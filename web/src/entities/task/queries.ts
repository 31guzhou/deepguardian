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

/**
 * 列表 + 活动行单条刷新（司法检测）：未完成任务用 GET /v1/task/{id} 补最新状态。
 * 单条失败不覆盖列表（保留列表返回的原行）。
 */
export const taskListWithDetailsQuery = (limit = 50) =>
  queryOptions({
    queryKey: ['tasks', limit, 'with-details'],
    queryFn: async (): Promise<TaskRow[]> => {
      const items = TaskListSchema.parse(await request<unknown>(`/v1/tasks?limit=${limit}`)).items as TaskRow[];
      const active = items.filter((row) => row.status !== 'done' && row.status !== 'failed');
      const details = await Promise.all(
        active.map(async (row) => {
          try {
            return TaskRowSchema.parse(await request<unknown>(`/v1/task/${encodeURIComponent(row.task_id)}`)) as TaskRow;
          } catch {
            return row;
          }
        }),
      );
      const byId = new Map(details.map((row) => [row.task_id, row]));
      return items.map((row) => byId.get(row.task_id) ?? row);
    },
    staleTime: 0,
    gcTime: 5 * 60_000,
  });