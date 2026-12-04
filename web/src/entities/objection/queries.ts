import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query';
import { z } from 'zod';
import { request } from '../../shared/api/http';
import { ObjectionRowSchema } from './schema.gen';
import type { ObjectionRow } from './types.gen';

const ObjectionListSchema = z.object({
  items: z.array(ObjectionRowSchema),
  total: z.number(),
});

/** 异议列表（v2 §5.3）：staleTime 0，提交/处置后立即失效。 */
export const objectionsQuery = () =>
  queryOptions({
    queryKey: ['objections'],
    queryFn: async (): Promise<ObjectionRow[]> =>
      ObjectionListSchema.parse(await request<unknown>('/v1/objections?limit=200')).items as ObjectionRow[],
    staleTime: 0,
    gcTime: 5 * 60_000,
  });

export interface SubmitObjectionInput {
  reportId: string;
  contactMethod: string;
  contactInfo: string;
  reason: string;
}

function invalidate(queryClient: ReturnType<typeof useQueryClient>): void {
  void queryClient.invalidateQueries({ queryKey: ['objections'] });
}

export function useSubmitObjection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: SubmitObjectionInput): Promise<ObjectionRow> =>
      ObjectionRowSchema.parse(await request<unknown>('/v1/objection', {
        method: 'POST',
        json: {
          report_id: input.reportId.trim(),
          contact_method: input.contactMethod,
          contact_info: input.contactInfo.trim(),
          reason: input.reason.trim(),
        },
      })) as ObjectionRow,
    onSuccess: () => invalidate(queryClient),
  });
}

export interface HandleObjectionInput {
  id: string;
  status: 'processing' | 'completed';
  reply: string;
}

export function useHandleObjection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: HandleObjectionInput): Promise<ObjectionRow> =>
      ObjectionRowSchema.parse(await request<unknown>(`/v1/objection/${encodeURIComponent(input.id)}`, {
        method: 'POST',
        json: { status: input.status, reply: input.reply.trim() || null },
      })) as ObjectionRow,
    onSuccess: () => invalidate(queryClient),
  });
}