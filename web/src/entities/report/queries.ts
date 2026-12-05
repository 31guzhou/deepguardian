import { queryOptions } from '@tanstack/react-query';
import { request } from '../../shared/api/http';
import { ReportPayloadSchema } from './schema.gen';
import type { ReportPayload } from './types.gen';

/** 报告查询（v2 §5.3）：契约先校验再进缓存，页面拿到的就是生成类型。 */
export const reportQuery = (reportId: string) =>
  queryOptions({
    queryKey: ['report', reportId],
    queryFn: async (): Promise<ReportPayload> =>
      ReportPayloadSchema.parse(await request<unknown>(`/v1/report/${encodeURIComponent(reportId)}?format=json`)) as ReportPayload,
    staleTime: 30_000,
    gcTime: 5 * 60_000,
  });