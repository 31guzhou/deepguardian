import { queryOptions } from '@tanstack/react-query';
import { z } from 'zod';
import { request } from '../../shared/api/http';
import { AuditRowSchema } from './schema.gen';
import type { AuditRow } from './types.gen';

const AuditListSchema = z.object({
  items: z.array(AuditRowSchema),
  total: z.number(),
});

/** 调用日志（v2 §5.3）：admin 列表，筛选在前端做、刷新走 Query。 */
export const logsQuery = (limit = 100) =>
  queryOptions({
    queryKey: ['logs', limit],
    queryFn: async (): Promise<AuditRow[]> =>
      AuditListSchema.parse(await request<unknown>(`/v1/logs?limit=${limit}`)).items as AuditRow[],
    staleTime: 0,
    gcTime: 5 * 60_000,
  });