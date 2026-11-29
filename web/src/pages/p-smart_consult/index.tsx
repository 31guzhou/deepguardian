import { useEffect, useRef, useState } from 'react';
import type { ChangeEvent, DragEvent, KeyboardEvent } from 'react';
import ReactMarkdown from 'react-markdown';
import type { Components } from 'react-markdown';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Section } from '../../design/ui';
import llmService from '../../services/llm';
import type { ChatMessage as LLMChatMessage } from '../../types/llm';

// 附件接口
interface Attachment {
  type: 'image' | 'document';
  previewUrl?: string;  // 图片预览URL
  name: string;         // 文件名
  mimeType: string;     // MIME类型
}

// 消息接口
interface Message {
  id: string;
  text: string;
  sender: 'user' | 'ai';
  attachment?: Attachment; // 附件（可选）
}

const WELCOME =
  '您好！我是DeepGuardian智能助手，可以为您提供媒体真伪检测相关的专业咨询服务。请问有什么可以帮助您的吗？';

// 从 localStorage 加载缓存的聊天记录
const loadCachedMessages = (): Message[] => {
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
const saveMessagesToCache = (messages: Message[]) => {
  try {
    localStorage.setItem('smart_consult_messages', JSON.stringify(messages));
  } catch (error) {
    console.error('保存聊天记录缓存失败:', error);
  }
};

const QUICK = [
  '如何判断一张图片是否被AI生成？',
  '音频检测的准确率有多高？',
  '什么是深度伪造技术？',
  '如何防范AI换脸诈骗？',
];

const MD: Components = {
  p: ({ children }) => <p className="mb-2.5 last:mb-0">{children}</p>,
  ul: ({ children }) => <ul className="mb-2.5 list-disc space-y-1 pl-4 last:mb-0">{children}</ul>,
  ol: ({ children }) => <ol className="mb-2.5 list-decimal space-y-1 pl-4 last:mb-0">{children}</ol>,
  li: ({ children }) => <li className="pl-0.5">{children}</li>,
  strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
  h3: ({ children }) => <h3 className="mb-2 mt-3 text-[14.5px] font-semibold first:mt-0">{children}</h3>,
  h4: ({ children }) => <h4 className="mb-1.5 mt-3 text-[13.5px] font-semibold first:mt-0">{children}</h4>,
  a: ({ children, href }) => (
    <a href={href} className="underline underline-offset-2">{children}</a>
  ),
  code: ({ className, children }) =>
    className ? (
      <code className={className} style={{ fontFamily: 'var(--dg-font-mono)' }}>{children}</code>
    ) : (
      <code className="border px-1 py-0.5 text-[12px]" style={{ borderColor: 'var(--dg-line)', borderRadius: 2, fontFamily: 'var(--dg-font-mono)' }}>
        {children}
      </code>
    ),
  blockquote: ({ children }) => (
    <blockquote className="my-2 border-l-2 pl-3" style={{ borderColor: 'var(--dg-line-2)', color: 'var(--dg-ink-2)' }}>
      {children}
    </blockquote>
  ),
};

export default function SmartConsultPage() {
  // 聊天状态 - 从缓存加载初始消息
  const [chatMessages, setChatMessages] = useState<Message[]>(loadCachedMessages());
  const [chatInput, setChatInput] = useState('');
  const [isChatLoading, setIsChatLoading] = useState(false);
  const chatMessagesRef = useRef<HTMLDivElement>(null);

  // 文件上传状态
  const [pendingAttachment, setPendingAttachment] = useState<Attachment | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // 设置页面标题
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

  // 文件类型校验
  const ALLOWED_TYPES = {
    image: ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp'],
    document: ['application/pdf', 'application/msword', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']
  };

  // 验证文件类型
  const validateFileType = (file: File): { valid: boolean; type?: 'image' | 'document'; error?: string } => {
    const allAllowedTypes = [...ALLOWED_TYPES.image, ...ALLOWED_TYPES.document];

    if (!allAllowedTypes.includes(file.type)) {
      return { valid: false, error: '不支持的文件类型，仅支持图片(jpg/png/gif/webp)和文档(pdf/doc/docx)' };
    }

    const type = ALLOWED_TYPES.image.includes(file.type) ? 'image' : 'document';
    return { valid: true, type };
  };

  // 图片转base64
  const imageToBase64 = (file: File): Promise<string> => {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as string);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  };

  // 处理文件选择
  const handleFileSelect = async (file: File) => {
    const validation = validateFileType(file);

    if (!validation.valid) {
      alert(validation.error);
      return;
    }

    // 创建附件对象
    const attachment: Attachment = {
      type: validation.type!,
      name: file.name,
      mimeType: file.type
    };

    // 如果是图片，转为base64存储
    if (validation.type === 'image') {
      try {
        const base64 = await imageToBase64(file);
        attachment.previewUrl = base64;
      } catch (error) {
        console.error('图片转换失败:', error);
        alert('图片处理失败，请重试');
        return;
      }
    }

    setPendingAttachment(attachment);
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
      <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap py-12">
          <p className="dg-label">智能咨询 / CONSULT</p>
          <h1 className="dg-display mt-4" style={{ maxWidth: 820, fontSize: 48, lineHeight: 1.1 }}>
            先问清楚，<em>再决定信不信</em>
          </h1>
          <p className="dg-lede mt-5 max-w-[620px]">
            问检测口径、问模态边界、问怎么防骗。助手会把问题拆开解释；但判定结论只认检测接口，
            不认对话——这一点写在右侧的边界里。
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Btn to="/free-detect">直接去检测</Btn>
            <Btn to="/api-doc" variant="ghost">看接口契约</Btn>
          </div>
        </div>
      </section>

      <Section>
        <div className="grid gap-10 lg:grid-cols-[minmax(0,1.62fr)_minmax(0,0.78fr)] lg:items-start">
          {/* 左：对话 */}
          <div className="dg-card flex h-[540px] flex-col lg:h-[660px]">
            <div className="flex items-center justify-between gap-4 border-b px-5 py-3.5" style={{ borderColor: 'var(--dg-line)' }}>
              <div className="flex items-baseline gap-3">
                <h2 className="text-[14.5px] font-semibold">DeepGuardian 智能助手</h2>
                <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
                  {chatMessages.length} 条记录 · 本地缓存
                </span>
              </div>
              <button
                type="button"
                onClick={handleClearChat}
                className="text-[12.5px]"
                style={{ color: 'var(--dg-ink-3)' }}
                title="清空聊天记录"
              >
                清空记录
              </button>
            </div>

            <div
              ref={chatMessagesRef}
              className="flex-1 space-y-5 overflow-y-auto px-5 py-6"
              style={{ background: 'var(--dg-paper)' }}
            >
              {chatMessages.map((message) => {
                const isUser = message.sender === 'user';
                return (
                  <div key={message.id} className={isUser ? 'flex items-start justify-end gap-3' : 'flex items-start gap-3'}>
                    {!isUser ? (
                      <span
                        className="dg-num mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center border text-[9px]"
                        style={{ borderColor: 'var(--dg-line-2)', background: 'var(--dg-surface)', color: 'var(--dg-ink-3)', borderRadius: 2 }}
                      >
                        DG
                      </span>
                    ) : null}

                    <div
                      className="max-w-[76%] px-4 py-3 text-[14px] leading-[1.7]"
                      style={isUser
                        ? { background: 'var(--dg-ink)', color: '#fff', borderRadius: 2 }
                        : { background: 'var(--dg-surface)', border: '1px solid var(--dg-line)', borderRadius: 2 }}
                    >
                      {message.attachment ? (
                        <div className="mb-2">
                          {message.attachment.type === 'image' && message.attachment.previewUrl ? (
                            <img
                              src={message.attachment.previewUrl}
                              alt={message.attachment.name}
                              className="max-h-52 max-w-full"
                              style={{ borderRadius: 2 }}
                            />
                          ) : (
                            <div
                              className="flex items-center gap-2 border px-2.5 py-1.5 text-[12px]"
                              style={{
                                borderColor: isUser ? 'rgba(255,255,255,0.3)' : 'var(--dg-line)',
                                borderRadius: 2,
                              }}
                            >
                              <span className="dg-num text-[10px]" style={{ color: isUser ? '#cfd3d9' : 'var(--dg-ink-3)' }}>
                                {message.attachment.mimeType === 'application/pdf' ? 'PDF' : 'DOC'}
                              </span>
                              <span className="dg-num truncate text-[11.5px]">{message.attachment.name}</span>
                            </div>
                          )}
                        </div>
                      ) : null}

                      {isUser ? (
                        message.text ? <p className="whitespace-pre-wrap">{message.text}</p> : null
                      ) : (
                        <div>
                          <ReactMarkdown components={MD}>{message.text}</ReactMarkdown>
                        </div>
                      )}
                    </div>

                    {isUser ? (
                      <span
                        className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center border text-[10px]"
                        style={{ borderColor: 'var(--dg-line-2)', background: 'var(--dg-surface)', color: 'var(--dg-ink-2)', borderRadius: 2 }}
                      >
                        你
                      </span>
                    ) : null}
                  </div>
                );
              })}
            </div>

            <div className="border-t px-5 py-4" style={{ borderColor: 'var(--dg-line)' }}>
              {pendingAttachment ? (
                <div
                  className="mb-3 flex items-center justify-between gap-3 border px-3 py-2"
                  style={{ borderColor: 'var(--dg-line-2)', background: 'var(--dg-surface-2)', borderRadius: 2 }}
                >
                  <div className="flex min-w-0 items-center gap-3">
                    {pendingAttachment.type === 'image' && pendingAttachment.previewUrl ? (
                      <img src={pendingAttachment.previewUrl} alt={pendingAttachment.name} className="h-9 w-9 object-cover" style={{ borderRadius: 2 }} />
                    ) : (
                      <span className="dg-num text-[10px]" style={{ color: 'var(--dg-ink-3)' }}>
                        {pendingAttachment.mimeType === 'application/pdf' ? 'PDF' : 'DOC'}
                      </span>
                    )}
                    <span className="dg-num truncate text-[11.5px]">{pendingAttachment.name}</span>
                  </div>
                  <button
                    type="button"
                    onClick={handleRemoveAttachment}
                    className="shrink-0 text-[12px]"
                    style={{ color: 'var(--dg-ink-3)' }}
                    title="删除附件"
                  >
                    移除
                  </button>
                </div>
              ) : null}

              <div
                className="flex items-stretch gap-2"
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                style={isDragOver ? { outline: '1px dashed var(--dg-ink)', outlineOffset: 4 } : undefined}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.gif,.webp,.pdf,.doc,.docx"
                  onChange={handleFileInputChange}
                  className="hidden"
                />
                <button
                  type="button"
                  onClick={handleUploadClick}
                  className="dg-btn dg-btn--ghost dg-btn--sm shrink-0"
                  title="上传文件"
                >
                  附件
                </button>
                <input
                  type="text"
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  onKeyPress={handleChatKeyPress}
                  placeholder={isDragOver ? '松开鼠标上传文件...' : '请输入您的问题...'}
                  className="w-full flex-1 border bg-white px-3 py-2.5 text-[14px] outline-none"
                  style={{ borderColor: 'var(--dg-line-2)', borderRadius: 2 }}
                />
                <Btn
                  onClick={handleSendMessage}
                  disabled={(!chatInput.trim() && !pendingAttachment) || isChatLoading}
                  size="sm"
                  className="shrink-0"
                >
                  {isChatLoading ? '回复中…' : '发送'}
                </Btn>
              </div>

              <p className="dg-small mt-2.5">
                附件支持 jpg / png / gif / webp / pdf / doc / docx；Enter 发送，记录只存在本浏览器。
              </p>
            </div>
          </div>

          {/* 右：说明 */}
          <aside>
            <div className="dg-label">这个助手能回答什么</div>
            <div className="mt-3 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
              {[
                ['检测口径', '判定三态、置信度、通道分数分别是什么意思'],
                ['模态边界', '图像 / 视频 / 音频 / 文本 / 深度伪造各自能做到哪一步'],
                ['材料处理', '本地化部署与“材料不出域”的具体含义'],
                ['防骗常识', 'AI 换脸、语音克隆、伪造票据的常见破绽'],
              ].map(([k, v]) => (
                <div key={k} className="border-b py-3" style={{ borderColor: 'var(--dg-line)' }}>
                  <div className="text-[13px] font-medium">{k}</div>
                  <p className="dg-small mt-1">{v}</p>
                </div>
              ))}
            </div>

            <div className="dg-label mt-8">可以这样问</div>
            <div className="mt-3 flex flex-col gap-2">
              {QUICK.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => handleQuickQuestion(q)}
                  className="border px-3 py-2 text-left text-[12.5px] transition-colors"
                  style={{ borderColor: 'var(--dg-line)', borderRadius: 2, color: 'var(--dg-ink-2)' }}
                >
                  {q}
                </button>
              ))}
            </div>

            <div className="mt-8">
              <Honesty>
                对话由大模型生成，可能出错或不完整；涉及真假判定一律以检测接口返回的结论与证据为准。
                阈值未完成生产标定（calibrated = false），回复中的精度表述不构成承诺。
              </Honesty>
            </div>

            <div className="mt-6 border-t pt-4" style={{ borderColor: 'var(--dg-line)' }}>
              <p className="dg-small">
                聊天记录保存在本浏览器 localStorage（键名 smart_consult_messages），点“清空记录”会同时删除本地缓存；
                对话内容会发送到大模型服务处理。
              </p>
            </div>
          </aside>
        </div>
      </Section>
    </PublicShell>
  );
}
