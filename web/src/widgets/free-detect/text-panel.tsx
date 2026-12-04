import type { ChangeEvent } from 'react';

interface TextPanelProps {
  value: string;
  isDetecting: boolean;
  onChange: (e: ChangeEvent<HTMLTextAreaElement>) => void;
  onStart: () => void;
}

/** 文本检测卡片（字符 n-gram 重复段落基线）。 */
export default function TextPanel({ value, isDetecting, onChange, onStart }: TextPanelProps) {
  return (
    <div className="dg-card  p-8">
      <h3 className="text-xl font-bold text-[#14181d] mb-6">文本检测</h3>
      <p className="text-[#6d757e] mb-6">
        检测复制粘贴型重复段落（字符 n-gram；基线，阈值未校准）；不检测 AI 改写、语义或事实错误。
      </p>

      {/* 文本输入区域 */}
      <div className="mb-6">
        <label htmlFor="text-input" className="block text-sm font-medium text-[#14181d] mb-3">请输入或粘贴要检测的文本内容</label>
        <textarea
          id="text-input"
          rows={8}
          value={value}
          onChange={onChange}
          className="w-full px-4 py-3 border border-[#ddd8d0] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#14181d] focus:border-transparent resize-none"
          placeholder="在此输入文本内容..."
        />
        <div className="flex justify-between items-center mt-2">
          <p className="text-sm text-[#6d757e]">支持中英文检测，建议文本长度不超过10000字符</p>
          <span className="text-sm text-[#6d757e]">{value.length}/10000</span>
        </div>
      </div>

      {/* 检测按钮 */}
      <div className="text-center">
        <button
          onClick={onStart}
          disabled={!value || isDetecting}
          className="dg-btn dg-btn--ghost"
        >
          开始检测
        </button>
      </div>
    </div>
  );
}