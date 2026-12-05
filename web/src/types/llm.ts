/**
 * 智能咨询消息类型（LLM 调用已收口到 services/llm.ts → 同源 /v1/consult，
 * 不再有前端直连 provider 的 config/response/chunk 类型）。
 */

export interface ChatMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}
