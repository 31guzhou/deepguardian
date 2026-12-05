/** 异议行的展示映射（只做展示，不参与状态机）。 */
export type ObjectionTone = 'forged' | 'suspect' | 'clear' | 'muted';

export const STATUS_TEXT: Record<'pending' | 'processing' | 'completed', string> = {
  pending: '待处理',
  processing: '处理中',
  completed: '已完成',
};

export const STATUS_TONE: Record<'pending' | 'processing' | 'completed', ObjectionTone> = {
  pending: 'muted',
  processing: 'suspect',
  completed: 'clear',
};

export const CONTACT_LABEL: Record<string, string> = {
  email: '邮箱',
  phone: '电话',
  both: '邮箱和电话',
};

export const CONTACT_OPTIONS = [
  { value: '', label: '请选择联系方式' },
  { value: 'email', label: '邮箱' },
  { value: 'phone', label: '电话' },
  { value: 'both', label: '邮箱和电话' },
];