import type { ApiKeyRow } from '../../../entities/key/types.gen';
import type { StatsPayload } from '../../../entities/stats/types.gen';
import { cellLine } from '../shared';

interface Props {
  stats: StatsPayload | null;
  keys: ApiKeyRow[] | null;
  statsError: string;
}

export default function ApiManageStatsCard({ stats, keys, statsError }: Props) {
  const successRate = stats && typeof stats.success_rate === 'number' ? stats.success_rate * 100 : null;
  const activeKeyCount = keys === null ? null : keys.filter((key) => key.status === 'active').length;

  const metricCells: Array<[string, string, string]> = [
    [stats ? String(stats.total) : '—', '30 日调用', 'stats.total'],
    [stats && stats.series.length > 0 ? String(stats.series[stats.series.length - 1].total) : '—', '最近一日调用', 'series 末点（仅有调用的日期）'],
    [successRate === null ? '—' : successRate.toFixed(1) + '%', '成功率', 'success_rate = success / (success + failed)'],
    [stats ? String(stats.failed) : '—', '失败次数', 'stats.failed'],
    [stats && typeof stats.avg_latency_ms === 'number' ? Math.round(stats.avg_latency_ms) + ' ms' : '—', '平均耗时', 'stats.avg_latency_ms'],
    [activeKeyCount === null ? '—' : String(activeKeyCount) + ' / ' + String(keys ? keys.length : 0), '可用密钥', 'GET /v1/keys · status=active'],
  ];

  return (
    <section className="dg-card">
      <div className="flex flex-wrap items-baseline justify-between gap-3 border-b px-6 py-4" style={cellLine}>
        <div>
          <div className="dg-label">调用统计 · USAGE</div>
          <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>近 30 天调用</h2>
        </div>
        <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
          GET /v1/stats?range=30d · total / success / failed 只含已完成样本
        </span>
      </div>
      <div className="grid grid-cols-2 gap-px md:grid-cols-3 xl:grid-cols-6" style={{ background: 'var(--dg-desk-line)' }}>
        {metricCells.map(([value, label, note]) => (
          <div key={label} className="p-4" style={{ background: 'var(--dg-desk-2)' }}>
            <div className="dg-num text-[22px] font-semibold leading-none tracking-[-0.02em]">{value}</div>
            <div className="mt-2 text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{label}</div>
            <div className="dg-num mt-1 text-[10px]" style={{ color: 'var(--dg-desk-text-2)' }}>{note}</div>
          </div>
        ))}
      </div>
      {statsError ? (
        <p className="border-t px-6 py-3 text-[11.5px]" style={{ ...cellLine, color: 'var(--dg-desk-text-2)' }}>
          {statsError}
        </p>
      ) : null}
    </section>
  );
}

