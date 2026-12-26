import React, { useEffect, useState } from 'react';
import { CheckCircle2, Cpu, ShieldCheck, Wifi, WifiOff, X } from 'lucide-react';
import { api } from '../api';
import type { AiConfigState } from '../types';

interface AiSettingsDrawerProps {
  open: boolean;
  onClose: () => void;
  onSaved: (cfg: AiConfigState, msg: string) => void;
}

const DEFAULT_AI_ENDPOINT_HINT = 'https://superai.fan/v1';

export const AiSettingsDrawer: React.FC<AiSettingsDrawerProps> = ({
  open,
  onClose,
  onSaved,
}) => {
  const [enabled, setEnabled] = useState(false);
  const [baseUrl, setBaseUrl] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [model, setModel] = useState('gpt-4o-mini');
  const [maskedKey, setMaskedKey] = useState('');
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null);

  useEffect(() => {
    if (!open) return;
    setTestResult(null);
    api
      .getAiConfig()
      .then((cfg) => {
        setEnabled(cfg.enabled);
        setBaseUrl(cfg.base_url || '');
        setModel(cfg.model || 'gpt-4o-mini');
        setMaskedKey(cfg.api_key_masked || '');
        setApiKey('');
      })
      .catch(() => {});
  }, [open]);

  if (!open) return null;

  const handleSave = async () => {
    setSaving(true);
    try {
      const saved = await api.saveAiConfig({
        enabled,
        base_url: baseUrl.trim(),
        api_key: apiKey.trim(),
        model: model.trim() || 'gpt-4o-mini',
      });
      onSaved(saved, enabled ? 'AI 增强配置已保存' : '已切换为纯本地离线引擎模式');
      onClose();
    } catch (err) {
      setTestResult({
        ok: false,
        message: err instanceof Error ? err.message : '保存失败',
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testAi({
        enabled: true,
        base_url: baseUrl.trim() || DEFAULT_AI_ENDPOINT_HINT,
        api_key: apiKey.trim(),
        model: model.trim() || 'gpt-4o-mini',
      });
      setTestResult(res);
    } catch (err) {
      setTestResult({
        ok: false,
        message: err instanceof Error ? err.message : '连通性测试失败',
      });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm">
      <div
        className="w-full max-w-md h-full flex flex-col shadow-2xl border-l"
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderColor: 'var(--border-strong)',
        }}
      >
        {/* Header */}
        <div
          className="px-6 py-4 flex items-center justify-between border-b"
          style={{ borderColor: 'var(--border-subtle)' }}
        >
          <div className="flex items-center gap-2.5">
            <Cpu className="w-5 h-5" style={{ color: 'var(--accent)' }} />
            <div>
              <h3 className="font-bold text-sm">AI 智能增强引擎设置（可选）</h3>
              <p className="text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                未配置或断网时自动无缝回退本地离线引擎
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg hover:opacity-80"
            style={{ backgroundColor: 'var(--bg-surface-2)' }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 space-y-5 flex-1 overflow-y-auto">
          <div
            className="rounded-xl p-4 text-xs leading-relaxed flex gap-3"
            style={{ backgroundColor: 'var(--emerald-soft)', color: 'var(--emerald)' }}
          >
            <ShieldCheck className="w-5 h-5 shrink-0 mt-0.5" />
            <div>
              <strong>隐私与离线保障：</strong>
              基础解析、题型分类、难度评估、知识点打标、查重与 Word/PDF/Excel 导出均为
              100% 本地离线运行。填写您自己的 API Key 后可开启 AI 深度解析与答案自动补全。
            </div>
          </div>

          <label className="flex items-center justify-between theme-surface-2 rounded-xl p-4 cursor-pointer">
            <div className="flex items-center gap-2.5">
              {enabled ? (
                <Wifi className="w-4 h-4" style={{ color: 'var(--accent)' }} />
              ) : (
                <WifiOff className="w-4 h-4" style={{ color: 'var(--text-muted)' }} />
              )}
              <div>
                <div className="text-sm font-semibold">启用 AI 智能增强</div>
                <div className="text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                  支持题库批量重分类、深度考点标注、自动补全答案解析
                </div>
              </div>
            </div>
            <input
              type="checkbox"
              checked={enabled}
              onChange={(e) => setEnabled(e.target.checked)}
              className="w-4 h-4 accent-blue-600"
            />
          </label>

          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                OpenAI 兼容接口地址 (Base URL)
              </label>
              <input
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder={DEFAULT_AI_ENDPOINT_HINT}
                className="theme-input w-full rounded-xl px-3.5 py-2.5 text-sm"
              />
              <button
                type="button"
                onClick={() => setBaseUrl(DEFAULT_AI_ENDPOINT_HINT)}
                className="text-[11px] mt-1 hover:underline"
                style={{ color: 'var(--accent)' }}
              >
                填入 SuperAI 官方聚合网关 ({DEFAULT_AI_ENDPOINT_HINT})
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                API Key {maskedKey && <span className="ml-1 opacity-75">(当前已保存: {maskedKey})</span>}
              </label>
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={maskedKey ? '留空保持原有密钥不变，或粘贴新密钥' : '粘贴您的 API Key'}
                className="theme-input w-full rounded-xl px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                模型名称 (Model)
              </label>
              <input
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="gpt-4o-mini / deepseek-chat / qwen-plus"
                className="theme-input w-full rounded-xl px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          {testResult && (
            <div
              className="rounded-xl p-3.5 text-xs flex items-start gap-2"
              style={{
                backgroundColor: testResult.ok ? 'var(--emerald-soft)' : 'var(--danger-soft)',
                color: testResult.ok ? 'var(--emerald)' : 'var(--danger)',
              }}
            >
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{testResult.message}</span>
            </div>
          )}
        </div>

        {/* Footer */}
        <div
          className="px-6 py-4 border-t flex items-center justify-between gap-3"
          style={{ borderColor: 'var(--border-subtle)' }}
        >
          <button
            type="button"
            disabled={testing}
            onClick={handleTest}
            className="px-4 py-2 rounded-xl text-xs font-semibold theme-surface-2 hover:opacity-85 disabled:opacity-50"
          >
            {testing ? '测试连接中...' : '测试接口连通性'}
          </button>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-semibold theme-surface-2"
            >
              取消
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={handleSave}
              className="px-5 py-2 rounded-xl text-xs font-semibold text-white"
              style={{ backgroundColor: 'var(--accent)' }}
            >
              {saving ? '保存中...' : '保存配置'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
