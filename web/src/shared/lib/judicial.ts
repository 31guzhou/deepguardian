import type { CSSProperties } from 'react';
import type { Task, Tone } from '../types/judicial';

export const MAX_FILES = 10;

export const IMAGE_EXT = /\.(jpe?g|png|bmp|webp|tiff?)$/i;
export const VIDEO_EXT = /\.(mp4|avi|mov|mkv|webm|m4v)$/i;
export const AUDIO_EXT = /\.wav$/i;
export const TEXT_EXT = /\.(txt|md)$/i;

export const FIELD: CSSProperties = {
  border: '1px solid var(--dg-desk-line)',
  borderRadius: 'var(--dg-r)',
  background: 'transparent',
  color: 'var(--dg-desk-text)',
};

export const OPTION: CSSProperties = { color: 'var(--dg-ink)', background: 'var(--dg-surface)' };

// dg-table 的纸面令牌在取证台内重映射，避免白色表头
export const DESK_TABLE = {
  '--dg-line': 'var(--dg-desk-line)',
  '--dg-line-2': 'var(--dg-desk-line)',
  '--dg-surface': 'var(--dg-desk-2)',
  '--dg-ink-2': 'var(--dg-desk-text-2)',
  '--dg-ink-3': 'var(--dg-desk-text-2)',
} as CSSProperties;

export const STATUS: Record<Task['status'], { text: string; tone: Tone }> = {
  pending: { text: '待处理', tone: 'muted' },
  processing: { text: '处理中', tone: 'suspect' },
  completed: { text: '已完成', tone: 'clear' },
  failed: { text: '失败', tone: 'forged' },
};

export const DETECTION_TYPES = [
  { value: 'image', label: '图像伪造检测' },
  { value: 'audio', label: '音频合成检测' },
  { value: 'video', label: '视频篡改检测' },
  { value: 'deepfake', label: '深度伪造检测' },
];

export const formatTime = (value?: string | null): string => {
  if (!value) return '—';
  return value.replace('T', ' ').slice(0, 16);
};

export const contentTypeLabel = (contentType: string): string => {
  const labels: Record<string, string> = { image: '图片', deepfake: '深度伪造', video: '视频', audio: '音频', text: '文本' };
  return labels[contentType] || contentType || '-';
};

export const fileKind = (name: string): string => {
  if (IMAGE_EXT.test(name)) return '图片';
  if (VIDEO_EXT.test(name)) return '视频';
  if (AUDIO_EXT.test(name)) return 'WAV';
  if (TEXT_EXT.test(name)) return '文本';
  return '不支持';
};

export const mapStatus = (status: string): Task['status'] => {
  if (status === 'done') return 'completed';
  if (status === 'running' || status === 'processing') return 'processing';
  if (status === 'failed') return 'failed';
  return 'pending';
};

export const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};