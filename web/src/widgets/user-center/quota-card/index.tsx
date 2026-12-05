import { Link } from 'react-router-dom';
import type { ApiKeyRow } from '../../../entities/key/types.gen';
import type { StatsPayload } from '../../../entities/stats/types.gen';

interface QuotaCardProps {
  stats: StatsPayload | null;
  keys: ApiKeyRow[] | null;
  statsError: string;
  keysError: string;
}

export default function QuotaCard({ stats, keys, statsError, keysError }: QuotaCardProps) {
  const successRate = stats && stats.total > 0 ? (stats.success / stats.total) * 100 : null;
  const quotaTotal = keys && keys.length > 0
    ? keys.reduce((sum, key) => sum + (key.quota_month || 0), 0)
    : null;

  const cells: Array<[string, string, string]> = [
    ['30 日调用', stats ? String(stats.total) : '—', 'GET /v1/stats?range=30d'],
    ['成功', stats ? String(stats.success) : '—', 'success'],
    ['失败', stats ? String(stats.failed) : '—', 'failed'],
    ['成功率', successRate === null ? '—' : successRate.toFixed(1) + '%', 'success / total'],
    ['平均耗时', stats && typeof stats.avg_latency_ms === 'number' ? Math.round(stats.avg_latency_ms) + ' ms' : '—', 'avg_latency_ms'],
    ['月配额合计', quotaTotal === null ? '—' : quotaTotal.toLocaleString(), 'Σ quota_month'],
  ];

  return (
    <section className="dg-card p-6">
      <div className="flex items-baseline justify-between">
        <div className="dg-label">配额与用量 · QUOTA</div>
        <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>近 30 天</span>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-px" style={{ background: 'var(--dg-desk-line)' }}>
        {cells.map(([label, value, note]) => (
          <div key={label} className="p-4" style={{ background: 'var(--dg-desk-2)' }}>
            <div className="dg-num text-[22px] font-semibold leading-none tracking-[-0.02em]">{value}</div>
            <div className="mt-2 text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{label}</div>
            <div className="dg-num mt-1 text-[10px]" style={{ color: 'var(--dg-desk-text-2)' }}>{note}</div>
          </div>
        ))}
      </div>

      <p className="mt-3 text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
        口径：调用量取 GET /v1/stats?range=30d 的 total / success / failed；配额为{' '}
        <Link to="/api-manage" className="underline decoration-1 underline-offset-2">API 管理</Link>{' '}
        中密钥 quota_month 的合计，非密钥级扣减。
      </p>

      {statsError ? (
        <p className="mt-3 border-l-2 pl-3 text-[11.5px]" style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}>
          统计读取失败：{statsError}
        </p>
      ) : null}
      {keysError ? (
        <p className="mt-2 border-l-2 pl-3 text-[11.5px]" style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}>
          密钥读取失败：{keysError}
        </p>
      ) : null}
    </section>
  );
}
