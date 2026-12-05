import type { ApiDetail } from './types';
import { cellLine } from './styles';

interface Props {
  examples: NonNullable<ApiDetail['codeExamples']>;
  currentExample: { language: string; code: string };
  safeExampleIndex: number;
  copiedKey: string;
  exampleKey: string;
  onCopy: (text: string, key: string) => void;
  onSelectExample: (index: number) => void;
}

/* 右栏：示例代码 + 鉴权与限制；xl 以下随正文下沉，避免窄屏三栏 */
export default function RightRail({
  examples,
  currentExample,
  safeExampleIndex,
  copiedKey,
  exampleKey,
  onCopy,
  onSelectExample,
}: Props) {
  return (
    <div className="space-y-6">
      <div className="border" style={cellLine}>
        <div className="flex items-center justify-between border-b px-4 py-3" style={cellLine}>
          <span className="dg-label">示例代码 · {currentExample.language}</span>
          <button
            type="button"
            onClick={() => onCopy(currentExample.code, exampleKey)}
            className="h-6 px-2 text-[11px]"
            style={{ border: '1px solid var(--dg-line-2)', borderRadius: 'var(--dg-r)', color: 'var(--dg-ink-2)' }}
          >
            {copiedKey === exampleKey ? '已复制' : '复制'}
          </button>
        </div>
        {examples.length > 1 ? (
          <div className="flex flex-wrap gap-1.5 border-b px-4 py-2.5" style={cellLine}>
            {examples.map((ex, index) => (
              <button
                key={ex.language}
                type="button"
                onClick={() => onSelectExample(index)}
                className="h-6 px-2.5 text-[11px]"
                style={{
                  border: '1px solid ' + (index === safeExampleIndex ? 'var(--dg-ink)' : 'var(--dg-line)'),
                  borderRadius: 'var(--dg-r)',
                  background: index === safeExampleIndex ? 'var(--dg-ink)' : 'transparent',
                  color: index === safeExampleIndex ? 'var(--dg-c-fff)' : 'var(--dg-ink-2)',
                }}
              >
                {ex.language}
              </button>
            ))}
          </div>
        ) : null}
        <pre
          className="dg-num max-h-[380px] overflow-auto px-4 py-3 text-[11.5px] leading-[1.7]"
          style={{ color: 'var(--dg-ink-2)' }}
        >
          <code>{currentExample.code}</code>
        </pre>
        <div className="border-t px-4 py-2.5" style={cellLine}>
          <p className="dg-num text-[10px]" style={{ color: 'var(--dg-ink-3)' }}>
            API_BASE = VITE_API_BASE_URL；构建为 same-origin 时走 /v1 相对路径
          </p>
        </div>
      </div>

      <div className="border p-4" style={cellLine}>
        <div className="dg-label">鉴权与限制</div>
        <dl className="mt-3">
          {[
            ['鉴权头', 'X-Api-Key: dgk_<32 hex>；或 Authorization: Bearer <JWT>（8h）'],
            ['限流', '每密钥默认 60 次/分（可配）；超限 429 rate_limited'],
            ['配额', '密钥字段 quota_month；用尽 429 quota_exceeded + Retry-After'],
            ['上限', '图片 10MB · 音频 50MB · 视频 200MB · 批量 50 个'],
            ['未实现', '自定义算法 501 · 报告 PDF 501'],
          ].map(([k, v]) => (
            <div key={k} className="flex gap-3 border-t py-2 first:border-t-0" style={cellLine}>
              <dt className="w-[52px] shrink-0 text-[11.5px]" style={{ color: 'var(--dg-ink-3)' }}>{k}</dt>
              <dd className="text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>{v}</dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  );
}