import { describe, it, expect, vi, afterEach } from 'vitest';
import { taskListWithDetailsQuery } from './queries';

const envelope = (data: unknown, status = 200) =>
  new Response(JSON.stringify({ code: 0, message: 'ok', data }), { status });

const active = {
  task_id: 'tsk_active',
  status: 'running',
  content_type: 'image',
  created_at: '2026-12-05T01:00:00Z',
  report_id: null,
};
const done = {
  task_id: 'tsk_done',
  status: 'done',
  content_type: 'image',
  created_at: '2026-12-05T00:00:00Z',
  report_id: 'rpt_done',
};

afterEach(() => vi.unstubAllGlobals());

describe('taskListWithDetailsQuery（I2）', () => {
  it('活动行用 GET /v1/task/{id} 补状态，单条详情失败不覆盖列表', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).includes('/v1/task/tsk_active')) {
        return envelope({ ...active, status: 'done', finished_at: '2026-12-05T02:00:00Z' });
      }
      return envelope({ items: [active, done], total: 2 });
    }));

    const rows = await taskListWithDetailsQuery(50).queryFn!({} as never);
    expect((rows as Array<{ task_id: string; status: string }>).map((row) => row.task_id)).toEqual(['tsk_active', 'tsk_done']);
    expect((rows as Array<{ task_id: string; status: string }>)[0].status).toBe('done');
  });

  it('单条详情 500 时保留列表原行', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).includes('/v1/task/')) return envelope({ error: 'boom' }, 500);
      return envelope({ items: [active], total: 1 });
    }));

    const rows = await taskListWithDetailsQuery(50).queryFn!({} as never);
    expect((rows as Array<{ status: string }>)[0].status).toBe('running');
  });
});