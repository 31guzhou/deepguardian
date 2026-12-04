import { Pill } from '../../design/ui';
import type { Metrics, RationaleItem, ReportPayload } from '../../services/api';
import type { VerdictPresentation } from '../../entities/report/model';

const CONTENT_ZH: Record<string, string> = { image: '图片文件', deepfake: '深度伪造图片', video: '视频文件', audio: '音频文件', text: '文本文件' };

const num = (v: unknown, digits = 3): string => (typeof v === 'number' ? v.toFixed(digits) : '—');

interface Props {
  payload: ReportPayload;
  report: ReportPayload['report'] | undefined;
  metrics: Metrics | undefined;
  presentation: VerdictPresentation | null;
  verdictTone: 'forged' | 'suspect' | 'clear' | 'muted';
  rationale: RationaleItem[];
  isTampered: boolean | undefined;
}

export default function ReportBanner({ payload, report, metrics, presentation, verdictTone, rationale, isTampered }: Props) {
  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
      <div className="dg-wrap grid gap-8 py-10 md:grid-cols-[minmax(0,1fr)_320px] md:items-start">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <Pill tone={verdictTone}>{payload?.verdict === 'fake' ? '篡改' : payload?.verdict === 'real' ? '通过' : payload?.verdict === 'suspicious' ? '待复核' : '未知'}</Pill>
            <span className="dg-label">{CONTENT_ZH[String(report?.content_type || '')] || '未知内容'} · {report?.filename || '—'}</span>
          </div>
          <h1 className="mt-4 text-[34px] font-semibold leading-tight tracking-[-0.03em]" style={{ color: verdictTone === 'forged' ? 'var(--dg-forged)' : verdictTone === 'suspect' ? 'var(--dg-suspect)' : verdictTone === 'clear' ? 'var(--dg-clear)' : 'var(--dg-ink)' }}>
            {presentation?.label || '—'}
          </h1>
          {presentation?.caveat ? (
            <p className="dg-small mt-2" style={{ color: 'var(--dg-ink-3)' }}>{presentation.caveat}</p>
          ) : null}
          <p className="dg-body mt-3 max-w-[640px]">
            {rationale.length > 0 ? rationale.map((r) => r.text).join('；') : isTampered ? '判定为篡改内容，仲裁指标见下。' : '未发现篡改特征，仲裁指标见下。'}
          </p>
          <div className="mt-6 flex flex-wrap gap-6">
            {[
              ['置信度', (typeof payload.confidence === 'number' ? payload.confidence : 0).toFixed(2)],
              ['篡改区域占比', num(payload.tampered_ratio ?? (report as unknown as { tampered_ratio?: number })?.tampered_ratio, 3)],
              ['通道分支', metrics?.branch || '—'],
              ['阶段', metrics?.stage || '—'],
            ].map(([k, v]) => (
              <div key={k}>
                <div className="dg-label">{k}</div>
                <div className="dg-num mt-1 text-[18px]">{v}</div>
              </div>
            ))}
          </div>
        </div>
        <div className="dg-card p-5">
          <div className="dg-label mb-3">存证</div>
          <div className="space-y-2.5 text-[12px]">
            <div className="flex justify-between gap-3"><span style={{ color: 'var(--dg-ink-3)' }}>报告编号</span><span className="dg-num break-all text-right">{payload.report_id}</span></div>
            <div className="flex justify-between gap-3"><span style={{ color: 'var(--dg-ink-3)' }}>任务号</span><span className="dg-num break-all text-right">{payload.task_id}</span></div>
            <div className="flex justify-between gap-3"><span style={{ color: 'var(--dg-ink-3)' }}>生成时间</span><span className="dg-num">{payload.created_at || report?.created_at || '—'}</span></div>
            <div className="border-t pt-2.5" style={{ borderColor: 'var(--dg-line)' }}>
              <div className="dg-label mb-1">report sha256</div>
              <div className="dg-num break-all" style={{ color: 'var(--dg-ink-2)' }}>{payload.report_sha256 || '—'}</div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}