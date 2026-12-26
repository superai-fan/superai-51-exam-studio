import React from 'react';

interface BrandLogoProps {
  compact?: boolean;
}

export const BrandLogo: React.FC<BrandLogoProps> = ({ compact = false }) => {
  return (
    <div className="flex items-center gap-3 select-none">
      <div className="relative flex items-center justify-center w-9 h-9 rounded-xl shadow-md ring-1 ring-white/10 shrink-0 overflow-hidden bg-[#0F172A]">
        <svg
          width="36"
          height="36"
          viewBox="0 0 64 64"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          aria-label="SuperAI Logo"
        >
          <rect width="64" height="64" rx="14" fill="#0F172A" />
          <path
            d="M32 6L52 17.5V25.5L32 14L19 21.5L47 37.5V46.5L32 55.5L12 44V36L32 47.5L45 40L17 24V15L32 6Z"
            fill="#E2E8F0"
          />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="flex items-center gap-1.5">
            <span className="font-bold tracking-tight text-base" style={{ color: 'var(--text-primary)' }}>
              SuperAI 智卷通
            </span>
            <span
              className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full"
              style={{
                backgroundColor: 'var(--accent-soft)',
                color: 'var(--accent)',
              }}
            >
              ExamStudio
            </span>
          </div>
          <p className="text-[11px] mt-0.5" style={{ color: 'var(--text-secondary)' }}>
            AI 题库智能分类与出版级组卷工作台
          </p>
        </div>
      )}
    </div>
  );
};
