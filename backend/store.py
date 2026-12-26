"""SQLite persistence layer for SuperAI 智卷通 (questions, papers, settings)."""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import sqlite3
import threading
import uuid
from typing import Any, Dict, List, Optional, Tuple

from .models import (
    AiConfigModel,
    DIFFICULTY_LABELS,
    PaperHeaderConfig,
    PaperItem,
    PaperRecord,
    PaperSaveRequest,
    QTYPE_ORDER,
    QuestionCreate,
    QuestionRecord,
    QuestionUpdate,
)
from .seed_data import DEMO_QUESTIONS


def default_db_path() -> pathlib.Path:
    env_path = os.environ.get("EXAM_STUDIO_DB", "").strip()
    if env_path:
        return pathlib.Path(env_path)
    base_dir = os.environ.get("LOCALAPPDATA", "").strip()
    if base_dir:
        return pathlib.Path(base_dir) / "SuperAI" / "ExamStudio" / "bank.db"
    return pathlib.Path.home() / ".superai_exam_studio" / "bank.db"


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class ExamStore:
    """Thread-safe SQLite store for question bank, saved papers, and app config."""

    def __init__(
        self,
        db_path: Optional[pathlib.Path] = None,
        auto_seed: Optional[bool] = None,
    ) -> None:
        self.db_path = pathlib.Path(db_path) if db_path else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()
        if auto_seed is None:
            auto_seed = os.environ.get("EXAM_STUDIO_AUTO_SEED", "1") != "0"
        if auto_seed:
            self._seed_if_first_run()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS questions (
                    id TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    qtype TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    stem TEXT NOT NULL,
                    options_json TEXT NOT NULL DEFAULT '[]',
                    answer TEXT NOT NULL DEFAULT '',
                    analysis TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    score REAL NOT NULL DEFAULT 2.0,
                    source TEXT NOT NULL DEFAULT '手动录入',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_questions_subject ON questions(subject);
                CREATE INDEX IF NOT EXISTS idx_questions_qtype ON questions(qtype);
                CREATE INDEX IF NOT EXISTS idx_questions_difficulty ON questions(difficulty);

                CREATE TABLE IF NOT EXISTS papers (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    header_json TEXT NOT NULL,
                    items_json TEXT NOT NULL,
                    total_score REAL NOT NULL DEFAULT 0.0,
                    question_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def _seed_if_first_run(self) -> None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = 'demo_seeded'"
            ).fetchone()
            if row is not None:
                return
            count = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
            if count == 0:
                now = _utc_now()
                for item in DEMO_QUESTIONS:
                    qid = uuid.uuid4().hex[:12]
                    conn.execute(
                        """
                        INSERT INTO questions (
                            id, subject, qtype, difficulty, stem, options_json,
                            answer, analysis, tags_json, score, source, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            qid,
                            item["subject"],
                            item["qtype"],
                            item["difficulty"],
                            item["stem"],
                            json.dumps(item.get("options", []), ensure_ascii=False),
                            item.get("answer", ""),
                            item.get("analysis", ""),
                            json.dumps(item.get("tags", []), ensure_ascii=False),
                            float(item.get("score", 2.0)),
                            item.get("source", "内置示范题库"),
                            now,
                            now,
                        ),
                    )
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('demo_seeded', '1')"
            )

    def load_demo_questions(self) -> Tuple[int, int]:
        """Insert built-in demo questions, skipping exact stem duplicates."""
        with self._lock, self._connect() as conn:
            existing_stems = {
                row[0].strip()
                for row in conn.execute("SELECT stem FROM questions").fetchall()
            }
            inserted = 0
            skipped = 0
            now = _utc_now()
            for item in DEMO_QUESTIONS:
                if item["stem"].strip() in existing_stems:
                    skipped += 1
                    continue
                qid = uuid.uuid4().hex[:12]
                conn.execute(
                    """
                    INSERT INTO questions (
                        id, subject, qtype, difficulty, stem, options_json,
                        answer, analysis, tags_json, score, source, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        qid,
                        item["subject"],
                        item["qtype"],
                        item["difficulty"],
                        item["stem"],
                        json.dumps(item.get("options", []), ensure_ascii=False),
                        item.get("answer", ""),
                        item.get("analysis", ""),
                        json.dumps(item.get("tags", []), ensure_ascii=False),
                        float(item.get("score", 2.0)),
                        item.get("source", "内置示范题库"),
                        now,
                        now,
                    ),
                )
                existing_stems.add(item["stem"].strip())
                inserted += 1
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('demo_seeded', '1')"
            )
            return inserted, skipped

    @staticmethod
    def _row_to_question(row: sqlite3.Row) -> QuestionRecord:
        return QuestionRecord(
            id=row["id"],
            subject=row["subject"],
            qtype=row["qtype"],
            difficulty=row["difficulty"],
            stem=row["stem"],
            options=json.loads(row["options_json"] or "[]"),
            answer=row["answer"] or "",
            analysis=row["analysis"] or "",
            tags=json.loads(row["tags_json"] or "[]"),
            score=float(row["score"]),
            source=row["source"] or "",
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def add_questions(self, items: List[QuestionCreate]) -> List[QuestionRecord]:
        created: List[QuestionRecord] = []
        now = _utc_now()
        with self._lock, self._connect() as conn:
            for q in items:
                qid = uuid.uuid4().hex[:12]
                clean_tags = list(dict.fromkeys(t.strip() for t in q.tags if t.strip()))
                clean_opts = [o.strip() for o in q.options if o.strip()]
                conn.execute(
                    """
                    INSERT INTO questions (
                        id, subject, qtype, difficulty, stem, options_json,
                        answer, analysis, tags_json, score, source, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        qid,
                        q.subject.strip() or "综合学科",
                        q.qtype,
                        q.difficulty,
                        q.stem.strip(),
                        json.dumps(clean_opts, ensure_ascii=False),
                        q.answer.strip(),
                        q.analysis.strip(),
                        json.dumps(clean_tags, ensure_ascii=False),
                        float(q.score),
                        q.source.strip() or "导入题目",
                        now,
                        now,
                    ),
                )
                created.append(
                    QuestionRecord(
                        id=qid,
                        subject=q.subject.strip() or "综合学科",
                        qtype=q.qtype,
                        difficulty=q.difficulty,
                        stem=q.stem.strip(),
                        options=clean_opts,
                        answer=q.answer.strip(),
                        analysis=q.analysis.strip(),
                        tags=clean_tags,
                        score=float(q.score),
                        source=q.source.strip() or "导入题目",
                        created_at=now,
                        updated_at=now,
                    )
                )
        return created

    def list_questions(
        self,
        subject: Optional[str] = None,
        qtype: Optional[str] = None,
        difficulty: Optional[str] = None,
        tag: Optional[str] = None,
        keyword: Optional[str] = None,
        ids: Optional[List[str]] = None,
    ) -> List[QuestionRecord]:
        clauses: List[str] = []
        params: List[Any] = []
        if subject and subject != "全部":
            clauses.append("subject = ?")
            params.append(subject)
        if qtype and qtype != "all":
            clauses.append("qtype = ?")
            params.append(qtype)
        if difficulty and difficulty != "all":
            clauses.append("difficulty = ?")
            params.append(difficulty)
        if ids:
            placeholders = ",".join("?" for _ in ids)
            clauses.append(f"id IN ({placeholders})")
            params.extend(ids)

        sql = "SELECT * FROM questions"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY updated_at DESC, rowid DESC"

        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        records = [self._row_to_question(r) for r in rows]
        if tag and tag != "全部":
            records = [r for r in records if tag in r.tags]
        if keyword and keyword.strip():
            kw = keyword.strip().lower()
            records = [
                r
                for r in records
                if kw in r.stem.lower()
                or kw in r.answer.lower()
                or kw in r.analysis.lower()
                or kw in r.subject.lower()
                or any(kw in t.lower() for t in r.tags)
                or any(kw in o.lower() for o in r.options)
            ]
        return records

    def get_question(self, qid: str) -> Optional[QuestionRecord]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
        return self._row_to_question(row) if row else None

    def update_question(self, qid: str, patch: QuestionUpdate) -> Optional[QuestionRecord]:
        existing = self.get_question(qid)
        if not existing:
            return None
        data = existing.model_dump()
        updates = patch.model_dump(exclude_none=True)
        data.update(updates)
        now = _utc_now()
        clean_tags = list(dict.fromkeys(t.strip() for t in data["tags"] if t.strip()))
        clean_opts = [o.strip() for o in data["options"] if o.strip()]
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE questions SET
                    subject = ?, qtype = ?, difficulty = ?, stem = ?,
                    options_json = ?, answer = ?, analysis = ?, tags_json = ?,
                    score = ?, source = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    data["subject"].strip() or "综合学科",
                    data["qtype"],
                    data["difficulty"],
                    data["stem"].strip(),
                    json.dumps(clean_opts, ensure_ascii=False),
                    data["answer"].strip(),
                    data["analysis"].strip(),
                    json.dumps(clean_tags, ensure_ascii=False),
                    float(data["score"]),
                    data["source"].strip(),
                    now,
                    qid,
                ),
            )
        return self.get_question(qid)

    def delete_questions(self, ids: List[str]) -> int:
        if not ids:
            return 0
        placeholders = ",".join("?" for _ in ids)
        with self._lock, self._connect() as conn:
            cur = conn.execute(f"DELETE FROM questions WHERE id IN ({placeholders})", ids)
            return cur.rowcount

    def batch_retag(
        self,
        ids: List[str],
        subject: Optional[str] = None,
        difficulty: Optional[str] = None,
        add_tags: Optional[List[str]] = None,
        replace_tags: Optional[List[str]] = None,
    ) -> int:
        updated = 0
        now = _utc_now()
        with self._lock, self._connect() as conn:
            for qid in ids:
                row = conn.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
                if not row:
                    continue
                cur_subject = subject.strip() if subject and subject.strip() else row["subject"]
                cur_diff = difficulty if difficulty else row["difficulty"]
                cur_tags = json.loads(row["tags_json"] or "[]")
                if replace_tags is not None:
                    cur_tags = [t.strip() for t in replace_tags if t.strip()]
                elif add_tags:
                    cur_tags = list(
                        dict.fromkeys(cur_tags + [t.strip() for t in add_tags if t.strip()])
                    )
                conn.execute(
                    "UPDATE questions SET subject = ?, difficulty = ?, tags_json = ?, updated_at = ? WHERE id = ?",
                    (
                        cur_subject,
                        cur_diff,
                        json.dumps(cur_tags, ensure_ascii=False),
                        now,
                        qid,
                    ),
                )
                updated += 1
        return updated

    def get_bank_stats(self) -> Dict[str, Any]:
        questions = self.list_questions()
        by_type = {qt: 0 for qt in QTYPE_ORDER}
        by_diff = {d: 0 for d in DIFFICULTY_LABELS}
        by_subject: Dict[str, int] = {}
        tag_counts: Dict[str, int] = {}
        for q in questions:
            by_type[q.qtype] = by_type.get(q.qtype, 0) + 1
            by_diff[q.difficulty] = by_diff.get(q.difficulty, 0) + 1
            by_subject[q.subject] = by_subject.get(q.subject, 0) + 1
            for t in q.tags:
                tag_counts[t] = tag_counts.get(t, 0) + 1

        top_tags = sorted(tag_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:40]
        return {
            "total": len(questions),
            "by_type": by_type,
            "by_difficulty": by_diff,
            "by_subject": by_subject,
            "subjects": sorted(by_subject.keys()),
            "tags": [t for t, _ in top_tags],
            "tag_counts": dict(top_tags),
        }

    # -------------------- Papers --------------------

    @staticmethod
    def _row_to_paper(row: sqlite3.Row) -> PaperRecord:
        header = PaperHeaderConfig(**json.loads(row["header_json"]))
        items = [PaperItem(**it) for it in json.loads(row["items_json"])]
        return PaperRecord(
            id=row["id"],
            name=row["name"],
            header=header,
            items=items,
            total_score=float(row["total_score"]),
            question_count=int(row["question_count"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def save_paper(self, req: PaperSaveRequest) -> PaperRecord:
        pid = req.id or uuid.uuid4().hex[:12]
        now = _utc_now()
        total_score = round(sum(it.score for it in req.items), 2)
        qcount = len(req.items)
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT created_at FROM papers WHERE id = ?", (pid,)
            ).fetchone()
            created_at = existing["created_at"] if existing else now
            conn.execute(
                """
                INSERT OR REPLACE INTO papers (
                    id, name, header_json, items_json, total_score,
                    question_count, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    req.name.strip(),
                    json.dumps(req.header.model_dump(), ensure_ascii=False),
                    json.dumps([it.model_dump() for it in req.items], ensure_ascii=False),
                    total_score,
                    qcount,
                    created_at,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM papers WHERE id = ?", (pid,)).fetchone()
        return self._row_to_paper(row)

    def list_papers(self) -> List[PaperRecord]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM papers ORDER BY updated_at DESC, rowid DESC"
            ).fetchall()
        return [self._row_to_paper(r) for r in rows]

    def get_paper(self, pid: str) -> Optional[PaperRecord]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM papers WHERE id = ?", (pid,)).fetchone()
        return self._row_to_paper(row) if row else None

    def delete_paper(self, pid: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM papers WHERE id = ?", (pid,))
            return cur.rowcount > 0

    # -------------------- AI Config --------------------

    def get_ai_config(self) -> AiConfigModel:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = 'ai_config'").fetchone()
        if not row:
            return AiConfigModel()
        try:
            return AiConfigModel(**json.loads(row["value"]))
        except Exception:
            return AiConfigModel()

    def save_ai_config(self, cfg: AiConfigModel) -> AiConfigModel:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('ai_config', ?)",
                (json.dumps(cfg.model_dump(), ensure_ascii=False),),
            )
        return cfg
