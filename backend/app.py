"""FastAPI application for SuperAI 智卷通 (SuperAI ExamStudio)."""

from __future__ import annotations

import os
import pathlib
import sys
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from .classifier import enhance_question_with_ai, find_duplicate_pairs, test_ai_connection
from .composer import compose_exam_paper, compute_paper_summary, swap_paper_question
from .exporter import (
    export_docx_bytes,
    export_docx_zip_bytes,
    export_pdf_bytes,
    export_xlsx_bytes,
)
from .models import (
    AiConfigModel,
    AiEnhanceRequest,
    BatchDeleteRequest,
    BatchImportTextRequest,
    BatchRetagRequest,
    ComposeRuleRequest,
    DedupRequest,
    ExportRequest,
    PaperSaveRequest,
    QuestionCreate,
    QuestionRecord,
    QuestionUpdate,
    SwapQuestionRequest,
)
from .parser import parse_plain_text, parse_uploaded_file
from .store import ExamStore


def _resolve_dist_dir() -> pathlib.Path:
    env_dir = os.environ.get("EXAM_STUDIO_DIST_DIR", "").strip()
    if env_dir and pathlib.Path(env_dir).is_dir():
        return pathlib.Path(env_dir)
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        p = pathlib.Path(getattr(sys, "_MEIPASS")) / "dist"
        if p.is_dir():
            return p
    project_root = pathlib.Path(__file__).resolve().parent.parent
    return project_root / "dist"


def _content_disposition(filename: str) -> str:
    encoded = quote(filename)
    return f"attachment; filename=\"export\"; filename*=UTF-8''{encoded}"


def create_app(
    db_path: Optional[pathlib.Path] = None,
    auto_seed: Optional[bool] = None,
) -> FastAPI:
    app = FastAPI(
        title="SuperAI 智卷通 · AI 题库智能分类组卷工作台",
        version="1.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    store = ExamStore(db_path=db_path, auto_seed=auto_seed)
    app.state.store = store

    # -------------------- Health --------------------

    @app.get("/api/health")
    def health() -> Dict[str, Any]:
        stats = store.get_bank_stats()
        papers = store.list_papers()
        return {
            "status": "ok",
            "app": "SuperAI ExamStudio",
            "cn_name": "SuperAI 智卷通",
            "version": "1.0.0",
            "question_count": stats["total"],
            "paper_count": len(papers),
            "db_path": str(store.db_path),
        }

    # -------------------- Question Bank CRUD & Stats --------------------

    @app.get("/api/bank/stats")
    def bank_stats() -> Dict[str, Any]:
        return store.get_bank_stats()

    @app.get("/api/questions")
    def list_questions(
        subject: Optional[str] = Query(default=None),
        qtype: Optional[str] = Query(default=None),
        difficulty: Optional[str] = Query(default=None),
        tag: Optional[str] = Query(default=None),
        keyword: Optional[str] = Query(default=None),
    ) -> Dict[str, Any]:
        items = store.list_questions(
            subject=subject,
            qtype=qtype,
            difficulty=difficulty,
            tag=tag,
            keyword=keyword,
        )
        return {"items": [q.model_dump() for q in items], "total": len(items)}

    @app.post("/api/questions")
    def create_question(payload: QuestionCreate) -> Dict[str, Any]:
        created = store.add_questions([payload])
        return {"item": created[0].model_dump()}

    @app.put("/api/questions/{qid}")
    def update_question(qid: str, payload: QuestionUpdate) -> Dict[str, Any]:
        updated = store.update_question(qid, payload)
        if not updated:
            raise HTTPException(status_code=404, detail="题目不存在")
        return {"item": updated.model_dump()}

    @app.delete("/api/questions/{qid}")
    def delete_question(qid: str) -> Dict[str, Any]:
        deleted = store.delete_questions([qid])
        if deleted == 0:
            raise HTTPException(status_code=404, detail="题目不存在")
        return {"deleted": deleted}

    @app.post("/api/questions/batch-delete")
    def batch_delete(req: BatchDeleteRequest) -> Dict[str, Any]:
        deleted = store.delete_questions(req.ids)
        return {"deleted": deleted}

    @app.post("/api/questions/batch-retag")
    def batch_retag(req: BatchRetagRequest) -> Dict[str, Any]:
        updated = store.batch_retag(
            ids=req.ids,
            subject=req.subject,
            difficulty=req.difficulty,
            add_tags=req.add_tags,
            replace_tags=req.replace_tags,
        )
        return {"updated": updated}

    @app.post("/api/bank/load-demo")
    def load_demo() -> Dict[str, Any]:
        inserted, skipped = store.load_demo_questions()
        return {
            "inserted": inserted,
            "skipped": skipped,
            "stats": store.get_bank_stats(),
        }

    # -------------------- Multi-Format Import --------------------

    @app.post("/api/import/text")
    def import_text(req: BatchImportTextRequest) -> Dict[str, Any]:
        parsed = parse_plain_text(
            text=req.text,
            default_subject=req.default_subject,
            default_tags=req.default_tags,
            source_name=req.source_name,
        )
        saved: List[QuestionRecord] = []
        if req.save_immediately and parsed:
            saved = store.add_questions(parsed)
        return {
            "parsed_count": len(parsed),
            "saved_count": len(saved),
            "items": [q.model_dump() for q in (saved if req.save_immediately else parsed)],
        }

    @app.post("/api/import/files")
    async def import_files(
        files: List[UploadFile] = File(...),
        default_subject: str = Form(default="自动识别"),
        default_tags: str = Form(default=""),
        save_immediately: bool = Form(default=True),
    ) -> Dict[str, Any]:
        tag_list = [t.strip() for t in default_tags.replace("，", ",").split(",") if t.strip()]
        all_parsed: List[QuestionCreate] = []
        file_reports: List[Dict[str, Any]] = []

        for uf in files:
            fname = uf.filename or "untitled.txt"
            raw = await uf.read()
            try:
                parsed = parse_uploaded_file(
                    filename=fname,
                    content=raw,
                    default_subject=default_subject,
                    default_tags=tag_list,
                )
                all_parsed.extend(parsed)
                file_reports.append(
                    {"filename": fname, "status": "ok", "count": len(parsed), "error": ""}
                )
            except Exception as exc:
                file_reports.append(
                    {"filename": fname, "status": "error", "count": 0, "error": str(exc)}
                )

        saved: List[QuestionRecord] = []
        if save_immediately and all_parsed:
            saved = store.add_questions(all_parsed)

        return {
            "parsed_count": len(all_parsed),
            "saved_count": len(saved),
            "files": file_reports,
            "items": [q.model_dump() for q in (saved if save_immediately else all_parsed)],
        }

    # -------------------- Smart Fuzzy Dedup & AI Enhancement --------------------

    @app.post("/api/bank/dedup")
    def scan_duplicates(req: DedupRequest) -> Dict[str, Any]:
        questions = store.list_questions(subject=req.subject)
        pairs = find_duplicate_pairs(questions, threshold=req.threshold)
        return {
            "pair_count": len(pairs),
            "pairs": [p.model_dump() for p in pairs],
        }

    @app.get("/api/ai/config")
    def get_ai_config() -> Dict[str, Any]:
        cfg = store.get_ai_config()
        masked_key = ""
        if cfg.api_key:
            masked_key = (
                cfg.api_key[:4] + "****" + cfg.api_key[-4:]
                if len(cfg.api_key) > 8
                else "****"
            )
        return {
            "enabled": cfg.enabled,
            "base_url": cfg.base_url,
            "model": cfg.model,
            "has_api_key": bool(cfg.api_key),
            "api_key_masked": masked_key,
        }

    @app.put("/api/ai/config")
    def save_ai_config(cfg: AiConfigModel) -> Dict[str, Any]:
        existing = store.get_ai_config()
        # Allow updating base_url/model/enabled without wiping existing key if blank
        if not cfg.api_key and existing.api_key and cfg.enabled:
            cfg = cfg.model_copy(update={"api_key": existing.api_key})
        saved = store.save_ai_config(cfg)
        return {
            "enabled": saved.enabled,
            "base_url": saved.base_url,
            "model": saved.model,
            "has_api_key": bool(saved.api_key),
        }

    @app.post("/api/ai/test")
    def test_ai(cfg: Optional[AiConfigModel] = None) -> Dict[str, Any]:
        effective = cfg if cfg and (cfg.base_url or cfg.api_key) else store.get_ai_config()
        if not effective.api_key:
            stored = store.get_ai_config()
            if stored.api_key:
                effective = effective.model_copy(update={"api_key": stored.api_key})
        ok, message = test_ai_connection(effective)
        return {"ok": ok, "message": message}

    @app.post("/api/ai/enhance")
    def ai_enhance(req: AiEnhanceRequest) -> Dict[str, Any]:
        cfg = store.get_ai_config()
        questions = store.list_questions(ids=req.ids)
        enhanced_count = 0
        fallback_count = 0
        updated_items: List[Dict[str, Any]] = []
        mode_used = "offline"

        for q in questions:
            patch_dict, status = enhance_question_with_ai(
                q,
                cfg,
                generate_missing_answer=req.generate_missing_answer,
                reclassify=req.reclassify,
            )
            if patch_dict:
                mode_used = "ai"
                updated = store.update_question(q.id, QuestionUpdate(**patch_dict))
                if updated:
                    enhanced_count += 1
                    updated_items.append(updated.model_dump())
            else:
                # Graceful offline fallback: re-run local classifier to ensure clean metadata
                from .classifier import classify_question_offline

                local_q = classify_question_offline(
                    stem=q.stem,
                    options=q.options,
                    answer=q.answer,
                    analysis=q.analysis,
                    subject_hint="自动识别" if req.reclassify else q.subject,
                    extra_tags=q.tags,
                    score_hint=q.score,
                    source=q.source,
                )
                updated = store.update_question(
                    q.id,
                    QuestionUpdate(
                        subject=local_q.subject,
                        qtype=local_q.qtype,
                        difficulty=local_q.difficulty,
                        tags=local_q.tags,
                    ),
                )
                fallback_count += 1
                if updated:
                    updated_items.append(updated.model_dump())

        return {
            "mode": mode_used,
            "enhanced_count": enhanced_count,
            "offline_refined_count": fallback_count,
            "items": updated_items,
        }

    # -------------------- Exam Paper Composer & Saved Papers --------------------

    @app.post("/api/composer/generate")
    def generate_paper(req: ComposeRuleRequest) -> Dict[str, Any]:
        bank = store.list_questions()
        items, header, warnings, summary = compose_exam_paper(bank, req)
        return {
            "header": header.model_dump(),
            "items": [it.model_dump() for it in items],
            "warnings": warnings,
            "summary": summary,
        }

    @app.post("/api/composer/swap")
    def swap_question(req: SwapQuestionRequest) -> Dict[str, Any]:
        bank = store.list_questions()
        replacement = swap_paper_question(bank, req)
        if not replacement:
            raise HTTPException(
                status_code=404,
                detail="题库中没有更多未使用的候选题目可供替换",
            )
        return {"item": replacement.model_dump()}

    @app.get("/api/papers")
    def list_papers() -> Dict[str, Any]:
        papers = store.list_papers()
        return {"items": [p.model_dump() for p in papers], "total": len(papers)}

    @app.post("/api/papers")
    def save_paper(req: PaperSaveRequest) -> Dict[str, Any]:
        saved = store.save_paper(req)
        return {"item": saved.model_dump(), "summary": compute_paper_summary(saved.items)}

    @app.get("/api/papers/{pid}")
    def get_paper(pid: str) -> Dict[str, Any]:
        paper = store.get_paper(pid)
        if not paper:
            raise HTTPException(status_code=404, detail="试卷不存在")
        return {"item": paper.model_dump(), "summary": compute_paper_summary(paper.items)}

    @app.delete("/api/papers/{pid}")
    def delete_paper(pid: str) -> Dict[str, Any]:
        if not store.delete_paper(pid):
            raise HTTPException(status_code=404, detail="试卷不存在")
        return {"deleted": True}

    # -------------------- Publication-Grade Multi-Format Exports --------------------

    @app.post("/api/export/docx")
    def export_docx(req: ExportRequest) -> Response:
        if not req.items:
            raise HTTPException(status_code=400, detail="试卷中暂无题目，请先组卷或添加题目")
        data = export_docx_bytes(req.header, req.items, answer_sheet=req.include_answers)
        suffix = "答案与解析卷" if req.include_answers else "试题卷"
        fname = f"{req.filename_prefix}-{suffix}.docx"
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": _content_disposition(fname)},
        )

    @app.post("/api/export/docx-zip")
    def export_docx_zip(req: ExportRequest) -> Response:
        if not req.items:
            raise HTTPException(status_code=400, detail="试卷中暂无题目，请先组卷或添加题目")
        data = export_docx_zip_bytes(req.header, req.items, prefix=req.filename_prefix)
        fname = f"{req.filename_prefix}-试题与答案双卷.zip"
        return Response(
            content=data,
            media_type="application/zip",
            headers={"Content-Disposition": _content_disposition(fname)},
        )

    @app.post("/api/export/pdf")
    def export_pdf(req: ExportRequest) -> Response:
        if not req.items:
            raise HTTPException(status_code=400, detail="试卷中暂无题目，请先组卷或添加题目")
        data = export_pdf_bytes(req.header, req.items, answer_sheet=req.include_answers)
        suffix = "答案与解析卷" if req.include_answers else "试题卷"
        fname = f"{req.filename_prefix}-{suffix}.pdf"
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": _content_disposition(fname)},
        )

    @app.post("/api/export/xlsx")
    def export_xlsx(req: ExportRequest) -> Response:
        if not req.items:
            raise HTTPException(status_code=400, detail="试卷中暂无题目，请先组卷或添加题目")
        data = export_xlsx_bytes(req.header, req.items)
        fname = f"{req.filename_prefix}-试卷明细与双向细目表.xlsx"
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": _content_disposition(fname)},
        )

    # -------------------- Built Frontend Static Hosting --------------------

    dist_dir = _resolve_dist_dir()
    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/", include_in_schema=False)
    def serve_index() -> Response:
        index_file = dist_dir / "index.html"
        if index_file.is_file():
            return FileResponse(str(index_file))
        return HTMLResponse(
            "<h1>SuperAI 智卷通 Backend Ready</h1><p>请先构建前端 dist/ 目录。</p>"
        )

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> Response:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = (dist_dir / full_path).resolve()
        if dist_dir.is_dir() and candidate.is_file() and str(candidate).startswith(str(dist_dir.resolve())):
            return FileResponse(str(candidate))
        index_file = dist_dir / "index.html"
        if index_file.is_file():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="Not found")

    return app


app = create_app()


def main() -> None:
    import uvicorn

    host = os.environ.get("EXAM_STUDIO_HOST", "127.0.0.1")
    port = int(os.environ.get("EXAM_STUDIO_PORT", "8751"))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
