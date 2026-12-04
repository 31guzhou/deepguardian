import { queryOptions } from '@tanstack/react-query';
import { request } from '../../shared/api/http';
import { CapabilitiesPayloadSchema } from './schema.gen';
import type { CapabilitiesPayload } from './types.gen';

/** 能力查询（v2 §5.3）：Claim Gate 的条件来源，应用启动即可预热。 */
export const capabilityQuery = () =>
  queryOptions({
    queryKey: ['capability'],
    queryFn: async (): Promise<CapabilitiesPayload> =>
      CapabilitiesPayloadSchema.parse(await request<unknown>('/v1/agent/capabilities')) as CapabilitiesPayload,
    staleTime: 5 * 60_000,
    gcTime: 30 * 60_000,
  });