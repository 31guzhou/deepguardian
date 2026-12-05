import { queryOptions } from '@tanstack/react-query';
import { request } from '../../shared/api/http';
import { StatsPayloadSchema } from './schema.gen';
import type { StatsPayload } from './types.gen';

/** 统计面板查询（v2 §5.3）：契约先校验再进缓存。 */
export const statsQuery = (days = 30) =>
  queryOptions({
    queryKey: ['stats', days],
    queryFn: async (): Promise<StatsPayload> =>
      StatsPayloadSchema.parse(await request<unknown>(`/v1/stats?range=${days}d`)) as StatsPayload,
    staleTime: 30_000,
    gcTime: 5 * 60_000,
  });