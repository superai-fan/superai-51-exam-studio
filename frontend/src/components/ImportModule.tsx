import React, { useRef, useState } from 'react';
import {
  CheckCircle2,
  ClipboardPaste,
  FileSpreadsheet,
  FileText,
  FolderUp,
  Layers,
  Sparkles,
  Upload,
} from 'lucide-react';
import { api } from '../api';
import {
  DIFFICULTY_LABELS,
  QTYPE_SHORT_LABELS,
  type QuestionRecord,
} from '../types';

interface ImportModuleProps {
  subjects: string[];
  onImported: (msg: string) => void;
  onGoToBank: () => void;
}

const SAMPLE_PASTE_TEXT = `一、单项选择题
1. 在 Python 中，以下哪种数据结构是有序且不可变的？（ ）
A. list（列表）
B. dict（字典）
C. tuple（元组）
D. set（集合）
答案：C
解析：tuple（元组）是有序不可变序列，而 list、dict、set 均为可变容器。
知识点：Python基础，数据结构

2. TCP 协议中用于可靠传输的核心机制包括确认应答、超时重传和（ ）
A. 广播泛洪
B. 滑动窗口与拥塞控制
C. 无连接转发
D. ARP 地址解析
答案：B
解析：TCP 通过序号、确认应答、超时重传、滑动窗口（流量控制）及拥塞控制确保可靠传输。

二、判断题
3. 哈希表在理想散列函数下平均查找时间复杂度可以达到 O(1)。
答案：正确
解析：当冲突较少且装填因子合理时，散列表平均查找长度为常数级 O(1)。

三、填空题
4. 已知函数 f(x) = x³ - 3x，则其导函数 f'(x) = ________。
答案：3x² - 3
解析：根据幂函数求导法则 (xⁿ)' = n·xⁿ⁻¹ 可得 f'(x) = 3x² - 3。`;

export const ImportModule: React.FC<ImportModuleProps> = ({
  subjects,
  onImported,
  onGoToBank,
}) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [defaultSubject, setDefaultSubject] = useState('自动识别');
  const [customSubject, setCustomSubject] = useState('');
  const [defaultTags, setDefaultTags] = useState('');
  const [pasteText, setPasteText] = useState('');
  const [busy, setBusy] = useState(false);
  const [fileReports, setFileReports] = useState<
    Array<{ filename: string; status: string; count: number; error: string }>
  >([]);
  const [previewItems, setPreviewItems] = useState<QuestionRecord[]>([]);

  const effectiveSubject =
    defaultSubject === '__custom__' ? customSubject.trim() || '自动识别' : defaultSubject;

  const handleFiles = async (fileList: FileList | File[]) => {
    const arr = Array.from(fileList);
    if (!arr.length) return;
    setBusy(true);
    setFileReports([]);
    try {
      const res = await api.importFiles(arr, effectiveSubject, defaultTags, true);
      setFileReports(res.files);
      setPreviewItems(res.items);
      onImported(
        `批量解析完成：共识别 ${res.parsed_count} 题，已自动分类打标并入库 ${res.saved_count} 题！`
      );
    } catch (err) {
      onImported(`导入失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setBusy(false);
    }
  };

  const handleParsePaste = async () => {
    if (!pasteText.trim()) return;
    setBusy(true);
    try {
      const tagList = defaultTags
        .replace(/，/g, ',')
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const res = await api.importText({
        text: pasteText,
        default_subject: effectiveSubject,
        default_tags: tagList,
        source_name: '文本粘贴导入',
        save_immediately: true,
      });
      setPreviewItems(res.items);
      setFileReports([
        {
          filename: '直接粘贴文本',
          status: 'ok',
          count: res.saved_count,
          error: '',
        },
      ]);
      onImported(`文本智能解析成功：已自动识别并入库 ${res.saved_count} 道题目！`);
    } catch (err) {
      onImported(`解析失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setBusy(false);
    }
  };

  const handleLoadDemo = async () => {
    setBusy(true);
    try {
      const res = await api.loadDemo();
      onImported(
        res.inserted > 0
          ? `已加载 ${res.inserted} 道多学科精选示范题（跳过已存在 ${res.skipped} 题）！`
          : `全部 36 道多学科示范题均已在题库中（共 ${res.stats.total} 题）。`
      );
    } catch (err) {
      onImported(`加载示范题失败：${err instanceof Error ? err.message : '未知错误'}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="theme-surface rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span
              className="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full"
              style={{ backgroundColor: 'var(--emerald-soft)', color: 'var(--emerald)' }}
            >
              <Sparkles className="w-3.5 h-3.5" />
              100% 本地离线正则引擎 · 零 API 也能秒解析
            </span>
          </div>
          <h2 className="text-lg font-bold mt-2">多格式批量拖拽导入 & 智能打标入库</h2>
          <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
            支持同时拖入多个 .txt / .pdf / .docx / .xlsx / .csv（自动识别 UTF-8 与 GBK 编码），自动切分题干、选项、答案、解析、题型、难度与知识点标签。
          </p>
        </div>

        <button
          onClick={handleLoadDemo}
          disabled={busy}
          className="px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all hover:opacity-90 disabled:opacity-50"
          style={{ backgroundColor: 'var(--gold-soft)', color: 'var(--gold)' }}
        >
          <Layers className="w-4 h-4" />
          一键补充 36 道多学科示范题库
        </button>
      </div>

      {/* Default Subject & Tags Bar */}
      <div className="theme-surface rounded-2xl p-4 grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
            导入默认学科（可选自动识别）
          </label>
          <select
            value={defaultSubject}
            onChange={(e) => setDefaultSubject(e.target.value)}
            className="theme-input w-full rounded-xl px-3 py-2 text-sm"
          >
            <option value="自动识别">自动识别学科与知识点</option>
            {Array.from(
              new Set(['高中数学', '计算机408', '考研政治', '大学英语', '考公行测', ...subjects])
            ).map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
            <option value="__custom__">+ 自定义学科名称...</option>
          </select>
        </div>
        {defaultSubject === '__custom__' && (
          <div>
            <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              自定义学科名称
            </label>
            <input
              value={customSubject}
              onChange={(e) => setCustomSubject(e.target.value)}
              placeholder="例如：初中物理 / 临床医学"
              className="theme-input w-full rounded-xl px-3 py-2 text-sm"
            />
          </div>
        )}
        <div className={defaultSubject === '__custom__' ? '' : 'md:col-span-2'}>
          <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
            附加自定义知识点标签（逗号分隔，自动与离线识别标签合并）
          </label>
          <input
            value={defaultTags}
            onChange={(e) => setDefaultTags(e.target.value)}
            placeholder="例如：2026期中真题, 易错高频, 模拟卷A"
            className="theme-input w-full rounded-xl px-3 py-2 text-sm"
          />
        </div>
      </div>

      {/* Split Workspace: Drag Drop + Direct Paste */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Dropzone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            if (e.dataTransfer.files?.length) handleFiles(e.dataTransfer.files);
          }}
          onClick={() => fileInputRef.current?.click()}
          className="theme-surface rounded-2xl p-8 flex flex-col items-center justify-center text-center cursor-pointer transition-all border-2 border-dashed min-h-[340px]"
          style={{
            borderColor: dragging ? 'var(--accent)' : 'var(--border-strong)',
            backgroundColor: dragging ? 'var(--accent-soft)' : 'var(--bg-surface)',
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".txt,.md,.pdf,.docx,.xlsx,.csv"
            className="hidden"
            onChange={(e) => {
              if (e.target.files?.length) handleFiles(e.target.files);
              e.target.value = '';
            }}
          />
          <div
            className="w-16 h-16 rounded-2xl flex items-center justify-center mb-4"
            style={{ backgroundColor: 'var(--accent-soft)', color: 'var(--accent)' }}
          >
            <FolderUp className="w-8 h-8" />
          </div>
          <h3 className="text-base font-bold">
            {busy ? '正在解析题库文件，请稍候...' : '拖拽文件到此处，或点击选择多文件批量导入'}
          </h3>
          <p className="text-xs mt-2 max-w-sm leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
            支持 Word (.docx)、PDF (.pdf)、Excel (.xlsx)、CSV (.csv) 与纯文本 (.txt)。Excel/CSV 支持“题干/选项A-D/答案/解析/难度/知识点”表头自动映射。
          </p>
          <div className="flex flex-wrap items-center justify-center gap-2 mt-5">
            {['.DOCX', '.PDF', '.XLSX', '.CSV', '.TXT'].map((fmt) => (
              <span
                key={fmt}
                className="text-[11px] font-semibold px-2.5 py-1 rounded-lg"
                style={{
                  backgroundColor: 'var(--bg-surface-2)',
                  color: 'var(--text-secondary)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                {fmt}
              </span>
            ))}
          </div>
        </div>

        {/* Direct Text Paste */}
        <div className="theme-surface rounded-2xl p-5 flex flex-col min-h-[340px]">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <ClipboardPaste className="w-4 h-4" style={{ color: 'var(--accent)' }} />
              <h3 className="text-sm font-bold">直接粘贴文本智能切题</h3>
            </div>
            <button
              type="button"
              onClick={() => setPasteText(SAMPLE_PASTE_TEXT)}
              className="text-xs font-medium px-2.5 py-1 rounded-lg hover:opacity-80"
              style={{ backgroundColor: 'var(--accent-soft)', color: 'var(--accent)' }}
            >
              填入格式示例
            </button>
          </div>
          <textarea
            value={pasteText}
            onChange={(e) => setPasteText(e.target.value)}
            placeholder={'支持 1. / 1、 / (1) / 第1题 编号，自动识别 A-F 选项、【答案】、【解析】、【知识点】...\n可直接从微信、网页、Word 复制整套试题粘贴至此！'}
            className="theme-input flex-1 w-full rounded-xl p-3.5 text-xs leading-relaxed resize-none font-mono"
            rows={11}
          />
          <div className="flex items-center justify-between mt-3">
            <span className="text-[11px]" style={{ color: 'var(--text-muted)' }}>
              当前字符数：{pasteText.length}
            </span>
            <button
              type="button"
              disabled={busy || !pasteText.trim()}
              onClick={handleParsePaste}
              className="px-4 py-2 rounded-xl text-xs font-semibold text-white flex items-center gap-1.5 transition-all disabled:opacity-50"
              style={{ backgroundColor: 'var(--accent)' }}
            >
              <Upload className="w-3.5 h-3.5" />
              立即智能解析并入库
            </button>
          </div>
        </div>
      </div>

      {/* Import Results Preview */}
      {(fileReports.length > 0 || previewItems.length > 0) && (
        <div className="theme-surface rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5" style={{ color: 'var(--emerald)' }} />
              <h3 className="text-sm font-bold">本次解析入库结果（共 {previewItems.length} 题）</h3>
            </div>
            <button
              onClick={onGoToBank}
              className="px-3.5 py-1.5 rounded-xl text-xs font-semibold text-white"
              style={{ backgroundColor: 'var(--accent)' }}
            >
              前往题库管理中心查看 →
            </button>
          </div>

          {fileReports.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {fileReports.map((f, idx) => (
                <div
                  key={idx}
                  className="text-xs px-3 py-1.5 rounded-xl flex items-center gap-2"
                  style={{
                    backgroundColor: f.status === 'ok' ? 'var(--emerald-soft)' : 'var(--danger-soft)',
                    color: f.status === 'ok' ? 'var(--emerald)' : 'var(--danger)',
                  }}
                >
                  {f.filename.endsWith('.xlsx') || f.filename.endsWith('.csv') ? (
                    <FileSpreadsheet className="w-3.5 h-3.5" />
                  ) : (
                    <FileText className="w-3.5 h-3.5" />
                  )}
                  <span className="font-medium">{f.filename}</span>
                  <span>{f.status === 'ok' ? `成功 ${f.count} 题` : `失败: ${f.error}`}</span>
                </div>
              ))}
            </div>
          )}

          <div className="space-y-2.5 max-h-[340px] overflow-y-auto pr-1">
            {previewItems.slice(0, 20).map((q, idx) => (
              <div key={q.id || idx} className="theme-surface-2 rounded-xl p-3.5 text-xs space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold">#{idx + 1}</span>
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
                  {q.tags.map((t) => (
                    <span
                      key={t}
                      className="px-2 py-0.5 rounded-md"
                      style={{
                        backgroundColor: 'var(--bg-surface)',
                        color: 'var(--text-secondary)',
                      }}
                    >
                      #{t}
                    </span>
                  ))}
                </div>
                <p className="text-sm font-medium leading-relaxed">{q.stem}</p>
                {q.options.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1 pl-2" style={{ color: 'var(--text-secondary)' }}>
                    {q.options.map((o, oi) => (
                      <div key={oi}>{o}</div>
                    ))}
                  </div>
                )}
                {q.answer && (
                  <div style={{ color: 'var(--emerald)' }}>
                    <strong>答案：</strong>
                    {q.answer}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
