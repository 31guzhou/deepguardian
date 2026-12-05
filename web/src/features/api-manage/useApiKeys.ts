/**
 * 能力层：API 管理写动作（v2 §3 features）。
 * 页面只做确认文案与抽屉状态；请求与缓存失效在这里。
 */
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { request } from '../../shared/api/http';
import { ApiKeyRowSchema } from '../../entities/key/schema.gen';
import type { ApiKeyCreated } from '../../entities/key/types';

export interface CreateApiKeyInput {
  role: string;
  quotaMonth?: number;
}

export function useCreateApiKey() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CreateApiKeyInput): Promise<ApiKeyCreated> =>
      ApiKeyRowSchema.parse(await request<unknown>('/v1/keys', {
        method: 'POST',
        json: input.quotaMonth === undefined
          ? { role: input.role }
          : { role: input.role, quota_month: input.quotaMonth },
      })) as ApiKeyCreated,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['keys'] }),
  });
}

export type KeyAction = 'active' | 'disabled' | 'delete';

export interface KeyActionInput {
  action: KeyAction;
  keyId: string;
}

export function useApiKeyAction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ action, keyId }: KeyActionInput): Promise<unknown> =>
      action === 'delete'
        ? request(`/v1/keys/${encodeURIComponent(keyId)}`, { method: 'DELETE' })
        : request(`/v1/keys/${encodeURIComponent(keyId)}`, { method: 'POST', json: { status: action } }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['keys'] }),
  });
}