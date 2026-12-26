import type {
  AiConfigState,
  BankStats,
  ComposeRulePayload,
  DedupPair,
  DifficultyLevel,
  PaperHeaderConfig,
  PaperItem,
  PaperRecord,
  QuestionRecord,
  QuestionType,
} from './types';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let detail = `请求失败 (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = String(data.detail);
    } catch {
      // ignore parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getStats: () => requestJson<BankStats>('/api/bank/stats'),

  loadDemo: () =>
    requestJson<{ inserted: number; skipped: number; stats: BankStats }>('/api/bank/load-demo', {
      method: 'POST',
    }),

  listQuestions: (params: {
    subject?: string;
    qtype?: string;
    difficulty?: string;
    tag?: string;
    keyword?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params.subject && params.subject !== '全部') qs.set('subject', params.subject);
    if (params.qtype && params.qtype !== 'all') qs.set('qtype', params.qtype);
    if (params.difficulty && params.difficulty !== 'all') qs.set('difficulty', params.difficulty);
    if (params.tag && params.tag !== '全部') qs.set('tag', params.tag);
    if (params.keyword?.trim()) qs.set('keyword', params.keyword.trim());
    const q = qs.toString();
    return requestJson<{ items: QuestionRecord[]; total: number }>(
      `/api/questions${q ? `?${q}` : ''}`
    );
  },

  createQuestion: (payload: Omit<QuestionRecord, 'id' | 'created_at' | 'updated_at'>) =>
    requestJson<{ item: QuestionRecord }>('/api/questions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  updateQuestion: (id: string, patch: Partial<QuestionRecord>) =>
    requestJson<{ item: QuestionRecord }>(`/api/questions/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    }),

  deleteQuestion: (id: string) =>
    requestJson<{ deleted: number }>(`/api/questions/${id}`, { method: 'DELETE' }),

  batchDelete: (ids: string[]) =>
    requestJson<{ deleted: number }>('/api/questions/batch-delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ids }),
    }),

  batchRetag: (payload: {
    ids: string[];
    subject?: string;
    difficulty?: DifficultyLevel;
    add_tags?: string[];
  }) =>
    requestJson<{ updated: number }>('/api/questions/batch-retag', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  importText: (payload: {
    text: string;
    default_subject: string;
    default_tags: string[];
    source_name: string;
    save_immediately: boolean;
  }) =>
    requestJson<{
      parsed_count: number;
      saved_count: number;
      items: QuestionRecord[];
    }>('/api/import/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  importFiles: (
    files: File[],
    defaultSubject: string,
    defaultTags: string,
    saveImmediately: boolean
  ) => {
    const fd = new FormData();
    files.forEach((f) => fd.append('files', f));
    fd.append('default_subject', defaultSubject);
    fd.append('default_tags', defaultTags);
    fd.append('save_immediately', String(saveImmediately));
    return requestJson<{
      parsed_count: number;
      saved_count: number;
      files: Array<{ filename: string; status: string; count: number; error: string }>;
      items: QuestionRecord[];
    }>('/api/import/files', {
      method: 'POST',
      body: fd,
    });
  },

  scanDedup: (threshold: number, subject?: string) =>
    requestJson<{ pair_count: number; pairs: DedupPair[] }>('/api/bank/dedup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        threshold,
        subject: subject && subject !== '全部' ? subject : null,
      }),
    }),

  getAiConfig: () => requestJson<AiConfigState>('/api/ai/config'),

  saveAiConfig: (payload: {
    enabled: boolean;
    base_url: string;
    api_key: string;
    model: string;
  }) =>
    requestJson<AiConfigState>('/api/ai/config', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  testAi: (payload: { enabled: boolean; base_url: string; api_key: string; model: string }) =>
    requestJson<{ ok: boolean; message: string }>('/api/ai/test', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  aiEnhance: (ids: string[]) =>
    requestJson<{
      mode: string;
      enhanced_count: number;
      offline_refined_count: number;
      items: QuestionRecord[];
    }>('/api/ai/enhance', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ids,
        generate_missing_answer: true,
        reclassify: true,
      }),
    }),

  composePaper: (rule: ComposeRulePayload) =>
    requestJson<{
      header: PaperHeaderConfig;
      items: PaperItem[];
      warnings: string[];
      summary: unknown;
    }>('/api/composer/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(rule),
    }),

  swapQuestion: (payload: {
    current_question_id: string;
    exclude_ids: string[];
    qtype?: QuestionType;
    difficulty?: DifficultyLevel;
    subject?: string;
    score?: number;
  }) =>
    requestJson<{ item: PaperItem }>('/api/composer/swap', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  listPapers: () => requestJson<{ items: PaperRecord[]; total: number }>('/api/papers'),

  savePaper: (payload: {
    id?: string | null;
    name: string;
    header: PaperHeaderConfig;
    items: PaperItem[];
  }) =>
    requestJson<{ item: PaperRecord }>('/api/papers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  deletePaper: (id: string) =>
    requestJson<{ deleted: boolean }>(`/api/papers/${id}`, { method: 'DELETE' }),

  downloadExport: async (
    endpoint: '/api/export/docx' | '/api/export/docx-zip' | '/api/export/pdf' | '/api/export/xlsx',
    payload: {
      header: PaperHeaderConfig;
      items: PaperItem[];
      include_answers: boolean;
      filename_prefix: string;
    },
    fallbackFilename: string
  ) => {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let msg = `导出失败 (${res.status})`;
      try {
        const j = await res.json();
        if (j?.detail) msg = String(j.detail);
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fallbackFilename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  },
};
