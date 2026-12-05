import type { StatsPayload } from '../../../entities/stats/types.gen';
import { cellLine } from '../shared';

interface Props {
  stats: StatsPayload | null;
}

export default function ApiManageUsageCharts({ stats }: Props) {
  const successRate = stats && typeof stats.success_rate === 'number' ? stats.success_rate * 100 : null;
  const series = stats?.series ?? [];
  const maxTotal = series.reduce((max, point) => Math.max(max, point.total), 0);
  const splitTotal = (stats?.success ?? 0) + (stats?.failed ?? 0);
  const successPct = splitTotal > 0 && stats ? (stats.success / splitTotal) * 100 : 0;
  const failedPct = splitTotal > 0 && stats ? (stats.failed / splitTotal) * 100 : 0;

  return (
    <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]">
      <section className="dg-card">
        <div className="flex flex-wrap items-baseline justify-between gap-2 border-b px-6 py-4" style={cellLine}>
          <div>
            <div className="dg-label">调用趋势 · SERIES</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>每日调用量</h2>
          </div>
          <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>按天 · 仅含有调用的日期</span>
        </div>
        <div className="px-6 py-5">
          {series.length === 0 ? (
            <div className="border-l-2 pl-3" style={{ borderColor: 'var(--dg-desk-line)' }}>
              <p className="text-[12.5px]" style={{ color: 'var(--dg-desk-text)' }}>暂无调用</p>
              <p className="mt-1 text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                GET /v1/stats 的 series 为空：近 30 天没有已落库的检测任务。
              </p>
            </div>
          ) : (
            <>
              <div className="flex h-[150px] items-end gap-[4px]">
                {series.map((point) => (
                  <div
                    key={point.date}
                    className="shrink-0"
                    title={point.date + ' · 调用 ' + String(point.total) + '（成功 ' + String(point.success) + ' / 失败 ' + String(point.failed) + '）'}
                    style={{
                      width: 10,
                      height: maxTotal > 0 ? Math.max(2, (point.total / maxTotal) * 150) : 2,
                      background: point.total > 0 ? 'var(--dg-desk-accent)' : 'var(--dg-desk-line)',
                    }}
                  />
                ))}
              </div>
              <div className="mt-2 flex items-baseline justify-between border-t pt-2" style={cellLine}>
                <span className="dg-num text-[10px]" style={{ color: 'var(--dg-desk-text-2)' }}>{series[0].date}</span>
                <span className="dg-num text-[10px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  {String(series.length) + ' 天 · 峰值 ' + String(maxTotal)}
                </span>
                <span className="dg-num text-[10px]" style={{ color: 'var(--dg-desk-text-2)' }}>{series[series.length - 1].date}</span>
              </div>
            </>
          )}
        </div>
      </section>

      <section className="dg-card p-6">
        <div className="flex items-baseline justify-between">
          <div className="dg-label">状态分布 · STATUS</div>
          <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>success / failed</span>
        </div>

        <div className="mt-5 flex items-baseline gap-2">
          <span className="dg-num text-[30px] font-semibold leading-none tracking-[-0.02em]">
            {successRate === null ? '—' : successRate.toFixed(1) + '%'}
          </span>
          <span className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>成功率</span>
        </div>

        <div className="mt-4 flex h-[7px]" style={{ background: 'var(--dg-desk-line)' }}>
          {splitTotal > 0 ? (
            <>
              <div style={{ width: successPct + '%', background: 'var(--dg-desk-accent)' }} />
              <div style={{ width: failedPct + '%', background: 'var(--dg-desk-text-2)' }} />
            </>
          ) : null}
        </div>
        <div className="mt-2 flex items-baseline justify-between text-[11px]">
          <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>成功 {stats ? stats.success : '—'}</span>
          <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>失败 {stats ? stats.failed : '—'}</span>
        </div>

        <dl className="mt-5">
          {[
            ['完成样本', splitTotal > 0 ? String(splitTotal) : '—', 'status=done|failed'],
            ['调用总量', stats ? String(stats.total) : '—', '含未完成'],
            ['平均耗时', stats && typeof stats.avg_latency_ms === 'number' ? Math.round(stats.avg_latency_ms) + ' ms' : '—', 'started_at → finished_at'],
          ].map(([label, value, note]) => (
            <div key={label} className="flex items-baseline justify-between gap-3 border-t py-2.5 first:border-t-0" style={cellLine}>
              <dt className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
              <dd className="dg-num text-[12px] text-right" style={{ color: 'var(--dg-desk-text)' }} title={note}>{value}</dd>
            </div>
          ))}
        </dl>

        <p className="mt-3 text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
          成功率分母只含已完成样本；无完成样本显示「—」，不以 0% 代替。
        </p>
      </section>
    </div>
  );
}

