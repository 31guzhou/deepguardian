import type { ChangeEvent, DragEvent, KeyboardEvent, RefObject } from 'react';
import ReactMarkdown from 'react-markdown';
import type { Components } from 'react-markdown';
import { Btn } from '../../design/ui';
import type { Attachment, Message } from './types';

interface Props {
  messages: Message[];
  messagesRef: RefObject<HTMLDivElement | null>;
  onClear: () => void;
  pendingAttachment: Attachment | null;
  isDragOver: boolean;
  chatInput: string;
  isChatLoading: boolean;
  consultUnavailable: boolean;
  onRetry: () => void;
  fileInputRef: RefObject<HTMLInputElement | null>;
  onUploadClick: () => void;
  onFileInputChange: (e: ChangeEvent<HTMLInputElement>) => void;
  onRemoveAttachment: () => void;
  onDragOver: (e: DragEvent) => void;
  onDragLeave: (e: DragEvent) => void;
  onDrop: (e: DragEvent) => void;
  onInputChange: (value: string) => void;
  onKeyPress: (e: KeyboardEvent) => void;
  onSend: () => void;
}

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

export default function ChatConversation({
  messages,
  messagesRef,
  onClear,
  pendingAttachment,
  isDragOver,
  chatInput,
  isChatLoading,
  consultUnavailable,
  onRetry,
  fileInputRef,
  onUploadClick,
  onFileInputChange,
  onRemoveAttachment,
  onDragOver,
  onDragLeave,
  onDrop,
  onInputChange,
  onKeyPress,
  onSend,
}: Props) {
  return (
    <div className="dg-card flex h-[540px] flex-col lg:h-[660px]">
      <div className="flex items-center justify-between gap-4 border-b px-5 py-3.5" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="flex items-baseline gap-3">
          <h2 className="text-[14.5px] font-semibold">DeepGuardian 智能助手</h2>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
            {messages.length} 条记录 · 本地缓存
          </span>
        </div>
        <button
          type="button"
          onClick={onClear}
          className="text-[12.5px]"
          style={{ color: 'var(--dg-ink-3)' }}
          title="清空聊天记录"
        >
          清空记录
        </button>
      </div>

      <div
        ref={messagesRef}
        className="flex-1 space-y-5 overflow-y-auto px-5 py-6"
        style={{ background: 'var(--dg-paper)' }}
      >
        {messages.map((message) => {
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
                  ? { background: 'var(--dg-ink)', color: 'var(--dg-c-fff)', borderRadius: 2 }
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
                        <span className="dg-num text-[10px]" style={{ color: isUser ? 'var(--dg-c-cfd3d9)' : 'var(--dg-ink-3)' }}>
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
        {consultUnavailable ? (
          <div
            role="status"
            className="mb-3 flex items-center justify-between gap-3 border px-3 py-2 text-[12.5px]"
            style={{ borderColor: 'var(--dg-line-2)', background: 'var(--dg-surface-2)', borderRadius: 2 }}
          >
            <span>智能咨询后端未接入（/v1/consult 未实现）：消息不会发送给任何第三方。</span>
            <button
              type="button"
              onClick={onRetry}
              className="shrink-0 text-[12px]"
              style={{ color: 'var(--dg-ink-3)' }}
            >
              重试
            </button>
          </div>
        ) : null}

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
              onClick={onRemoveAttachment}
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
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
          onDrop={onDrop}
          style={isDragOver ? { outline: '1px dashed var(--dg-ink)', outlineOffset: 4 } : undefined}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.gif,.webp,.pdf,.doc,.docx"
            onChange={onFileInputChange}
            className="hidden"
          />
          <button
            type="button"
            onClick={onUploadClick}
            className="dg-btn dg-btn--ghost dg-btn--sm shrink-0"
            title="上传文件"
          >
            附件
          </button>
          <input
            type="text"
            value={chatInput}
            onChange={(e) => onInputChange(e.target.value)}
            onKeyPress={onKeyPress}
            placeholder={isDragOver ? '松开鼠标上传文件...' : '请输入您的问题...'}
            disabled={consultUnavailable}
            className="w-full flex-1 border bg-white px-3 py-2.5 text-[14px] outline-none"
            style={{ borderColor: 'var(--dg-line-2)', borderRadius: 2 }}
          />
          <Btn
            onClick={onSend}
            disabled={(!chatInput.trim() && !pendingAttachment) || isChatLoading || consultUnavailable}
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
  );
}