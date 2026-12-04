/** GET /v1/logs 审计行（repo.audit_log 字段） */
export interface AuditRow {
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

export const ROLE_LABEL: Record<string, string> = {
  viewer: '只读',
  editor: '检测',
  admin: '管理员',
};

export const formatTime = (value?: string | null): string => (value ? value.replace('T', ' ').slice(0, 16) : '—');

export const cellLine = { borderColor: 'var(--dg-desk-line)' } as const;