export type QuestionType =
  | 'single_choice'
  | 'multi_choice'
  | 'true_false'
  | 'fill_blank'
  | 'short_answer';

export type DifficultyLevel = 'basic' | 'medium' | 'advanced';

export type ThemeMode = 'dark' | 'eyecare';

export const QTYPE_LABELS: Record<QuestionType, string> = {
  single_choice: '单项选择题',
  multi_choice: '多项选择题',
  true_false: '判断题',
  fill_blank: '填空题',
  short_answer: '简答题',
};

export const QTYPE_SHORT_LABELS: Record<QuestionType, string> = {
  single_choice: '单选',
  multi_choice: '多选',
  true_false: '判断',
  fill_blank: '填空',
  short_answer: '简答',
};

export const QTYPE_ORDER: QuestionType[] = [
  'single_choice',
  'multi_choice',
  'true_false',
  'fill_blank',
  'short_answer',
];

export const DIFFICULTY_LABELS: Record<DifficultyLevel, string> = {
  basic: '基础',
  medium: '中等',
  advanced: '拔高',
};

export const CHINESE_NUMERALS = ['一', '二', '三', '四', '五', '六', '七', '八', '九', '十'];

export interface QuestionRecord {
  id: string;
  subject: string;
  qtype: QuestionType;
  difficulty: DifficultyLevel;
  stem: string;
  options: string[];
  answer: string;
  analysis: string;
  tags: string[];
  score: number;
  source: string;
  created_at: string;
  updated_at: string;
}

export interface BankStats {
  total: number;
  by_type: Record<QuestionType, number>;
  by_difficulty: Record<DifficultyLevel, number>;
  by_subject: Record<string, number>;
  subjects: string[];
  tags: string[];
  tag_counts: Record<string, number>;
}

export interface DedupPair {
  similarity: number;
  exact: boolean;
  question_a: QuestionRecord;
  question_b: QuestionRecord;
  recommended_keep_id: string;
  recommended_remove_id: string;
}

export interface PaperHeaderConfig {
  school_name: string;
  title: string;
  subtitle: string;
  subject: string;
  duration_minutes: number;
  student_fields: string[];
  show_sealing_line: boolean;
  sealing_text: string;
  show_score_table: boolean;
  precautions: string;
}

export interface PaperItem {
  question_id: string;
  qtype: QuestionType;
  difficulty: DifficultyLevel;
  subject: string;
  stem: string;
  options: string[];
  answer: string;
  analysis: string;
  tags: string[];
  score: number;
}

export interface PaperRecord {
  id: string;
  name: string;
  header: PaperHeaderConfig;
  items: PaperItem[];
  total_score: number;
  question_count: number;
  created_at: string;
  updated_at: string;
}

export interface ComposeRulePayload {
  subjects: string[];
  tags: string[];
  counts: Record<QuestionType, number>;
  scores: Record<QuestionType, number>;
  difficulty_ratio: Record<DifficultyLevel, number>;
  header?: PaperHeaderConfig;
}

export interface AiConfigState {
  enabled: boolean;
  base_url: string;
  model: string;
  has_api_key: boolean;
  api_key_masked?: string;
}

export const DEFAULT_PAPER_HEADER: PaperHeaderConfig = {
  school_name: 'SuperAI 智卷通示范中学 / 教研中心',
  title: '2026 学年阶段性综合素质测评试卷',
  subtitle: '（闭卷考试 · 请在答题卡或指定区域作答）',
  subject: '综合学科',
  duration_minutes: 90,
  student_fields: ['姓名', '班级', '学号', '考场'],
  show_sealing_line: true,
  sealing_text: '密 封 线 内 不 要 答 题',
  show_score_table: true,
  precautions:
    '1. 答题前请将密封线内的个人信息填写清楚。\n' +
    '2. 请使用黑色签字笔规范书写，字迹工整、卷面整洁。\n' +
    '3. 选择题请将正确选项填入题干括号或答题栏内。',
};
