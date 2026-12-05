import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { DeskShell } from '../../components/AppShell';
import { Btn } from '../../design/ui';
import { ApiError, getApiKey, getToken } from '../../services/api';
import { tasksQuery } from '../../entities/task/queries';
import { statsQuery } from '../../entities/stats/queries';
import { keysQuery } from '../../entities/key/queries';
import ProfileCard from '../../widgets/user-center/profile-card';
import QuotaCard from '../../widgets/user-center/quota-card';
import TaskHistory from '../../widgets/user-center/task-history';
import type { TaskSortKey } from '../../widgets/user-center/types';

const pageSize = 8;

const describeError = (error: unknown): string =>
  error instanceof ApiError ? error.message + '（' + error.code + '）' : '网络错误：无法连接网关';

const UserCenter: React.FC = () => {
  const navigate = useNavigate();

  const tasksResult = useQuery(tasksQuery(50));
  const statsResult = useQuery(statsQuery(30));
  const keysResult = useQuery(keysQuery());

  // 列表 UI 状态
  const [historySearchTerm, setHistorySearchTerm] = useState('');
  const [historyFilter, setHistoryFilter] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [sortKey, setSortKey] = useState<TaskSortKey>('time');

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '个人中心 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const hasToken = Boolean(getToken());
  const hasApiKey = Boolean(getApiKey());
  const tasks = tasksResult.data ?? [];
  const stats = statsResult.data ?? null;
  const keys = keysResult.data ?? null;
  const tasksLoading = tasksResult.isPending;
  const tasksError = tasksResult.isError ? describeError(tasksResult.error) : '';
  const statsError = statsResult.isError ? describeError(statsResult.error) : '';
  const keysError = keysResult.isError ? describeError(keysResult.error) : '';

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
      return (b.created_at ?? '').localeCompare(a.created_at ?? '');
    });
    return sorted;
  }, [tasks, historySearchTerm, historyFilter, sortKey]);

  const totalPages = Math.max(1, Math.ceil(filteredTasks.length / pageSize));
  const safePage = Math.min(currentPage, totalPages);
  const pageRows = filteredTasks.slice((safePage - 1) * pageSize, safePage * pageSize);
  const rangeStart = filteredTasks.length === 0 ? 0 : (safePage - 1) * pageSize + 1;
  const rangeEnd = Math.min(safePage * pageSize, filteredTasks.length);

  // 事件处理
  const handleViewReport = (reportId: string) => {
    navigate('/report-detail?report_id=' + reportId);
  };

  const handleTableSort = (field: TaskSortKey) => {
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

  return (
    <DeskShell
      title="个人中心"
      meta="会话身份 · 检测记录 · 配额与用量　｜　数据来自 GET /v1/tasks · /v1/stats · /v1/keys"
      actions={<Btn to="/free-detect" variant="invert" size="sm">发起检测</Btn>}
    >
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_336px]">
        <ProfileCard hasToken={hasToken} hasApiKey={hasApiKey} keys={keys} keysError={keysError} />
        <QuotaCard stats={stats} keys={keys} statsError={statsError} keysError={keysError} />
      </div>

      <TaskHistory
        tasksLoading={tasksLoading}
        tasksError={tasksError}
        pageRows={pageRows}
        filteredCount={filteredTasks.length}
        searchTerm={historySearchTerm}
        filter={historyFilter}
        sortKey={sortKey}
        safePage={safePage}
        totalPages={totalPages}
        rangeStart={rangeStart}
        rangeEnd={rangeEnd}
        onSearchChange={handleSearchChange}
        onFilterChange={handleFilterChange}
        onSort={handleTableSort}
        onPage={handlePaginationClick}
        onViewReport={handleViewReport}
      />
    </DeskShell>
  );
};

export default UserCenter;