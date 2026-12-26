import React from 'react';
import {
  CHINESE_NUMERALS,
  DIFFICULTY_LABELS,
  QTYPE_LABELS,
  QTYPE_ORDER,
  type PaperHeaderConfig,
  type PaperItem,
  type QuestionType,
} from '../types';

interface PaperPreviewA4Props {
  header: PaperHeaderConfig;
  items: PaperItem[];
  viewMode: 'exam' | 'answers';
}

function fmtScore(n: number): string {
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

export const PaperPreviewA4: React.FC<PaperPreviewA4Props> = ({
  header,
  items,
  viewMode,
}) => {
  const sections: Array<{ qtype: QuestionType; label: string; items: PaperItem[] }> = [];
  for (const qt of QTYPE_ORDER) {
    const grp = items.filter((it) => it.qtype === qt);
    if (grp.length > 0) {
      sections.push({ qtype: qt, label: QTYPE_LABELS[qt], items: grp });
    }
  }

  const totalScore = items.reduce((acc, it) => acc + it.score, 0);
  let qNo = 0;

  return (
    <div
      className="mx-auto bg-white text-slate-900 rounded-md overflow-hidden transition-all"
      style={{
        width: '100%',
        maxWidth: '794px',
        minHeight: '960px',
        boxShadow: 'var(--paper-shadow)',
      }}
    >
      <div className="flex min-h-[960px]">
        {/* Optional Left Sealing Line Column (密封线) */}
        {header.show_sealing_line && viewMode === 'exam' && (
          <div className="w-16 shrink-0 border-r-2 border-dashed border-slate-400 bg-slate-50/70 flex flex-col items-center justify-between py-10 px-1.5 select-none">
            <div className="space-y-4 text-[11px] text-slate-600 font-serif">
              {header.student_fields.map((field) => (
                <div key={field} className="sealing-vertical">
                  {field}：______
                </div>
              ))}
            </div>
            <div className="sealing-vertical text-xs font-bold tracking-widest text-slate-500 py-4">
              {header.sealing_text || '密 封 线 内 不 要 答 题'}
            </div>
            <div className="text-[10px] text-slate-400 sealing-vertical">装 订 线</div>
          </div>
        )}

        {/* Main A4 Content */}
        <div className="flex-1 px-8 py-9 font-serif">
          {/* Header Block */}
          <div className="text-center space-y-1.5 border-b border-slate-300 pb-4">
            {header.school_name.trim() && (
              <div className="text-sm font-semibold tracking-wide text-slate-600">
                {header.school_name}
              </div>
            )}
            <h1 className="text-2xl font-bold tracking-wide text-slate-950">
              {header.title}
              {viewMode === 'answers' ? '（参考答案与解析）' : ''}
            </h1>
            {header.subtitle.trim() && (
              <div className="text-xs text-slate-500">{header.subtitle}</div>
            )}
            <div className="text-xs text-slate-700 pt-1 flex flex-wrap items-center justify-center gap-x-5 gap-y-1">
              <span>学科：{header.subject}</span>
              <span>考试时长：{header.duration_minutes} 分钟</span>
              <span>满分：{fmtScore(totalScore)} 分</span>
              <span>共 {items.length} 小题</span>
            </div>
          </div>

          {/* Score Table */}
          {header.show_score_table && viewMode === 'exam' && sections.length > 0 && (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full max-w-md mx-auto border-collapse text-xs text-center">
                <thead>
                  <tr className="bg-slate-100">
                    <th className="border border-slate-400 px-3 py-1.5 font-semibold">题号</th>
                    {sections.map((_, i) => (
                      <th key={i} className="border border-slate-400 px-3 py-1.5 font-semibold">
                        {CHINESE_NUMERALS[i] || i + 1}
                      </th>
                    ))}
                    <th className="border border-slate-400 px-3 py-1.5 font-semibold">总分</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td className="border border-slate-400 px-3 py-2 font-semibold">得分</td>
                    {sections.map((_, i) => (
                      <td key={i} className="border border-slate-400 px-3 py-2">
                        &nbsp;
                      </td>
                    ))}
                    <td className="border border-slate-400 px-3 py-2">&nbsp;</td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}

          {/* Precautions */}
          {header.precautions.trim() && viewMode === 'exam' && (
            <div className="mt-4 bg-slate-50 border border-slate-200 rounded px-3.5 py-2.5 text-[11px] leading-relaxed text-slate-600 whitespace-pre-line">
              <div className="font-bold text-slate-800 mb-0.5">注意事项：</div>
              {header.precautions}
            </div>
          )}

          {/* Sections & Questions */}
          {sections.length === 0 ? (
            <div className="py-24 text-center text-sm text-slate-400">
              当前试卷为空，请在左侧点击「一键智能组卷」或从题库添加试题。
            </div>
          ) : (
            <div className="mt-6 space-y-6">
              {sections.map((sec, secIdx) => {
                const secScore = sec.items.reduce((a, b) => a + b.score, 0);
                const uniqScores = new Set(sec.items.map((x) => x.score));
                const secHeading =
                  uniqScores.size === 1
                    ? `${CHINESE_NUMERALS[secIdx] || secIdx + 1}、${sec.label}（本大题共 ${
                        sec.items.length
                      } 小题，每小题 ${fmtScore(sec.items[0].score)} 分，共 ${fmtScore(secScore)} 分）`
                    : `${CHINESE_NUMERALS[secIdx] || secIdx + 1}、${sec.label}（本大题共 ${
                        sec.items.length
                      } 小题，共 ${fmtScore(secScore)} 分）`;

                return (
                  <div key={sec.qtype} className="space-y-3">
                    <h2 className="text-[15px] font-bold text-slate-900 border-b border-slate-200 pb-1">
                      {secHeading}
                    </h2>
                    <div className="space-y-3.5">
                      {sec.items.map((it) => {
                        qNo += 1;
                        return (
                          <div key={`${it.question_id}-${qNo}`} className="text-[13.5px] leading-relaxed">
                            {viewMode === 'exam' ? (
                              <>
                                <div>
                                  <span className="font-bold">{qNo}. </span>
                                  <span>{it.stem}</span>
                                  <span className="text-xs text-slate-500 ml-1.5">
                                    （{fmtScore(it.score)}分）
                                  </span>
                                </div>
                                {it.options.length > 0 && (
                                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1 pl-5 mt-1.5 text-[13px] text-slate-800">
                                    {it.options.map((o, oi) => (
                                      <div key={oi}>{o}</div>
                                    ))}
                                  </div>
                                )}
                                {sec.qtype === 'short_answer' && (
                                  <div className="h-20 border-b border-dotted border-slate-300 mt-3" />
                                )}
                              </>
                            ) : (
                              <div className="bg-slate-50 rounded p-3 border border-slate-200 space-y-1">
                                <div className="font-bold text-blue-700">
                                  {qNo}. 【参考答案】{it.answer || '略'}
                                  <span className="ml-2 text-xs font-normal text-slate-500">
                                    （{fmtScore(it.score)}分 · {DIFFICULTY_LABELS[it.difficulty]}）
                                  </span>
                                </div>
                                <div className="text-xs text-slate-700">
                                  <strong>【试题解析】</strong>
                                  {it.analysis || '暂无解析'}
                                </div>
                                {it.tags.length > 0 && (
                                  <div className="text-[11px] text-slate-500">
                                    【考查知识点】{it.tags.join(' / ')}
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
