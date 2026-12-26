import React, { useEffect, useState } from 'react';
import {
  BookMarked,
  Cpu,
  Database,
  Eye,
  FilePlus2,
  Moon,
  Sparkles,
  Sun,
} from 'lucide-react';
import { api } from './api';
import { AiSettingsDrawer } from './components/AiSettingsDrawer';
import { BankModule } from './components/BankModule';
import { BrandLogo } from './components/BrandLogo';
import { ComposerModule } from './components/ComposerModule';
import { ImportModule } from './components/ImportModule';
import {
  DEFAULT_PAPER_HEADER,
  type AiConfigState,
  type BankStats,
  type PaperHeaderConfig,
  type PaperItem,
  type QuestionRecord,
  type ThemeMode,
} from './types';

type ActiveModule = 'composer' | 'bank' | 'import';

export function App() {
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = localStorage.getItem('superai_exam_theme');
    return saved === 'eyecare' ? 'eyecare' : 'dark';
  });
  const [activeTab, setActiveTab] = useState<ActiveModule>('composer');
  const [stats, setStats] = useState<BankStats | null>(null);
  const [aiCfg, setAiCfg] = useState<AiConfigState | null>(null);
  const [aiDrawerOpen, setAiDrawerOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  // Active exam paper state (shared between Bank -> Composer)
  const [paperId, setPaperId] = useState<string | null>(null);
  const [paperName, setPaperName] = useState('2026 学年阶段性综合素质测评试卷');
  const [paperHeader, setPaperHeader] = useState<PaperHeaderConfig>(DEFAULT_PAPER_HEADER);
  const [paperItems, setPaperItems] = useState<PaperItem[]>([]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('superai_exam_theme', theme);
  }, [theme]);

  const showToast = (msg: string) => {
    setToast(msg);
  };

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 3800);
    return () => clearTimeout(t);
  }, [toast]);

  const refreshStats = async () => {
    try {
      const s = await api.getStats();
      setStats(s);
    } catch {
      // ignore initial offline error
    }
  };

  useEffect(() => {
    refreshStats();
    api
      .getAiConfig()
      .then(setAiCfg)
      .catch(() => {});

    // Auto-compose an initial demo preview paper on first open so buyers immediately see a live A4 exam!
    api
      .composePaper({
        subjects: [],
        tags: [],
        counts: {
          single_choice: 5,
          multi_choice: 2,
          true_false: 2,
          fill_blank: 2,
          short_answer: 1,
        },
        scores: {
          single_choice: 4,
          multi_choice: 6,
          true_false: 3,
          fill_blank: 5,
          short_answer: 12,
        },
        difficulty_ratio: { basic: 50, medium: 35, advanced: 15 },
        header: DEFAULT_PAPER_HEADER,
      })
      .then((res) => {
        if (res.items.length > 0) {
          setPaperItems(res.items);
        }
      })
      .catch(() => {});
  }, []);

  const handleAddToPaper = (q: QuestionRecord) => {
    if (paperItems.some((it) => it.question_id === q.id)) {
      showToast('该题目已在当前试卷中');
      return;
    }
    const nextItem: PaperItem = {
      question_id: q.id,
      qtype: q.qtype,
      difficulty: q.difficulty,
      subject: q.subject,
      stem: q.stem,
      options: q.options,
      answer: q.answer,
      analysis: q.analysis,
      tags: q.tags,
      score: q.score,
    };
    setPaperItems((prev) => [...prev, nextItem]);
    showToast(`已将题目加入当前试卷（当前共 ${paperItems.length + 1} 题）`);
  };

  const navItems: Array<{
    id: ActiveModule;
    label: string;
    desc: string;
    icon: React.FC<{ className?: string }>;
    badge?: string;
  }> = [
    {
      id: 'composer',
      label: '可视化组卷与导出',
      desc: '规则抽题 · 密封线 · Word/PDF/Excel',
      icon: BookMarked,
      badge: paperItems.length ? `${paperItems.length}题` : undefined,
    },
    {
      id: 'bank',
      label: '题库管理与查重',
      desc: '多维检索 · 精编打标 · 模糊去重',
      icon: Database,
      badge: stats ? `${stats.total}` : undefined,
    },
    {
      id: 'import',
      label: '多格式批量导入',
      desc: 'TXT/PDF/Word/Excel/CSV 离线解析',
      icon: FilePlus2,
    },
  ];

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Application Bar */}
      <header
        className="sticky top-0 z-30 border-b backdrop-blur-md px-4 lg:px-6 py-3 flex flex-wrap items-center justify-between gap-4"
        style={{
          backgroundColor: 'var(--bg-sidebar)',
          borderColor: 'var(--border-subtle)',
        }}
      >
        <BrandLogo />

        {/* Center Navigation Pills */}
        <nav className="flex items-center gap-1.5 theme-surface rounded-2xl p-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all"
                style={{
                  backgroundColor: active ? 'var(--accent)' : 'transparent',
                  color: active ? '#fff' : 'var(--text-secondary)',
                }}
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
                {item.badge && (
                  <span
                    className="px-1.5 py-0.5 rounded-full text-[10px] font-bold"
                    style={{
                      backgroundColor: active ? 'rgba(255,255,255,0.22)' : 'var(--bg-surface-2)',
                      color: active ? '#fff' : 'var(--text-primary)',
                    }}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Right Controls: Theme Switcher + AI Engine Drawer */}
        <div className="flex items-center gap-2">
          <button
            onClick={() => setTheme(theme === 'dark' ? 'eyecare' : 'dark')}
            className="px-3 py-2 rounded-xl text-xs font-semibold theme-surface flex items-center gap-1.5 hover:opacity-85 transition-all"
            title="一键切换暗黑尊享 / 护眼晨光主题"
          >
            {theme === 'dark' ? (
              <>
                <Sun className="w-3.5 h-3.5 text-amber-400" />
                <span>护眼模式</span>
              </>
            ) : (
              <>
                <Moon className="w-3.5 h-3.5 text-blue-600" />
                <span>暗黑尊享</span>
              </>
            )}
          </button>

          <button
            onClick={() => setAiDrawerOpen(true)}
            className="px-3 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition-all"
            style={{
              backgroundColor: aiCfg?.enabled ? 'var(--emerald-soft)' : 'var(--bg-surface)',
              color: aiCfg?.enabled ? 'var(--emerald)' : 'var(--text-secondary)',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <Cpu className="w-3.5 h-3.5" />
            <span>{aiCfg?.enabled ? 'AI 增强已开启' : '离线引擎 / AI设置'}</span>
          </button>
        </div>
      </header>

      {/* Main Content Container */}
      <main className="flex-1 w-full max-w-[1520px] mx-auto px-4 lg:px-6 py-5">
        {activeTab === 'composer' && (
          <ComposerModule
            stats={stats}
            paperId={paperId}
            paperName={paperName}
            header={paperHeader}
            items={paperItems}
            onPaperChange={(patch) => {
              if (patch.paperId !== undefined) setPaperId(patch.paperId);
              if (patch.paperName !== undefined) setPaperName(patch.paperName);
              if (patch.header !== undefined) setPaperHeader(patch.header);
              if (patch.items !== undefined) setPaperItems(patch.items);
            }}
            onNotify={showToast}
          />
        )}

        {activeTab === 'bank' && (
          <BankModule
            stats={stats}
            onChanged={(msg) => {
              refreshStats();
              if (msg) showToast(msg);
            }}
            onAddToPaper={handleAddToPaper}
          />
        )}

        {activeTab === 'import' && (
          <ImportModule
            subjects={stats?.subjects || []}
            onImported={(msg) => {
              refreshStats();
              showToast(msg);
            }}
            onGoToBank={() => setActiveTab('bank')}
          />
        )}
      </main>

      {/* Subtle Commercial Footer */}
      <footer
        className="border-t px-6 py-2.5 text-[11px] flex flex-wrap items-center justify-between gap-2"
        style={{
          borderColor: 'var(--border-subtle)',
          color: 'var(--text-muted)',
          backgroundColor: 'var(--bg-sidebar)',
        }}
      >
        <div className="flex items-center gap-2">
          <Sparkles className="w-3.5 h-3.5" style={{ color: 'var(--accent)' }} />
          <span>SuperAI 智卷通 · 本地离线优先 · SQLite 持久化题库与出版级试卷排版引擎</span>
        </div>
        <div className="flex items-center gap-3">
          <span className="flex items-center gap-1">
            <Eye className="w-3 h-3" />
            当前主题：{theme === 'dark' ? '暗黑尊享' : '护眼晨光'}
          </span>
          <span>题库总量：{stats?.total ?? 0} 题</span>
        </div>
      </footer>

      {/* AI Settings Slide-over */}
      <AiSettingsDrawer
        open={aiDrawerOpen}
        onClose={() => setAiDrawerOpen(false)}
        onSaved={(cfg, msg) => {
          setAiCfg(cfg);
          showToast(msg);
        }}
      />

      {/* Toast Notification */}
      {toast && (
        <div
          className="fixed bottom-6 right-6 z-50 px-4 py-3 rounded-2xl shadow-2xl text-xs font-semibold text-white flex items-center gap-2 max-w-md border border-white/15"
          style={{ backgroundColor: '#0F172A' }}
        >
          <Sparkles className="w-4 h-4 text-blue-400 shrink-0" />
          <span>{toast}</span>
        </div>
      )}
    </div>
  );
}

export default App;
