import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { DeskShell } from '../../components/AppShell';
import { Btn, Pill } from '../../design/ui';
import {
  ApiError,
  getApiKey,
  getStats,
  getToken,
  listKeys,
  listTasks,
} from '../../services/api';
import type { ApiKeyRow, StatsPayload, TaskRow } from '../../services/api';

type Tone = 'forged' | 'suspect' | 'clear' | 'muted';
type SortKey = 'time' | 'type' | 'status';

const TYPE_LABEL: Record<string, string> = {
  image: '图像',
  video: '视频',
  audio: '音频',
  text: '文本',
  deepfake: '深度伪造',
};

const pageSize = 8;

const statusTone = (status: string): Tone => {
  const s = status.toLowerCase();
  if (s.includes('fail') || s.includes('error')) return 'forged';
  if (s.includes('process') || s.includes('queue') || s.includes('run') || s.includes('pend')) return 'suspect';
  if (s.includes('succ') || s.includes('done') || s.includes('complete') || s.includes('ok')) return 'clear';
  return 'muted';
};

const formatTime = (value?: string | null): string => {
  if (!value) return '—';
  return value.replace('T', ' ').slice(0, 16);
};

const cellLine = { borderColor: 'var(--dg-desk-line)' } as const;

const HEAD_GRID = 'grid grid-cols-[168px_84px_minmax(0,1fr)_112px_84px] items-center gap-3';

const UserCenter: React.FC = () => {
  const navigate = useNavigate();

  // 检测记录 / 统计 / 密钥：全部来自现有接口
  const [tasks, setTasks] = useState<TaskRow[]>([]);
  const [tasksLoading, setTasksLoading] = useState(true);
  const [tasksError, setTasksError] = useState('');
  const [stats, setStats] = useState<StatsPayload | null>(null);
  const [statsError, setStatsError] = useState('');
  const [keys, setKeys] = useState<ApiKeyRow[] | null>(null);
  const [keysError, setKeysError] = useState('');

  // 列表 UI 状态
  const [historySearchTerm, setHistorySearchTerm] = useState('');
  const [historyFilter, setHistoryFilter] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [sortKey, setSortKey] = useState<SortKey>('time');

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '个人中心 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  useEffect(() => {
    let alive = true;

    const load = async () => {
      try {
        const res = await listTasks(50);
        if (alive) setTasks(res.items);
      } catch (error) {
        if (alive) {
          setTasksError(error instanceof ApiError ? error.message + '（' + error.code + '）' : '网络错误：无法连接网关');
        }
      } finally {
        if (alive) setTasksLoading(false);
      }

      try {
        const data = await getStats(30);
        if (alive) setStats(data);
      } catch (error) {
        if (alive) {
          setStatsError(error instanceof ApiError ? error.message + '（' + error.code + '）' : '网络错误');
        }
      }

      try {
        const res = await listKeys();
        if (alive) setKeys(res.items);
      } catch (error) {
        if (alive) {
          setKeysError(error instanceof ApiError ? error.message + '（' + error.code + '）' : '网络错误');
        }
      }
    };

    load();
    return () => { alive = false; };
  }, []);

  const hasToken = Boolean(getToken());
  const hasApiKey = Boolean(getApiKey());

  const filteredTasks = useMemo(() => {
    const q = historySearchTerm.trim().toLowerCase();
    const rows = tasks.filter((task) => {
      if (historyFilter && task.content_type !== historyFilter) return false;
      if (!q) return true;
      return [task.task_id, task.report_id ?? '', task.content_type, task.status]
        .some((value) => value.toLowerCase().includes(q));
    });

    const sorted = [...rows];
    sorted.sort((a, b) => {
      if (sortKey === 'type') return a.content_type.localeCompare(b.content_type);
      if (sortKey === 'status') return a.status.localeCompare(b.status);
      return (b.created_at ?? b.submitTime ?? '').localeCompare(a.created_at ?? a.submitTime ?? '');
    });
    return sorted;
  }, [tasks, historySearchTerm, historyFilter, sortKey]);

  const totalPages = Math.max(1, Math.ceil(filteredTasks.length / pageSize));
  const safePage = Math.min(currentPage, totalPages);
  const pageRows = filteredTasks.slice((safePage - 1) * pageSize, safePage * pageSize);
  const rangeStart = filteredTasks.length === 0 ? 0 : (safePage - 1) * pageSize + 1;
  const rangeEnd = Math.min(safePage * pageSize, filteredTasks.length);

  const successRate = stats && stats.total > 0 ? (stats.success / stats.total) * 100 : null;
  const quotaTotal = keys && keys.length > 0
    ? keys.reduce((sum: number, key) => sum + (key.quota_month || 0), 0)
    : null;

  // 事件处理
  const handleViewReport = (reportId: string) => {
    navigate('/report-detail?report_id=' + reportId);
  };

  const handleTableSort = (field: SortKey) => {
    setSortKey(field);
    setCurrentPage(1);
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setHistorySearchTerm(e.target.value);
    setCurrentPage(1);
  };

  const handleFilterChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setHistoryFilter(e.target.value);
    setCurrentPage(1);
  };

  const handlePaginationClick = (page: number) => {
    if (page >= 1 && page <= totalPages) {
      setCurrentPage(page);
    }
  };

  const profileRows: Array<[string, string, string]> = [
    ['会话令牌', 'sessionStorage · dg_token', hasToken ? '已签发' : '未签发'],
    ['API 密钥', 'sessionStorage · dg_api_key', hasApiKey ? '已注入' : '未注入'],
    ['认证方式', 'Authorization: Bearer', '每次请求携带'],
    ['可用密钥', keysError ? '读取失败' : keys === null ? '读取中…' : keys.length + ' 把', 'GET /v1/keys'],
  ];

  const quotaCells: Array<[string, string, string]> = [
    ['30 日调用', stats ? String(stats.total) : '—', 'GET /v1/stats?range=30d'],
    ['成功', stats ? String(stats.success) : '—', 'success'],
    ['失败', stats ? String(stats.failed) : '—', 'failed'],
    ['成功率', successRate === null ? '—' : successRate.toFixed(1) + '%', 'success / total'],
    ['平均耗时', stats && stats.avg_latency_ms !== null ? Math.round(stats.avg_latency_ms) + ' ms' : '—', 'avg_latency_ms'],
    ['月配额合计', quotaTotal === null ? '—' : quotaTotal.toLocaleString(), 'Σ quota_month'],
  ];

  return (
    <DeskShell
      title="个人中心"
      meta="会话身份 · 检测记录 · 配额与用量　｜　数据来自 GET /v1/tasks · /v1/stats · /v1/keys"
      actions={<Btn to="/free-detect" variant="invert" size="sm">发起检测</Btn>}
    >
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_336px]">
        {/* 资料卡 */}
        <section className="dg-card">
          <div className="flex items-start justify-between border-b px-6 py-4" style={cellLine}>
            <div>
              <div className="dg-label">账户 · ACCOUNT</div>
              <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>会话身份</h2>
            </div>
            <Pill tone={hasToken ? 'clear' : 'muted'}>{hasToken ? '已登录' : '未登录'}</Pill>
          </div>

          <dl>
            {profileRows.map(([label, value, note]) => (
              <div
                key={label}
                className="grid grid-cols-[88px_minmax(0,1fr)_auto] items-baseline gap-4 border-b px-6 py-3 last:border-b-0"
                style={cellLine}
              >
                <dt className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
                <dd className="dg-num truncate text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{value}</dd>
                <dd className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>{note}</dd>
              </div>
            ))}
          </dl>

          <p
            className="border-t px-6 py-4 text-[12px] leading-relaxed"
            style={{ ...cellLine, color: 'var(--dg-desk-text-2)' }}
          >
            姓名、联系方式、注册时间与最后登录由网关侧维护。本页未接账户资料接口，因此不展示、也不推测这些字段。
          </p>
        </section>

        {/* 配额与用量 */}
        <section className="dg-card p-6">
          <div className="flex items-baseline justify-between">
            <div className="dg-label">配额与用量 · QUOTA</div>
            <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>近 30 天</span>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-px" style={{ background: 'var(--dg-desk-line)' }}>
            {quotaCells.map(([label, value, note]) => (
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
      </div>

      {/* 检测记录 */}
      <section className="dg-card mt-6">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4" style={cellLine}>
          <div>
            <div className="dg-label">检测记录 · TASKS</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>历史任务</h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={historySearchTerm}
              onChange={handleSearchChange}
              placeholder="搜索任务号 / 报告号 / 状态"
              className="h-9 w-[228px] max-w-full bg-transparent px-3 text-[12.5px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
            />
            <select
              value={historyFilter}
              onChange={handleFilterChange}
              className="h-9 bg-transparent px-2 text-[12.5px] outline-none"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
            >
              <option value="" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>全部类型</option>
              <option value="image" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>图像</option>
              <option value="video" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>视频</option>
              <option value="audio" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>音频</option>
              <option value="text" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>文本</option>
              <option value="deepfake" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>深度伪造</option>
            </select>
          </div>
        </div>

        <div className={HEAD_GRID + ' border-b px-6 py-2.5'} style={cellLine}>
          <button type="button" onClick={() => handleTableSort('time')} className="dg-label text-left">
            提交时间{sortKey === 'time' ? ' ↓' : ''}
          </button>
          <button type="button" onClick={() => handleTableSort('type')} className="dg-label text-left">
            类型{sortKey === 'type' ? ' ↑' : ''}
          </button>
          <span className="dg-label">任务号</span>
          <button type="button" onClick={() => handleTableSort('status')} className="dg-label text-left">
            状态{sortKey === 'status' ? ' ↑' : ''}
          </button>
          <span className="dg-label text-right">报告</span>
        </div>

        {tasksLoading ? (
          <p className="px-6 py-10 text-center text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            正在读取 GET /v1/tasks…
          </p>
        ) : tasksError ? (
          <div className="px-6 py-8">
            <p className="border-l-2 pl-3 text-[12.5px]" style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}>
              任务读取失败：{tasksError}　·　请确认网关状态与登录态
            </p>
          </div>
        ) : pageRows.length === 0 ? (
          <div className="px-6 py-10 text-center">
            <p className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>暂无检测任务</p>
            <p className="mt-1 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              {filteredTasks.length === 0 && (historySearchTerm || historyFilter)
                ? '当前筛选条件没有命中记录。'
                : '提交一次检测后，任务会出现在这里。'}
            </p>
            <div className="mt-4 flex justify-center">
              <Btn to="/free-detect" variant="outline-invert" size="sm">去检测</Btn>
            </div>
          </div>
        ) : (
          pageRows.map((task) => {
            const reportId = task.report_id;
            return (
              <div
                key={task.task_id}
                className={HEAD_GRID + ' border-b px-6 py-3 text-[12.5px] last:border-b-0'}
                style={cellLine}
              >
                <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>
                  {formatTime(task.created_at ?? task.submitTime)}
                </span>
                <span style={{ color: 'var(--dg-desk-text)' }}>{TYPE_LABEL[task.content_type] ?? task.content_type}</span>
                <span className="dg-num min-w-0 truncate" title={task.task_id} style={{ color: 'var(--dg-desk-text)' }}>
                  {task.task_id}
                </span>
                <span><Pill tone={statusTone(task.status)}>{task.status}</Pill></span>
                <span className="text-right">
                  {reportId ? (
                    <button
                      type="button"
                      onClick={() => handleViewReport(reportId)}
                      className="text-[12px] underline decoration-1 underline-offset-2"
                      style={{ color: 'var(--dg-desk-text)' }}
                    >
                      查看 →
                    </button>
                  ) : (
                    <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>—</span>
                  )}
                </span>
              </div>
            );
          })
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t px-6 py-3.5" style={cellLine}>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            {tasksLoading
              ? 'GET /v1/tasks'
              : '显示 ' + rangeStart + '–' + rangeEnd + ' 条 / 共 ' + filteredTasks.length + ' 条'}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => handlePaginationClick(safePage - 1)}
              disabled={safePage <= 1}
              className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
            >
              上一页
            </button>
            {Array.from({ length: totalPages }, (_, index) => index + 1).map((page) => (
              <button
                key={page}
                type="button"
                onClick={() => handlePaginationClick(page)}
                className="dg-num h-7 min-w-[28px] px-2 text-[11.5px]"
                style={{
                  border: '1px solid var(--dg-desk-line)',
                  borderRadius: 'var(--dg-r)',
                  background: page === safePage ? 'var(--dg-desk-accent)' : 'transparent',
                  color: page === safePage ? 'var(--dg-desk)' : 'var(--dg-desk-text-2)',
                }}
              >
                {page}
              </button>
            ))}
            <button
              type="button"
              onClick={() => handlePaginationClick(safePage + 1)}
              disabled={safePage >= totalPages}
              className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
            >
              下一页
            </button>
          </div>
        </div>
      </section>

      <p className="mt-4 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
        列表字段以 GET /v1/tasks 行为准，不含 verdict：判定、置信度与证据在报告页（GET /v1/report/{'{id}'}）读取。
        记录删除与账户资料修改未接入接口，本页不提供入口。
      </p>
    </DeskShell>
  );
};

export default UserCenter;
