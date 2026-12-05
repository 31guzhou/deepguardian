import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { DeskShell } from '../../components/AppShell';
import { Btn } from '../../design/ui';
import { ApiError, request } from '../../services/api';
import { keysQuery, useCreateKey } from '../../entities/key/queries';
import { statsQuery } from '../../entities/stats/queries';
import { logsQuery } from '../../entities/audit/queries';
import type { ApiKeyRow } from '../../entities/key/types.gen';
import type { ApiKeyCreated } from '../../entities/key/types';
import ApiManageStatsCard from '../../widgets/api-manage/stats-card';
import ApiManageKeysTable from '../../widgets/api-manage/keys-table';
import ApiManageUsageCharts from '../../widgets/api-manage/usage-charts';
import ApiManageLogsTable from '../../widgets/api-manage/logs-table';
import ApiManageGenerateKeyModal from '../../widgets/api-manage/generate-key-modal';
import ApiManageKeyDetailDrawer from '../../widgets/api-manage/key-detail-drawer';
import ApiManageLogDetailDrawer from '../../widgets/api-manage/log-detail-drawer';
import ApiManageUsageNote from '../../widgets/api-manage/usage-note';
import type { AuditRow } from '../../widgets/api-manage/shared';

const describeError = (error: unknown): string =>
  error instanceof ApiError
    ? error.message + '（' + error.code + '）'
    : '网络错误：请确认 VITE_API_BASE_URL 与网关状态';

export default function ApiManagePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const createKeyMutation = useCreateKey();

  // 密钥 / 统计 / 日志：全部走 Query（与个人中心共用缓存）
  const keysResult = useQuery(keysQuery());
  const statsResult = useQuery(statsQuery(30));
  const logsResult = useQuery(logsQuery(100));
  const keys = keysResult.data ?? null;
  const stats = statsResult.data ?? null;
  const logs = logsResult.data ?? null;
  const keysLoading = keysResult.isPending;
  const logsLoading = logsResult.isPending;
  const keysError = keysResult.isError ? '密钥读取失败：' + describeError(keysResult.error) : '';
  const statsError = statsResult.isError ? '统计加载失败：' + describeError(statsResult.error) : '';
  const logsError = logsResult.isError ? '日志读取失败：' + describeError(logsResult.error) : '';

  const [keyBusy, setKeyBusy] = useState('');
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

  const handleRefresh = () => {
    void Promise.all([statsResult.refetch(), keysResult.refetch(), logsResult.refetch()]);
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

  const handleGenerateKey = async () => {
    if (creating) return;
    setCreating(true);
    try {
      const created = await createKeyMutation.mutateAsync({ role: keyRole, quotaMonth: Number(keyQuota) });
      setCreatedKey(created);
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
      await queryClient.invalidateQueries({ queryKey: ['keys'] });
    } catch (error) {
      alert(actionText + '失败：' + describeError(error));
    } finally {
      setKeyBusy('');
    }
  };

  const handleLogFilter = () => {
    void logsResult.refetch();
  };

  const handleLogout = () => {
    if (confirm('确定要退出登录吗？')) {
      navigate('/login');
    }
  };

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
      <ApiManageStatsCard stats={stats} keys={keys} statsError={statsError} />

      {/* API 密钥 */}
      <ApiManageKeysTable
        keys={keys}
        loading={keysLoading}
        error={keysError}
        keyBusy={keyBusy}
        onOpenGenerate={openGenerateModal}
        onOpenDetail={setActiveKey}
        onKeyAction={handleKeyAction}
      />

      {/* 趋势 + 状态分布 */}
      <ApiManageUsageCharts stats={stats} />

      {/* 调用日志 */}
      <ApiManageLogsTable
        logs={logs}
        loading={logsLoading}
        error={logsError}
        statusFilter={logStatusFilter}
        apiFilter={logApiFilter}
        page={logPage}
        onStatusFilter={(value) => { setLogStatusFilter(value); setLogPage(1); }}
        onApiFilter={(value) => { setLogApiFilter(value); setLogPage(1); }}
        onRefresh={handleLogFilter}
        onOpenLog={setActiveLog}
        onPage={setLogPage}
      />

      <ApiManageUsageNote onLogout={handleLogout} />

      {/* 生成新密钥 */}
      {showGenerateKeyModal ? (
        <ApiManageGenerateKeyModal
          createdKey={createdKey} keyRole={keyRole} keyQuota={keyQuota} creating={creating} copiedSecret={copiedSecret}
          onRoleChange={setKeyRole} onQuotaChange={setKeyQuota} onGenerate={handleGenerateKey} onCopy={handleCopySecret}
          onClose={closeGenerateModal}
        />
      ) : null}

      {/* 密钥详情抽屉 */}
      {activeKey ? (
        <ApiManageKeyDetailDrawer activeKey={activeKey} onClose={() => setActiveKey(null)} />
      ) : null}

      {/* 日志详情抽屉 */}
      {activeLog ? (
        <ApiManageLogDetailDrawer activeLog={activeLog} onClose={() => setActiveLog(null)} />
      ) : null}
    </DeskShell>
  );
}