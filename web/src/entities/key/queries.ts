import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query';
import { z } from 'zod';
import { request } from '../../shared/api/http';
import { ApiKeyRowSchema } from './schema.gen';
import type { ApiKeyRow } from './types.gen';
import type { ApiKeyCreated } from './types';

const ApiKeyListSchema = z.object({
  items: z.array(ApiKeyRowSchema),
  total: z.number(),
});

/** 密钥列表（v2 §5.3）：页面不再自建 keys/loading/error 三份状态。 */
export const keysQuery = () =>
  queryOptions({
    queryKey: ['keys'],
    queryFn: async (): Promise<ApiKeyRow[]> =>
      ApiKeyListSchema.parse(await request<unknown>('/v1/keys')).items as ApiKeyRow[],
    staleTime: 0,
    gcTime: 5 * 60_000,
  });

export interface CreateKeyInput {
  role: string;
  quotaMonth?: number;
}

export function useCreateKey() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CreateKeyInput): Promise<ApiKeyCreated> =>
      ApiKeyRowSchema.parse(await request<unknown>('/v1/keys', {
        method: 'POST',
        json: input.quotaMonth === undefined
          ? { role: input.role }
          : { role: input.role, quota_month: input.quotaMonth },
      })) as ApiKeyCreated,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['keys'] }),
  });
}