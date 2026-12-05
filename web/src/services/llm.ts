/**
 * 智能咨询 LLM 服务封装。
 * 前端不直连第三方模型：统一 POST 同源 /v1/consult，密钥留在网关侧。
 * （VITE_ 变量会原样打进 dist，因此这里不读取任何 VITE_LLM_*。）
 */

import { apiUrl, newRequestId } from '../shared/api/http';
import type { ChatMessage } from '../types/llm';

interface ConsultConfig {
  model: string;
  temperature?: number;
  maxTokens?: number;
}

interface ConsultBody {
  model: string;
  messages: ChatMessage[];
  temperature: number;
  max_tokens: number;
  stream: boolean;
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return typeof value === 'object' && value !== null ? (value as Record<string, unknown>) : null;
}

function readString(record: Record<string, unknown> | null, key: string): string | null {
  const value = record?.[key];
  return typeof value === 'string' ? value : null;
}

/** 兼容 {code,data:{content}} 与 OpenAI choices[0].delta / choices[0].message.content。 */
function extractContent(raw: unknown): string | null {
  const root = asRecord(raw);
  if (!root) return null;
  const wrapped = readString(asRecord(root.data), 'content');
  if (wrapped !== null) return wrapped;
  const choices = root.choices;
  const first = asRecord(Array.isArray(choices) ? choices[0] : null);
  if (!first) return null;
  return readString(asRecord(first.delta), 'content') ?? readString(asRecord(first.message), 'content');
}

class LLMService {
  private readonly config: Required<ConsultConfig>;

  constructor(config: ConsultConfig) {
    this.config = {
      model: config.model,
      temperature: config.temperature ?? 0.7,
      maxTokens: config.maxTokens ?? 2000,
    };
  }

  private async post(messages: ChatMessage[], stream: boolean): Promise<Response> {
    const body: ConsultBody = {
      model: this.config.model,
      messages,
      temperature: this.config.temperature,
      max_tokens: this.config.maxTokens,
      stream,
    };
    const response = await fetch(apiUrl('/v1/consult'), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Request-Id': newRequestId(),
      },
      body: JSON.stringify(body),
    });
    if (!response.ok) {
      throw new Error(
        response.status === 404 || response.status === 501
          ? `智能咨询后端未接入（POST /v1/consult 返回 ${response.status}）`
          : `智能咨询请求失败（HTTP ${response.status}）`,
      );
    }
    return response;
  }

  /** 非流式：兼容 {code,data:{content}} 与 OpenAI choices[0].message.content。 */
  async chat(messages: ChatMessage[]): Promise<string> {
    const response = await this.post(messages, false);
    const text = await response.text();
    let parsed: unknown;
    try {
      parsed = JSON.parse(text);
    } catch {
      throw new Error('智能咨询返回非 JSON');
    }
    const content = extractContent(parsed);
    if (content === null) throw new Error('智能咨询返回数据格式错误');
    return content;
  }

  /** 流式：SSE `data: {...}` 逐块；也接受整段 JSON 包裹 {code,data:{content}}。 */
  async *chatStream(messages: ChatMessage[]): AsyncGenerator<string, void, unknown> {
    const response = await this.post(messages, true);
    const reader = response.body?.getReader();
    if (!reader) throw new Error('智能咨询响应流不可读');

    const decoder = new TextDecoder();
    let buffer = '';
    const consume = (line: string): string | null => {
      const trimmed = line.trim();
      if (!trimmed || trimmed === 'data: [DONE]') return null;
      const payload = trimmed.startsWith('data:') ? trimmed.slice(5).trim() : trimmed;
      if (!payload.startsWith('{')) return null;
      try {
        return extractContent(JSON.parse(payload) as unknown);
      } catch (error) {
        console.warn('智能咨询流式响应解析失败:', trimmed, error);
        return null;
      }
    };

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() ?? '';
      for (const line of lines) {
        const content = consume(line);
        if (content !== null) yield content;
      }
    }
    const tail = consume(buffer);
    if (tail !== null) yield tail;
  }
}

// 默认实例：模型名由前端固定声明，实际路由与密钥都在网关侧。
const llmService = new LLMService({
  model: 'qwen3-32b',
  temperature: 0.7,
  maxTokens: 2000,
});

export default llmService;
export { LLMService };