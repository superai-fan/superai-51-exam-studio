"""Visual rule-based exam paper composer, smart question swap, and stats."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

from .models import (
    ComposeRuleRequest,
    DIFFICULTY_LABELS,
    PaperHeaderConfig,
    PaperItem,
    QTYPE_LABELS,
    QTYPE_ORDER,
    QuestionRecord,
    SwapQuestionRequest,
)


def _question_to_paper_item(q: QuestionRecord, score_override: Optional[float] = None) -> PaperItem:
    return PaperItem(
        question_id=q.id,
        qtype=q.qtype,
        difficulty=q.difficulty,
        subject=q.subject,
        stem=q.stem,
        options=list(q.options),
        answer=q.answer,
        analysis=q.analysis,
        tags=list(q.tags),
        score=float(score_override) if score_override is not None else float(q.score),
    )


def _allocate_difficulty_targets(total: int, ratio: Dict[str, float]) -> Dict[str, int]:
    """Distribute `total` questions across basic/medium/advanced using largest remainder."""
    if total <= 0:
        return {"basic": 0, "medium": 0, "advanced": 0}
    raw_weights = {
        "basic": max(0.0, float(ratio.get("basic", 50.0))),
        "medium": max(0.0, float(ratio.get("medium", 35.0))),
        "advanced": max(0.0, float(ratio.get("advanced", 15.0))),
    }
    wsum = sum(raw_weights.values())
    if wsum <= 0:
        raw_weights = {"basic": 50.0, "medium": 35.0, "advanced": 15.0}
        wsum = 100.0

    exact = {k: total * v / wsum for k, v in raw_weights.items()}
    floors = {k: int(v) for k, v in exact.items()}
    rem = total - sum(floors.values())
    order = sorted(exact.keys(), key=lambda k: -(exact[k] - floors[k]))
    for k in order[:rem]:
        floors[k] += 1
    return floors


def compute_paper_summary(items: List[PaperItem]) -> Dict[str, Any]:
    total_score = round(sum(it.score for it in items), 2)
    by_type: Dict[str, Dict[str, Any]] = {}
    for qt in QTYPE_ORDER:
        sub = [it for it in items if it.qtype == qt]
        if sub:
            by_type[qt] = {
                "label": QTYPE_LABELS[qt],
                "count": len(sub),
                "score": round(sum(it.score for it in sub), 2),
            }
    by_diff: Dict[str, Dict[str, Any]] = {}
    total_n = len(items)
    for d, label in DIFFICULTY_LABELS.items():
        cnt = sum(1 for it in items if it.difficulty == d)
        by_diff[d] = {
            "label": label,
            "count": cnt,
            "ratio": round((cnt / total_n) * 100.0, 1) if total_n else 0.0,
        }
    return {
        "question_count": total_n,
        "total_score": total_score,
        "by_type": by_type,
        "by_difficulty": by_diff,
    }


def compose_exam_paper(
    bank: List[QuestionRecord],
    rule: ComposeRuleRequest,
    seed: Optional[int] = None,
) -> Tuple[List[PaperItem], PaperHeaderConfig, List[str], Dict[str, Any]]:
    """Compose an exam paper from the question bank following rule targets."""
    rng = random.Random(seed)
    pool = list(bank)

    # Filter by subjects if specified
    if rule.subjects:
        subj_set = set(rule.subjects)
        pool = [q for q in pool if q.subject in subj_set]

    # Filter by tags if specified
    if rule.tags:
        tag_set = set(rule.tags)
        pool = [q for q in pool if any(t in tag_set for t in q.tags)]

    selected_items: List[PaperItem] = []
    used_ids: set[str] = set()
    warnings: List[str] = []

    for qt in QTYPE_ORDER:
        target_count = max(0, int(rule.counts.get(qt, 0)))
        if target_count == 0:
            continue
        unit_score = float(rule.scores.get(qt, 2.0))
        candidates = [q for q in pool if q.qtype == qt and q.id not in used_ids]
        diff_targets = _allocate_difficulty_targets(target_count, rule.difficulty_ratio)

        chosen_for_type: List[QuestionRecord] = []
        # Pass 1: satisfy difficulty quota
        for diff in ("basic", "medium", "advanced"):
            need = diff_targets[diff]
            if need <= 0:
                continue
            diff_pool = [q for q in candidates if q.difficulty == diff and q.id not in used_ids]
            rng.shuffle(diff_pool)
            picked = diff_pool[:need]
            chosen_for_type.extend(picked)
            used_ids.update(q.id for q in picked)

        # Pass 2: fill any shortfall from remaining difficulties of same qtype
        shortfall = target_count - len(chosen_for_type)
        if shortfall > 0:
            rem_pool = [q for q in candidates if q.id not in used_ids]
            rng.shuffle(rem_pool)
            extra = rem_pool[:shortfall]
            chosen_for_type.extend(extra)
            used_ids.update(q.id for q in extra)

        if len(chosen_for_type) < target_count:
            warnings.append(
                f"{QTYPE_LABELS[qt]}目标 {target_count} 题，当前题库匹配仅 {len(chosen_for_type)} 题，已全部纳入。"
            )

        # Sort inside type from basic -> medium -> advanced for exam progression
        diff_rank = {"basic": 0, "medium": 1, "advanced": 2}
        chosen_for_type.sort(key=lambda q: diff_rank.get(q.difficulty, 1))
        for q in chosen_for_type:
            selected_items.append(_question_to_paper_item(q, score_override=unit_score))

    header = rule.header or PaperHeaderConfig()
    if rule.subjects and len(rule.subjects) == 1:
        header = header.model_copy(update={"subject": rule.subjects[0]})

    summary = compute_paper_summary(selected_items)
    return selected_items, header, warnings, summary


def swap_paper_question(
    bank: List[QuestionRecord],
    req: SwapQuestionRequest,
) -> Optional[PaperItem]:
    """1-click 「智能换题」: find an unused bank question matching type/difficulty/subject."""
    excluded = set(req.exclude_ids)
    excluded.add(req.current_question_id)

    unused = [q for q in bank if q.id not in excluded]
    if not unused:
        return None

    # Tiered preference matching:
    # 1) same qtype + same difficulty + same subject
    # 2) same qtype + same difficulty
    # 3) same qtype + same subject
    # 4) same qtype
    # 5) any unused
    tiers: List[List[QuestionRecord]] = [
        [
            q
            for q in unused
            if (not req.qtype or q.qtype == req.qtype)
            and (not req.difficulty or q.difficulty == req.difficulty)
            and (not req.subject or q.subject == req.subject)
        ],
        [
            q
            for q in unused
            if (not req.qtype or q.qtype == req.qtype)
            and (not req.difficulty or q.difficulty == req.difficulty)
        ],
        [
            q
            for q in unused
            if (not req.qtype or q.qtype == req.qtype)
            and (not req.subject or q.subject == req.subject)
        ],
        [q for q in unused if not req.qtype or q.qtype == req.qtype],
        unused,
    ]
    for tier in tiers:
        if tier:
            pick = random.choice(tier)
            return _question_to_paper_item(pick, score_override=req.score)
    return None
