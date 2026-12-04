import { IMAGE_EXT, VIDEO_EXT, AUDIO_EXT, TEXT_EXT } from './constants';
import type { Task, Tone } from './types';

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