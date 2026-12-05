import { useState } from 'react';
import type { Box, EvidenceImage } from '../../services/api';

const EVIDENCE_ZH: Record<string, string> = {
  original: '原始材料',
  deep_overlay: '区域叠加',
  deep_heatmap: '风险热力图',
  deep_mask: '深度掩膜',
  trad_mask: '传统簇掩膜',
  trad_lines: '匹配线图',
};
const EVIDENCE_ORDER = ['original', 'deep_overlay', 'deep_heatmap', 'trad_lines', 'deep_mask', 'trad_mask'];

interface Props {
  images: Record<string, EvidenceImage>;
  boxes: Box[];
}

export default function ReportEvidence({ images, boxes }: Props) {
  const [activeEvidence, setActiveEvidence] = useState<string>('original');
  const activeImg = images[activeEvidence] || images.original;
  const available = EVIDENCE_ORDER.filter((k) => images[k]);

  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
      <div className="dg-wrap grid gap-8 py-10 md:grid-cols-[minmax(0,1fr)_260px] md:items-start">
        <div className="dg-card dg-crop" style={{ overflow: 'hidden' }}>
          <div className="relative" style={{ background: 'var(--dg-c-0e151b)' }}>
            {activeImg ? (
              <div className="relative mx-auto" style={{ maxWidth: activeImg.w ? Math.min(activeImg.w, 900) : 900 }}>
                <img src={activeImg.url} alt={EVIDENCE_ZH[activeEvidence] || activeEvidence} style={{ display: 'block', width: '100%', height: 'auto' }} />
                {activeEvidence === 'original' || activeEvidence === 'deep_overlay' ? (
                  boxes.map((b, i) => (
                    <span
                      key={i}
                      style={{
                        position: 'absolute',
                        left: b.x * 100 + '%', top: b.y * 100 + '%',
                        width: b.w * 100 + '%', height: b.h * 100 + '%',
                        border: '2px solid var(--dg-c-ad3529)', boxShadow: '0 0 0 1px rgba(255,255,255,0.35) inset',
                      }}
                    >
                      <span className="dg-num" style={{ position: 'absolute', left: -2, top: -20, fontSize: 11, background: 'var(--dg-c-ad3529)', color: 'var(--dg-c-fff)', padding: '1px 5px' }}>
                        {b.score.toFixed(2)}
                      </span>
                    </span>
                  ))
                ) : null}
              </div>
            ) : (
              <div className="flex h-[320px] items-center justify-center"><span className="dg-small" style={{ color: 'var(--dg-desk-text-2)' }}>本报告没有返回证据图</span></div>
            )}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t px-4 py-2.5" style={{ borderColor: 'var(--dg-line)' }}>
            <span className="text-[12.5px]">{EVIDENCE_ZH[activeEvidence] || activeEvidence}</span>
            <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
              {activeImg ? activeImg.w + '×' + activeImg.h + (activeImg.sha256 ? ' · ' + activeImg.sha256.slice(0, 12) : '') : '—'}
            </span>
          </div>
        </div>

        <div>
          <div className="dg-label mb-3">证据件套（{available.length}）</div>
          <div className="grid grid-cols-2 gap-2">
            {available.map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setActiveEvidence(k)}
                className="border px-2.5 py-2 text-left text-[12px] transition-colors"
                style={{
                  borderColor: activeEvidence === k ? 'var(--dg-ink)' : 'var(--dg-line)',
                  background: activeEvidence === k ? 'var(--dg-surface-2)' : 'var(--dg-c-fff)',
                }}
              >
                {EVIDENCE_ZH[k] || k}
              </button>
            ))}
          </div>
          <div className="dg-small mt-4 leading-relaxed">
            证据图由后端逐类落盘、独立序列化；本页只做展示，不做二次加工。
          </div>
        </div>
      </div>
    </section>
  );
}