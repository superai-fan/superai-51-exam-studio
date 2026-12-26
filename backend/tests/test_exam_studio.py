"""Comprehensive automated test suite for SuperAI 智卷通 (SuperAI ExamStudio)."""

from __future__ import annotations

import io
import pathlib
import sys
import zipfile

ROOT_DIR = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import openpyxl
import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.classifier import (
    classify_question_offline,
    compute_similarity,
    find_duplicate_pairs,
)
from backend.exporter import (
    export_docx_bytes,
    export_docx_zip_bytes,
    export_pdf_bytes,
    export_xlsx_bytes,
)
from backend.models import PaperHeaderConfig, PaperItem
from backend.parser import parse_plain_text, parse_uploaded_file


@pytest.fixture()
def client(tmp_path: pathlib.Path) -> TestClient:
    db_file = tmp_path / "test_bank.db"
    app = create_app(db_path=db_file, auto_seed=True)
    return TestClient(app)


@pytest.fixture()
def empty_client(tmp_path: pathlib.Path) -> TestClient:
    db_file = tmp_path / "empty_bank.db"
    app = create_app(db_path=db_file, auto_seed=False)
    return TestClient(app)


# ==================== 1. Multi-Format Import Fixtures & Tests ====================


def test_import_real_txt_csv_xlsx_docx_pdf(empty_client: TestClient, tmp_path: pathlib.Path) -> None:
    # 1) .txt fixture
    txt_bytes = (
        "一、单项选择题\n"
        "1. TCP 协议建立连接需要经过几次握手？（ ）\n"
        "A. 2次\nB. 3次\nC. 4次\nD. 5次\n"
        "答案：B\n解析：TCP 建立连接采用三次握手。\n\n"
        "二、填空题\n"
        "2. 函数 f(x) = x² 的导数为 ________。\n"
        "答案：2x\n解析：幂函数求导。\n"
    ).encode("utf-8")

    # 2) GBK-encoded .csv fixture (verifies UTF-8/GBK auto-detect!)
    csv_text = (
        "学科,题型,难度,题干,选项A,选项B,选项C,选项D,答案,解析,知识点,分值\n"
        "高中数学,单选,基础,集合{1,2}的子集个数为（）,2,3,4,8,C,2的2次方等于4,集合与逻辑,5\n"
        "考研政治,判断,基础,运动是物质的根本属性。,正确,错误,,,正确,唯物论核心考点,马原,2\n"
    )
    csv_bytes = csv_text.encode("gbk")

    # 3) Real .xlsx fixture
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["学科", "题型", "难度", "题干", "选项", "答案", "解析", "知识点"])
    ws.append([
        "计算机408",
        "多选",
        "拔高",
        "关于操作系统死锁的四个必要条件包括（）",
        "A. 互斥|B. 请求与保持|C. 不剥夺|D. 循环等待",
        "ABCD",
        "死锁四条件经典定义",
        "操作系统,死锁",
    ])
    xlsx_buf = io.BytesIO()
    wb.save(xlsx_buf)
    xlsx_bytes = xlsx_buf.getvalue()

    # 4) Real .docx fixture
    doc = Document()
    doc.add_paragraph("1. 简述银行家算法的核心思想及其所属死锁处理类别。")
    doc.add_paragraph("答案：属于死锁避免策略，通过安全性算法检查是否存在安全序列。")
    doc.add_paragraph("解析：在资源分配前预判系统是否处于安全状态。")
    docx_buf = io.BytesIO()
    doc.save(docx_buf)
    docx_bytes = docx_buf.getvalue()

    # 5) Real .pdf fixture generated via our reportlab exporter (contains real Chinese text!)
    sample_items = [
        PaperItem(
            question_id="pdf_seed_1",
            qtype="single_choice",
            difficulty="basic",
            subject="大学英语",
            stem="Not only ______ to speak, but he also chaired the session.",
            options=["A. was he invited", "B. he was invited", "C. did he invite", "D. invited he"],
            answer="A",
            analysis="Partial inversion after Not only.",
            tags=["语法结构"],
            score=2.0,
        )
    ]
    pdf_bytes = export_pdf_bytes(
        PaperHeaderConfig(
            school_name="",
            title="Test",
            subtitle="",
            show_sealing_line=False,
            show_score_table=False,
            precautions="",
        ),
        sample_items,
        answer_sheet=False,
    )

    # Verify direct parser on all 5 real formats
    assert len(parse_uploaded_file("sample.txt", txt_bytes)) == 2
    assert len(parse_uploaded_file("sample_gbk.csv", csv_bytes)) == 2
    assert len(parse_uploaded_file("sample.xlsx", xlsx_bytes)) == 1
    assert len(parse_uploaded_file("sample.docx", docx_bytes)) == 1
    parsed_pdf = parse_uploaded_file("sample.pdf", pdf_bytes)
    assert len(parsed_pdf) >= 1
    assert any("Not only" in q.stem for q in parsed_pdf)

    # Verify batch upload API endpoint with all 5 files at once
    files_payload = [
        ("files", ("sample.txt", txt_bytes, "text/plain")),
        ("files", ("sample_gbk.csv", csv_bytes, "text/csv")),
        ("files", ("sample.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")),
        ("files", ("sample.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
        ("files", ("sample.pdf", pdf_bytes, "application/pdf")),
    ]
    resp = empty_client.post(
        "/api/import/files",
        files=files_payload,
        data={"default_subject": "自动识别", "default_tags": "批量测试", "save_immediately": "true"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["saved_count"] >= 7
    assert all(f["status"] == "ok" for f in body["files"])


# ==================== 2. Offline Classification, Tagging & Fuzzy Dedup ====================


def test_offline_classification_and_tagging() -> None:
    q_single = classify_question_offline(
        stem="在操作系统中，采用 LRU 页面置换算法时缺页中断次数为（ ）",
        options=["A. 5", "B. 6", "C. 7", "D. 8"],
        answer="B",
    )
    assert q_single.qtype == "single_choice"
    assert q_single.subject == "计算机408"
    assert "操作系统" in q_single.tags

    q_multi = classify_question_offline(
        stem="关于等差数列的前n项和，下列正确的有（ ）",
        options=["A. 1", "B. 2", "C. 3", "D. 4"],
        answer="ABC",
    )
    assert q_multi.qtype == "multi_choice"
    assert q_multi.subject == "高中数学"

    q_tf = classify_question_offline(
        stem="快速排序在最坏情况下的时间复杂度为 O(n²)。",
        options=[],
        answer="正确",
    )
    assert q_tf.qtype == "true_false"
    assert len(q_tf.options) == 2

    q_fill = classify_question_offline(
        stem="某省增加值为 4800 亿元，同比增长 20%，基期量为 ________ 亿元。",
        options=[],
        answer="4000",
    )
    assert q_fill.qtype == "fill_blank"
    assert q_fill.subject == "考公行测"

    q_short = classify_question_offline(
        stem="请结合矛盾的普遍性与特殊性辩证关系原理，阐述坚持两个结合的哲学意义。",
        options=[],
        answer="矛盾的普遍性寓于特殊性之中，要实现共性与个性具体的历史的统一。",
    )
    assert q_short.qtype == "short_answer"
    assert q_short.difficulty == "advanced"
    assert q_short.subject == "考研政治"


def test_fuzzy_dedup_engine(empty_client: TestClient) -> None:
    # Insert 1 exact duplicate (differing only in numbering/punctuation) and 1 near-duplicate
    text = (
        "1. 已知集合 A = {x | x² - 3x + 2 ≤ 0}，集合 B = {x | 1 < x < 4}，求 A ∩ B。\n"
        "答案：B\n解析：完整解析说明。\n\n"
        "2. 已知集合 A = {x | x² - 3x + 2 ≤ 0}，集合 B = {x | 1 < x < 4}，求 A ∩ B！\n"
        "答案：B\n\n"
        "3. 已知集合 A = {x | x² - 3x + 2 ≤ 0}，集合 B = {x | 1 < x < 4}，则 A ∩ B 等于多少？\n"
        "答案：B\n"
    )
    r = empty_client.post(
        "/api/import/text",
        json={"text": text, "default_subject": "高中数学", "save_immediately": True},
    )
    assert r.status_code == 200
    assert r.json()["saved_count"] == 3

    sim = compute_similarity(
        "已知集合 A = {x | x² - 3x + 2 ≤ 0}，集合 B = {x | 1 < x < 4}，求 A ∩ B。",
        "已知集合 A = {x | x² - 3x + 2 ≤ 0}，集合 B = {x | 1 < x < 4}，则 A ∩ B 等于多少？",
    )
    assert sim >= 0.82

    dedup_resp = empty_client.post("/api/bank/dedup", json={"threshold": 0.82})
    assert dedup_resp.status_code == 200
    pairs = dedup_resp.json()["pairs"]
    assert len(pairs) >= 2
    assert any(p["exact"] is True and p["similarity"] == 1.0 for p in pairs)
    # Recommended keep should prefer the one with analysis
    exact_pair = next(p for p in pairs if p["exact"])
    keep_q = (
        exact_pair["question_a"]
        if exact_pair["recommended_keep_id"] == exact_pair["question_a"]["id"]
        else exact_pair["question_b"]
    )
    assert "完整解析" in keep_q["analysis"]


# ==================== 3. Demo Bank, Composer, Swap, Reorder & Persistence ====================


def test_demo_seed_compose_swap_save_and_ai_fallback(client: TestClient) -> None:
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["question_count"] >= 36

    # Compose rule-based exam paper
    compose_resp = client.post(
        "/api/composer/generate",
        json={
            "subjects": [],
            "tags": [],
            "counts": {
                "single_choice": 6,
                "multi_choice": 2,
                "true_false": 2,
                "fill_blank": 2,
                "short_answer": 2,
            },
            "scores": {
                "single_choice": 3,
                "multi_choice": 5,
                "true_false": 2,
                "fill_blank": 4,
                "short_answer": 10,
            },
            "difficulty_ratio": {"basic": 50, "medium": 35, "advanced": 15},
        },
    )
    assert compose_resp.status_code == 200
    paper_data = compose_resp.json()
    items = paper_data["items"]
    assert len(items) == 14
    assert paper_data["summary"]["total_score"] == 60.0

    # Test 1-click smart swap (智能换题)
    first_item = items[0]
    swap_resp = client.post(
        "/api/composer/swap",
        json={
            "current_question_id": first_item["question_id"],
            "exclude_ids": [x["question_id"] for x in items],
            "qtype": first_item["qtype"],
            "difficulty": first_item["difficulty"],
            "subject": first_item["subject"],
            "score": first_item["score"],
        },
    )
    assert swap_resp.status_code == 200
    swapped = swap_resp.json()["item"]
    assert swapped["question_id"] != first_item["question_id"]
    assert swapped["question_id"] not in {x["question_id"] for x in items}
    assert swapped["qtype"] == first_item["qtype"]

    # Reorder & Save paper to SQLite
    items[0], items[1] = items[1], swapped
    save_resp = client.post(
        "/api/papers",
        json={
            "name": "2026期中综合仿真测试卷",
            "header": paper_data["header"],
            "items": items,
        },
    )
    assert save_resp.status_code == 200
    saved_paper = save_resp.json()["item"]
    assert saved_paper["question_count"] == 14
    assert saved_paper["total_score"] == 60.0

    # Verify persisted paper retrieval
    get_resp = client.get(f"/api/papers/{saved_paper['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["item"]["name"] == "2026期中综合仿真测试卷"

    # Verify AI enhance gracefully falls back to offline engine when unconfigured
    ai_resp = client.post(
        "/api/ai/enhance",
        json={"ids": [items[0]["question_id"]], "generate_missing_answer": True, "reclassify": True},
    )
    assert ai_resp.status_code == 200
    assert ai_resp.json()["mode"] == "offline"
    assert ai_resp.json()["offline_refined_count"] == 1


# ==================== 4. Publication-Grade Exports (.docx, .zip, .pdf, .xlsx) ====================


def test_publication_grade_exports(client: TestClient) -> None:
    compose_resp = client.post(
        "/api/composer/generate",
        json={
            "counts": {
                "single_choice": 4,
                "multi_choice": 2,
                "true_false": 2,
                "fill_blank": 2,
                "short_answer": 1,
            },
            "scores": {
                "single_choice": 4,
                "multi_choice": 6,
                "true_false": 3,
                "fill_blank": 5,
                "short_answer": 12,
            },
        },
    )
    assert compose_resp.status_code == 200
    header = compose_resp.json()["header"]
    items = compose_resp.json()["items"]
    assert len(items) == 11

    export_payload = {
        "header": header,
        "items": items,
        "include_answers": False,
        "filename_prefix": "测试试卷",
    }

    # 1) .docx exam paper
    r_docx = client.post("/api/export/docx", json=export_payload)
    assert r_docx.status_code == 200
    assert len(r_docx.content) > 5000
    doc_exam = Document(io.BytesIO(r_docx.content))
    exam_text = "\n".join(p.text for p in doc_exam.paragraphs)
    assert "密 封 线 内 不 要 答 题" in exam_text
    assert "一、单项选择题" in exam_text
    assert len(doc_exam.tables) >= 1  # Score grid table present

    # 2) .docx standalone answer & analysis sheet
    r_ans = client.post(
        "/api/export/docx",
        json={**export_payload, "include_answers": True},
    )
    assert r_ans.status_code == 200
    doc_ans = Document(io.BytesIO(r_ans.content))
    ans_text = "\n".join(p.text for p in doc_ans.paragraphs)
    assert "参考答案与解析" in ans_text
    assert "【试题解析】" in ans_text

    # 3) .zip bundle containing both .docx files
    r_zip = client.post("/api/export/docx-zip", json=export_payload)
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = zf.namelist()
        assert len(names) == 2
        assert any("试题卷.docx" in n for n in names)
        assert any("答案与解析卷.docx" in n for n in names)

    # 4) .pdf exam paper + answer sheet (valid PDF + real Chinese text!)
    r_pdf = client.post("/api/export/pdf", json=export_payload)
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF-")
    pdf_doc = pymupdf.open(stream=r_pdf.content, filetype="pdf")
    assert pdf_doc.page_count >= 1
    extracted_pdf_text = "\n".join(page.get_text("text") for page in pdf_doc)
    pdf_doc.close()
    assert "单项选择题" in extracted_pdf_text

    r_pdf_ans = client.post(
        "/api/export/pdf",
        json={**export_payload, "include_answers": True},
    )
    assert r_pdf_ans.status_code == 200
    assert r_pdf_ans.content.startswith(b"%PDF-")

    # 5) .xlsx workbook (2 sheets: 试卷题目明细 + 双向细目表统计)
    r_xlsx = client.post("/api/export/xlsx", json=export_payload)
    assert r_xlsx.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r_xlsx.content))
    assert wb.sheetnames == ["试卷题目明细", "双向细目表统计"]
    ws1 = wb["试卷题目明细"]
    assert ws1.max_row == len(items) + 1
    ws2 = wb["双向细目表统计"]
    sheet2_values = [cell.value for row in ws2.iter_rows() for cell in row if cell.value is not None]
    assert "合计" in sheet2_values
    assert "知识点覆盖分布" in sheet2_values
    wb.close()


def test_frontend_dist_and_spa_serving(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert "SuperAI 智卷通" in html
    assert "fonts.googleapis.com" not in html
    # Confirm zero .map files in dist/
    dist_dir = ROOT_DIR / "dist"
    assert dist_dir.is_dir()
    assert list(dist_dir.rglob("*.map")) == []

