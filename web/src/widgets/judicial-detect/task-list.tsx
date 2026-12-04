import { Btn, Pill } from '../../design/ui';
import { DESK_TABLE, FIELD, OPTION } from './constants';
import { STATUS, formatTime } from './helpers';
import type { Task } from './types';

interface TaskListProps {
  tasks: Task[];
  tasksError: string;
  tasksLoading: boolean;
  statusFilter: string;
  setStatusFilter: (value: string) => void;
  handleRefreshTasks: () => void;
  handleViewReport: (reportId: string) => void;
  handleDownloadReport: (reportId: string) => void;
  handleApplyReview: (taskId: string, reportId: string | null) => void;
  handleDeleteTask: (taskId: string) => void;
}

export const TaskList = ({
  tasks,
  tasksError,
  tasksLoading,
  statusFilter,
  setStatusFilter,
  handleRefreshTasks,
  handleViewReport,
  handleDownloadReport,
  handleApplyReview,
  handleDeleteTask,
}: TaskListProps) => {
  const filteredTasks = statusFilter ? tasks.filter((task) => task.status === statusFilter) : tasks;

  return (
    <>
      <section className="dg-card mt-6 overflow-hidden">
        <div
          className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4"
          style={{ borderColor: 'var(--dg-desk-line)' }}
        >
          <div>
            <div className="dg-label">任务 · TASKS</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>检测任务列表</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="按状态筛选任务"
              className="h-9 bg-transparent px-2 text-[12.5px] outline-none"
              style={FIELD}
            >
              <option value="" style={OPTION}>全部状态</option>
              {(Object.keys(STATUS) as Task['status'][]).map((status) => (
                <option key={status} value={status} style={OPTION}>{STATUS[status].text}</option>
              ))}
            </select>
            <Btn variant="outline-invert" size="sm" onClick={handleRefreshTasks}>刷新</Btn>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="dg-table" style={DESK_TABLE}>
            <thead>
              <tr>
                <th>任务号</th>
                <th>提交时间</th>
                <th>类型</th>
                <th>状态</th>
                <th>报告</th>
                <th style={{ textAlign: 'right' }}>操作</th>
              </tr>
            </thead>
            <tbody>
              {tasksError ? (
                <tr>
                  <td colSpan={6} className="text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    <span className="border-l-2 pl-3" style={{ borderColor: 'var(--dg-forged)' }}>
                      {tasksError}　·　请确认网关状态与登录态
                    </span>
                  </td>
                </tr>
              ) : filteredTasks.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    {tasksLoading ? '正在读取 GET /v1/tasks…' : '暂无检测任务。提交证据后，任务会出现在这里。'}
                  </td>
                </tr>
              ) : (
                filteredTasks.map((task) => (
                  <tr key={task.id}>
                    <td>
                      <span
                        className="dg-num block max-w-[240px] truncate text-[12px]"
                        title={task.id}
                        style={{ color: 'var(--dg-desk-text)' }}
                      >
                        {task.id}
                      </span>
                    </td>
                    <td>
                      <span className="dg-num whitespace-nowrap text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                        {formatTime(task.submitTime)}
                      </span>
                    </td>
                    <td className="text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>{task.contentType}</td>
                    <td>
                      <Pill tone={STATUS[task.status].tone}>{STATUS[task.status].text}</Pill>
                      {task.errorCode ? (
                        <span className="dg-num mt-1 block text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                          错误码 {task.errorCode}
                        </span>
                      ) : null}
                    </td>
                    <td>
                      {task.reportId ? (
                        <button
                          type="button"
                          onClick={() => handleViewReport(task.reportId as string)}
                          className="dg-num block max-w-[220px] truncate text-left text-[11.5px] underline decoration-1 underline-offset-2"
                          title={task.reportId}
                          style={{ color: 'var(--dg-desk-text)' }}
                        >
                          {task.reportId}
                        </button>
                      ) : (
                        <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>—</span>
                      )}
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <div className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1">
                        {task.reportId ? (
                          <button
                            type="button"
                            onClick={() => handleDownloadReport(task.reportId as string)}
                            className="text-[12px] underline decoration-1 underline-offset-2"
                            style={{ color: 'var(--dg-desk-text)' }}
                          >
                            HTML
                          </button>
                        ) : null}
                        {task.status === 'completed' ? (
                          <button
                            type="button"
                            onClick={() => handleApplyReview(task.id, task.reportId)}
                            className="text-[12px]"
                            style={{ color: 'var(--dg-desk-text-2)' }}
                          >
                            申请复核
                          </button>
                        ) : null}
                        <button
                          type="button"
                          onClick={() => handleDeleteTask(task.id)}
                          className="text-[12px]"
                          style={{ color: 'var(--dg-desk-text-2)' }}
                        >
                          移除
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div
          className="flex flex-wrap items-center justify-between gap-3 border-t px-6 py-3"
          style={{ borderColor: 'var(--dg-desk-line)' }}
        >
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            {tasksLoading
              ? 'GET /v1/tasks · 每 5 秒轮询'
              : '共 ' + filteredTasks.length + ' 条 · GET /v1/tasks（单页最多 50 条，每 5 秒轮询）'}
          </span>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            {statusFilter ? '筛选：' + (STATUS[statusFilter as Task['status']]?.text ?? statusFilter) : '全部状态'}
          </span>
        </div>
      </section>

      <p className="mt-4 text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
        任务与报告来自 GET /v1/tasks；报告查看走 /report-detail，下载走 GET /v1/report/{'{id}'}?format=html（PDF 后端 501）。
        状态与错误码按接口原值展示，不做前端二次判定；后端未提供任务删除接口，「移除」只作用于当前列表。
      </p>
    </>
  );
};