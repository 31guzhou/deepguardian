// 附件接口
export interface Attachment {
  type: 'image' | 'document';
  previewUrl?: string;  // 图片预览URL
  name: string;         // 文件名
  mimeType: string;     // MIME类型
}

// 消息接口
export interface Message {
  id: string;
  text: string;
  sender: 'user' | 'ai';
  attachment?: Attachment; // 附件（可选）
}