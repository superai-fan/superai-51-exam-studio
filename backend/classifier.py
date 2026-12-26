"""Offline regex/heuristic classifier, knowledge tagger, fuzzy dedup & optional AI enhancer."""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Set, Tuple

import httpx

from .models import (
    AiConfigModel,
    DedupPair,
    DifficultyLevel,
    QuestionCreate,
    QuestionRecord,
    QuestionType,
)

# Built-in subject + knowledge-point taxonomy for 100% offline classification
SUBJECT_TAXONOMY: Dict[str, Dict[str, List[str]]] = {
    "高中数学": {
        "集合与逻辑": ["集合", "子集", "交集", "并集", "补集", "充分条件", "必要条件", "命题"],
        "函数与导数": ["导数", "极值", "单调性", "切线", "定义域", "值域", "f(x)", "ln", "eˣ", "对数"],
        "三角函数": ["sin", "cos", "tan", "三角函数", "最小正周期", "正弦定理", "余弦定理"],
        "数列": ["等差数列", "等比数列", "通项公式", "前n项和", "前 n 项和", "数列"],
        "平面向量": ["向量", "数量积", "共线", "模长"],
        "复数": ["复数", "虚数", "共轭复数", "复平面"],
        "立体几何": ["平面", "棱锥", "棱柱", "外接球", "二面角", "线面垂直", "线面平行"],
        "解析几何": ["椭圆", "双曲线", "抛物线", "离心率", "焦点", "弦长", "圆锥曲线"],
        "概率统计": ["概率", "期望", "方差", "正态分布", "二项分布", "排列", "组合"],
    },
    "计算机408": {
        "数据结构": ["二叉树", "链表", "栈", "队列", "哈希", "散列", "快排", "快速排序", "归并排序", "堆排序", "图", "最小生成树", "Dijkstra", "B树", "时间复杂度", "O(n"],
        "计算机组成原理": ["Cache", "流水线", "IEEE 754", "浮点数", "补码", "主存", "总线", "微程序", "指令周期", "寻址方式", "CPU"],
        "操作系统": ["进程", "线程", "死锁", "银行家算法", "信号量", "PV操作", "页表", "缺页", "LRU", "虚拟内存", "磁盘调度", "文件系统"],
        "计算机网络": ["TCP", "UDP", "IP", "子网", "掩码", "路由", "OSPF", "HTTP", "DNS", "滑动窗口", "拥塞控制", "三次握手", "OSI", "ARP"],
    },
    "考研政治": {
        "马原": ["马克思主义", "唯物论", "辩证法", "矛盾", "实践", "认识论", "剩余价值", "商品经济", "社会存在", "生产力", "生产关系"],
        "毛中特": ["毛泽东", "新民主主义", "社会主义改造", "三大法宝", "改革开放", "邓小平", "共同富裕"],
        "中特理论": ["新质生产力", "中国式现代化", "两个结合", "高质量发展", "全过程人民民主", "人类命运共同体"],
        "史纲": ["遵义会议", "辛亥革命", "五四运动", "长征", "抗日战争", "延安", "解放战争", "洋务运动"],
        "思修法基": ["社会主义核心价值观", "道德", "法治", "宪法", "人生观", "理想信念"],
    },
    "大学英语": {
        "语法结构": ["Not only", "Had it not been", "倒装", "虚拟语气", "定语从句", "非谓语", "subjunctive", "clause"],
        "核心词汇": ["hypothesis", "abandon", "vocabulary", "synonym", "词义", "词汇"],
        "写作衔接": ["Nevertheless", "Furthermore", "transitional", "essay", "academic writing", "composition"],
        "汉译英": ["翻译", "translate", "translation", "译为"],
        "阅读理解": ["passage", "author", "infer", "according to", "reading"],
    },
    "考公行测": {
        "数量关系": ["工程问题", "行程问题", "利润", "溶液", "合作", "单独完成", "容斥"],
        "判断推理": ["类比推理", "假言命题", "必要条件", "削弱", "加强", "图形推理", "如果上述判断为真"],
        "言语理解": ["填入画横线", "成语", "主旨", "概括", "意图判断"],
        "资料分析": ["同比增长", "基期", "现期", "比重", "百分点", "增加值"],
        "申论对策": ["对策", "基层治理", "政务", "街道办", "社区", "申论"],
    },
}

DEFAULT_SCORES: Dict[str, float] = {
    "single_choice": 2.0,
    "multi_choice": 4.0,
    "true_false": 2.0,
    "fill_blank": 3.0,
    "short_answer": 10.0,
}

ADVANCED_CUES = [
    "证明", "推导", "综合", "探讨", "阐述", "结合", "最坏情况", "极值", "离心率",
    "冒险", "死锁", "虚拟语气", "银行家", "弦长", "至少", "取值范围", "必要条件",
    "对策", "辨证", "辩证", "复杂度", "设计算法", "论述",
]

BASIC_CUES = [
    "下列属于", "最小正周期", "唯一", "定义", "简称", "编号为", "占用的比特数",
    "根本属性", "三大法宝", "正确", "错误", "是非",
]


def detect_qtype(stem: str, options: List[str], answer: str) -> QuestionType:
    """Offline heuristic question type classifier."""
    clean_ans = re.sub(r"[\s,，、;；.]+", "", answer).upper()
    stem_low = stem.lower()

    # Check true/false explicitly
    tf_answers = {"对", "错", "正确", "错误", "T", "F", "TRUE", "FALSE", "√", "×", "YES", "NO", "是", "否"}
    if clean_ans in tf_answers:
        return "true_false"
    if len(options) == 2:
        joined_opts = " ".join(options)
        if ("正确" in joined_opts and "错误" in joined_opts) or ("对" in joined_opts and "错" in joined_opts):
            return "true_false"
    if re.search(r"判断(?:对错|正误|题)", stem):
        return "true_false"

    # Options present -> single vs multi choice
    if len(options) >= 2:
        # Multi-choice cues in answer or stem
        if re.fullmatch(r"[A-F]{2,6}", clean_ans):
            return "multi_choice"
        if re.search(r"多选|正确的有|以下哪些|包括（|包括\(|which of the following.+can", stem, re.IGNORECASE):
            if not re.fullmatch(r"[A-F]", clean_ans):
                return "multi_choice"
            if "多选" in stem or "正确的有" in stem:
                return "multi_choice"
        return "single_choice"

    # No options -> fill blank vs short answer
    if re.search(r"_{3,}|（\s*）|\(\s*\)|【\s*】|填空", stem) and len(answer) <= 40:
        if not re.search(r"简述|阐述|请将|翻译|计算并|证明|提出.*对策|求.*方程", stem):
            return "fill_blank"

    if re.search(r"简述|简答|阐述|论述|分析|证明|翻译|提出|设计|结合.*原理|求.*标准方程", stem):
        return "short_answer"

    if len(answer) > 35 or len(stem) > 110:
        return "short_answer"

    if re.search(r"_{2,}", stem):
        return "fill_blank"

    return "short_answer" if not options else "single_choice"


def estimate_difficulty(stem: str, options: List[str], qtype: QuestionType, analysis: str = "") -> DifficultyLevel:
    """Offline difficulty heuristic based on stem complexity, multi-step cues, and type."""
    score = 0
    combined = f"{stem} {' '.join(options)} {analysis}"
    stem_len = len(stem.strip())

    if qtype == "short_answer":
        score += 2
    elif qtype == "multi_choice":
        score += 1
    elif qtype == "true_false":
        score -= 1

    if stem_len >= 95:
        score += 2
    elif stem_len >= 55:
        score += 1
    elif stem_len <= 32:
        score -= 1

    adv_hits = sum(1 for cue in ADVANCED_CUES if cue in combined)
    basic_hits = sum(1 for cue in BASIC_CUES if cue in combined)

    score += min(3, adv_hits)
    score -= min(2, basic_hits)

    # Multi-question / multi-step indicators
    if stem.count("，") >= 3 or stem.count("；") >= 1 or "并求" in stem or "并说明" in stem:
        score += 1

    if score >= 3:
        return "advanced"
    if score <= 0:
        return "basic"
    return "medium"


def infer_subject_and_tags(
    stem: str,
    options: List[str],
    analysis: str = "",
    preferred_subject: str = "自动识别",
    extra_tags: Optional[List[str]] = None,
) -> Tuple[str, List[str]]:
    """Infer subject and knowledge-point tags using local domain taxonomy."""
    text = f"{stem} {' '.join(options)} {analysis}"
    text_low = text.lower()

    subject_scores: Dict[str, int] = {}
    matched_tags_by_subject: Dict[str, List[str]] = {}

    for subj, topic_map in SUBJECT_TAXONOMY.items():
        s_score = 0
        s_tags: List[str] = []
        for topic, keywords in topic_map.items():
            hit = False
            for kw in keywords:
                if kw.lower() in text_low:
                    s_score += 2 if len(kw) >= 3 else 1
                    hit = True
            if hit:
                s_tags.append(topic)
        if s_score > 0:
            subject_scores[subj] = s_score
            matched_tags_by_subject[subj] = s_tags

    if preferred_subject and preferred_subject not in ("自动识别", "综合学科", ""):
        chosen_subject = preferred_subject
    elif subject_scores:
        chosen_subject = max(subject_scores.items(), key=lambda kv: kv[1])[0]
    else:
        # English ratio heuristic
        ascii_letters = sum(1 for ch in stem if "a" <= ch.lower() <= "z")
        if len(stem) > 0 and ascii_letters / max(1, len(stem)) > 0.45:
            chosen_subject = "大学英语"
        else:
            chosen_subject = "综合学科"

    tags: List[str] = []
    if chosen_subject in matched_tags_by_subject:
        tags.extend(matched_tags_by_subject[chosen_subject][:3])
    elif matched_tags_by_subject:
        best_subj = max(subject_scores.items(), key=lambda kv: kv[1])[0]
        tags.extend(matched_tags_by_subject[best_subj][:2])

    if extra_tags:
        for t in extra_tags:
            if t.strip() and t.strip() not in tags:
                tags.append(t.strip())

    if not tags:
        tags.append("核心考点")

    return chosen_subject, tags[:5]


def classify_question_offline(
    stem: str,
    options: List[str],
    answer: str = "",
    analysis: str = "",
    subject_hint: str = "自动识别",
    qtype_hint: Optional[str] = None,
    difficulty_hint: Optional[str] = None,
    extra_tags: Optional[List[str]] = None,
    score_hint: Optional[float] = None,
    source: str = "本地解析",
) -> QuestionCreate:
    """Enrich a parsed raw question using the 100% offline engine."""
    qtype: QuestionType = (
        qtype_hint
        if qtype_hint in DEFAULT_SCORES
        else detect_qtype(stem, options, answer)
    )  # type: ignore[assignment]

    difficulty: DifficultyLevel = (
        difficulty_hint
        if difficulty_hint in ("basic", "medium", "advanced")
        else estimate_difficulty(stem, options, qtype, analysis)
    )  # type: ignore[assignment]

    subject, tags = infer_subject_and_tags(
        stem=stem,
        options=options,
        analysis=analysis,
        preferred_subject=subject_hint,
        extra_tags=extra_tags,
    )

    score = float(score_hint) if score_hint and score_hint > 0 else DEFAULT_SCORES[qtype]

    # Normalize true/false options if omitted
    clean_opts = [o.strip() for o in options if o.strip()]
    if qtype == "true_false" and not clean_opts:
        clean_opts = ["A. 正确", "B. 错误"]

    return QuestionCreate(
        subject=subject,
        qtype=qtype,
        difficulty=difficulty,
        stem=stem.strip(),
        options=clean_opts,
        answer=answer.strip(),
        analysis=analysis.strip(),
        tags=tags,
        score=score,
        source=source,
    )


# -------------------- Smart Fuzzy Deduplication Engine --------------------

_NORM_STRIP_RE = re.compile(r"[\s\W_]+", re.UNICODE)
_LEAD_NUM_RE = re.compile(r"^\s*(?:第?\d+[题、.．)）]|\(\d+\)|（\d+）)\s*")


def normalize_stem(text: str) -> str:
    cleaned = _LEAD_NUM_RE.sub("", text.strip())
    return _NORM_STRIP_RE.sub("", cleaned).lower()


def _char_ngrams(s: str, n: int = 3) -> Set[str]:
    if len(s) < n:
        return {s} if s else set()
    return {s[i : i + n] for i in range(len(s) - n + 1)}


def compute_similarity(stem_a: str, stem_b: str) -> float:
    """Hybrid similarity combining SequenceMatcher and 3-gram Jaccard."""
    na = normalize_stem(stem_a)
    nb = normalize_stem(stem_b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0

    # Fast length ratio pre-filter
    shorter, longer = (len(na), len(nb)) if len(na) <= len(nb) else (len(nb), len(na))
    if shorter / longer < 0.45:
        return round(SequenceMatcher(None, na, nb).ratio(), 4)

    seq_ratio = SequenceMatcher(None, na, nb).ratio()
    ga = _char_ngrams(na, 3)
    gb = _char_ngrams(nb, 3)
    union = len(ga | gb)
    jaccard = (len(ga & gb) / union) if union else 0.0

    # Weighted blend favoring sequence order while rewarding shared n-grams
    blended = 0.65 * seq_ratio + 0.35 * jaccard
    return round(min(1.0, max(seq_ratio, blended)), 4)


def _completeness_score(q: QuestionRecord) -> int:
    score = 0
    if q.answer.strip():
        score += 3
    if q.analysis.strip():
        score += 4
    if q.options:
        score += 2
    score += min(3, len(q.tags))
    score += min(2, len(q.stem) // 40)
    return score


def find_duplicate_pairs(
    questions: List[QuestionRecord],
    threshold: float = 0.82,
) -> List[DedupPair]:
    """Identify exact and near-duplicate question pairs above threshold."""
    pairs: List[DedupPair] = []
    norm_cache = [normalize_stem(q.stem) for q in questions]
    n = len(questions)
    for i in range(n):
        for j in range(i + 1, n):
            na, nb = norm_cache[i], norm_cache[j]
            if not na or not nb:
                continue
            if na == nb:
                sim = 1.0
                exact = True
            else:
                # Cheap length bound before detailed comparison
                lo, hi = (len(na), len(nb)) if len(na) <= len(nb) else (len(nb), len(na))
                if lo / hi < max(0.4, threshold - 0.35):
                    continue
                sim = compute_similarity(questions[i].stem, questions[j].stem)
                exact = False
            if sim >= threshold:
                qa, qb = questions[i], questions[j]
                if _completeness_score(qa) >= _completeness_score(qb):
                    keep_id, rem_id = qa.id, qb.id
                else:
                    keep_id, rem_id = qb.id, qa.id
                pairs.append(
                    DedupPair(
                        similarity=sim,
                        exact=exact,
                        question_a=qa,
                        question_b=qb,
                        recommended_keep_id=keep_id,
                        recommended_remove_id=rem_id,
                    )
                )
    pairs.sort(key=lambda p: (-p.similarity, p.question_a.stem))
    return pairs


# -------------------- Optional OpenAI-Compatible AI Enhancer --------------------


def enhance_question_with_ai(
    question: QuestionRecord,
    cfg: AiConfigModel,
    generate_missing_answer: bool = True,
    reclassify: bool = True,
) -> Tuple[Optional[Dict[str, object]], str]:
    """Optional remote AI enhancement; gracefully falls back when unconfigured or offline."""
    base_url = (cfg.base_url or "").strip().rstrip("/")
    api_key = (cfg.api_key or "").strip()
    if not cfg.enabled or not base_url or not api_key:
        return None, "offline_fallback"
    if not (base_url.startswith("http://") or base_url.startswith("https://")):
        return None, "invalid_base_url"

    endpoint = f"{base_url}/chat/completions"
    prompt = (
        "你是中国教研命题专家。请分析以下试题并返回纯 JSON（不要包含 Markdown 代码块），字段包含：\n"
        "subject(学科字符串), qtype(single_choice|multi_choice|true_false|fill_blank|short_answer), "
        "difficulty(basic|medium|advanced), tags(2到4个中文知识点数组), "
        "answer(标准答案字符串), analysis(简洁清晰的中文解析字符串)。\n\n"
        f"题干：{question.stem}\n"
        f"选项：{json.dumps(question.options, ensure_ascii=False)}\n"
        f"现有答案：{question.answer}\n"
        f"现有解析：{question.analysis}\n"
    )
    payload = {
        "model": cfg.model or "gpt-4o-mini",
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": "只输出合法的 JSON 对象。"},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        # Strip possible markdown code fences
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE).strip()
        parsed = json.loads(content)
        patch: Dict[str, object] = {}
        if reclassify:
            if isinstance(parsed.get("subject"), str) and parsed["subject"].strip():
                patch["subject"] = parsed["subject"].strip()
            if parsed.get("qtype") in DEFAULT_SCORES:
                patch["qtype"] = parsed["qtype"]
            if parsed.get("difficulty") in ("basic", "medium", "advanced"):
                patch["difficulty"] = parsed["difficulty"]
            if isinstance(parsed.get("tags"), list):
                clean_tags = [str(t).strip() for t in parsed["tags"] if str(t).strip()]
                if clean_tags:
                    patch["tags"] = clean_tags[:5]
        if generate_missing_answer:
            if not question.answer.strip() and isinstance(parsed.get("answer"), str):
                patch["answer"] = parsed["answer"].strip()
            if not question.analysis.strip() and isinstance(parsed.get("analysis"), str):
                patch["analysis"] = parsed["analysis"].strip()
        return patch, "ai_enhanced"
    except Exception as exc:
        return None, f"fallback_error:{type(exc).__name__}"


def test_ai_connection(cfg: AiConfigModel) -> Tuple[bool, str]:
    base_url = (cfg.base_url or "").strip().rstrip("/")
    api_key = (cfg.api_key or "").strip()
    if not base_url or not api_key:
        return False, "请先填写接口地址（Base URL）和 API Key。"
    if not (base_url.startswith("http://") or base_url.startswith("https://")):
        return False, "接口地址必须以 http:// 或 https:// 开头。"
    endpoint = f"{base_url}/models"
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.get(endpoint, headers=headers)
            if resp.status_code < 400:
                return True, f"连接成功（HTTP {resp.status_code}），AI 智能增强已就绪。"
            return False, f"服务端返回状态码 HTTP {resp.status_code}，请核对 API Key 或接口路径。"
    except Exception as exc:
        return False, f"网络不可达或超时（{type(exc).__name__}），系统将继续无缝使用本地离线引擎。"
