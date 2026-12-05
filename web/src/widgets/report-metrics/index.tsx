import type { CrafPayload, Metrics, Timings } from '../../services/api';

const num = (v: unknown, digits = 3): string => (typeof v === 'number' ? v.toFixed(digits) : '—');

interface Props {
  metrics: Metrics | undefined;
  timings: Timings | undefined;
  craf: CrafPayload | undefined;
}

export default function ReportMetrics({ metrics, timings, craf }: Props) {
  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
      <div className="dg-wrap py-10">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="dg-h2">仲裁指标</h2>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
            calibrated = {String(metrics?.calibrated ?? false)} · backend = {String(metrics?.backend || '—')} · device = {String(metrics?.device || '—')}
          </span>
        </div>
        <div className="mt-6 grid gap-8 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div className="dg-card overflow-hidden">
            <table className="dg-table">
              <tbody>
                {[
                  ['支撑度 s1', num(metrics?.s1)],
                  ['残差 s2', num(metrics?.s2)],
                  ['权重 w', num(metrics?.w)],
                  ['分歧度', num(metrics?.divergence)],
                  ['裁决阶段', String(metrics?.stage || '—')],
                  ['分支', String(metrics?.branch || '—')],
                  ['匹配对数', String(metrics?.pair_count ?? '—')],
                  ['簇数', String(metrics?.cluster_count ?? '—')],
                  ['簇面积占比', num(metrics?.cluster_area_ratio)],
                  ['深度像素覆盖', num(metrics?.pixel_cov_deep)],
                ].map(([k, v]) => (
                  <tr key={k}>
                    <td style={{ color: 'var(--dg-ink-3)', width: '42%' }}>{k}</td>
                    <td className="num">{v}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <div className="dg-label mb-3">耗时分解（ms）</div>
            <div className="space-y-3">
              {[['预处理 pre', timings?.pre_ms], ['深度通道 deep', timings?.deep_ms], ['传统通道 trad', timings?.trad_ms], ['仲裁 arb', timings?.arb_ms], ['证据生成 evi', timings?.evi_ms], ['合计 total', timings?.total_ms]].map(([k, v]) => {
                const total = typeof timings?.total_ms === 'number' && timings.total_ms > 0 ? timings.total_ms : 1;
                const val = typeof v === 'number' ? v : 0;
                return (
                  <div key={String(k)}>
                    <div className="mb-1 flex justify-between text-[12px]">
                      <span style={{ color: 'var(--dg-ink-2)' }}>{k}</span>
                      <span className="dg-num" style={{ color: 'var(--dg-ink-3)' }}>{val.toFixed(1)}</span>
                    </div>
                    <div className="dg-bar"><i style={{ width: Math.min(100, (val / total) * 100) + '%' }} /></div>
                  </div>
                );
              })}
            </div>
            {craf ? (
              <>
                <div className="dg-label mb-3 mt-8">CRAF 证据源（{String(craf.plan?.kernels?.join(', ') || '—')}）</div>
                <div className="space-y-2.5">
                  {(craf.sources || []).map((kind) => {
                    const score = craf.source_scores?.[kind];
                    return (
                      <div key={kind} className="flex items-center justify-between text-[12.5px]">
                        <span style={{ color: 'var(--dg-ink-2)' }}>{kind}</span>
                        <span className="dg-num" style={{ color: 'var(--dg-ink-3)' }}>
                          {typeof score === 'number' ? score.toFixed(3) : '—'}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </>
            ) : null}
          </div>
        </div>
      </div>
    </section>
  );
}