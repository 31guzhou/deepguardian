import { queryOptions } from '@tanstack/react-query';
import { z } from 'zod';
import { request } from '../../shared/api/http';
import { TaskRowSchema } from './schema.gen';
import type { TaskRow } from './types.gen';

const TaskListSchema = z.object({
  items: z.array(TaskRowSchema),
  total: z.number(),
});

/** 检测任务列表（v2 §5.3）：页面不再自建 loading/error 副本。 */
export const tasksQuery = (limit = 10) =>
  queryOptions({
    queryKey: ['tasks', limit],
    queryFn: async (): Promise<TaskRow[]> =>
      TaskListSchema.parse(await request<unknown>(`/v1/tasks?limit=${limit}`)).items as TaskRow[],
    staleTime: 0,
    gcTime: 5 * 60_000,
  });