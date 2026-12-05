import { describe, it, expect } from 'vitest';
import { toObjectionStatus, allowedActions, canSubmit } from './model';
import type { ObjectionRow } from './types.gen';

const row = (patch: Partial<ObjectionRow>): ObjectionRow => ({
  objection_id: 'obj_1',
  report_id: 'rpt_1',
  status: 'pending',
  ...patch,
});

describe('异议状态机（I7）', () => {
  it('pending → 允许 startProcessing/complete', () => {
    const status = toObjectionStatus(row({ status: 'pending' }));
    expect(status).toEqual({ s: 'pending' });
    expect(allowedActions(status!)).toEqual(['startProcessing', 'complete']);
  });

  it('processing → 只允许 complete', () => {
    const status = toObjectionStatus(row({ status: 'processing', handled_at: '2026-12-05T02:00:00Z' }));
    expect(status).toEqual({ s: 'processing', handledAt: '2026-12-05T02:00:00Z' });
    expect(canSubmit(status!, 'startProcessing')).toBe(false);
    expect(canSubmit(status!, 'complete')).toBe(true);
  });

  it('completed 必须有 reply 与 handled_at，否则判为非法数据', () => {
    expect(toObjectionStatus(row({ status: 'completed', reply: null, handled_at: null }))).toBeNull();
    expect(
      toObjectionStatus(row({ status: 'completed', reply: '已复核', handled_at: '2026-12-05T03:00:00Z' })),
    ).toEqual({ s: 'completed', reply: '已复核', handledAt: '2026-12-05T03:00:00Z' });
  });

  it('completed 无可用动作', () => {
    const status = toObjectionStatus(
      row({ status: 'completed', reply: '已复核', handled_at: '2026-12-05T03:00:00Z' }),
    );
    expect(allowedActions(status!)).toEqual([]);
  });
});