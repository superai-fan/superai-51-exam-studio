"""Publication-grade multi-format exam exporter (.docx, .pdf, .xlsx, .zip)."""

from __future__ import annotations

import io
import os
import pathlib
import zipfile
from typing import Dict, List, Optional, Tuple

from .models import (
    CHINESE_NUMERALS,
    DIFFICULTY_LABELS,
    PaperHeaderConfig,
    PaperItem,
    QTYPE_LABELS,
    QTYPE_ORDER,
)


def _group_items_by_section(items: List[PaperItem]) -> List[Tuple[str, str, List[PaperItem]]]:
    """Group paper items by question type in canonical exam order while preserving user order within each type."""
    sections: List[Tuple[str, str, List[PaperItem]]] = []
    for qt in QTYPE_ORDER:
        grp = [it for it in items if it.qtype == qt]
        if grp:
            sections.append((qt, QTYPE_LABELS[qt], grp))
    return sections


def _fmt_score(val: float) -> str:
    return str(int(val)) if float(val).is_integer() else f"{val:.1f}"


def _section_heading_text(idx: int, label: str, items: List[PaperItem]) -> str:
    cn = CHINESE_NUMERALS[idx] if idx < len(CHINESE_NUMERALS) else str(idx + 1)
    total = sum(it.score for it in items)
    scores = {it.score for it in items}
    if len(scores) == 1:
        unit = _fmt_score(items[0].score)
        return f"{cn}、{label}（本大题共 {len(items)} 小题，每小题 {unit} 分，共 {_fmt_score(total)} 分）"
    return f"{cn}、{label}（本大题共 {len(items)} 小题，共 {_fmt_score(total)} 分）"


# ==================== DOCX Exporter ====================


def _set_cn_font(run, font_name: str = "宋体", size_pt: float = 10.5, bold: bool = False, rgb=None) -> None:
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    if rgb is not None:
        run.font.color.rgb = RGBColor(*rgb)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        from docx.oxml import OxmlElement

        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), font_name)


def _set_cell_shading(cell, fill_hex: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill_hex)
    tc_pr.append(shd)


def export_docx_bytes(
    header: PaperHeaderConfig,
    items: List[PaperItem],
    answer_sheet: bool = False,
) -> bytes:
    """Generate crisp A4 Chinese Word exam paper or standalone answer/analysis sheet."""
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.0)

    sections = _group_items_by_section(items)
    total_score = sum(it.score for it in items)

    # Sealing line block at top/margin if enabled on exam sheet
    if header.show_sealing_line and not answer_sheet:
        p_stu = doc.add_paragraph()
        p_stu.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_stu.paragraph_format.space_after = Pt(4)
        stu_str = "    ".join(f"{f}：____________" for f in header.student_fields)
        r_stu = p_stu.add_run(stu_str)
        _set_cn_font(r_stu, "宋体", 9.5)

        p_seal = doc.add_paragraph()
        p_seal.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_seal.paragraph_format.space_after = Pt(10)
        seal_banner = f"-------------------- {header.sealing_text} --------------------"
        r_seal = p_seal.add_run(seal_banner)
        _set_cn_font(r_seal, "黑体", 9.0, bold=True, rgb=(90, 98, 112))

    # School / Institution Header
    if header.school_name.strip():
        p_sch = doc.add_paragraph()
        p_sch.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_sch.paragraph_format.space_after = Pt(2)
        r_sch = p_sch.add_run(header.school_name.strip())
        _set_cn_font(r_sch, "黑体", 11.5, bold=True, rgb=(51, 65, 85))

    # Main Title
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(4)
    title_text = f"{header.title}（参考答案与解析）" if answer_sheet else header.title
    r_title = p_title.add_run(title_text)
    _set_cn_font(r_title, "黑体", 16.0, bold=True, rgb=(15, 23, 42))

    # Subtitle & Meta line
    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_meta.paragraph_format.space_after = Pt(8)
    meta_text = (
        f"学科：{header.subject}    考试时间：{header.duration_minutes} 分钟    "
        f"满分：{_fmt_score(total_score)} 分    共 {len(items)} 题"
    )
    if header.subtitle.strip():
        meta_text = f"{header.subtitle.strip()}\n{meta_text}"
    r_meta = p_meta.add_run(meta_text)
    _set_cn_font(r_meta, "宋体", 10.0, rgb=(71, 85, 105))

    # Score grid table (only on exam paper)
    if header.show_score_table and not answer_sheet and sections:
        cols = len(sections) + 2
        tbl = doc.add_table(rows=2, cols=cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.style = "Table Grid"
        headers_row = ["题号"] + [
            CHINESE_NUMERALS[i] if i < len(CHINESE_NUMERALS) else str(i + 1)
            for i in range(len(sections))
        ] + ["总分"]
        for c_idx, text_val in enumerate(headers_row):
            cell = tbl.cell(0, c_idx)
            _set_cell_shading(cell, "F1F5F9")
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(text_val)
            _set_cn_font(r, "黑体", 9.5, bold=True)
        lbl_cell = tbl.cell(1, 0)
        p_lbl = lbl_cell.paragraphs[0]
        p_lbl.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _set_cn_font(p_lbl.add_run("得分"), "黑体", 9.5, bold=True)
        for c_idx in range(1, cols):
            p_empty = tbl.cell(1, c_idx).paragraphs[0]
            p_empty.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _set_cn_font(p_empty.add_run(" "), "宋体", 10.0)

    # Exam precautions
    if header.precautions.strip() and not answer_sheet:
        p_pre = doc.add_paragraph()
        p_pre.paragraph_format.space_before = Pt(8)
        p_pre.paragraph_format.space_after = Pt(8)
        r_pre_lbl = p_pre.add_run("注意事项：\n")
        _set_cn_font(r_pre_lbl, "黑体", 9.5, bold=True)
        r_pre = p_pre.add_run(header.precautions.strip())
        _set_cn_font(r_pre, "宋体", 9.0, rgb=(71, 85, 105))

    # Questions or Answer Key Body
    global_idx = 1
    for sec_idx, (qt, label, sec_items) in enumerate(sections):
        p_sec = doc.add_paragraph()
        p_sec.paragraph_format.space_before = Pt(10)
        p_sec.paragraph_format.space_after = Pt(6)
        r_sec = p_sec.add_run(_section_heading_text(sec_idx, label, sec_items))
        _set_cn_font(r_sec, "黑体", 11.5, bold=True, rgb=(15, 23, 42))

        for it in sec_items:
            if not answer_sheet:
                p_q = doc.add_paragraph()
                p_q.paragraph_format.space_before = Pt(4)
                p_q.paragraph_format.space_after = Pt(2)
                r_num = p_q.add_run(f"{global_idx}. ")
                _set_cn_font(r_num, "宋体", 10.5, bold=True)
                r_stem = p_q.add_run(f"{it.stem}  （{_fmt_score(it.score)}分）")
                _set_cn_font(r_stem, "宋体", 10.5)

                if it.options:
                    # Pair short options 2 per line, or 1 per line if long
                    max_opt_len = max(len(o) for o in it.options)
                    if max_opt_len <= 18 and len(it.options) == 4:
                        for row_pair in ((0, 1), (2, 3)):
                            p_opt = doc.add_paragraph()
                            p_opt.paragraph_format.left_indent = Cm(0.6)
                            p_opt.paragraph_format.space_after = Pt(2)
                            line_str = f"{it.options[row_pair[0]]:<24}    {it.options[row_pair[1]]}"
                            _set_cn_font(p_opt.add_run(line_str), "宋体", 10.0)
                    else:
                        for opt in it.options:
                            p_opt = doc.add_paragraph()
                            p_opt.paragraph_format.left_indent = Cm(0.6)
                            p_opt.paragraph_format.space_after = Pt(2)
                            _set_cn_font(p_opt.add_run(opt), "宋体", 10.0)

                if qt == "short_answer":
                    for _ in range(4):
                        p_sp = doc.add_paragraph()
                        p_sp.paragraph_format.space_after = Pt(8)
                        _set_cn_font(p_sp.add_run(" "), "宋体", 10.0)
            else:
                p_ans = doc.add_paragraph()
                p_ans.paragraph_format.space_before = Pt(4)
                p_ans.paragraph_format.space_after = Pt(2)
                _set_cn_font(p_ans.add_run(f"{global_idx}. 【参考答案】"), "黑体", 10.5, bold=True, rgb=(29, 78, 216))
                _set_cn_font(p_ans.add_run(f"{it.answer or '略'}  （{_fmt_score(it.score)}分 · {DIFFICULTY_LABELS.get(it.difficulty, '中等')}）"), "宋体", 10.5, bold=True)

                p_ana = doc.add_paragraph()
                p_ana.paragraph_format.left_indent = Cm(0.5)
                p_ana.paragraph_format.space_after = Pt(4)
                _set_cn_font(p_ana.add_run("【试题解析】"), "黑体", 9.5, bold=True, rgb=(71, 85, 105))
                _set_cn_font(p_ana.add_run(it.analysis or "暂无解析"), "宋体", 9.5, rgb=(51, 65, 85))
                if it.tags:
                    p_tag = doc.add_paragraph()
                    p_tag.paragraph_format.left_indent = Cm(0.5)
                    p_tag.paragraph_format.space_after = Pt(4)
                    _set_cn_font(p_tag.add_run(f"【考查知识点】{' / '.join(it.tags)}"), "宋体", 9.0, rgb=(100, 116, 139))

            global_idx += 1

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_docx_zip_bytes(header: PaperHeaderConfig, items: List[PaperItem], prefix: str = "SuperAI智卷通试卷") -> bytes:
    """Create a ZIP containing both the clean exam paper .docx and standalone answer sheet .docx."""
    exam_bytes = export_docx_bytes(header, items, answer_sheet=False)
    ans_bytes = export_docx_bytes(header, items, answer_sheet=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{prefix}-试题卷.docx", exam_bytes)
        zf.writestr(f"{prefix}-答案与解析卷.docx", ans_bytes)
    return buf.getvalue()


# ==================== PDF Exporter (Windows Chinese TrueType Font Discovery) ====================

_REGISTERED_CN_FONT: Optional[str] = None


def _discover_and_register_cn_font() -> str:
    """Locate a Windows Chinese TrueType font and register it with ReportLab."""
    global _REGISTERED_CN_FONT
    if _REGISTERED_CN_FONT:
        return _REGISTERED_CN_FONT

    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    windir = os.environ.get("WINDIR", "")
    search_dirs: List[pathlib.Path] = []
    if windir:
        search_dirs.append(pathlib.Path(windir) / "Fonts")
    search_dirs.extend(
        [
            pathlib.Path("/usr/share/fonts"),
            pathlib.Path("/System/Library/Fonts"),
        ]
    )

    candidates = [
        ("SuperAI_MSYH", "msyh.ttc", 0),
        ("SuperAI_SimHei", "simhei.ttf", None),
        ("SuperAI_SimSun", "simsun.ttc", 0),
        ("SuperAI_SimKai", "simkai.ttf", None),
        ("SuperAI_STSong", "STSONG.TTF", None),
    ]

    for font_name, filename, sub_idx in candidates:
        for directory in search_dirs:
            fp = directory / filename
            if fp.is_file():
                try:
                    if sub_idx is not None:
                        pdfmetrics.registerFont(TTFont(font_name, str(fp), subfontIndex=sub_idx))
                    else:
                        pdfmetrics.registerFont(TTFont(font_name, str(fp)))
                    _REGISTERED_CN_FONT = font_name
                    return font_name
                except Exception:
                    continue

    # Fallback built-in CID Chinese font in ReportLab (zero external files needed)
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont

    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    _REGISTERED_CN_FONT = "STSong-Light"
    return _REGISTERED_CN_FONT


def _xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )


def export_pdf_bytes(
    header: PaperHeaderConfig,
    items: List[PaperItem],
    answer_sheet: bool = False,
) -> bytes:
    """Render clean A4 Chinese PDF exam paper or answer/analysis sheet using ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font_name = _discover_and_register_cn_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2.0 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=header.title,
        author="SuperAI 智卷通",
    )

    s_school = ParagraphStyle("school", fontName=font_name, fontSize=11, leading=15, alignment=TA_CENTER, textColor=colors.HexColor("#334155"))
    s_title = ParagraphStyle("title", fontName=font_name, fontSize=16, leading=22, alignment=TA_CENTER, textColor=colors.HexColor("#0F172A"), spaceAfter=4)
    s_meta = ParagraphStyle("meta", fontName=font_name, fontSize=9.5, leading=14, alignment=TA_CENTER, textColor=colors.HexColor("#475569"), spaceAfter=8)
    s_seal = ParagraphStyle("seal", fontName=font_name, fontSize=9, leading=13, alignment=TA_CENTER, textColor=colors.HexColor("#64748B"), spaceAfter=6)
    s_sec = ParagraphStyle("sec", fontName=font_name, fontSize=11.5, leading=17, alignment=TA_LEFT, textColor=colors.HexColor("#0F172A"), spaceBefore=10, spaceAfter=5)
    s_q = ParagraphStyle("q", fontName=font_name, fontSize=10.5, leading=16, alignment=TA_LEFT, textColor=colors.HexColor("#1E293B"), spaceBefore=4, spaceAfter=2)
    s_opt = ParagraphStyle("opt", fontName=font_name, fontSize=10, leading=15, leftIndent=16, textColor=colors.HexColor("#334155"), spaceAfter=1.5)
    s_ans = ParagraphStyle("ans", fontName=font_name, fontSize=10, leading=15, leftIndent=12, textColor=colors.HexColor("#1D4ED8"), spaceAfter=2)
    s_ana = ParagraphStyle("ana", fontName=font_name, fontSize=9.5, leading=14.5, leftIndent=12, textColor=colors.HexColor("#475569"), spaceAfter=5)

    sections = _group_items_by_section(items)
    total_score = sum(it.score for it in items)
    story: List[object] = []

    if header.show_sealing_line and not answer_sheet:
        stu_str = "    ".join(f"{f}：________" for f in header.student_fields)
        story.append(Paragraph(_xml_escape(stu_str), s_seal))
        story.append(Paragraph(_xml_escape(f"- - - - - - -  {header.sealing_text}  - - - - - - -"), s_seal))

    if header.school_name.strip():
        story.append(Paragraph(_xml_escape(header.school_name.strip()), s_school))

    title_str = f"{header.title}（参考答案与解析）" if answer_sheet else header.title
    story.append(Paragraph(_xml_escape(title_str), s_title))

    meta_str = (
        f"学科：{header.subject}　|　时长：{header.duration_minutes} 分钟　|　"
        f"满分：{_fmt_score(total_score)} 分　|　共 {len(items)} 题"
    )
    if header.subtitle.strip():
        meta_str = f"{header.subtitle.strip()}\n{meta_str}"
    story.append(Paragraph(_xml_escape(meta_str), s_meta))

    if header.show_score_table and not answer_sheet and sections:
        top_row = ["题号"] + [
            CHINESE_NUMERALS[i] if i < len(CHINESE_NUMERALS) else str(i + 1)
            for i in range(len(sections))
        ] + ["总分"]
        bot_row = ["得分"] + [""] * (len(sections) + 1)
        tbl = Table([top_row, bot_row], hAlign="CENTER")
        tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), font_name),
                    ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                    ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#94A3B8")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ]
            )
        )
        story.append(tbl)
        story.append(Spacer(1, 8))

    if header.precautions.strip() and not answer_sheet:
        story.append(Paragraph(_xml_escape("注意事项：\n" + header.precautions.strip()), s_ana))

    global_idx = 1
    for sec_idx, (qt, label, sec_items) in enumerate(sections):
        story.append(Paragraph(_xml_escape(_section_heading_text(sec_idx, label, sec_items)), s_sec))
        for it in sec_items:
            if not answer_sheet:
                story.append(
                    Paragraph(
                        _xml_escape(f"{global_idx}. {it.stem}  （{_fmt_score(it.score)}分）"),
                        s_q,
                    )
                )
                for opt in it.options:
                    story.append(Paragraph(_xml_escape(opt), s_opt))
                if qt == "short_answer":
                    story.append(Spacer(1, 46))
            else:
                story.append(
                    Paragraph(
                        _xml_escape(
                            f"{global_idx}. 【参考答案】{it.answer or '略'}  "
                            f"（{_fmt_score(it.score)}分 · {DIFFICULTY_LABELS.get(it.difficulty, '中等')}）"
                        ),
                        s_ans,
                    )
                )
                ana_text = f"【试题解析】{it.analysis or '暂无解析'}"
                if it.tags:
                    ana_text += f"\n【考查知识点】{' / '.join(it.tags)}"
                story.append(Paragraph(_xml_escape(ana_text), s_ana))
            global_idx += 1

    doc.build(story)
    return buf.getvalue()


# ==================== XLSX Exporter (试卷明细 + 双向细目表) ====================


def export_xlsx_bytes(header: PaperHeaderConfig, items: List[PaperItem]) -> bytes:
    """Generate styled Excel workbook: Sheet 1 = 试卷题目明细, Sheet 2 = 双向细目表与难度统计."""
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "试卷题目明细"

    thin_side = Side(style="thin", color="CBD5E1")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="微软雅黑", size=10.5, bold=True, color="FFFFFF")
    body_font = Font(name="微软雅黑", size=10)
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

    columns = ["题号", "学科", "题型", "难度", "分值", "题干", "选项", "参考答案", "试题解析", "知识点标签"]
    ws1.append(columns)
    for col_idx in range(1, len(columns) + 1):
        cell = ws1.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws1.row_dimensions[1].height = 26

    sections = _group_items_by_section(items)
    ordered_items: List[PaperItem] = [it for _, _, grp in sections for it in grp]

    for idx, it in enumerate(ordered_items, start=1):
        row_vals = [
            idx,
            it.subject,
            QTYPE_LABELS.get(it.qtype, it.qtype),
            DIFFICULTY_LABELS.get(it.difficulty, it.difficulty),
            it.score,
            it.stem,
            "\n".join(it.options),
            it.answer,
            it.analysis,
            "、".join(it.tags),
        ]
        ws1.append(row_vals)
        r_num = idx + 1
        for c_idx in range(1, len(columns) + 1):
            c = ws1.cell(row=r_num, column=c_idx)
            c.font = body_font
            c.border = border
            c.alignment = Alignment(
                horizontal="center" if c_idx in (1, 2, 3, 4, 5) else "left",
                vertical="center",
                wrap_text=True,
            )
            if idx % 2 == 0:
                c.fill = zebra_fill

    col_widths = [8, 14, 14, 10, 9, 44, 34, 22, 42, 24]
    for c_idx, width in enumerate(col_widths, start=1):
        col_letter = openpyxl.utils.get_column_letter(c_idx)
        ws1.column_dimensions[col_letter].width = width
    ws1.freeze_panes = "A2"

    # Sheet 2: 双向细目表与分值难度统计
    ws2 = wb.create_sheet(title="双向细目表统计")
    ws2.append(["试卷名称", header.title, "学科", header.subject, "考试时长(分钟)", header.duration_minutes])
    ws2.append([])
    stat_headers = ["题型", "基础(题)", "中等(题)", "拔高(题)", "小计(题)", "小计(分)", "分值占比(%)"]
    ws2.append(stat_headers)
    for c_idx in range(1, len(stat_headers) + 1):
        c = ws2.cell(row=3, column=c_idx)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border

    total_score = sum(it.score for it in ordered_items) or 1.0
    row_cursor = 4
    for qt, label, grp in sections:
        c_basic = sum(1 for x in grp if x.difficulty == "basic")
        c_med = sum(1 for x in grp if x.difficulty == "medium")
        c_adv = sum(1 for x in grp if x.difficulty == "advanced")
        s_score = round(sum(x.score for x in grp), 2)
        ratio = round(s_score / total_score * 100.0, 1)
        ws2.append([label, c_basic, c_med, c_adv, len(grp), s_score, ratio])
        for c_idx in range(1, 8):
            c = ws2.cell(row=row_cursor, column=c_idx)
            c.font = body_font
            c.border = border
            c.alignment = Alignment(horizontal="center", vertical="center")
        row_cursor += 1

    # Total row
    tot_basic = sum(1 for x in ordered_items if x.difficulty == "basic")
    tot_med = sum(1 for x in ordered_items if x.difficulty == "medium")
    tot_adv = sum(1 for x in ordered_items if x.difficulty == "advanced")
    ws2.append(["合计", tot_basic, tot_med, tot_adv, len(ordered_items), round(sum(it.score for it in ordered_items), 2), 100.0])
    for c_idx in range(1, 8):
        c = ws2.cell(row=row_cursor, column=c_idx)
        c.font = Font(name="微软雅黑", size=10.5, bold=True)
        c.fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
        c.border = border
        c.alignment = Alignment(horizontal="center", vertical="center")

    # Knowledge point coverage breakdown
    row_cursor += 2
    ws2.cell(row=row_cursor, column=1, value="知识点覆盖分布").font = Font(name="微软雅黑", size=11, bold=True)
    row_cursor += 1
    ws2.append(["知识点", "考查题数", "涉及分值"])
    for c_idx in range(1, 4):
        c = ws2.cell(row=row_cursor, column=c_idx)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border
    row_cursor += 1

    kp_stats: Dict[str, Tuple[int, float]] = {}
    for it in ordered_items:
        for t in (it.tags or ["未标注知识点"]):
            cnt, sc = kp_stats.get(t, (0, 0.0))
            kp_stats[t] = (cnt + 1, round(sc + it.score, 2))
    for tag, (cnt, sc) in sorted(kp_stats.items(), key=lambda kv: (-kv[1][1], kv[0])):
        ws2.append([tag, cnt, sc])
        for c_idx in range(1, 4):
            c = ws2.cell(row=row_cursor, column=c_idx)
            c.font = body_font
            c.border = border
            c.alignment = Alignment(horizontal="center" if c_idx > 1 else "left", vertical="center")
        row_cursor += 1

    for c_idx, width in enumerate([22, 14, 14, 14, 14, 14, 15], start=1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(c_idx)].width = width

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
