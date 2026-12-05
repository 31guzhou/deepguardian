/** GET /v1/logs 审计行（repo.audit_log 字段；类型来自契约生成物） */
export type { AuditRow } from '../../entities/audit/types.gen';

export const ROLE_LABEL: Record<string, string> = {
  viewer: '只读',
  editor: '检测',
  admin: '管理员',
};

export const formatTime = (value?: string | null): string => (value ? value.replace('T', ' ').slice(0, 16) : '—');

export const cellLine = { borderColor: 'var(--dg-desk-line)' } as const;