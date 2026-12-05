import { Pill } from '../../../design/ui';
import type { AuditRow } from '../shared';
import { cellLine, formatTime } from '../shared';

const LOG_GRID = 'grid grid-cols-[150px_58px_minmax(0,1fr)_140px_86px_74px_44px] items-center gap-3';

const logPageSize = 12;

interface Props {
  logs: AuditRow[] | null;
  loading: boolean;
  error: string;
  statusFilter: string;
  apiFilter: string;
  page: number;
  onStatusFilter: (value: string) => void;
  onApiFilter: (value: string) => void;
  onRefresh: () => void;
  onOpenLog: (row: AuditRow) => void;
  onPage: (page: number) => void;
}

export default function ApiManageLogsTable({
  logs,
  loading,
  error,
  statusFilter,
  apiFilter,
  page,
  onStatusFilter,
  onApiFilter,
  onRefresh,
  onOpenLog,
  onPage,
}: Props) {
  const filteredLogs = (logs ?? []).filter((row) => {
    const ok = row.status_code >= 200 && row.status_code < 400;
    if (statusFilter === 'ok' && !ok) return false;
    if (statusFilter === 'fail' && ok) return false;
    if (apiFilter && row.path !== apiFilter) return false;
    return true;
  });
  const logPaths = Array.from(new Set((logs ?? []).map((row) => row.path))).sort();
  const pageCount = Math.max(1, Math.ceil(filteredLogs.length / logPageSize));
  const safePage = Math.min(page, pageCount);
  const pageLogs = filteredLogs.slice((safePage - 1) * logPageSize, safePage * logPageSize);

  return (
    <section className="dg-card mt-6">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4" style={cellLine}>
        <div>
          <div className="dg-label">调用日志 · AUDIT</div>
          <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>调用日志</h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => { onStatusFilter(e.target.value); }}
            aria-label="按状态筛选日志"
            className="h-8 bg-transparent px-2 text-[12px] outline-none"
            style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
          >
            <option value="" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>全部状态</option>
            <option value="ok" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>2xx 成功</option>
            <option value="fail" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>4xx / 5xx 失败</option>
          </select>
          <select
            value={apiFilter}
            onChange={(e) => { onApiFilter(e.target.value); }}
            aria-label="按接口路径筛选日志"
            className="h-8 max-w-[190px] bg-transparent px-2 text-[12px] outline-none"
            style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
          >
            <option value="" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>全部路径</option>
            {logPaths.map((path) => (
              <option key={path} value={path} style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>{path}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={onRefresh}
            className="h-8 px-3 text-[12px]"
            style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
          >
            刷新日志
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <div className="min-w-[860px]">
          <div className={LOG_GRID + ' border-b px-6 py-2.5'} style={cellLine}>
            <span className="dg-label">调用时间</span>
            <span className="dg-label">方法</span>
            <span className="dg-label">路径</span>
            <span className="dg-label">密钥</span>
            <span className="dg-label">状态</span>
            <span className="dg-label text-right">耗时</span>
            <span className="dg-label text-right">详情</span>
          </div>

          {loading ? (
            <p className="px-6 py-10 text-center text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              正在读取 GET /v1/logs?limit=100…
            </p>
          ) : error ? (
            <div className="px-6 py-8">
              <p className="border-l-2 pl-3 text-[12.5px]" style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}>
                {error}　·　该接口要求 admin 角色，请确认登录态
              </p>
            </div>
          ) : filteredLogs.length === 0 ? (
            <div className="px-6 py-10 text-center">
              <p className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>暂无调用日志</p>
              <p className="mt-1 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                {logs && logs.length > 0 ? '当前筛选条件没有命中记录。' : 'GET /v1/logs 返回 0 条；产生调用后会按时间倒序出现在这里。'}
              </p>
            </div>
          ) : (
            pageLogs.map((row) => {
              const ok = row.status_code >= 200 && row.status_code < 400;
              return (
                <div
                  key={String(row.id ?? row.request_id ?? row.created_at + row.path)}
                  className={LOG_GRID + ' border-b px-6 py-3 text-[12.5px] last:border-b-0'}
                  style={cellLine}
                >
                  <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>{formatTime(row.created_at)}</span>
                  <span className="dg-num" style={{ color: 'var(--dg-desk-text)' }}>{row.method}</span>
                  <span className="dg-num min-w-0 truncate" title={row.path} style={{ color: 'var(--dg-desk-text)' }}>{row.path}</span>
                  <span className="dg-num min-w-0 truncate" title={row.api_key_id ?? undefined} style={{ color: 'var(--dg-desk-text-2)' }}>
                    {row.api_key_id ?? '—'}
                  </span>
                  <span>{ok ? <Pill tone="clear">成功</Pill> : <Pill tone="forged">失败</Pill>}</span>
                  <span className="dg-num text-right" style={{ color: 'var(--dg-desk-text-2)' }}>
                    {typeof row.ms === 'number' ? String(row.ms) : '—'}
                  </span>
                  <span className="text-right">
                    <button
                      type="button"
                      onClick={() => onOpenLog(row)}
                      className="text-[12px] underline decoration-1 underline-offset-2"
                      style={{ color: 'var(--dg-desk-text)' }}
                      title="查看日志详情"
                    >
                      →
                    </button>
                  </span>
                </div>
              );
            })
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t px-6 py-3.5" style={cellLine}>
        <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
          {loading
            ? 'GET /v1/logs?limit=100'
            : '共 ' + String(filteredLogs.length) + ' 条' + (logs && logs.length !== filteredLogs.length ? '（原始 ' + String(logs.length) + ' 条）' : '')}
        </span>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => onPage(safePage - 1)}
            disabled={safePage <= 1}
            className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
            style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
          >
            上一页
          </button>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            {String(safePage) + ' / ' + String(pageCount)}
          </span>
          <button
            type="button"
            onClick={() => onPage(safePage + 1)}
            disabled={safePage >= pageCount}
            className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
            style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
          >
            下一页
          </button>
        </div>
      </div>
    </section>
  );
}