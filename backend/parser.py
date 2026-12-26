"""Multi-format question bank parser (.txt, .pdf, .docx, .xlsx, .csv, direct text)."""

from __future__ import annotations

import csv
import io
import re
from typing import Dict, List, Optional, Tuple

from .classifier import classify_question_offline
from .models import QuestionCreate

# Header / section markers that may indicate question type in raw documents
SECTION_QTYPE_HINTS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"^[一二三四五六七八九十]+[、.．]\s*.*多选"), "multi_choice"),
    (re.compile(r"^[一二三四五六七八九十]+[、.．]\s*.*单选"), "single_choice"),
    (re.compile(r"^[一二三四五六七八九十]+[、.．]\s*.*选择"), "single_choice"),
    (re.compile(r"^[一二三四五六七八九十]+[、.．]\s*.*判断"), "true_false"),
    (re.compile(r"^[一二三四五六七八九十]+[、.．]\s*.*填空"), "fill_blank"),
    (re.compile(r"^[一二三四五六七八九十]+[、.．]\s*.*(?:简答|解答|计算|论述|翻译|材料|分析)"), "short_answer"),
]

QUESTION_START_RE = re.compile(
    r"^\s*(?:第\s*\d+\s*题[：:、.．\s]*|\d+\s*[.．、)）]\s*|[\(（]\s*\d+\s*[\)）]\s*)(.+)$"
)
OPTION_LINE_RE = re.compile(r"^\s*([A-F])\s*[.．、:：)）]\s*(.+)$")
INLINE_OPTIONS_RE = re.compile(r"(?:^|\s)([A-F])\s*[.．、)）]\s*")
ANSWER_RE = re.compile(r"^\s*(?:【\s*(?:参考)?答案\s*】|(?:参考|标准)?答案\s*[：:]\s*)(.*)$")
ANALYSIS_RE = re.compile(r"^\s*(?:【\s*(?:答案)?解析\s*】|(?:答案|试题)?解析\s*[：:]\s*)(.*)$")
TAG_LINE_RE = re.compile(r"^\s*(?:【\s*知识点\s*】|知识点\s*[：:]\s*|标签\s*[：:]\s*)(.*)$")
DIFF_LINE_RE = re.compile(r"^\s*(?:【\s*难度\s*】|难度\s*[：:]\s*)(.*)$")
SUBJECT_LINE_RE = re.compile(r"^\s*(?:【\s*学科\s*】|学科\s*[：:]\s*|科目\s*[：:]\s*)(.*)$")


def _map_qtype_cn(raw: str) -> Optional[str]:
    v = raw.strip().lower()
    if v in ("single_choice", "单选", "单选题", "单项选择题", "选择", "选择题"):
        return "single_choice"
    if v in ("multi_choice", "多选", "多选题", "多项选择题"):
        return "multi_choice"
    if v in ("true_false", "判断", "判断题", "是非题"):
        return "true_false"
    if v in ("fill_blank", "填空", "填空题"):
        return "fill_blank"
    if v in ("short_answer", "简答", "简答题", "解答题", "主观题", "计算题", "论述题", "应用题", "材料分析"):
        return "short_answer"
    return None


def _map_difficulty_cn(raw: str) -> Optional[str]:
    v = raw.strip().lower()
    if v in ("basic", "基础", "简单", "易", "容易", "1"):
        return "basic"
    if v in ("medium", "中等", "中", "一般", "适中", "2"):
        return "medium"
    if v in ("advanced", "拔高", "困难", "难", "较难", "难题", "3"):
        return "advanced"
    return None


def _split_inline_options(line: str) -> List[str]:
    """Handle single-line options like 'A. 1   B. 2   C. 3   D. 4'."""
    matches = list(INLINE_OPTIONS_RE.finditer(line))
    if len(matches) < 2:
        m = OPTION_LINE_RE.match(line)
        return [f"{m.group(1)}. {m.group(2).strip()}"] if m else []
    out: List[str] = []
    for idx, m in enumerate(matches):
        letter = m.group(1)
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(line)
        body = line[start:end].strip()
        if body:
            out.append(f"{letter}. {body}")
    return out


def parse_plain_text(
    text: str,
    default_subject: str = "自动识别",
    default_tags: Optional[List[str]] = None,
    source_name: str = "文本解析",
) -> List[QuestionCreate]:
    """Parse numbered Chinese/English questions from plain text."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: List[Dict[str, object]] = []
    current: Optional[Dict[str, object]] = None
    section_qtype: Optional[str] = None
    mode = "stem"

    def flush_current() -> None:
        nonlocal current
        if current and str(current["stem"]).strip():
            blocks.append(current)
        current = None

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue

        # Check section heading like "一、单项选择题"
        matched_section = False
        for pat, qt in SECTION_QTYPE_HINTS:
            if pat.match(line):
                flush_current()
                section_qtype = qt
                matched_section = True
                break
        if matched_section:
            continue

        # Check new question start
        q_match = QUESTION_START_RE.match(line)
        if q_match:
            # Guard: avoid false positive when inside analysis and numbered step like "1. 保留..."
            if current is not None and mode in ("answer", "analysis") and len(q_match.group(1)) < 15:
                if mode == "analysis":
                    current["analysis"] = (str(current["analysis"]) + " " + line).strip()
                    continue
            flush_current()
            stem_text = q_match.group(1).strip()
            # Check inline answer/options on same line
            current = {
                "stem": stem_text,
                "options": [],
                "answer": "",
                "analysis": "",
                "tags": [],
                "qtype_hint": section_qtype,
                "difficulty_hint": None,
                "subject_hint": default_subject,
            }
            mode = "stem"
            continue

        if current is None:
            # Unnumbered first question fallback
            current = {
                "stem": line,
                "options": [],
                "answer": "",
                "analysis": "",
                "tags": [],
                "qtype_hint": section_qtype,
                "difficulty_hint": None,
                "subject_hint": default_subject,
            }
            mode = "stem"
            continue

        # Metadata lines
        m_ans = ANSWER_RE.match(line)
        if m_ans:
            ans_body = m_ans.group(1).strip()
            # Handle inline "答案：B  解析：xxx"
            inline_an = re.search(r"(?:【解析】|解析[：:])\s*(.+)$", ans_body)
            if inline_an:
                current["answer"] = ans_body[: inline_an.start()].strip()
                current["analysis"] = inline_an.group(1).strip()
                mode = "analysis"
            else:
                current["answer"] = ans_body
                mode = "answer"
            continue

        m_ana = ANALYSIS_RE.match(line)
        if m_ana:
            current["analysis"] = m_ana.group(1).strip()
            mode = "analysis"
            continue

        m_tag = TAG_LINE_RE.match(line)
        if m_tag:
            raw_tags = re.split(r"[,，、;；/|]+", m_tag.group(1))
            current["tags"] = [t.strip() for t in raw_tags if t.strip()]
            continue

        m_diff = DIFF_LINE_RE.match(line)
        if m_diff:
            current["difficulty_hint"] = _map_difficulty_cn(m_diff.group(1))
            continue

        m_subj = SUBJECT_LINE_RE.match(line)
        if m_subj and m_subj.group(1).strip():
            current["subject_hint"] = m_subj.group(1).strip()
            continue

        # Option line (single or multiple inline options)
        if OPTION_LINE_RE.match(line):
            parsed_opts = _split_inline_options(line)
            if parsed_opts:
                opts_list = current["options"]
                assert isinstance(opts_list, list)
                opts_list.extend(parsed_opts)
                mode = "options"
                continue

        # Continuation line
        if mode == "analysis":
            current["analysis"] = (str(current["analysis"]) + "\n" + line).strip()
        elif mode == "answer":
            current["answer"] = (str(current["answer"]) + " " + line).strip()
        elif mode == "options" and isinstance(current["options"], list) and current["options"]:
            current["options"][-1] = f"{current['options'][-1]} {line}"
        else:
            current["stem"] = (str(current["stem"]) + "\n" + line).strip()

    flush_current()

    results: List[QuestionCreate] = []
    for blk in blocks:
        tags_combined = list(default_tags or [])
        blk_tags = blk.get("tags")
        if isinstance(blk_tags, list):
            tags_combined.extend(str(t) for t in blk_tags)
        results.append(
            classify_question_offline(
                stem=str(blk["stem"]),
                options=list(blk["options"]),  # type: ignore[arg-type]
                answer=str(blk["answer"]),
                analysis=str(blk["analysis"]),
                subject_hint=str(blk["subject_hint"]),
                qtype_hint=blk["qtype_hint"] if isinstance(blk["qtype_hint"], str) else None,
                difficulty_hint=blk["difficulty_hint"] if isinstance(blk["difficulty_hint"], str) else None,
                extra_tags=tags_combined,
                source=source_name,
            )
        )
    return results


def _decode_bytes_auto(raw: bytes) -> str:
    """Auto-detect UTF-8 (with/without BOM) or GBK/GB18030 for Chinese files."""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _parse_tabular_rows(
    headers: List[str],
    rows: List[List[str]],
    default_subject: str,
    default_tags: Optional[List[str]],
    source_name: str,
) -> List[QuestionCreate]:
    """Parse structured CSV/XLSX rows with flexible Chinese/English column headers."""
    col_map: Dict[str, int] = {}
    for idx, h in enumerate(headers):
        key = h.strip().lower()
        if any(k in key for k in ("题干", "题目", "问题", "stem", "question")):
            col_map.setdefault("stem", idx)
        elif any(k in key for k in ("学科", "科目", "subject")):
            col_map.setdefault("subject", idx)
        elif any(k in key for k in ("题型", "类型", "type", "qtype")):
            col_map.setdefault("qtype", idx)
        elif any(k in key for k in ("难度", "difficulty", "level")):
            col_map.setdefault("difficulty", idx)
        elif any(k in key for k in ("答案", "answer")):
            col_map.setdefault("answer", idx)
        elif any(k in key for k in ("解析", "analysis", "explanation")):
            col_map.setdefault("analysis", idx)
        elif any(k in key for k in ("知识点", "标签", "tag")):
            col_map.setdefault("tags", idx)
        elif any(k in key for k in ("分值", "分数", "score")):
            col_map.setdefault("score", idx)
        elif any(k in key for k in ("选项", "options")):
            for letter in ("a", "b", "c", "d", "e", "f"):
                if key.endswith(letter) or f"选项{letter}" in key or f"option_{letter}" in key or f"option {letter}" in key:
                    col_map[f"opt_{letter}"] = idx
                    break
            else:
                col_map.setdefault("options", idx)
        elif key in ("a", "b", "c", "d", "e", "f"):
            col_map[f"opt_{key}"] = idx

    if "stem" not in col_map and headers:
        # Fallback: treat first column as stem
        col_map["stem"] = 0

    def cell(row: List[str], name: str) -> str:
        idx = col_map.get(name)
        if idx is None or idx >= len(row):
            return ""
        return str(row[idx] or "").strip()

    questions: List[QuestionCreate] = []
    for row in rows:
        stem = cell(row, "stem")
        if not stem:
            continue

        opts: List[str] = []
        for letter in ("a", "b", "c", "d", "e", "f"):
            val = cell(row, f"opt_{letter}")
            if val:
                prefix = f"{letter.upper()}."
                opts.append(val if re.match(r"^[A-Fa-f][.．、]", val) else f"{prefix} {val}")
        if not opts:
            raw_opts = cell(row, "options")
            if raw_opts:
                parts = re.split(r"[\n|；;]+", raw_opts)
                for idx, p in enumerate(parts):
                    p = p.strip()
                    if not p:
                        continue
                    if re.match(r"^[A-Fa-f][.．、)）]", p):
                        opts.append(p)
                    elif idx < 6:
                        opts.append(f"{chr(65 + idx)}. {p}")

        raw_tags = cell(row, "tags")
        row_tags = [t.strip() for t in re.split(r"[,，、;；/|]+", raw_tags) if t.strip()]
        combined_tags = list(default_tags or []) + row_tags

        score_val: Optional[float] = None
        raw_score = cell(row, "score")
        if raw_score:
            try:
                score_val = float(raw_score)
            except ValueError:
                score_val = None

        subj_val = cell(row, "subject") or default_subject
        questions.append(
            classify_question_offline(
                stem=stem,
                options=opts,
                answer=cell(row, "answer"),
                analysis=cell(row, "analysis"),
                subject_hint=subj_val,
                qtype_hint=_map_qtype_cn(cell(row, "qtype")),
                difficulty_hint=_map_difficulty_cn(cell(row, "difficulty")),
                extra_tags=combined_tags,
                score_hint=score_val,
                source=source_name,
            )
        )
    return questions


def parse_uploaded_file(
    filename: str,
    content: bytes,
    default_subject: str = "自动识别",
    default_tags: Optional[List[str]] = None,
) -> List[QuestionCreate]:
    """Dispatch multi-format file bytes (.txt, .csv, .xlsx, .docx, .pdf) to parser."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    source_name = f"文件导入: {filename}"

    if ext in ("txt", "md"):
        text = _decode_bytes_auto(content)
        return parse_plain_text(text, default_subject, default_tags, source_name)

    if ext == "csv":
        text = _decode_bytes_auto(content)
        reader = csv.reader(io.StringIO(text))
        all_rows = [[c.strip() for c in r] for r in reader if any(c.strip() for c in r)]
        if not all_rows:
            return []
        return _parse_tabular_rows(all_rows[0], all_rows[1:], default_subject, default_tags, source_name)

    if ext in ("xlsx", "xlsm"):
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        all_rows: List[List[str]] = []
        for row in ws.iter_rows(values_only=True):
            str_row = [("" if v is None else str(v).strip()) for v in row]
            if any(str_row):
                all_rows.append(str_row)
        wb.close()
        if not all_rows:
            return []
        return _parse_tabular_rows(all_rows[0], all_rows[1:], default_subject, default_tags, source_name)

    if ext == "docx":
        from docx import Document

        doc = Document(io.BytesIO(content))
        parts: List[str] = []
        for p in doc.paragraphs:
            if p.text.strip():
                parts.append(p.text.strip())
        # Also inspect tables in case questions are stored in Word tables
        for tbl in doc.tables:
            for row in tbl.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" ".join(cells))
        return parse_plain_text("\n".join(parts), default_subject, default_tags, source_name)

    if ext == "pdf":
        import pymupdf

        doc = pymupdf.open(stream=content, filetype="pdf")
        pages_text = [page.get_text("text") for page in doc]
        doc.close()
        return parse_plain_text("\n".join(pages_text), default_subject, default_tags, source_name)

    raise ValueError(f"暂不支持的文件格式: .{ext}（支持 .txt / .pdf / .docx / .xlsx / .csv）")
