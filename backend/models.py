"""Pydantic models and domain constants for SuperAI 智卷通."""

from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

QuestionType = Literal[
    "single_choice",
    "multi_choice",
    "true_false",
    "fill_blank",
    "short_answer",
]

DifficultyLevel = Literal["basic", "medium", "advanced"]

QTYPE_LABELS: Dict[str, str] = {
    "single_choice": "单项选择题",
    "multi_choice": "多项选择题",
    "true_false": "判断题",
    "fill_blank": "填空题",
    "short_answer": "简答题",
}

QTYPE_SHORT_LABELS: Dict[str, str] = {
    "single_choice": "单选",
    "multi_choice": "多选",
    "true_false": "判断",
    "fill_blank": "填空",
    "short_answer": "简答",
}

QTYPE_ORDER: List[str] = [
    "single_choice",
    "multi_choice",
    "true_false",
    "fill_blank",
    "short_answer",
]

DIFFICULTY_LABELS: Dict[str, str] = {
    "basic": "基础",
    "medium": "中等",
    "advanced": "拔高",
}

CHINESE_NUMERALS = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]


class QuestionBase(BaseModel):
    subject: str = Field(default="综合学科", max_length=64)
    qtype: QuestionType = Field(default="single_choice")
    difficulty: DifficultyLevel = Field(default="medium")
    stem: str = Field(..., min_length=1)
    options: List[str] = Field(default_factory=list)
    answer: str = Field(default="")
    analysis: str = Field(default="")
    tags: List[str] = Field(default_factory=list)
    score: float = Field(default=2.0, ge=0.5, le=100.0)
    source: str = Field(default="手动录入", max_length=128)


class QuestionCreate(QuestionBase):
    pass


class QuestionUpdate(BaseModel):
    subject: Optional[str] = None
    qtype: Optional[QuestionType] = None
    difficulty: Optional[DifficultyLevel] = None
    stem: Optional[str] = None
    options: Optional[List[str]] = None
    answer: Optional[str] = None
    analysis: Optional[str] = None
    tags: Optional[List[str]] = None
    score: Optional[float] = Field(default=None, ge=0.5, le=100.0)
    source: Optional[str] = None


class QuestionRecord(QuestionBase):
    id: str
    created_at: str
    updated_at: str


class BatchImportTextRequest(BaseModel):
    text: str = Field(..., min_length=1)
    default_subject: str = Field(default="自动识别")
    default_tags: List[str] = Field(default_factory=list)
    source_name: str = Field(default="直接粘贴导入")
    save_immediately: bool = Field(default=True)
    use_ai: bool = Field(default=False)


class BatchDeleteRequest(BaseModel):
    ids: List[str] = Field(..., min_length=1)


class BatchRetagRequest(BaseModel):
    ids: List[str] = Field(..., min_length=1)
    subject: Optional[str] = None
    difficulty: Optional[DifficultyLevel] = None
    add_tags: List[str] = Field(default_factory=list)
    replace_tags: Optional[List[str]] = None


class DedupRequest(BaseModel):
    threshold: float = Field(default=0.82, ge=0.5, le=1.0)
    subject: Optional[str] = None


class DedupPair(BaseModel):
    similarity: float
    exact: bool
    question_a: QuestionRecord
    question_b: QuestionRecord
    recommended_keep_id: str
    recommended_remove_id: str


class PaperHeaderConfig(BaseModel):
    school_name: str = Field(default="SuperAI 智卷通示范中学 / 教研中心")
    title: str = Field(default="2026 学年阶段性综合素质测评试卷")
    subtitle: str = Field(default="（闭卷考试 · 请在答题卡或指定区域作答）")
    subject: str = Field(default="综合学科")
    duration_minutes: int = Field(default=90, ge=10, le=300)
    student_fields: List[str] = Field(
        default_factory=lambda: ["姓名", "班级", "学号", "考场"]
    )
    show_sealing_line: bool = Field(default=True)
    sealing_text: str = Field(default="密 封 线 内 不 要 答 题")
    show_score_table: bool = Field(default=True)
    precautions: str = Field(
        default="1. 答题前请将密封线内的个人信息填写清楚。\n"
        "2. 请使用黑色签字笔规范书写，字迹工整、卷面整洁。\n"
        "3. 选择题请将正确选项填入题干括号或答题栏内。"
    )


class PaperItem(BaseModel):
    question_id: str
    qtype: QuestionType
    difficulty: DifficultyLevel
    subject: str
    stem: str
    options: List[str] = Field(default_factory=list)
    answer: str = ""
    analysis: str = ""
    tags: List[str] = Field(default_factory=list)
    score: float = Field(default=2.0, ge=0.5, le=100.0)


class ComposeRuleRequest(BaseModel):
    subjects: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    counts: Dict[str, int] = Field(
        default_factory=lambda: {
            "single_choice": 6,
            "multi_choice": 2,
            "true_false": 2,
            "fill_blank": 2,
            "short_answer": 2,
        }
    )
    scores: Dict[str, float] = Field(
        default_factory=lambda: {
            "single_choice": 3.0,
            "multi_choice": 5.0,
            "true_false": 2.0,
            "fill_blank": 4.0,
            "short_answer": 10.0,
        }
    )
    difficulty_ratio: Dict[str, float] = Field(
        default_factory=lambda: {"basic": 50.0, "medium": 35.0, "advanced": 15.0}
    )
    header: Optional[PaperHeaderConfig] = None


class SwapQuestionRequest(BaseModel):
    current_question_id: str
    exclude_ids: List[str] = Field(default_factory=list)
    qtype: Optional[QuestionType] = None
    difficulty: Optional[DifficultyLevel] = None
    subject: Optional[str] = None
    score: Optional[float] = None


class PaperSaveRequest(BaseModel):
    id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=128)
    header: PaperHeaderConfig
    items: List[PaperItem]


class PaperRecord(BaseModel):
    id: str
    name: str
    header: PaperHeaderConfig
    items: List[PaperItem]
    total_score: float
    question_count: int
    created_at: str
    updated_at: str


class ExportRequest(BaseModel):
    header: PaperHeaderConfig
    items: List[PaperItem]
    include_answers: bool = Field(default=False)
    filename_prefix: str = Field(default="SuperAI智卷通试卷")


class AiConfigModel(BaseModel):
    enabled: bool = Field(default=False)
    base_url: str = Field(default="")
    api_key: str = Field(default="")
    model: str = Field(default="gpt-4o-mini")


class AiEnhanceRequest(BaseModel):
    ids: List[str] = Field(..., min_length=1)
    generate_missing_answer: bool = Field(default=True)
    reclassify: bool = Field(default=True)
