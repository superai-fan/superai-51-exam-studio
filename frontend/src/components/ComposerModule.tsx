import React, { useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  BookOpen,
  Download,
  Eye,
  FileArchive,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  RefreshCw,
  Save,
  Sliders,
  Sparkles,
  Trash2,
  Wand2,
} from 'lucide-react';
import { api } from '../api';
import {
  DIFFICULTY_LABELS,
  QTYPE_ORDER,
  QTYPE_SHORT_LABELS,
  type BankStats,
  type DifficultyLevel,
  type PaperHeaderConfig,
  type PaperItem,
  type PaperRecord,
  type QuestionType,
} from '../types';
import { PaperPreviewA4 } from './PaperPreviewA4';

interface ComposerModuleProps {
  stats: BankStats | null;
  paperId: string | null;
  paperName: string;
  header: PaperHeaderConfig;
  items: PaperItem[];
  onPaperChange: (next: {
    paperId?: string | null;
    paperName?: string;
    header?: PaperHeaderConfig;
    items?: PaperItem[];
  }) => void;
  onNotify: (msg: string) => void;
}

export const ComposerModule: React.FC<ComposerModuleProps> = ({
  stats,
  paperId,
  paperName,
  header,
  items,
  onPaperChange,
  onNotify,
}) => {
  const [controlTab, setControlTab] = useState<'rules' | 'editor' | 'header' | 'saved'>('rules');
  const [previewMode, setPreviewMode] = useState<'exam' | 'answers'>('exam');
  const [busy, setBusy] = useState(false);
  const [exporting, setExporting] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [savedPapers, setSavedPapers] = useState<PaperRecord[]>([]);
  const [dragIdx, setDragIdx] = useState<number | null>(null);

  // Rule state
  const [selectedSubjects, setSelectedSubjects] = useState<string[]>([]);
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [counts, setCounts] = useState<Record<QuestionType, number>>({
    single_choice: 6,
    multi_choice: 2,
    true_false: 2,
    fill_blank: 2,
    short_answer: 2,
  });
  const [scores, setScores] = useState<Record<QuestionType, number>>({
    single_choice: 3,
    multi_choice: 5,
    true_false: 2,
    fill_blank: 4,
    short_answer: 10,
  });
  const [diffRatio, setDiffRatio] = useState<Record<DifficultyLevel, number>>({
    basic: 50,
    medium: 35,
    advanced: 15,
  });

  const loadSavedPapers = async () => {
    try {
      const res = await api.listPapers();
      setSavedPapers(res.items);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadSavedPapers();
  }, []);

  const totalScore = items.reduce((acc, it) => acc + it.score, 0);
  const targetScorePreview = QTYPE_ORDER.reduce(
    (acc, qt) => acc + (counts[qt] || 0) * (scores[qt] || 0),
    0
  );

  const handleGenerate = async () => {
    setBusy(true);
    setWarnings([]);
    try {
      const res = await api.composePaper({
        subjects: selectedSubjects,
        tags: selectedTags,
        counts,
        scores,
        difficulty_ratio: diffRatio,
        header,
      });
      onPaperChange({
        paperId: null,
        header: res.header,
        items: res.items,
      });
      setWarnings(res.warnings);
      setControlTab('editor');
      onNotify(`智能组卷完成：共抽取 ${res.items.length} 道题，总分 ${res.items.reduce((a, b) => a + b.score, 0)} 分！`);
    } catch (err) {
      onNotify(`组卷失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setBusy(false);
    }
  };

  const handleSwap = async (idx: number) => {
    const target = items[idx];
    if (!target) return;
    setBusy(true);
    try {
      const res = await api.swapQuestion({
        current_question_id: target.question_id,
        exclude_ids: items.map((x) => x.question_id),
        qtype: target.qtype,
        difficulty: target.difficulty,
        subject: target.subject,
        score: target.score,
      });
      const next = [...items];
      next[idx] = res.item;
      onPaperChange({ items: next });
      onNotify('已智能替换一道同类型题目');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '暂无可替换的未使用题目');
    } finally {
      setBusy(false);
    }
  };

  const moveItem = (from: number, to: number) => {
    if (to < 0 || to >= items.length || from === to) return;
    const next = [...items];
    const [moved] = next.splice(from, 1);
    next.splice(to, 0, moved);
    onPaperChange({ items: next });
  };

  const removeItem = (idx: number) => {
    const next = items.filter((_, i) => i !== idx);
    onPaperChange({ items: next });
  };

  const updateItemScore = (idx: number, val: number) => {
    const next = [...items];
    next[idx] = { ...next[idx], score: Math.max(0.5, val || 1) };
    onPaperChange({ items: next });
  };

  const handleSavePaper = async () => {
    if (!items.length) {
      onNotify('请先组卷后再保存');
      return;
    }
    setBusy(true);
    try {
      const name = paperName.trim() || header.title || '未命名试卷';
      const res = await api.savePaper({
        id: paperId,
        name,
        header,
        items,
      });
      onPaperChange({ paperId: res.item.id, paperName: res.item.name });
      await loadSavedPapers();
      onNotify(`试卷「${res.item.name}」已保存至本地试卷库！`);
    } catch (err) {
      onNotify(`保存失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setBusy(false);
    }
  };

  const handleExport = async (
    key: string,
    endpoint: '/api/export/docx' | '/api/export/docx-zip' | '/api/export/pdf' | '/api/export/xlsx',
    includeAnswers: boolean,
    ext: string
  ) => {
    if (!items.length) {
      onNotify('试卷为空，请先点击「一键智能组卷」生成试卷');
      return;
    }
    setExporting(key);
    try {
      const prefix = (header.title || 'SuperAI智卷通试卷').replace(/[\\/:*?"<>|]/g, '_');
      await api.downloadExport(
        endpoint,
        { header, items, include_answers: includeAnswers, filename_prefix: prefix },
        `${prefix}-${key}.${ext}`
      );
      onNotify(`已成功导出 ${prefix}-${key}.${ext}`);
    } catch (err) {
      onNotify(`导出失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setExporting(null);
    }
  };

  const toggleSubjectFilter = (s: string) => {
    setSelectedSubjects((prev) =>
      prev.includes(s) ? prev.filter((x) => x !== s) : [...prev, s]
    );
  };

  const toggleTagFilter = (t: string) => {
    setSelectedTags((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]));
  };

  const diffDist = (['basic', 'medium', 'advanced'] as DifficultyLevel[]).map((d) => {
    const cnt = items.filter((it) => it.difficulty === d).length;
    return {
      key: d,
      label: DIFFICULTY_LABELS[d],
      count: cnt,
      pct: items.length ? Math.round((cnt / items.length) * 100) : 0,
    };
  });

  return (
    <div className="space-y-4">
      {/* Top Export & Summary Action Bar */}
      <div className="theme-surface rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <input
            value={paperName}
            onChange={(e) => onPaperChange({ paperName: e.target.value })}
            placeholder="试卷存档名称"
            className="theme-input rounded-xl px-3 py-1.5 text-sm font-semibold w-56"
          />
          <div className="flex items-center gap-2 text-xs">
            <span
              className="px-2.5 py-1 rounded-lg font-semibold"
              style={{ backgroundColor: 'var(--accent-soft)', color: 'var(--accent)' }}
            >
              共 {items.length} 题
            </span>
            <span
              className="px-2.5 py-1 rounded-lg font-semibold"
              style={{ backgroundColor: 'var(--emerald-soft)', color: 'var(--emerald)' }}
            >
              总分 {Number.isInteger(totalScore) ? totalScore : totalScore.toFixed(1)} 分
            </span>
            {diffDist.map((d) => (
              <span
                key={d.key}
                className="hidden xl:inline-block px-2 py-1 rounded-lg"
                style={{
                  backgroundColor: 'var(--bg-surface-2)',
                  color: 'var(--text-secondary)',
                }}
              >
                {d.label} {d.pct}%
              </span>
            ))}
          </div>
        </div>

        {/* Publication-Grade Export Buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleSavePaper}
            disabled={busy || !items.length}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold theme-surface-2 flex items-center gap-1.5 hover:opacity-85 disabled:opacity-45"
          >
            <Save className="w-3.5 h-3.5" />
            保存试卷
          </button>
          <button
            onClick={() => handleExport('Word双卷包', '/api/export/docx-zip', false, 'zip')}
            disabled={!!exporting || !items.length}
            className="px-3.5 py-1.5 rounded-xl text-xs font-semibold text-white flex items-center gap-1.5 disabled:opacity-45"
            style={{ backgroundColor: 'var(--accent)' }}
          >
            <FileArchive className="w-3.5 h-3.5" />
            {exporting === 'Word双卷包' ? '生成中...' : 'Word 试题+答案双卷 (.zip)'}
          </button>
          <button
            onClick={() => handleExport('Word试题卷', '/api/export/docx', false, 'docx')}
            disabled={!!exporting || !items.length}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold theme-surface-2 flex items-center gap-1 disabled:opacity-45"
          >
            <FileText className="w-3.5 h-3.5" />
            .docx 卷
          </button>
          <button
            onClick={() => handleExport('Word答案卷', '/api/export/docx', true, 'docx')}
            disabled={!!exporting || !items.length}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold theme-surface-2 flex items-center gap-1 disabled:opacity-45"
          >
            <BookOpen className="w-3.5 h-3.5" />
            .docx 答案
          </button>
          <button
            onClick={() =>
              handleExport(
                previewMode === 'answers' ? 'PDF答案卷' : 'PDF试题卷',
                '/api/export/pdf',
                previewMode === 'answers',
                'pdf'
              )
            }
            disabled={!!exporting || !items.length}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1 disabled:opacity-45"
            style={{ backgroundColor: 'var(--gold-soft)', color: 'var(--gold)' }}
          >
            <Download className="w-3.5 h-3.5" />
            {previewMode === 'answers' ? 'PDF 答案卷' : 'PDF 试题卷'}
          </button>
          <button
            onClick={() => handleExport('双向细目表', '/api/export/xlsx', false, 'xlsx')}
            disabled={!!exporting || !items.length}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1 disabled:opacity-45"
            style={{ backgroundColor: 'var(--emerald-soft)', color: 'var(--emerald)' }}
          >
            <FileSpreadsheet className="w-3.5 h-3.5" />
            Excel 细目表
          </button>
        </div>
      </div>

      {/* Main Split Workspace: Left Control Workbench + Right Live A4 Preview */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* Left Workbench (5 cols) */}
        <div className="xl:col-span-5 theme-surface rounded-2xl overflow-hidden">
          {/* Sub-tabs */}
          <div
            className="grid grid-cols-4 border-b text-xs font-semibold"
            style={{ borderColor: 'var(--border-subtle)' }}
          >
            {[
              { id: 'rules', label: '规则抽题', icon: Wand2 },
              { id: 'editor', label: `试题编排 (${items.length})`, icon: Sliders },
              { id: 'header', label: '抬头/密封线', icon: FileText },
              { id: 'saved', label: `试卷库 (${savedPapers.length})`, icon: FolderOpen },
            ].map((t) => {
              const Icon = t.icon;
              const active = controlTab === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => setControlTab(t.id as typeof controlTab)}
                  className="py-3 px-2 flex items-center justify-center gap-1 border-b-2 transition-all"
                  style={{
                    borderColor: active ? 'var(--accent)' : 'transparent',
                    color: active ? 'var(--accent)' : 'var(--text-secondary)',
                    backgroundColor: active ? 'var(--accent-soft)' : 'transparent',
                  }}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span className="truncate">{t.label}</span>
                </button>
              );
            })}
          </div>

          <div className="p-4 max-h-[760px] overflow-y-auto space-y-4">
            {controlTab === 'rules' && (
              <>
                {/* Subject Pills */}
                <div className="space-y-2">
                  <div className="text-xs font-semibold">1. 抽取学科范围（留空则全科抽题）</div>
                  <div className="flex flex-wrap gap-1.5">
                    {(stats?.subjects || []).map((s) => {
                      const active = selectedSubjects.includes(s);
                      return (
                        <button
                          key={s}
                          onClick={() => toggleSubjectFilter(s)}
                          className="px-2.5 py-1 rounded-lg text-xs font-medium transition-all"
                          style={{
                            backgroundColor: active ? 'var(--accent)' : 'var(--bg-surface-2)',
                            color: active ? '#fff' : 'var(--text-secondary)',
                          }}
                        >
                          {s} ({stats?.by_subject?.[s] || 0})
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Question Type Counts & Scores */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold">2. 题型题量与单题分值配置</span>
                    <span style={{ color: 'var(--emerald)' }}>
                      预计总分：<strong>{targetScorePreview}</strong> 分
                    </span>
                  </div>
                  <div className="space-y-2">
                    {QTYPE_ORDER.map((qt) => (
                      <div
                        key={qt}
                        className="theme-surface-2 rounded-xl px-3 py-2 flex items-center justify-between gap-2 text-xs"
                      >
                        <div className="w-24 font-medium">
                          {QTYPE_SHORT_LABELS[qt]}题
                          <span className="ml-1 text-[10px]" style={{ color: 'var(--text-muted)' }}>
                            (库{stats?.by_type?.[qt] || 0})
                          </span>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <span style={{ color: 'var(--text-secondary)' }}>题数</span>
                          <input
                            type="number"
                            min={0}
                            max={50}
                            value={counts[qt]}
                            onChange={(e) =>
                              setCounts({ ...counts, [qt]: Math.max(0, Number(e.target.value)) })
                            }
                            className="theme-input w-14 rounded-lg px-2 py-1 text-center"
                          />
                        </div>
                        <div className="flex items-center gap-1.5">
                          <span style={{ color: 'var(--text-secondary)' }}>每题分</span>
                          <input
                            type="number"
                            min={0.5}
                            step={0.5}
                            value={scores[qt]}
                            onChange={(e) =>
                              setScores({
                                ...scores,
                                [qt]: Math.max(0.5, Number(e.target.value)),
                              })
                            }
                            className="theme-input w-16 rounded-lg px-2 py-1 text-center"
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Difficulty Ratio */}
                <div className="space-y-2">
                  <div className="text-xs font-semibold">3. 难度梯度配比（基础 / 中等 / 拔高）</div>
                  <div className="grid grid-cols-3 gap-2">
                    {(['basic', 'medium', 'advanced'] as DifficultyLevel[]).map((d) => (
                      <div key={d} className="theme-surface-2 rounded-xl p-2.5 text-center text-xs">
                        <div style={{ color: 'var(--text-secondary)' }}>{DIFFICULTY_LABELS[d]} (%)</div>
                        <input
                          type="number"
                          min={0}
                          max={100}
                          value={diffRatio[d]}
                          onChange={(e) =>
                            setDiffRatio({
                              ...diffRatio,
                              [d]: Math.max(0, Number(e.target.value)),
                            })
                          }
                          className="theme-input w-full rounded-lg px-2 py-1 mt-1 text-center font-semibold"
                        />
                      </div>
                    ))}
                  </div>
                </div>

                {/* Knowledge Point Filter */}
                {(stats?.tags || []).length > 0 && (
                  <div className="space-y-2">
                    <div className="text-xs font-semibold">4. 知识点定向筛选（可选）</div>
                    <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto">
                      {(stats?.tags || []).slice(0, 24).map((t) => {
                        const active = selectedTags.includes(t);
                        return (
                          <button
                            key={t}
                            onClick={() => toggleTagFilter(t)}
                            className="px-2 py-0.5 rounded-md text-[11px]"
                            style={{
                              backgroundColor: active ? 'var(--emerald)' : 'var(--bg-surface-2)',
                              color: active ? '#fff' : 'var(--text-secondary)',
                            }}
                          >
                            #{t}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                <button
                  onClick={handleGenerate}
                  disabled={busy}
                  className="w-full py-3 rounded-xl text-sm font-bold text-white flex items-center justify-center gap-2 shadow-lg transition-all hover:opacity-95 disabled:opacity-50"
                  style={{ backgroundColor: 'var(--accent)' }}
                >
                  <Sparkles className="w-4 h-4" />
                  {busy ? '正在智能组卷...' : '一键智能规则组卷'}
                </button>
              </>
            )}

            {controlTab === 'editor' && (
              <div className="space-y-3">
                {warnings.length > 0 && (
                  <div
                    className="rounded-xl p-3 text-xs space-y-1"
                    style={{ backgroundColor: 'var(--gold-soft)', color: 'var(--gold)' }}
                  >
                    {warnings.map((w, i) => (
                      <div key={i}>• {w}</div>
                    ))}
                  </div>
                )}

                {items.length === 0 ? (
                  <div className="py-12 text-center text-xs" style={{ color: 'var(--text-muted)' }}>
                    当前试卷暂无题目，请切换至「规则抽题」一键生成，或在题库管理中心点击「+ 选入试卷」。
                  </div>
                ) : (
                  items.map((it, idx) => (
                    <div
                      key={`${it.question_id}-${idx}`}
                      draggable
                      onDragStart={() => setDragIdx(idx)}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={() => {
                        if (dragIdx !== null) moveItem(dragIdx, idx);
                        setDragIdx(null);
                      }}
                      className="theme-surface-2 rounded-xl p-3 space-y-2 cursor-move"
                    >
                      <div className="flex items-center justify-between gap-2 text-[11px]">
                        <div className="flex items-center gap-1.5">
                          <span className="font-bold">#{idx + 1}</span>
                          <span
                            className="px-1.5 py-0.5 rounded font-semibold"
                            style={{ backgroundColor: 'var(--accent-soft)', color: 'var(--accent)' }}
                          >
                            {QTYPE_SHORT_LABELS[it.qtype]}
                          </span>
                          <span
                            className="px-1.5 py-0.5 rounded"
                            style={{ backgroundColor: 'var(--gold-soft)', color: 'var(--gold)' }}
                          >
                            {DIFFICULTY_LABELS[it.difficulty]}
                          </span>
                        </div>
                        <div className="flex items-center gap-1">
                          <input
                            type="number"
                            min={0.5}
                            step={0.5}
                            value={it.score}
                            onChange={(e) => updateItemScore(idx, Number(e.target.value))}
                            className="theme-input w-14 rounded px-1.5 py-0.5 text-center text-xs"
                          />
                          <span style={{ color: 'var(--text-muted)' }}>分</span>
                        </div>
                      </div>
                      <p className="text-xs leading-relaxed line-clamp-2">{it.stem}</p>
                      <div className="flex items-center justify-between pt-1">
                        <div className="flex items-center gap-1">
                          <button
                            onClick={() => moveItem(idx, idx - 1)}
                            disabled={idx === 0}
                            className="p-1 rounded theme-surface disabled:opacity-35"
                            title="上移"
                          >
                            <ArrowUp className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => moveItem(idx, idx + 1)}
                            disabled={idx === items.length - 1}
                            className="p-1 rounded theme-surface disabled:opacity-35"
                            title="下移"
                          >
                            <ArrowDown className="w-3.5 h-3.5" />
                          </button>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={() => handleSwap(idx)}
                            disabled={busy}
                            className="px-2.5 py-1 rounded-lg text-[11px] font-semibold flex items-center gap-1"
                            style={{ backgroundColor: 'var(--accent-soft)', color: 'var(--accent)' }}
                          >
                            <RefreshCw className="w-3 h-3" />
                            智能换题
                          </button>
                          <button
                            onClick={() => removeItem(idx)}
                            className="p-1 rounded-lg"
                            style={{ backgroundColor: 'var(--danger-soft)', color: 'var(--danger)' }}
                            title="移出试卷"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {controlTab === 'header' && (
              <div className="space-y-3 text-xs">
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    学校 / 机构抬头
                  </label>
                  <input
                    value={header.school_name}
                    onChange={(e) =>
                      onPaperChange({ header: { ...header, school_name: e.target.value } })
                    }
                    className="theme-input w-full rounded-xl px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    试卷主标题
                  </label>
                  <input
                    value={header.title}
                    onChange={(e) =>
                      onPaperChange({ header: { ...header, title: e.target.value } })
                    }
                    className="theme-input w-full rounded-xl px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    副标题 / 考试说明
                  </label>
                  <input
                    value={header.subtitle}
                    onChange={(e) =>
                      onPaperChange({ header: { ...header, subtitle: e.target.value } })
                    }
                    className="theme-input w-full rounded-xl px-3 py-2"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                      考试学科
                    </label>
                    <input
                      value={header.subject}
                      onChange={(e) =>
                        onPaperChange({ header: { ...header, subject: e.target.value } })
                      }
                      className="theme-input w-full rounded-xl px-3 py-2"
                    />
                  </div>
                  <div>
                    <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                      考试时长（分钟）
                    </label>
                    <input
                      type="number"
                      min={10}
                      max={300}
                      value={header.duration_minutes}
                      onChange={(e) =>
                        onPaperChange({
                          header: { ...header, duration_minutes: Number(e.target.value) || 90 },
                        })
                      }
                      className="theme-input w-full rounded-xl px-3 py-2"
                    />
                  </div>
                </div>

                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    考生信息栏字段（逗号分隔）
                  </label>
                  <input
                    value={header.student_fields.join(', ')}
                    onChange={(e) =>
                      onPaperChange({
                        header: {
                          ...header,
                          student_fields: e.target.value
                            .replace(/，/g, ',')
                            .split(',')
                            .map((s) => s.trim())
                            .filter(Boolean),
                        },
                      })
                    }
                    className="theme-input w-full rounded-xl px-3 py-2"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <label className="theme-surface-2 rounded-xl p-3 flex items-center justify-between cursor-pointer">
                    <span className="font-semibold">显示左侧密封线</span>
                    <input
                      type="checkbox"
                      checked={header.show_sealing_line}
                      onChange={(e) =>
                        onPaperChange({
                          header: { ...header, show_sealing_line: e.target.checked },
                        })
                      }
                      className="accent-blue-600"
                    />
                  </label>
                  <label className="theme-surface-2 rounded-xl p-3 flex items-center justify-between cursor-pointer">
                    <span className="font-semibold">显示大题得分栏</span>
                    <input
                      type="checkbox"
                      checked={header.show_score_table}
                      onChange={(e) =>
                        onPaperChange({
                          header: { ...header, show_score_table: e.target.checked },
                        })
                      }
                      className="accent-blue-600"
                    />
                  </label>
                </div>

                {header.show_sealing_line && (
                  <div>
                    <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                      密封线提示文字
                    </label>
                    <input
                      value={header.sealing_text}
                      onChange={(e) =>
                        onPaperChange({ header: { ...header, sealing_text: e.target.value } })
                      }
                      className="theme-input w-full rounded-xl px-3 py-2"
                    />
                  </div>
                )}

                <div>
                  <label className="block mb-1" style={{ color: 'var(--text-secondary)' }}>
                    考生注意事项
                  </label>
                  <textarea
                    rows={4}
                    value={header.precautions}
                    onChange={(e) =>
                      onPaperChange({ header: { ...header, precautions: e.target.value } })
                    }
                    className="theme-input w-full rounded-xl p-3"
                  />
                </div>
              </div>
            )}

            {controlTab === 'saved' && (
              <div className="space-y-2.5">
                {savedPapers.length === 0 ? (
                  <div className="py-12 text-center text-xs" style={{ color: 'var(--text-muted)' }}>
                    尚未保存任何试卷，组卷后点击上方「保存试卷」即可长期归档复用。
                  </div>
                ) : (
                  savedPapers.map((p) => (
                    <div
                      key={p.id}
                      className="theme-surface-2 rounded-xl p-3.5 flex items-center justify-between gap-2 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="font-bold truncate">{p.name}</div>
                        <div className="mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                          {p.header.subject} · {p.question_count} 题 · 满分 {p.total_score} 分
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          onClick={() => {
                            onPaperChange({
                              paperId: p.id,
                              paperName: p.name,
                              header: p.header,
                              items: p.items,
                            });
                            setControlTab('editor');
                            onNotify(`已加载存档试卷「${p.name}」`);
                          }}
                          className="px-2.5 py-1 rounded-lg font-semibold text-white"
                          style={{ backgroundColor: 'var(--accent)' }}
                        >
                          载入
                        </button>
                        <button
                          onClick={async () => {
                            await api.deletePaper(p.id);
                            loadSavedPapers();
                            onNotify('已删除存档试卷');
                          }}
                          className="p-1.5 rounded-lg"
                          style={{ backgroundColor: 'var(--danger-soft)', color: 'var(--danger)' }}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        </div>

        {/* Right Live WYSIWYG A4 Preview (7 cols) */}
        <div className="xl:col-span-7 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-semibold">
              <Eye className="w-4 h-4" style={{ color: 'var(--accent)' }} />
              <span>A4 出版级实时所见即所得预览</span>
            </div>
            <div className="inline-flex theme-surface rounded-xl p-1 gap-1 text-xs">
              <button
                onClick={() => setPreviewMode('exam')}
                className="px-3 py-1 rounded-lg font-semibold"
                style={{
                  backgroundColor: previewMode === 'exam' ? 'var(--accent)' : 'transparent',
                  color: previewMode === 'exam' ? '#fff' : 'var(--text-secondary)',
                }}
              >
                试题卷视图
              </button>
              <button
                onClick={() => setPreviewMode('answers')}
                className="px-3 py-1 rounded-lg font-semibold"
                style={{
                  backgroundColor: previewMode === 'answers' ? 'var(--accent)' : 'transparent',
                  color: previewMode === 'answers' ? '#fff' : 'var(--text-secondary)',
                }}
              >
                答案与解析卷视图
              </button>
            </div>
          </div>

          <div
            className="rounded-2xl p-4 sm:p-6 overflow-y-auto max-h-[760px]"
            style={{ backgroundColor: 'var(--bg-surface-2)', border: '1px solid var(--border-subtle)' }}
          >
            <PaperPreviewA4 header={header} items={items} viewMode={previewMode} />
          </div>
        </div>
      </div>
    </div>
  );
};
