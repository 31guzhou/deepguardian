/**
 * 异议状态机（v2 I7）：UI 只读服务端状态，非法状态不可表示。
 * 后端约束：pending → processing → completed；completed 必须有 reply。
 */
import type { ObjectionRow } from './types.gen';

export type ObjectionStatus =
  | { s: 'pending' }
  | { s: 'processing'; handledAt: string }
  | { s: 'completed'; reply: string; handledAt: string };

export type ObjectionAction = 'startProcessing' | 'complete';

export const ALLOWED_ACTIONS: Record<ObjectionStatus['s'], readonly ObjectionAction[]> = {
  pending: ['startProcessing', 'complete'],
  processing: ['complete'],
  completed: [],
};

/** 服务端行 → 状态机；completed 缺 reply/handled_at 属非法数据，返回 null 由 UI 报错。 */
export function toObjectionStatus(row: ObjectionRow): ObjectionStatus | null {
  const status = row.status;
  if (status === 'pending') return { s: 'pending' };
  if (status === 'processing') {
    if (!row.handled_at) return null;
    return { s: 'processing', handledAt: row.handled_at };
  }
  if (status === 'completed') {
    if (!row.reply || !row.handled_at) return null;
    return { s: 'completed', reply: row.reply, handledAt: row.handled_at };
  }
  return null;
}

export function allowedActions(status: ObjectionStatus): readonly ObjectionAction[] {
  return ALLOWED_ACTIONS[status.s];
}

/** 提交前校验：动作必须由当前状态推导，页面不得自行判断。 */
export function canSubmit(status: ObjectionStatus, action: ObjectionAction): boolean {
  return allowedActions(status).includes(action);
}