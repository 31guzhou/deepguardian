import type React from 'react';
import { Btn, Pill } from '../../../design/ui';
import type { TaskRow } from '../../../entities/task/types.gen';
import type { TaskSortKey } from '../types';

type Tone = 'forged' | 'suspect' | 'clear' | 'muted';

const TYPE_LABEL: Record<string, string> = {
  image: '图像',
  video: '视频',
  audio: '音频',
  text: '文本',
  deepfake: '深度伪造',
};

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

interface TaskHistoryProps {
  tasksLoading: boolean;
  tasksError: string;
  pageRows: TaskRow[];
  filteredCount: number;
  searchTerm: string;
  filter: string;
  sortKey: TaskSortKey;
  safePage: number;
  totalPages: number;
  rangeStart: number;
  rangeEnd: number;
  onSearchChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onFilterChange: (e: React.ChangeEvent<HTMLSelectElement>) => void;
  onSort: (field: TaskSortKey) => void;
  onPage: (page: number) => void;
  onViewReport: (reportId: string) => void;
}

export default function TaskHistory({
  tasksLoading,
  tasksError,
  pageRows,
  filteredCount,
  searchTerm,
  filter,
  sortKey,
  safePage,
  totalPages,
  rangeStart,
  rangeEnd,
  onSearchChange,
  onFilterChange,
  onSort,
  onPage,
  onViewReport,
}: TaskHistoryProps) {
  return (
    <>
      <section className="dg-card mt-6">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4" style={cellLine}>
          <div>
            <div className="dg-label">检测记录 · TASKS</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>历史任务</h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={searchTerm}
              onChange={onSearchChange}
              placeholder="搜索任务号 / 报告号 / 状态"
              className="h-9 w-[228px] max-w-full bg-transparent px-3 text-[12.5px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
            />
            <select
              value={filter}
              onChange={onFilterChange}
              aria-label="按类型筛选"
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
          <button type="button" onClick={() => onSort('time')} className="dg-label text-left">
            提交时间{sortKey === 'time' ? ' ↓' : ''}
          </button>
          <button type="button" onClick={() => onSort('type')} className="dg-label text-left">
            类型{sortKey === 'type' ? ' ↑' : ''}
          </button>
          <span className="dg-label">任务号</span>
          <button type="button" onClick={() => onSort('status')} className="dg-label text-left">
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
              {filteredCount === 0 && (searchTerm || filter)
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
                  {formatTime(task.created_at)}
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
                      onClick={() => onViewReport(reportId)}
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
              : '显示 ' + rangeStart + '–' + rangeEnd + ' 条 / 共 ' + filteredCount + ' 条'}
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
            {Array.from({ length: totalPages }, (_, index) => index + 1).map((page) => (
              <button
                key={page}
                type="button"
                onClick={() => onPage(page)}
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
              onClick={() => onPage(safePage + 1)}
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
    </>
  );
}
