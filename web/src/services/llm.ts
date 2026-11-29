/**
 * LLM 服务封装
 * 支持 OpenAI 兼容格式的 API 调用
 */

import type { ChatMessage, LLMConfig, LLMResponse, StreamChunk } from '../types/llm';

class LLMService {
  private config: LLMConfig;

  constructor(config: LLMConfig) {
    this.config = {
      temperature: 0.7,
      maxTokens: 2000,
      stream: false,
      ...config,
    };
  }

  /**
   * 发送聊天请求（非流式）
   */
  async chat(messages: ChatMessage[]): Promise<string> {
    try {
      const response = await fetch(`${this.config.baseURL}/chat/completions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${this.config.apiKey}`,
        },
        body: JSON.stringify({
          model: this.config.model,
          messages,
          temperature: this.config.temperature,
          max_tokens: this.config.maxTokens,
          stream: false,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`LLM API 请求失败: ${response.status} ${errorText}`);
      }

      const data: LLMResponse = await response.json();
      
      if (!data.choices || data.choices.length === 0) {
        throw new Error('LLM API 返回数据格式错误');
      }

      return data.choices[0].message.content;
    } catch (error) {
      console.error('LLM 调用错误:', error);
      throw error;
    }
  }

  /**
   * 发送聊天请求（流式）
   */
  async *chatStream(messages: ChatMessage[]): AsyncGenerator<string, void, unknown> {
    try {
      console.log('📡 发起流式请求...');
      
      const response = await fetch(`${this.config.baseURL}/chat/completions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${this.config.apiKey}`,
        },
        body: JSON.stringify({
          model: this.config.model,
          messages,
          temperature: this.config.temperature,
          max_tokens: this.config.maxTokens,
          stream: true,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`LLM API 请求失败: ${response.status} ${errorText}`);
      }

      console.log('✅ 流式连接建立成功');

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('无法读取响应流');
      }

      const decoder = new TextDecoder();
      let buffer = '';
      let chunkCount = 0;

      while (true) {
        const { done, value } = await reader.read();
        
        if (done) {
          console.log(`📊 流式响应完成，共收到 ${chunkCount} 个数据块`);
          break;
        }

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          const trimmedLine = line.trim();
          if (!trimmedLine || trimmedLine === 'data: [DONE]') continue;
          
          if (trimmedLine.startsWith('data: ')) {
            try {
              const jsonStr = trimmedLine.slice(6);
              const chunk: StreamChunk = JSON.parse(jsonStr);
              
              if (chunk.choices && chunk.choices[0]?.delta?.content) {
                const content = chunk.choices[0].delta.content;
                chunkCount++;
                console.log(`✨ [${chunkCount}] 收到内容:`, content);
                yield content;
              }
            } catch (e) {
              console.warn('⚠️ 解析流式响应失败:', trimmedLine, e);
            }
          }
        }
      }
    } catch (error) {
      console.error('❌ LLM 流式调用错误:', error);
      throw error;
    }
  }
}

// 创建默认实例
const config = {
  apiKey: import.meta.env.VITE_LLM_API_KEY || '',
  baseURL: import.meta.env.VITE_LLM_API_BASE_URL || '',
  model: import.meta.env.VITE_LLM_MODEL || 'qwen3-32b',
  temperature: 0.7,
  maxTokens: 2000,
};

// 调试日志
console.log('🤖 LLM Service 配置:', {
  apiKey: config.apiKey ? `${config.apiKey.slice(0, 10)}...` : '未配置',
  baseURL: config.baseURL || '未配置',
  model: config.model,
});

const llmService = new LLMService(config);

export default llmService;
export { LLMService };
