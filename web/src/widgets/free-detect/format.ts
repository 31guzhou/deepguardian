import { ApiError } from '../../services/api';
import type { TaskRow } from '../../entities/task/types.gen';
import type { RecentTask } from './types';

/** 格式化文件大小（免费检测页上传区展示用）。 */
export const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};

/** GET /v1/tasks 行 → 历史表格展示字段。 */
export const toRecentTask = (row: TaskRow): RecentTask => ({
  id: row.task_id,
  contentType: row.content_type,
  submitTime: row.created_at || '',
  status: row.status,
  reportId: row.report_id ?? null,
  errorCode: row.error_code || null,
});

/** 检测历史加载失败文案（与原页面逐字一致）。 */
export const describeTasksError = (error: unknown): string =>
  error instanceof ApiError
    ? `检测历史加载失败：${error.message}（${error.code}）`
    : '检测历史加载失败：网络错误，请确认 VITE_API_BASE_URL 与网关状态';

/** 检测失败文案（与原页面逐字一致，含 415/501 特例）。 */
export const describeDetectError = (error: unknown): string => {
  if (error instanceof ApiError) {
    return error.code === 415
      ? `文件格式不支持：${error.message}（音频仅 WAV PCM；图片/视频格式以接口说明为准）`
      : error.code === 501
        ? '该检测能力暂不支持（后端 501 not_implemented）'
        : `检测失败：${error.message}（${error.code}）`;
  }
  return '网络错误：无法连接后端，请确认 VITE_API_BASE_URL 与网关状态';
};