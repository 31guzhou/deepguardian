/**
 * 能力层：异议提交与处置（v2 §3 features）。
 * 实体层只留查询；写动作和缓存失效在这里。
 */
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { request } from '../../shared/api/http';
import { ObjectionRowSchema } from '../../entities/objection/schema.gen';
import type { ObjectionRow } from '../../entities/objection/types.gen';
import type { HandleObjectionInput, SubmitObjectionInput } from '../../entities/objection/types';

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
