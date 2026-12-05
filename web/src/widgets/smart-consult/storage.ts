import type { Message } from './types';

export const WELCOME =
  '您好！我是DeepGuardian智能助手，可以为您提供媒体真伪检测相关的专业咨询服务。请问有什么可以帮助您的吗？';

// 从 localStorage 加载缓存的聊天记录
export const loadCachedMessages = (): Message[] => {
  try {
    const cached = localStorage.getItem('smart_consult_messages');
    if (cached) {
      const messages = JSON.parse(cached);
      // 确保至少有一条欢迎消息
      if (messages.length > 0) {
        return messages;
      }
    }
  } catch (error) {
    console.error('加载聊天记录缓存失败:', error);
  }
  // 返回默认欢迎消息
  return [{ id: '1', text: WELCOME, sender: 'ai' }];
};

// 保存聊天记录到 localStorage
export const saveMessagesToCache = (messages: Message[]) => {
  try {
    localStorage.setItem('smart_consult_messages', JSON.stringify(messages));
  } catch (error) {
    console.error('保存聊天记录缓存失败:', error);
  }
};