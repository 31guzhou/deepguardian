import { useEffect, useRef, useState } from 'react';
import type { ChangeEvent, DragEvent, KeyboardEvent } from 'react';
import llmService from '../../services/llm';
import type { ChatMessage as LLMChatMessage } from '../../types/llm';
import { PublicShell } from '../../components/AppShell';
import { Section } from '../../design/ui';
import { buildAttachment } from '../../widgets/smart-consult/attachment';
import ChatConversation from '../../widgets/smart-consult/chat-conversation';
import ConsultAside from '../../widgets/smart-consult/consult-aside';
import ConsultHero from '../../widgets/smart-consult/consult-hero';
import { loadCachedMessages, saveMessagesToCache, WELCOME } from '../../widgets/smart-consult/storage';
import type { Attachment, Message } from '../../widgets/smart-consult/types';

export default function SmartConsultPage() {
  const [chatMessages, setChatMessages] = useState<Message[]>(loadCachedMessages());
  const [chatInput, setChatInput] = useState('');
  const [isChatLoading, setIsChatLoading] = useState(false);
  const [consultUnavailable, setConsultUnavailable] = useState(false);
  const chatMessagesRef = useRef<HTMLDivElement>(null);

  // 文件上传状态
  const [pendingAttachment, setPendingAttachment] = useState<Attachment | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '智能咨询 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 保存聊天记录到缓存
  useEffect(() => {
    saveMessagesToCache(chatMessages);
  }, [chatMessages]);

  // 滚动聊天消息到底部
  useEffect(() => {
    if (chatMessagesRef.current) {
      chatMessagesRef.current.scrollTop = chatMessagesRef.current.scrollHeight;
    }
  }, [chatMessages]);

  // 处理文件选择
  const handleFileSelect = async (file: File) => {
    const result = await buildAttachment(file);
    if (!result.attachment) {
      alert(result.error);
      return;
    }
    setPendingAttachment(result.attachment);
  };

  // 点击上传按钮
  const handleUploadClick = () => {
    fileInputRef.current?.click();
  };

  // 文件输入变化
  const handleFileInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFileSelect(file);
    }
    // 清空input，允许重复选择同一文件
    e.target.value = '';
  };

  // 拖拽进入
  const handleDragOver = (e: DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(true);
  };

  // 拖拽离开
  const handleDragLeave = (e: DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
  };

  // 拖拽放下
  const handleDrop = (e: DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);

    const file = e.dataTransfer.files?.[0];
    if (file) {
      handleFileSelect(file);
    }
  };

  // 删除待发送的附件
  const handleRemoveAttachment = () => {
    // base64不需要revoke，直接清空即可
    setPendingAttachment(null);
  };

  // 聊天功能
  const handleSendMessage = async () => {
    const message = chatInput.trim();
    if (consultUnavailable) return;
    if ((message || pendingAttachment) && !isChatLoading) {
      // 构建消息内容：如果没有文字但有附件，自动填充描述
      let messageContent = message;
      if (!messageContent && pendingAttachment) {
        messageContent = pendingAttachment.type === 'image'
          ? `[用户上传了一张图片：${pendingAttachment.name}]`
          : `[用户上传了一个文档：${pendingAttachment.name}]`;
      }

      const newMessage: Message = {
        id: Date.now().toString(),
        text: message, // 保持原始文字（可能为空）
        sender: 'user',
        attachment: pendingAttachment || undefined
      };
      setChatMessages(prev => [...prev, newMessage]);
      setChatInput('');
      setPendingAttachment(null);
      setIsChatLoading(true);

      // 创建一个临时的 AI 消息用于流式更新
      const aiMessageId = (Date.now() + 1).toString();
      const aiReply: Message = {
        id: aiMessageId,
        text: '🤔 正在思考中...',
        sender: 'ai'
      };
      setChatMessages(prev => [...prev, aiReply]);

      try {
        console.log('🚀 开始调用 LLM...');

        // 构建对话历史
        const llmMessages: LLMChatMessage[] = [
          {
            role: 'system',
            content: '你是 DeepGuardian 智能助手，专门为用户提供媒体真伪检测相关的专业咨询服务。你可以帮助用户了解如何检测 AI 生成的图片、视频、音频和文本，解答关于深度伪造（Deepfake）的问题，并提供防骗建议。'
          },
          ...chatMessages.map(msg => ({
            role: msg.sender === 'user' ? 'user' as const : 'assistant' as const,
            content: msg.text || (msg.attachment ? `[附件：${msg.attachment.name}]` : '')
          })),
          {
            role: 'user',
            content: messageContent // 使用构建的消息内容
          }
        ];

        console.log('📤 发送消息:', messageContent);

        // 使用流式响应
        let fullResponse = '';
        for await (const chunk of llmService.chatStream(llmMessages)) {
          fullResponse += chunk;
          setChatMessages(prev =>
            prev.map(msg =>
              msg.id === aiMessageId
                ? { ...msg, text: fullResponse }
                : msg
            )
          );
        }

        // 如果流式响应为空，使用非流式调用作为备选
        if (!fullResponse) {
          console.log('⚠️ 流式响应为空，尝试非流式调用...');
          fullResponse = await llmService.chat(llmMessages);
          setChatMessages(prev =>
            prev.map(msg =>
              msg.id === aiMessageId
                ? { ...msg, text: fullResponse }
                : msg
            )
          );
        }

        console.log('✅ LLM 调用成功，回复长度:', fullResponse.length);
      } catch (error) {
        console.error('❌ LLM 调用失败:', error);
        setConsultUnavailable(true);
        const errorMessage = error instanceof Error ? error.message : '未知错误';
        setChatMessages(prev =>
          prev.map(msg =>
            msg.id === aiMessageId
              ? { ...msg, text: `抱歉，我遇到了一些问题：${errorMessage}。请稍后再试。` }
              : msg
          )
        );
      } finally {
        setIsChatLoading(false);
      }
    }
  };

  const handleChatKeyPress = (e: KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSendMessage();
    }
  };

  const handleQuickQuestion = (question: string) => {
    setChatInput(question);
    setTimeout(() => handleSendMessage(), 100);
  };

  // 清空聊天记录
  const handleClearChat = () => {
    if (window.confirm('确定要清空所有聊天记录吗？')) {
      setChatMessages([{ id: '1', text: WELCOME, sender: 'ai' }]);
      localStorage.removeItem('smart_consult_messages');
    }
  };

  return (
    <PublicShell>
      <ConsultHero />
      <Section>
        <div className="grid gap-10 lg:grid-cols-[minmax(0,1.62fr)_minmax(0,0.78fr)] lg:items-start">
          <ChatConversation
            messages={chatMessages}
            messagesRef={chatMessagesRef}
            onClear={handleClearChat}
            pendingAttachment={pendingAttachment}
            isDragOver={isDragOver}
            chatInput={chatInput}
            isChatLoading={isChatLoading}
            consultUnavailable={consultUnavailable}
            onRetry={() => { setConsultUnavailable(false); }}
            fileInputRef={fileInputRef}
            onUploadClick={handleUploadClick}
            onFileInputChange={handleFileInputChange}
            onRemoveAttachment={handleRemoveAttachment}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onInputChange={setChatInput}
            onKeyPress={handleChatKeyPress}
            onSend={handleSendMessage}
          />
          <ConsultAside onQuickQuestion={handleQuickQuestion} disabled={consultUnavailable} />
        </div>
      </Section>
    </PublicShell>
  );
}