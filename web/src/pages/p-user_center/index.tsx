import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DeskShell } from '../../components/AppShell';
import { Btn } from '../../design/ui';
import {
  ApiError,
  getApiKey,
  getStats,
  getToken,
  listKeys,
  listTasks,
} from '../../services/api';
import type { ApiKeyRow, StatsPayload, TaskRow } from '../../services/api';
import ProfileCard from '../../widgets/user-center/profile-card';
import QuotaCard from '../../widgets/user-center/quota-card';
import TaskHistory from '../../widgets/user-center/task-history';
import type { TaskSortKey } from '../../widgets/user-center/types';

const pageSize = 8;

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
  const [sortKey, setSortKey] = useState<TaskSortKey>('time');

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