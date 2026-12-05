import type { Attachment } from './types';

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

export type AttachmentResult =
  | { attachment: Attachment; error?: undefined }
  | { attachment?: undefined; error: string };

// 处理文件选择：校验类型，图片转为base64存储
export const buildAttachment = async (file: File): Promise<AttachmentResult> => {
  const validation = validateFileType(file);

  if (!validation.valid) {
    return { error: validation.error! };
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
      return { error: '图片处理失败，请重试' };
    }
  }

  return { attachment };
};