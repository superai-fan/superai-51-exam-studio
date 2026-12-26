import React, { useEffect, useState } from 'react';
import {
  CheckSquare,
  Edit3,
  GitCompare,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Square,
  Tag,
  Trash2,
  X,
} from 'lucide-react';
import { api } from '../api';
import {
  DIFFICULTY_LABELS,
  QTYPE_ORDER,
  QTYPE_SHORT_LABELS,
  type BankStats,
  type DedupPair,
  type DifficultyLevel,
  type QuestionRecord,
  type QuestionType,
} from '../types';

interface BankModuleProps {
  stats: BankStats | null;
  onChanged: (msg?: string) => void;
  onAddToPaper: (q: QuestionRecord) => void;
}

export const BankModule: React.FC<BankModuleProps> = ({
  stats,
  onChanged,
  onAddToPaper,
}) => {
  const [subTab, setSubTab] = useState<'manage' | 'dedup'>('manage');
  const [questions, setQuestions] = useState<QuestionRecord[]>([]);
  const [loading, setLoading] = useState(false);

  // Filters
  const [subject, setSubject] = useState('全部');
  const [qtype, setQtype] = useState('all');
  const [difficulty, setDifficulty] = useState('all');
  const [tag, setTag] = useState('全部');
  const [keyword, setKeyword] = useState('');

  // Selection & Batch actions
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [batchTagInput, setBatchTagInput] = useState('');
  const [batchSubjectInput, setBatchSubjectInput] = useState('');
  const [busyAction, setBusyAction] = useState(false);

  // Edit/Create modal
  const [editing, setEditing] = useState<QuestionRecord | null>(null);
  const [creating, setCreating] = useState(false);
  const [formState, setFormState] = useState({
    subject: '高中数学',
    qtype: 'single_choice' as QuestionType,
    difficulty: 'medium' as DifficultyLevel,
    stem: '',
    optionsText: '',
    answer: '',
    analysis: '',
    tagsText: '',
    score: 3,
  });

  // Dedup state
  const [dedupThreshold, setDedupThreshold] = useState(0.82);
  const [dedupPairs, setDedupPairs] = useState<DedupPair[]>([]);
  const [dedupScanned, setDedupScanned] = useState(false);

  const loadQuestions = async () => {
    setLoading(true);
    try {
      const res = await api.listQuestions({ subject, qtype, difficulty, tag, keyword });
      setQuestions(res.items);
      setSelectedIds(new Set());
    } catch (err) {
      onChanged(`加载题库失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQuestions();
  }, [subject, qtype, difficulty, tag]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (selectedIds.size === questions.length && questions.length > 0) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(questions.map((q) => q.id)));
    }
  };

  const openEditModal = (q: QuestionRecord) => {
    setCreating(false);
    setEditing(q);
    setFormState({
      subject: q.subject,
      qtype: q.qtype,
      difficulty: q.difficulty,
      stem: q.stem,
      optionsText: q.options.join('\n'),
      answer: q.answer,
      analysis: q.analysis,
      tagsText: q.tags.join(', '),
      score: q.score,
    });
  };

  const openCreateModal = () => {
    setEditing(null);
    setCreating(true);
    setFormState({
      subject: subject !== '全部' ? subject : '高中数学',
      qtype: 'single_choice',
      difficulty: 'medium',
      stem: '',
      optionsText: 'A. \nB. \nC. \nD. ',
      answer: '',
      analysis: '',
      tagsText: '',
      score: 3,
    });
  };

  const handleSaveModal = async () => {
    if (!formState.stem.trim()) return;
    const options = formState.optionsText
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean);
    const tags = formState.tagsText
      .replace(/，/g, ',')
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

    setBusyAction(true);
    try {
      if (editing) {
        await api.updateQuestion(editing.id, {
          subject: formState.subject.trim() || '综合学科',
          qtype: formState.qtype,
          difficulty: formState.difficulty,
          stem: formState.stem.trim(),
          options,
          answer: formState.answer.trim(),
          analysis: formState.analysis.trim(),
          tags,
          score: Number(formState.score) || 2,
        });
        onChanged('题目已更新保存');
      } else {
        await api.createQuestion({
          subject: formState.subject.trim() || '综合学科',
          qtype: formState.qtype,
          difficulty: formState.difficulty,
          stem: formState.stem.trim(),
          options,
          answer: formState.answer.trim(),
          analysis: formState.analysis.trim(),
          tags,
          score: Number(formState.score) || 2,
          source: '手动录入',
        });
        onChanged('新题目已加入题库');
      }
      setEditing(null);
      setCreating(false);
      await loadQuestions();
    } catch (err) {
      onChanged(`保存失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setBusyAction(false);
    }
  };

  const handleBatchDelete = async () => {
    const ids = Array.from(selectedIds);
    if (!ids.length) return;
    setBusyAction(true);
    try {
      const res = await api.batchDelete(ids);
      onChanged(`已批量删除 ${res.deleted} 道题目`);
      await loadQuestions();
    } finally {
      setBusyAction(false);
    }
  };

  const handleBatchRetag = async () => {
    const ids = Array.from(selectedIds);
    if (!ids.length) return;
    const addTags = batchTagInput
      .replace(/，/g, ',')
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);
    if (!addTags.length && !batchSubjectInput.trim()) return;
    setBusyAction(true);
    try {
      const res = await api.batchRetag({
        ids,
        subject: batchSubjectInput.trim() || undefined,
        add_tags: addTags,
      });
      setBatchTagInput('');
      setBatchSubjectInput('');
      onChanged(`已批量更新 ${res.updated} 道题目的学科/标签`);
      await loadQuestions();
    } finally {
      setBusyAction(false);
    }
  };

  const handleAiEnhanceSelected = async () => {
    const ids = Array.from(selectedIds);
    if (!ids.length) return;
    setBusyAction(true);
    try {
      const res = await api.aiEnhance(ids);
      onChanged(
        res.mode === 'ai'
          ? `AI 智能增强完成：升级 ${res.enhanced_count} 题（离线补全 ${res.offline_refined_count} 题）`
          : `本地离线引擎已重新校准 ${res.offline_refined_count} 道题目的题型、难度与知识点`
      );
      await loadQuestions();
    } catch (err) {
      onChanged(`智能增强失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setBusyAction(false);
    }
  };

  const handleScanDedup = async () => {
    setBusyAction(true);
    try {
      const res = await api.scanDedup(dedupThreshold, subject);
      setDedupPairs(res.pairs);
      setDedupScanned(true);
    } finally {
      setBusyAction(false);
    }
  };

  const handleRemoveOneDup = async (removeId: string) => {
    setBusyAction(true);
    try {
      await api.deleteQuestion(removeId);
      setDedupPairs((prev) =>
        prev.filter((p) => p.question_a.id !== removeId && p.question_b.id !== removeId)
      );
      onChanged('已移除重复题目');
      await loadQuestions();
    } finally {
      setBusyAction(false);
    }
  };

  const handleOneClickDedupAll = async () => {
    const removeIds = Array.from(new Set(dedupPairs.map((p) => p.recommended_remove_id)));
    if (!removeIds.length) return;
    setBusyAction(true);
    try {
      const res = await api.batchDelete(removeIds);
      setDedupPairs([]);
      onChanged(`一键去重完成：已清理 ${res.deleted} 道重复/低完整度冗余题目`);
      await loadQuestions();
    } finally {
      setBusyAction(false);
    }
  };

  const totalCount = stats?.total || 0;

  return (
    <div className="space-y-5">
      {/* Visual Statistics Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        <div className="theme-surface rounded-2xl p-4 col-span-2 flex items-center justify-between">
          <div>
            <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              题库总题量（本地 SQLite 持久保存）
            </div>
            <div className="text-3xl font-bold mt-1">{totalCount}</div>
          </div>
          <div className="space-y-1 text-right text-[11px]">
            {(['basic', 'medium', 'advanced'] as DifficultyLevel[]).map((d) => {
              const cnt = stats?.by_difficulty?.[d] || 0;
              const pct = totalCount ? Math.round((cnt / totalCount) * 100) : 0;
              return (
                <div key={d} className="flex items-center justify-end gap-2">
                  <span style={{ color: 'var(--text-secondary)' }}>{DIFFICULTY_LABELS[d]}</span>
                  <div className="w-20 h-1.5 rounded-full overflow-hidden bg-slate-700/30">
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: `${pct}%`,
                        backgroundColor:
                          d === 'basic'
                            ? 'var(--emerald)'
                            : d === 'medium'
                            ? 'var(--accent)'
                            : 'var(--gold)',
                      }}
                    />
                  </div>
                  <span className="w-8 font-mono font-semibold">{cnt}</span>
                </div>
              );
            })}
          </div>
        </div>

        {QTYPE_ORDER.slice(0, 4).map((qt) => (
          <div key={qt} className="theme-surface rounded-2xl p-4 flex flex-col justify-between">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              {QTYPE_SHORT_LABELS[qt]}题
            </span>
            <div className="flex items-baseline justify-between mt-2">
              <span className="text-2xl font-bold">{stats?.by_type?.[qt] || 0}</span>
              <span className="text-[11px]" style={{ color: 'var(--text-muted)' }}>
                {qt === 'fill_blank' ? `简答 ${stats?.by_type?.short_answer || 0}` : '题'}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Sub-mode switcher: Bank Manager vs Smart Dedup Engine */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex theme-surface rounded-xl p-1 gap-1">
          <button
            onClick={() => setSubTab('manage')}
            className="px-4 py-1.5 rounded-lg text-xs font-semibold transition-all"
            style={{
              backgroundColor: subTab === 'manage' ? 'var(--accent)' : 'transparent',
              color: subTab === 'manage' ? '#fff' : 'var(--text-secondary)',
            }}
          >
            题库管理与精编 ({questions.length})
          </button>
          <button
            onClick={() => {
              setSubTab('dedup');
              if (!dedupScanned) handleScanDedup();
            }}
            className="px-4 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all"
            style={{
              backgroundColor: subTab === 'dedup' ? 'var(--accent)' : 'transparent',
              color: subTab === 'dedup' ? '#fff' : 'var(--text-secondary)',
            }}
          >
            <GitCompare className="w-3.5 h-3.5" />
            智能模糊查重引擎
            {dedupPairs.length > 0 && (
              <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-amber-500 text-white">
                {dedupPairs.length}
              </span>
            )}
          </button>
        </div>

        <button
          onClick={openCreateModal}
          className="px-4 py-2 rounded-xl text-xs font-semibold text-white flex items-center gap-1.5"
          style={{ backgroundColor: 'var(--accent)' }}
        >
          <Plus className="w-4 h-4" />
          手工新增题目
        </button>
      </div>

      {subTab === 'manage' ? (
        <>
          {/* Filter Bar */}
          <div className="theme-surface rounded-2xl p-4 grid grid-cols-1 md:grid-cols-6 gap-3">
            <select
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="theme-input rounded-xl px-3 py-2 text-xs"
            >
              <option value="全部">全部学科</option>
              {(stats?.subjects || []).map((s) => (
                <option key={s} value={s}>
                  {s} ({stats?.by_subject?.[s] || 0})
                </option>
              ))}
            </select>

            <select
              value={qtype}
              onChange={(e) => setQtype(e.target.value)}
              className="theme-input rounded-xl px-3 py-2 text-xs"
            >
              <option value="all">全部题型</option>
              {QTYPE_ORDER.map((qt) => (
                <option key={qt} value={qt}>
                  {QTYPE_SHORT_LABELS[qt]}题
                </option>
              ))}
            </select>

            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="theme-input rounded-xl px-3 py-2 text-xs"
            >
              <option value="all">全部难度</option>
              <option value="basic">基础</option>
              <option value="medium">中等</option>
              <option value="advanced">拔高</option>
            </select>

            <select
              value={tag}
              onChange={(e) => setTag(e.target.value)}
              className="theme-input rounded-xl px-3 py-2 text-xs"
            >
              <option value="全部">全部知识点</option>
              {(stats?.tags || []).map((t) => (
                <option key={t} value={t}>
                  #{t}
                </option>
              ))}
            </select>

            <div className="md:col-span-2 flex gap-2">
              <div className="relative flex-1">
                <Search
                  className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2"
                  style={{ color: 'var(--text-muted)' }}
                />
                <input
                  value={keyword}
                  onChange={(e) => setKeyword(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && loadQuestions()}
                  placeholder="搜索题干、选项、答案或知识点..."
                  className="theme-input w-full rounded-xl pl-8 pr-3 py-2 text-xs"
                />
              </div>
              <button
                onClick={loadQuestions}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold text-white shrink-0"
                style={{ backgroundColor: 'var(--accent)' }}
              >
                检索
              </button>
            </div>
          </div>

          {/* Batch Operation Toolbar */}
          {selectedIds.size > 0 && (
            <div
              className="rounded-2xl p-3.5 flex flex-wrap items-center justify-between gap-3 border"
              style={{
                backgroundColor: 'var(--accent-soft)',
                borderColor: 'var(--accent)',
              }}
            >
              <div className="text-xs font-semibold flex items-center gap-2">
                <span>已选中 {selectedIds.size} 道题目</span>
                <button
                  onClick={handleAiEnhanceSelected}
                  disabled={busyAction}
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold text-white flex items-center gap-1"
                  style={{ backgroundColor: 'var(--accent)' }}
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  AI / 离线智能重分类打标
                </button>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  value={batchSubjectInput}
                  onChange={(e) => setBatchSubjectInput(e.target.value)}
                  placeholder="改学科(可选)"
                  className="theme-input rounded-lg px-2.5 py-1 text-xs w-28"
                />
                <input
                  value={batchTagInput}
                  onChange={(e) => setBatchTagInput(e.target.value)}
                  placeholder="追加标签(逗号隔开)"
                  className="theme-input rounded-lg px-2.5 py-1 text-xs w-40"
                />
                <button
                  onClick={handleBatchRetag}
                  disabled={busyAction}
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold theme-surface flex items-center gap-1"
                >
                  <Tag className="w-3.5 h-3.5" />
                  批量应用
                </button>
                <button
                  onClick={handleBatchDelete}
                  disabled={busyAction}
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold text-white flex items-center gap-1"
                  style={{ backgroundColor: 'var(--danger)' }}
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  批量删除
                </button>
              </div>
            </div>
          )}

          {/* Question List */}
          <div className="theme-surface rounded-2xl overflow-hidden">
            <div
              className="px-4 py-3 border-b flex items-center justify-between text-xs"
              style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}
            >
              <button
                onClick={toggleSelectAll}
                className="flex items-center gap-2 font-medium hover:opacity-80"
              >
                {selectedIds.size === questions.length && questions.length > 0 ? (
                  <CheckSquare className="w-4 h-4" style={{ color: 'var(--accent)' }} />
                ) : (
                  <Square className="w-4 h-4" />
                )}
                全选当前筛选结果（{questions.length} 题）
              </button>
              <button
                onClick={loadQuestions}
                className="flex items-center gap-1 hover:opacity-80"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                刷新
              </button>
            </div>

            <div className="divide-y" style={{ borderColor: 'var(--border-subtle)' }}>
              {questions.length === 0 ? (
                <div className="py-16 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
                  暂无匹配题目，请调整筛选条件或前往「多格式批量导入」添加题目。
                </div>
              ) : (
                questions.map((q) => {
                  const checked = selectedIds.has(q.id);
                  return (
                    <div
                      key={q.id}
                      className="p-4 flex items-start gap-3 transition-colors"
                      style={{
                        backgroundColor: checked ? 'var(--accent-soft)' : 'transparent',
                        borderColor: 'var(--border-subtle)',
                      }}
                    >
                      <button
                        onClick={() => toggleSelect(q.id)}
                        className="mt-0.5 shrink-0"
                        style={{ color: checked ? 'var(--accent)' : 'var(--text-muted)' }}
                      >
                        {checked ? (
                          <CheckSquare className="w-4 h-4" />
                        ) : (
                          <Square className="w-4 h-4" />
                        )}
                      </button>

                      <div className="flex-1 min-w-0 space-y-2">
                        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                          <span
                            className="px-2 py-0.5 rounded-md font-semibold"
                            style={{ backgroundColor: 'var(--accent-soft)', color: 'var(--accent)' }}
                          >
                            {q.subject}
                          </span>
                          <span
                            className="px-2 py-0.5 rounded-md font-semibold"
                            style={{ backgroundColor: 'var(--emerald-soft)', color: 'var(--emerald)' }}
                          >
                            {QTYPE_SHORT_LABELS[q.qtype]}
                          </span>
                          <span
                            className="px-2 py-0.5 rounded-md font-semibold"
                            style={{ backgroundColor: 'var(--gold-soft)', color: 'var(--gold)' }}
                          >
                            {DIFFICULTY_LABELS[q.difficulty]}
                          </span>
                          <span
                            className="px-2 py-0.5 rounded-md"
                            style={{
                              backgroundColor: 'var(--bg-surface-2)',
                              color: 'var(--text-secondary)',
                            }}
                          >
                            {q.score} 分
                          </span>
                          {q.tags.map((t) => (
                            <span
                              key={t}
                              className="px-2 py-0.5 rounded-md"
                              style={{
                                backgroundColor: 'var(--bg-surface-2)',
                                color: 'var(--text-muted)',
                              }}
                            >
                              #{t}
                            </span>
                          ))}
                        </div>

                        <p className="text-sm font-medium leading-relaxed">{q.stem}</p>

                        {q.options.length > 0 && (
                          <div
                            className="grid grid-cols-1 md:grid-cols-2 gap-1 text-xs pl-1"
                            style={{ color: 'var(--text-secondary)' }}
                          >
                            {q.options.map((opt, idx) => (
                              <div key={idx}>{opt}</div>
                            ))}
                          </div>
                        )}

                        <div className="text-xs space-y-0.5 pt-1">
                          <div>
                            <span className="font-semibold" style={{ color: 'var(--emerald)' }}>
                              参考答案：
                            </span>
                            <span>{q.answer || '（待补充）'}</span>
                          </div>
                          {q.analysis && (
                            <div style={{ color: 'var(--text-secondary)' }}>
                              <span className="font-semibold">试题解析：</span>
                              {q.analysis}
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="flex flex-col gap-1.5 shrink-0">
                        <button
                          onClick={() => onAddToPaper(q)}
                          className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-white"
                          style={{ backgroundColor: 'var(--accent)' }}
                        >
                          + 选入试卷
                        </button>
                        <button
                          onClick={() => openEditModal(q)}
                          className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold theme-surface-2 flex items-center justify-center gap-1"
                        >
                          <Edit3 className="w-3 h-3" />
                          编辑
                        </button>
                        <button
                          onClick={async () => {
                            await api.deleteQuestion(q.id);
                            onChanged('已删除题目');
                            loadQuestions();
                          }}
                          className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold flex items-center justify-center gap-1"
                          style={{ backgroundColor: 'var(--danger-soft)', color: 'var(--danger)' }}
                        >
                          <Trash2 className="w-3 h-3" />
                          删除
                        </button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </>
      ) : (
        /* ==================== Smart Fuzzy Deduplication Panel ==================== */
        <div className="space-y-4">
          <div className="theme-surface rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-4">
              <div>
                <h3 className="text-sm font-bold">混合相似度查重引擎 (SequenceMatcher + 3-gram Jaccard)</h3>
                <p className="text-xs mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                  自动忽略题号与标点差异，精准捕获完全重复及近义改写题对，并智能推荐保留信息更完整的一题。
                </p>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <span>查重阈值：</span>
                <input
                  type="range"
                  min={0.65}
                  max={0.98}
                  step={0.01}
                  value={dedupThreshold}
                  onChange={(e) => setDedupThreshold(Number(e.target.value))}
                  className="w-28 accent-blue-600"
                />
                <span className="font-mono font-bold w-10">
                  {Math.round(dedupThreshold * 100)}%
                </span>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={handleScanDedup}
                disabled={busyAction}
                className="px-4 py-2 rounded-xl text-xs font-semibold text-white"
                style={{ backgroundColor: 'var(--accent)' }}
              >
                {busyAction ? '扫描中...' : '重新扫描重复题'}
              </button>
              {dedupPairs.length > 0 && (
                <button
                  onClick={handleOneClickDedupAll}
                  disabled={busyAction}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-white"
                  style={{ backgroundColor: 'var(--danger)' }}
                >
                  一键全部去重 ({dedupPairs.length} 组)
                </button>
              )}
            </div>
          </div>

          {dedupPairs.length === 0 ? (
            <div className="theme-surface rounded-2xl py-16 text-center space-y-2">
              <div className="text-base font-bold" style={{ color: 'var(--emerald)' }}>
                题库非常干净！未发现相似度 ≥ {Math.round(dedupThreshold * 100)}% 的重复题目
              </div>
              <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                可适当调低查重阈值以排查高度相似变式题，或导入新题库后随时执行一键查重。
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {dedupPairs.map((pair, idx) => (
                <div key={idx} className="theme-surface rounded-2xl p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs">
                      <span
                        className="px-2.5 py-0.5 rounded-full font-bold"
                        style={{
                          backgroundColor: pair.exact ? 'var(--danger-soft)' : 'var(--gold-soft)',
                          color: pair.exact ? 'var(--danger)' : 'var(--gold)',
                        }}
                      >
                        {pair.exact ? '完全重复 100%' : `高度相似 ${Math.round(pair.similarity * 100)}%`}
                      </span>
                      <span style={{ color: 'var(--text-secondary)' }}>
                        推荐保留信息更完整的题目
                      </span>
                    </div>
                  </div>
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                    {[pair.question_a, pair.question_b].map((q) => {
                      const recommendedKeep = q.id === pair.recommended_keep_id;
                      return (
                        <div
                          key={q.id}
                          className="theme-surface-2 rounded-xl p-3.5 text-xs space-y-1.5 border"
                          style={{
                            borderColor: recommendedKeep ? 'var(--emerald)' : 'var(--border-subtle)',
                          }}
                        >
                          <div className="flex items-center justify-between">
                            <span
                              className="font-semibold"
                              style={{
                                color: recommendedKeep ? 'var(--emerald)' : 'var(--text-secondary)',
                              }}
                            >
                              {recommendedKeep ? '★ 建议保留' : '建议移除冗余项'} · {q.subject}
                            </span>
                            <button
                              onClick={() => handleRemoveOneDup(q.id)}
                              className="px-2.5 py-1 rounded-lg font-semibold"
                              style={{
                                backgroundColor: 'var(--danger-soft)',
                                color: 'var(--danger)',
                              }}
                            >
                              删除此题
                            </button>
                          </div>
                          <p className="text-sm font-medium">{q.stem}</p>
                          <div style={{ color: 'var(--text-secondary)' }}>
                            答案：{q.answer || '空'} | 解析：{q.analysis ? `${q.analysis.slice(0, 45)}...` : '空'}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Create / Edit Question Modal */}
      {(editing || creating) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-4">
          <div
            className="w-full max-w-2xl rounded-2xl shadow-2xl border overflow-hidden max-h-[90vh] flex flex-col"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-strong)',
            }}
          >
            <div
              className="px-6 py-4 border-b flex items-center justify-between"
              style={{ borderColor: 'var(--border-subtle)' }}
            >
              <h3 className="font-bold text-sm">{editing ? '编辑题目内容' : '手工新增试题'}</h3>
              <button
                onClick={() => {
                  setEditing(null);
                  setCreating(false);
                }}
                className="p-1.5 rounded-lg theme-surface-2"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-6 space-y-4 overflow-y-auto text-xs">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    学科
                  </label>
                  <input
                    value={formState.subject}
                    onChange={(e) => setFormState({ ...formState, subject: e.target.value })}
                    className="theme-input w-full rounded-xl px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    题型
                  </label>
                  <select
                    value={formState.qtype}
                    onChange={(e) =>
                      setFormState({ ...formState, qtype: e.target.value as QuestionType })
                    }
                    className="theme-input w-full rounded-xl px-3 py-2"
                  >
                    {QTYPE_ORDER.map((qt) => (
                      <option key={qt} value={qt}>
                        {QTYPE_SHORT_LABELS[qt]}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    难度
                  </label>
                  <select
                    value={formState.difficulty}
                    onChange={(e) =>
                      setFormState({
                        ...formState,
                        difficulty: e.target.value as DifficultyLevel,
                      })
                    }
                    className="theme-input w-full rounded-xl px-3 py-2"
                  >
                    <option value="basic">基础</option>
                    <option value="medium">中等</option>
                    <option value="advanced">拔高</option>
                  </select>
                </div>
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    默认分值
                  </label>
                  <input
                    type="number"
                    min={0.5}
                    step={0.5}
                    value={formState.score}
                    onChange={(e) => setFormState({ ...formState, score: Number(e.target.value) })}
                    className="theme-input w-full rounded-xl px-3 py-2"
                  />
                </div>
              </div>

              <div>
                <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                  题干内容 *
                </label>
                <textarea
                  rows={3}
                  value={formState.stem}
                  onChange={(e) => setFormState({ ...formState, stem: e.target.value })}
                  className="theme-input w-full rounded-xl p-3 text-sm"
                />
              </div>

              <div>
                <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                  选项（每行一个选项，非选择题可留空）
                </label>
                <textarea
                  rows={4}
                  value={formState.optionsText}
                  onChange={(e) => setFormState({ ...formState, optionsText: e.target.value })}
                  className="theme-input w-full rounded-xl p-3"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    参考答案
                  </label>
                  <input
                    value={formState.answer}
                    onChange={(e) => setFormState({ ...formState, answer: e.target.value })}
                    className="theme-input w-full rounded-xl px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    知识点标签（逗号分隔）
                  </label>
                  <input
                    value={formState.tagsText}
                    onChange={(e) => setFormState({ ...formState, tagsText: e.target.value })}
                    className="theme-input w-full rounded-xl px-3 py-2"
                  />
                </div>
              </div>

              <div>
                <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                  试题解析
                </label>
                <textarea
                  rows={3}
                  value={formState.analysis}
                  onChange={(e) => setFormState({ ...formState, analysis: e.target.value })}
                  className="theme-input w-full rounded-xl p-3"
                />
              </div>
            </div>
            <div
              className="px-6 py-4 border-t flex justify-end gap-2"
              style={{ borderColor: 'var(--border-subtle)' }}
            >
              <button
                onClick={() => {
                  setEditing(null);
                  setCreating(false);
                }}
                className="px-4 py-2 rounded-xl text-xs font-semibold theme-surface-2"
              >
                取消
              </button>
              <button
                disabled={busyAction || !formState.stem.trim()}
                onClick={handleSaveModal}
                className="px-5 py-2 rounded-xl text-xs font-semibold text-white"
                style={{ backgroundColor: 'var(--accent)' }}
              >
                保存题目
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
