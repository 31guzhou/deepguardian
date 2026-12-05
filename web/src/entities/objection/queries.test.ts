import { describe, it, expect, vi, afterEach } from 'vitest';
import { objectionsQuery } from './queries';

const row = {
  objection_id: 'obj_1',
  report_id: 'rpt_1',
  contact_method: 'email',
  contact_info: 'user@example.com',
  reason: '示例',
  status: 'pending',
  reply: null,
  created_at: '2026-12-05T02:00:00Z',
  handled_at: null,
};

afterEach(() => vi.unstubAllGlobals());

describe('objectionsQuery（I3/I7）', () => {
  it('列表解包并保留服务端状态', async () => {
    vi.stubGlobal('fetch', vi.fn(async () =>
      new Response(JSON.stringify({ code: 0, message: 'ok', data: { items: [row], total: 1 } }), { status: 200 })));
    const items = await objectionsQuery().queryFn!({} as never);
    expect(items).toHaveLength(1);
    expect(items[0].status).toBe('pending');
  });

  it('非法状态值在边界被拒绝', async () => {
    vi.stubGlobal('fetch', vi.fn(async () =>
      new Response(JSON.stringify({ code: 0, message: 'ok', data: { items: [{ ...row, status: 'weird' }], total: 1 } }), { status: 200 })));
    await expect(objectionsQuery().queryFn!({} as never)).rejects.toBeTruthy();
  });
});