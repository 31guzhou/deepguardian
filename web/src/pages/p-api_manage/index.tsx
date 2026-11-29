import { useEffect, useMemo, useState } from 'react';
import type { MouseEvent as ReactMouseEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { DeskShell } from '../../components/AppShell';
import { Btn, Pill } from '../../design/ui';
import { ApiError, createKey, getStats, listKeys, request } from '../../services/api';
import type { ApiKeyCreated, ApiKeyRow, StatsPayload } from '../../services/api';

/** GET /v1/logs 审计行（repo.audit_log 字段） */
interface AuditRow {
  id?: number;
  tenant_id?: string | null;
  api_key_id?: string | null;
  method: string;
  path: string;
  status_code: number;
  ip?: string | null;
  ms?: number;
  request_id?: string;
  created_at: string;
}

const ROLE_LABEL: Record<string, string> = {
  viewer: '只读',
  editor: '检测',
  admin: '管理员',
};

const formatTime = (value?: string | null): string => (value ? value.replace('T', ' ').slice(0, 16) : '—');

const describeError = (error: unknown): string =>
  error instanceof ApiError
    ? error.message + '（' + error.code + '）'
    : '网络错误：请确认 VITE_API_BASE_URL 与网关状态';

const cellLine = { borderColor: 'var(--dg-desk-line)' } as const;
const KEY_GRID = 'grid grid-cols-[minmax(190px,1.4fr)_104px_118px_88px_168px_150px] items-center gap-4';
const LOG_GRID = 'grid grid-cols-[150px_58px_minmax(0,1fr)_140px_86px_74px_44px] items-center gap-3';

const logPageSize = 12;

export default function ApiManagePage() {
  const navigate = useNavigate();

  // 密钥 / 统计 / 日志：全部来自现有接口
  const [keys, setKeys] = useState<ApiKeyRow[] | null>(null);
  const [keysLoading, setKeysLoading] = useState(true);
  const [keysError, setKeysError] = useState('');
  const [keyBusy, setKeyBusy] = useState('');

  const [stats, setStats] = useState<StatsPayload | null>(null);
  const [statsError, setStatsError] = useState('');

  const [logs, setLogs] = useState<AuditRow[] | null>(null);
  const [logsLoading, setLogsLoading] = useState(true);
  const [logsError, setLogsError] = useState('');
  const [logStatusFilter, setLogStatusFilter] = useState('');
  const [logApiFilter, setLogApiFilter] = useState('');
  const [logPage, setLogPage] = useState(1);

  // 生成密钥 / 详情抽屉
  const [showGenerateKeyModal, setShowGenerateKeyModal] = useState(false);
  const [keyRole, setKeyRole] = useState('editor');
  const [keyQuota, setKeyQuota] = useState('10000');
  const [creating, setCreating] = useState(false);
  const [createdKey, setCreatedKey] = useState<ApiKeyCreated | null>(null);
  const [copiedSecret, setCopiedSecret] = useState(false);
  const [activeKey, setActiveKey] = useState<ApiKeyRow | null>(null);
  const [activeLog, setActiveLog] = useState<AuditRow | null>(null);

  useEffect(() => {
    const originalTitle = document.title;
    document.title = 'API 管理 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const loadStats = async () => {
    try {
      const data = await getStats(30);
      setStats(data);
      setStatsError('');
    } catch (error) {
      setStats(null);
      setStatsError('统计加载失败：' + describeError(error));
    }
  };

  const loadKeys = async () => {
    setKeysLoading(true);
    try {
      const res = await listKeys();
      setKeys(res.items);
      setKeysError('');
    } catch (error) {
      setKeys(null);
      setKeysError('密钥读取失败：' + describeError(error));
    } finally {
      setKeysLoading(false);
    }
  };

  const loadLogs = async () => {
    setLogsLoading(true);
    try {
      const res = await request<{ items: AuditRow[]; total: number }>('/v1/logs?limit=100');
      setLogs(res.items);
      setLogsError('');
    } catch (error) {
      setLogs(null);
      setLogsError('日志读取失败：' + describeError(error));
    } finally {
      setLogsLoading(false);
    }
  };

  useEffect(() => {
    loadStats();
    loadKeys();
    loadLogs();
  }, []);

  const handleRefresh = () => {
    loadStats();
    loadKeys();
    loadLogs();
  };

  const openGenerateModal = () => {
    setCreatedKey(null);
    setCopiedSecret(false);
    setShowGenerateKeyModal(true);
  };

  const closeGenerateModal = () => {
    setShowGenerateKeyModal(false);
    setCreatedKey(null);
    setCopiedSecret(false);
  };

  const handleModalOverlayClick = (e: ReactMouseEvent, closeHandler: () => void) => {
    if (e.target === e.currentTarget) closeHandler();
  };

  const handleGenerateKey = async () => {
    if (creating) return;
    setCreating(true);
    try {
      const created = await createKey(keyRole, Number(keyQuota));
      setCreatedKey(created);
      await loadKeys();
    } catch (error) {
      alert('生成失败：' + describeError(error));
    } finally {
      setCreating(false);
    }
  };

  const handleCopySecret = async () => {
    if (!createdKey) return;
    try {
      await navigator.clipboard.writeText(createdKey.api_key);
      setCopiedSecret(true);
      setTimeout(() => setCopiedSecret(false), 2000);
    } catch (error) {
      console.error('复制失败:', error);
    }
  };

  const handleKeyAction = async (action: 'active' | 'disabled' | 'delete', keyId: string) => {
    const actionText = action === 'delete' ? '删除' : action === 'disabled' ? '禁用' : '启用';
    if (action === 'delete') {
      if (!confirm('确定要删除此 API 密钥吗？服务端只置为禁用，不物理删除。')) return;
    } else if (!confirm('确定要' + actionText + '此 API 密钥吗？')) {
      return;
    }
    setKeyBusy(keyId);
    try {
      if (action === 'delete') {
        await request('/v1/keys/' + encodeURIComponent(keyId), { method: 'DELETE' });
      } else {
        await request('/v1/keys/' + encodeURIComponent(keyId), { method: 'POST', json: { status: action } });
      }
      await loadKeys();
    } catch (error) {
      alert(actionText + '失败：' + describeError(error));
    } finally {
      setKeyBusy('');
    }
  };

  const handleLogFilter = () => {
    loadLogs();
  };

  const handleLogout = () => {
    if (confirm('确定要退出登录吗？')) {
      navigate('/login');
    }
  };

  const successRate = stats && stats.success_rate !== null ? stats.success_rate * 100 : null;
  const activeKeyCount = keys === null ? null : keys.filter((key) => key.status === 'active').length;
  const quotaTotal = keys && keys.length > 0 ? keys.reduce((sum, key) => sum + (key.quota_month || 0), 0) : null;

  const metricCells: Array<[string, string, string]> = [
    [stats ? String(stats.total) : '—', '30 日调用', 'stats.total'],
    [stats && stats.series.length > 0 ? String(stats.series[stats.series.length - 1].total) : '—', '最近一日调用', 'series 末点（仅有调用的日期）'],
    [successRate === null ? '—' : successRate.toFixed(1) + '%', '成功率', 'success_rate = success / (success + failed)'],
    [stats ? String(stats.failed) : '—', '失败次数', 'stats.failed'],
    [stats && stats.avg_latency_ms !== null ? Math.round(stats.avg_latency_ms) + ' ms' : '—', '平均耗时', 'stats.avg_latency_ms'],
    [activeKeyCount === null ? '—' : String(activeKeyCount) + ' / ' + String(keys ? keys.length : 0), '可用密钥', 'GET /v1/keys · status=active'],
  ];

  const series = stats?.series ?? [];
  const maxTotal = series.reduce((max, point) => Math.max(max, point.total), 0);
  const splitTotal = (stats?.success ?? 0) + (stats?.failed ?? 0);
  const successPct = splitTotal > 0 && stats ? (stats.success / splitTotal) * 100 : 0;
  const failedPct = splitTotal > 0 && stats ? (stats.failed / splitTotal) * 100 : 0;

  const filteredLogs = useMemo(() => {
    const rows = logs ?? [];
    return rows.filter((row) => {
      const ok = row.status_code >= 200 && row.status_code < 400;
      if (logStatusFilter === 'ok' && !ok) return false;
      if (logStatusFilter === 'fail' && ok) return false;
      if (logApiFilter && row.path !== logApiFilter) return false;
      return true;
    });
  }, [logs, logStatusFilter, logApiFilter]);

  const logPaths = useMemo(() => Array.from(new Set((logs ?? []).map((row) => row.path))).sort(), [logs]);
  const logPageCount = Math.max(1, Math.ceil(filteredLogs.length / logPageSize));
  const safeLogPage = Math.min(logPage, logPageCount);
  const pageLogs = filteredLogs.slice((safeLogPage - 1) * logPageSize, safeLogPage * logPageSize);

  return (
    <DeskShell
      title="API 管理"
      meta="密钥 · 调用统计 · 调用日志　｜　数据来自 GET /v1/keys · /v1/stats?range=30d · /v1/logs（admin）"
      actions={
        <>
          <Btn onClick={handleRefresh} variant="outline-invert" size="sm">刷新</Btn>
          <Btn to="/api-doc" variant="invert" size="sm">接口文档</Btn>
        </>
      }
    >
      {/* 统计口径条 */}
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

      {/* API 密钥 */}
      <section className="dg-card mt-6">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4" style={cellLine}>
          <div>
            <div className="dg-label">密钥 · KEYS</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>API 密钥</h2>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              {keys ? '共 ' + String(keys.length) + ' 把' : '读取中…'}
              {quotaTotal === null ? '' : ' · 月额度合计 ' + quotaTotal.toLocaleString()}
            </span>
            <Btn onClick={openGenerateModal} variant="invert" size="sm">生成新密钥</Btn>
          </div>
        </div>

        <div className="overflow-x-auto">
          <div className="min-w-[880px]">
            <div className={KEY_GRID + ' border-b px-6 py-2.5'} style={cellLine}>
              <span className="dg-label">密钥 ID / 前缀</span>
              <span className="dg-label">角色</span>
              <span className="dg-label">月额度</span>
              <span className="dg-label">状态</span>
              <span className="dg-label">创建时间</span>
              <span className="dg-label text-right">操作</span>
            </div>

            {keysLoading ? (
              <p className="px-6 py-10 text-center text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                正在读取 GET /v1/keys…
              </p>
            ) : keysError ? (
              <div className="px-6 py-8">
                <p className="border-l-2 pl-3 text-[12.5px]" style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}>
                  {keysError}　·　该接口要求 admin 角色，请确认登录态
                </p>
              </div>
            ) : !keys || keys.length === 0 ? (
              <div className="px-6 py-10 text-center">
                <p className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>暂无 API 密钥</p>
                <p className="mt-1 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  GET /v1/keys 返回 0 条。签发后密钥只在这里展示前缀，明文仅在创建时返回一次。
                </p>
                <div className="mt-4 flex justify-center">
                  <Btn onClick={openGenerateModal} variant="outline-invert" size="sm">生成新密钥</Btn>
                </div>
              </div>
            ) : (
              keys.map((key) => (
                <div
                  key={key.api_key_id}
                  className={KEY_GRID + ' border-b px-6 py-3 text-[12.5px] last:border-b-0'}
                  style={cellLine}
                >
                  <div className="min-w-0">
                    <div className="dg-num truncate" title={key.api_key_id} style={{ color: 'var(--dg-desk-text)' }}>
                      {key.api_key_id}
                    </div>
                    <div className="dg-num mt-0.5 text-[10px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                      {key.key_prefix ? key.key_prefix + '…' : '—'}
                    </div>
                  </div>
                  <span style={{ color: 'var(--dg-desk-text)' }}>{ROLE_LABEL[key.role] ?? key.role}</span>
                  <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>
                    {typeof key.quota_month === 'number' ? key.quota_month.toLocaleString() + ' /月' : '—'}
                  </span>
                  <span>
                    {key.status === 'active' ? <Pill tone="clear">启用</Pill> : <Pill tone="muted">禁用</Pill>}
                  </span>
                  <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>{formatTime(key.created_at)}</span>
                  <span className="flex items-center justify-end gap-1.5">
                    <button
                      type="button"
                      onClick={() => setActiveKey(key)}
                      className="h-6 px-2 text-[11px]"
                      style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
                    >
                      详情
                    </button>
                    <button
                      type="button"
                      disabled={keyBusy === key.api_key_id}
                      onClick={() => handleKeyAction(key.status === 'active' ? 'disabled' : 'active', key.api_key_id)}
                      className="h-6 px-2 text-[11px] disabled:opacity-40"
                      style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
                    >
                      {key.status === 'active' ? '禁用' : '启用'}
                    </button>
                    <button
                      type="button"
                      disabled={keyBusy === key.api_key_id}
                      onClick={() => handleKeyAction('delete', key.api_key_id)}
                      className="h-6 px-2 text-[11px] disabled:opacity-40"
                      style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
                    >
                      删除
                    </button>
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </section>

      {/* 趋势 + 状态分布 */}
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
              ['平均耗时', stats && stats.avg_latency_ms !== null ? Math.round(stats.avg_latency_ms) + ' ms' : '—', 'started_at → finished_at'],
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

      {/* 调用日志 */}
      <section className="dg-card mt-6">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4" style={cellLine}>
          <div>
            <div className="dg-label">调用日志 · AUDIT</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>调用日志</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={logStatusFilter}
              onChange={(e) => { setLogStatusFilter(e.target.value); setLogPage(1); }}
              aria-label="按状态筛选日志"
              className="h-8 bg-transparent px-2 text-[12px] outline-none"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
            >
              <option value="" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>全部状态</option>
              <option value="ok" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>2xx 成功</option>
              <option value="fail" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>4xx / 5xx 失败</option>
            </select>
            <select
              value={logApiFilter}
              onChange={(e) => { setLogApiFilter(e.target.value); setLogPage(1); }}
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
              onClick={handleLogFilter}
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

            {logsLoading ? (
              <p className="px-6 py-10 text-center text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                正在读取 GET /v1/logs?limit=100…
              </p>
            ) : logsError ? (
              <div className="px-6 py-8">
                <p className="border-l-2 pl-3 text-[12.5px]" style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}>
                  {logsError}　·　该接口要求 admin 角色，请确认登录态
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
                        onClick={() => setActiveLog(row)}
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
            {logsLoading
              ? 'GET /v1/logs?limit=100'
              : '共 ' + String(filteredLogs.length) + ' 条' + (logs && logs.length !== filteredLogs.length ? '（原始 ' + String(logs.length) + ' 条）' : '')}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setLogPage(safeLogPage - 1)}
              disabled={safeLogPage <= 1}
              className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
            >
              上一页
            </button>
            <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              {String(safeLogPage) + ' / ' + String(logPageCount)}
            </span>
            <button
              type="button"
              onClick={() => setLogPage(safeLogPage + 1)}
              disabled={safeLogPage >= logPageCount}
              className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
            >
              下一页
            </button>
          </div>
        </div>
      </section>

      <p className="mt-4 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
        口径：total / success / failed 来自 GET /v1/stats?range=30d，只统计 status=done 或 failed 的任务；
        series 仅含有调用的日期。日志取 GET /v1/logs?limit=100（admin），筛选按状态码与路径在本地进行。
        使用量预警与通知设置没有后端接口，本页不提供入口；密钥明文只在创建时返回一次，服务端只存 sha256。
        <button
          type="button"
          onClick={handleLogout}
          className="ml-2 underline decoration-1 underline-offset-2"
          style={{ color: 'var(--dg-desk-text-2)' }}
        >
          退出登录
        </button>
      </p>

      {/* 生成新密钥 */}
      {showGenerateKeyModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="absolute inset-0"
            style={{ background: 'rgba(6, 10, 14, 0.62)' }}
            onClick={(e) => handleModalOverlayClick(e, closeGenerateModal)}
          />
          <div
            className="relative w-[440px] max-w-full border"
            style={{ borderColor: 'var(--dg-desk-line)', background: 'var(--dg-desk-2)', borderRadius: 'var(--dg-r)' }}
          >
            <div className="flex items-center justify-between border-b px-6 py-4" style={cellLine}>
              <div>
                <div className="dg-label">新增 · CREATE</div>
                <h3 className="mt-1 text-[14px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>
                  {createdKey ? '密钥已签发' : '生成新 API 密钥'}
                </h3>
              </div>
              <button type="button" onClick={closeGenerateModal} className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                关闭
              </button>
            </div>

            {createdKey ? (
              <div className="px-6 py-5">
                <p className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  明文只返回这一次，关闭后无法再次查看。请立即复制保存。
                </p>
                <div className="mt-3 border p-3" style={{ borderColor: 'var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}>
                  <code className="dg-num break-all text-[12px] leading-relaxed" style={{ color: 'var(--dg-desk-text)' }}>
                    {createdKey.api_key}
                  </code>
                </div>
                <div className="mt-3 flex flex-wrap items-baseline gap-x-4 gap-y-1 text-[11px]">
                  <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>ID {createdKey.api_key_id}</span>
                  <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>角色 {ROLE_LABEL[createdKey.role] ?? createdKey.role}</span>
                  <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>月额度 {createdKey.quota_month.toLocaleString()}</span>
                </div>
                <p className="mt-3 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>{createdKey.notice}</p>
                <div className="mt-5 flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={handleCopySecret}
                    className="h-8 px-3 text-[12px]"
                    style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
                  >
                    {copiedSecret ? '已复制' : '复制密钥'}
                  </button>
                  <button
                    type="button"
                    onClick={closeGenerateModal}
                    className="h-8 px-3 text-[12px]"
                    style={{ background: '#fff', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk)' }}
                  >
                    完成
                  </button>
                </div>
              </div>
            ) : (
              <div className="px-6 py-5">
                <label htmlFor="key-role" className="dg-label">角色</label>
                <select
                  id="key-role"
                  value={keyRole}
                  onChange={(e) => setKeyRole(e.target.value)}
                  className="mt-1.5 h-9 w-full bg-transparent px-2 text-[12.5px] outline-none"
                  style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
                >
                  <option value="viewer" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>viewer · 只读</option>
                  <option value="editor" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>editor · 可检测</option>
                  <option value="admin" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>admin · 管密钥与统计</option>
                </select>

                <label htmlFor="key-quota" className="dg-label mt-4 block">月调用额度</label>
                <select
                  id="key-quota"
                  value={keyQuota}
                  onChange={(e) => setKeyQuota(e.target.value)}
                  className="mt-1.5 h-9 w-full bg-transparent px-2 text-[12.5px] outline-none"
                  style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
                >
                  <option value="10000" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>1 万次 / 月</option>
                  <option value="50000" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>5 万次 / 月</option>
                  <option value="100000" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>10 万次 / 月</option>
                </select>

                <p className="mt-4 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
                  提交 POST /v1/keys；密钥明文仅在响应中出现一次，服务端只存 sha256，本页之后只展示前缀。
                </p>

                <div className="mt-5 flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={closeGenerateModal}
                    className="h-8 px-3 text-[12px]"
                    style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
                  >
                    取消
                  </button>
                  <button
                    type="button"
                    onClick={handleGenerateKey}
                    disabled={creating}
                    className="h-8 px-3 text-[12px] disabled:opacity-40"
                    style={{ background: '#fff', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk)' }}
                  >
                    {creating ? '生成中…' : '生成密钥'}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      ) : null}

      {/* 密钥详情抽屉 */}
      {activeKey ? (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div
            className="absolute inset-0"
            style={{ background: 'rgba(6, 10, 14, 0.55)' }}
            onClick={(e) => handleModalOverlayClick(e, () => setActiveKey(null))}
          />
          <aside
            className="relative h-full w-[380px] max-w-full overflow-y-auto border-l"
            style={{ borderColor: 'var(--dg-desk-line)', background: 'var(--dg-desk-2)' }}
          >
            <div className="flex items-center justify-between border-b px-6 py-4" style={cellLine}>
              <div>
                <div className="dg-label">密钥详情 · KEY</div>
                <h3 className="mt-1 text-[14px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>安全字段</h3>
              </div>
              <button type="button" onClick={() => setActiveKey(null)} className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                关闭
              </button>
            </div>
            <dl className="p-6">
              {[
                ['密钥 ID', activeKey.api_key_id],
                ['前缀', activeKey.key_prefix ? activeKey.key_prefix + '…' : '—'],
                ['角色', ROLE_LABEL[activeKey.role] ?? activeKey.role],
                ['月额度', typeof activeKey.quota_month === 'number' ? activeKey.quota_month.toLocaleString() : '—'],
                ['状态', activeKey.status === 'active' ? '启用' : '禁用'],
                ['创建时间', formatTime(activeKey.created_at)],
              ].map(([label, value]) => (
                <div key={label} className="grid grid-cols-[78px_minmax(0,1fr)] gap-3 border-t py-2.5 first:border-t-0" style={cellLine}>
                  <dt className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
                  <dd className="dg-num break-all text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{value}</dd>
                </div>
              ))}
            </dl>
            <p className="border-t px-6 py-4 text-[11.5px] leading-relaxed" style={{ ...cellLine, color: 'var(--dg-desk-text-2)' }}>
              接口只返回安全字段（GET /v1/keys 白名单），不含 key_hash；明文密钥在创建时一次性返回，之后不可再取，页面因此不展示。
            </p>
          </aside>
        </div>
      ) : null}

      {/* 日志详情抽屉 */}
      {activeLog ? (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div
            className="absolute inset-0"
            style={{ background: 'rgba(6, 10, 14, 0.55)' }}
            onClick={(e) => handleModalOverlayClick(e, () => setActiveLog(null))}
          />
          <aside
            className="relative h-full w-[380px] max-w-full overflow-y-auto border-l"
            style={{ borderColor: 'var(--dg-desk-line)', background: 'var(--dg-desk-2)' }}
          >
            <div className="flex items-center justify-between border-b px-6 py-4" style={cellLine}>
              <div>
                <div className="dg-label">日志详情 · AUDIT</div>
                <h3 className="mt-1 text-[14px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>请求记录</h3>
              </div>
              <button type="button" onClick={() => setActiveLog(null)} className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                关闭
              </button>
            </div>
            <dl className="p-6">
              {[
                ['调用时间', formatTime(activeLog.created_at)],
                ['方法', activeLog.method],
                ['路径', activeLog.path],
                ['密钥', activeLog.api_key_id ?? '—'],
                ['状态码', String(activeLog.status_code)],
                ['耗时', typeof activeLog.ms === 'number' ? String(activeLog.ms) + ' ms' : '—'],
                ['IP', activeLog.ip ?? '—'],
                ['请求号', activeLog.request_id ?? '—'],
                ['租户', activeLog.tenant_id ?? '—'],
              ].map(([label, value]) => (
                <div key={label} className="grid grid-cols-[78px_minmax(0,1fr)] gap-3 border-t py-2.5 first:border-t-0" style={cellLine}>
                  <dt className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
                  <dd className="dg-num break-all text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{value}</dd>
                </div>
              ))}
            </dl>
            <p className="border-t px-6 py-4 text-[11.5px] leading-relaxed" style={{ ...cellLine, color: 'var(--dg-desk-text-2)' }}>
              日志字段以审计表行为准（method / path / status_code / ip / ms / request_id）；请求与响应正文不入审计表，因此不在本页展示。
            </p>
          </aside>
        </div>
      ) : null}
    </DeskShell>
  );
}
