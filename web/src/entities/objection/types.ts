/** 异议提交/处置的输入形状（非契约返回，手写补充类型）。 */
export interface SubmitObjectionInput {
  reportId: string;
  contactMethod: string;
  contactInfo: string;
  reason: string;
}

export interface HandleObjectionInput {
  id: string;
  status: 'processing' | 'completed';
  reply: string;
}