
import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import styles from './styles.module.css';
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
  return [{
    id: '1',
    text: '您好！我是DeepGuardian智能助手，可以为您提供媒体真伪检测相关的专业咨询服务。请问有什么可以帮助您的吗？',
    sender: 'ai'
  }];
};

// 保存聊天记录到 localStorage
const saveMessagesToCache = (messages: Message[]) => {
  try {
    localStorage.setItem('smart_consult_messages', JSON.stringify(messages));
  } catch (error) {
    console.error('保存聊天记录缓存失败:', error);
  }
};

const SmartConsultPage: React.FC = () => {
  const navigate = useNavigate();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  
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

  // 移动端菜单切换
  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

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
  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFileSelect(file);
    }
    // 清空input，允许重复选择同一文件
    e.target.value = '';
  };

  // 拖拽进入
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(true);
  };

  // 拖拽离开
  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
  };

  // 拖拽放下
  const handleDrop = (e: React.DragEvent) => {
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

  const handleChatKeyPress = (e: React.KeyboardEvent) => {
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
      const defaultMessage: Message = {
        id: '1',
        text: '您好！我是DeepGuardian智能助手，可以为您提供媒体真伪检测相关的专业咨询服务。请问有什么可以帮助您的吗？',
        sender: 'ai'
      };
      setChatMessages([defaultMessage]);
      localStorage.removeItem('smart_consult_messages');
    }
  };

  return (
    <div className={styles.pageWrapper}>
      {/* 顶部导航栏 */}
      <header className="fixed top-0 left-0 right-0 bg-white shadow-sm z-50 h-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            {/* Logo */}
            <div className="flex items-center">
              <div className="flex-shrink-0">
                <div className="flex items-center space-x-3">
                  <div className="w-8 h-8 bg-gradient-to-br from-primary to-secondary rounded-lg flex items-center justify-center">
                    <i className="fas fa-shield-alt text-white text-sm"></i>
                  </div>
                  <span className="text-xl font-bold text-text-primary">DeepGuardian</span>
                </div>
              </div>
            </div>
            
            {/* 主导航菜单 */}
            <nav className="hidden md:flex items-center space-x-8">
              <Link to="/home" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>首页</Link>
              <Link to="/free-detect" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>免费检测</Link>
              <Link to="/smart-consult" className="text-primary font-medium border-b-2 border-primary py-1">智能咨询</Link>
              <Link to="/solution" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>解决方案</Link>
              <Link to="/tech-adv" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>技术优势</Link>
              <Link to="/pricing" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>定价</Link>
              <Link to="/api-doc" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>API文档</Link>
              <Link to="/about-us" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>关于我们</Link>
            </nav>
            
            {/* 用户操作区 */}
            <div className="flex items-center space-x-4">
              <button className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100 transition-colors">
                <i className="fas fa-search"></i>
              </button>
              <Link to="/login" className={`text-text-secondary hover:text-primary ${styles.navLink}`}>登录</Link>
              <Link to="/register" className={`${styles.btnPrimary} text-white px-4 py-2 rounded-lg font-medium`}>注册</Link>
            </div>
            
            {/* 移动端菜单按钮 */}
            <button 
              onClick={handleMobileMenuToggle}
              className="md:hidden p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100"
            >
              <i className="fas fa-bars"></i>
            </button>
          </div>
        </div>
      </header>

      {/* 左侧菜单 */}
      <aside className={`fixed left-0 top-16 bottom-0 w-60 bg-white shadow-sm z-40 transform transition-transform duration-300 ${isMobileMenuOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'}`}>
        <div className="p-4">
          <nav className="space-y-2">
            <Link to="/home" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-home w-5"></i>
              <span>首页</span>
            </Link>
            <Link to="/free-detect" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-search w-5"></i>
              <span>免费检测</span>
            </Link>
            <Link to="/smart-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg bg-primary/10 text-primary font-medium">
              <i className="fas fa-comments w-5"></i>
              <span>智能咨询</span>
            </Link>
            <Link to="/enterprise-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-building w-5"></i>
              <span>企业方案</span>
            </Link>
            <Link to="/judicial-detect" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-balance-scale w-5"></i>
              <span>司法检测</span>
            </Link>
            <Link to="/user-center" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-user w-5"></i>
              <span>个人中心</span>
            </Link>
            <Link to="/api-manage" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-code w-5"></i>
              <span>API管理</span>
            </Link>
          </nav>
        </div>
      </aside>

      {/* 主内容区 */}
      <main className="ml-60 mt-16 min-h-screen">
        {/* 页面头部 */}
        <section className="bg-white border-b border-border-light px-6 py-4">
          <div className="max-w-6xl mx-auto">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-2xl font-bold text-text-primary">智能咨询</h1>
                <nav className="text-sm text-text-secondary mt-1">
                  <Link to="/home" className="hover:text-primary">首页</Link>
                  <span className="mx-2">/</span>
                  <span>智能咨询</span>
                </nav>
              </div>
            </div>
          </div>
        </section>

        {/* 智能咨询内容 */}
        <div className="max-w-6xl mx-auto px-6 py-8 h-[calc(100vh-140px)]">
          <div className="bg-white rounded-2xl shadow-card p-8 h-full flex flex-col">
            {/* 标题区 - 固定 */}
            <div className="mb-4 flex items-center justify-between flex-shrink-0">
              <div>
                <h3 className="text-xl font-bold text-text-primary mb-2">DeepGuardian 智能助手</h3>
                <p className="text-text-secondary">与AI助手对话，获取媒体真伪检测相关的专业咨询服务</p>
              </div>
              <button
                onClick={handleClearChat}
                className="px-4 py-2 text-sm text-danger hover:bg-danger/10 rounded-lg transition-colors flex items-center space-x-2"
                title="清空聊天记录"
              >
                <i className="fas fa-trash-alt"></i>
                <span>清空记录</span>
              </button>
            </div>
            
            {/* 聊天消息区域 - flex-1 撑满 */}
            <div 
              ref={chatMessagesRef}
              className={`${styles.chatContainer} rounded-xl p-6 flex-1 min-h-0 overflow-y-auto space-y-4 mb-4`}
            >
              {chatMessages.map((message) => (
                <div 
                  key={message.id}
                  className={message.sender === 'user' ? 'flex items-start justify-end space-x-3' : 'flex items-start space-x-3'}
                >
                  {message.sender === 'user' ? (
                    <>
                      <div className={`${styles.userMessage} ${styles.messageBubble} rounded-lg px-4 py-3 shadow-sm text-white`}>
                        {/* 附件显示 */}
                        {message.attachment && (
                          <div className="mb-2">
                            {message.attachment.type === 'image' && message.attachment.previewUrl ? (
                              <img 
                                src={message.attachment.previewUrl} 
                                alt={message.attachment.name}
                                className="max-w-xs rounded-lg"
                              />
                            ) : (
                              <div className="flex items-center space-x-2 bg-white/20 rounded px-3 py-2">
                                <i className={`fas ${
                                  message.attachment.mimeType === 'application/pdf' ? 'fa-file-pdf' :
                                  'fa-file-word'
                                } text-lg`}></i>
                                <span className="text-sm">{message.attachment.name}</span>
                              </div>
                            )}
                          </div>
                        )}
                        {message.text && <p className="whitespace-pre-wrap">{message.text}</p>}
                      </div>
                      <div className="w-8 h-8 bg-gray-300 rounded-full flex items-center justify-center flex-shrink-0">
                        <i className="fas fa-user text-white text-sm"></i>
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="w-8 h-8 bg-gradient-to-br from-primary to-secondary rounded-full flex items-center justify-center flex-shrink-0">
                        <i className="fas fa-robot text-white text-sm"></i>
                      </div>
                      <div className={`${styles.aiMessage} ${styles.messageBubble} rounded-lg px-4 py-3 shadow-sm`}>
                        <div className={styles.markdownContent}>
                          <ReactMarkdown>
                            {message.text}
                          </ReactMarkdown>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              ))}
            </div>
            
            {/* 快速问题 - 固定在输入框上方 */}
            <div className="mb-4 bg-bg-secondary rounded-lg p-4 flex-shrink-0">
              <h4 className="font-medium text-text-primary mb-3">您可以咨询以下内容：</h4>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                <button 
                  onClick={() => handleQuickQuestion('如何判断一张图片是否被AI生成？')}
                  className="bg-white px-4 py-2 rounded-lg text-left hover:bg-primary/5 transition-colors"
                >
                  <i className="fas fa-lightbulb text-warning mr-2"></i>如何判断一张图片是否被AI生成？
                </button>
                <button 
                  onClick={() => handleQuickQuestion('音频检测的准确率有多高？')}
                  className="bg-white px-4 py-2 rounded-lg text-left hover:bg-primary/5 transition-colors"
                >
                  <i className="fas fa-lightbulb text-warning mr-2"></i>音频检测的准确率有多高？
                </button>
                <button 
                  onClick={() => handleQuickQuestion('什么是深度伪造技术？')}
                  className="bg-white px-4 py-2 rounded-lg text-left hover:bg-primary/5 transition-colors"
                >
                  <i className="fas fa-lightbulb text-warning mr-2"></i>什么是深度伪造技术？
                </button>
                <button 
                  onClick={() => handleQuickQuestion('如何防范AI换脸诈骗？')}
                  className="bg-white px-4 py-2 rounded-lg text-left hover:bg-primary/5 transition-colors"
                >
                  <i className="fas fa-lightbulb text-warning mr-2"></i>如何防范AI换脸诈骗？
                </button>
              </div>
            </div>

            {/* 输入区域 - 固定 */}
            <div className="flex-shrink-0">
              {/* 附件预览区 */}
              {pendingAttachment && (
                <div className={`${styles.attachmentPreview} mb-3 p-3 rounded-lg flex items-center justify-between`}>
                  <div className="flex items-center space-x-3">
                    {pendingAttachment.type === 'image' && pendingAttachment.previewUrl ? (
                      <img 
                        src={pendingAttachment.previewUrl} 
                        alt={pendingAttachment.name}
                        className={styles.previewImage}
                      />
                    ) : (
                      <div className="flex items-center space-x-2">
                        <i className={`fas ${
                          pendingAttachment.mimeType === 'application/pdf' ? 'fa-file-pdf text-red-500' :
                          'fa-file-word text-blue-500'
                        } text-2xl`}></i>
                        <span className="text-sm text-text-primary">{pendingAttachment.name}</span>
                      </div>
                    )}
                  </div>
                  <button
                    onClick={handleRemoveAttachment}
                    className="text-danger hover:bg-danger/10 p-2 rounded-lg transition-colors"
                    title="删除附件"
                  >
                    <i className="fas fa-times"></i>
                  </button>
                </div>
              )}
              
              {/* 输入框和按钮 */}
              <div 
                className={`flex space-x-3 ${isDragOver ? styles.dropZoneActive : ''}`}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
              >
                {/* 隐藏的文件输入 */}
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.gif,.webp,.pdf,.doc,.docx"
                  onChange={handleFileInputChange}
                  className="hidden"
                />
                
                {/* 上传按钮 */}
                <button
                  onClick={handleUploadClick}
                  className="p-3 text-text-secondary hover:text-primary hover:bg-gray-100 rounded-lg transition-colors"
                  title="上传文件"
                >
                  <i className="fas fa-paperclip text-lg"></i>
                </button>
                
                <input 
                  type="text" 
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  onKeyPress={handleChatKeyPress}
                  placeholder={isDragOver ? "松开鼠标上传文件..." : "请输入您的问题..."} 
                  className={`flex-1 px-4 py-3 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent ${isDragOver ? styles.dropZoneInput : ''}`}
                />
                <button 
                  onClick={handleSendMessage}
                  disabled={(!chatInput.trim() && !pendingAttachment) || isChatLoading}
                  className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed`}
                >
                  {isChatLoading ? (
                    <i className="fas fa-spinner fa-spin"></i>
                  ) : (
                    <i className="fas fa-paper-plane"></i>
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};

export default SmartConsultPage;
