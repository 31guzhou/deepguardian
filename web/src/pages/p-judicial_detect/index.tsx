import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { DeskShell } from '../../components/AppShell';
import { Btn, Pill } from '../../design/ui';
import {
  ApiError,
  detectAudio,
  detectBatch,
  detectDeepfake,
  detectImage,
  detectText,
  detectVideo,
  getReport,
  getTask,
  listTasks,
} from '../../services/api';

interface Task {
  id: string;
  submitTime: string;
  completeTime: string;
  contentType: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  reportId: string | null;
  errorCode: string | null;
}

interface FileUpload {
  file: File;
  id: string;
}

type Tone = 'forged' | 'suspect' | 'clear' | 'muted';

const MAX_FILES = 10;

const IMAGE_EXT = /\.(jpe?g|png|bmp|webp|tiff?)$/i;
const VIDEO_EXT = /\.(mp4|avi|mov|mkv|webm|m4v)$/i;
const AUDIO_EXT = /\.wav$/i;
const TEXT_EXT = /\.(txt|md)$/i;

const STATUS: Record<Task['status'], { text: string; tone: Tone }> = {
  pending: { text: '待处理', tone: 'muted' },
  processing: { text: '处理中', tone: 'suspect' },
  completed: { text: '已完成', tone: 'clear' },
  failed: { text: '失败', tone: 'forged' },
};

const DETECTION_TYPES = [
  { value: 'image', label: '图像伪造检测' },
  { value: 'audio', label: '音频合成检测' },
  { value: 'video', label: '视频篡改检测' },
  { value: 'deepfake', label: '深度伪造检测' },
];

const FIELD: React.CSSProperties = {
  border: '1px solid var(--dg-desk-line)',
  borderRadius: 'var(--dg-r)',
  background: 'transparent',
  color: 'var(--dg-desk-text)',
};

const OPTION: React.CSSProperties = { color: 'var(--dg-ink)', background: 'var(--dg-surface)' };

// dg-table 的纸面令牌在取证台内重映射，避免白色表头
const DESK_TABLE = {
  '--dg-line': 'var(--dg-desk-line)',
  '--dg-line-2': 'var(--dg-desk-line)',
  '--dg-surface': 'var(--dg-desk-2)',
  '--dg-ink-2': 'var(--dg-desk-text-2)',
  '--dg-ink-3': 'var(--dg-desk-text-2)',
} as React.CSSProperties;

const formatTime = (value?: string | null): string => {
  if (!value) return '—';
  return value.replace('T', ' ').slice(0, 16);
};

const contentTypeLabel = (contentType: string): string => {
  const labels: Record<string, string> = { image: '图片', deepfake: '深度伪造', video: '视频', audio: '音频', text: '文本' };
  return labels[contentType] || contentType || '-';
};

const fileKind = (name: string): string => {
  if (IMAGE_EXT.test(name)) return '图片';
  if (VIDEO_EXT.test(name)) return '视频';
  if (AUDIO_EXT.test(name)) return 'WAV';
  if (TEXT_EXT.test(name)) return '文本';
  return '不支持';
};

const mapStatus = (status: string): Task['status'] => {
  if (status === 'done') return 'completed';
  if (status === 'running' || status === 'processing') return 'processing';
  if (status === 'failed') return 'failed';
  return 'pending';
};

const JudicialDetectPage: React.FC = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [selectedFiles, setSelectedFiles] = useState<FileUpload[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [detectionTypes, setDetectionTypes] = useState<string[]>([]);
  const [isLegalReport, setIsLegalReport] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [showReviewModal, setShowReviewModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [currentTaskId, setCurrentTaskId] = useState<string>('');
  const [currentReportId, setCurrentReportId] = useState<string>('');
  const [reviewReason, setReviewReason] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);

  // 任务全部来自 GET /v1/tasks
  const [tasks, setTasks] = useState<Task[]>([]);
  const [tasksError, setTasksError] = useState('');
  const [tasksLoading, setTasksLoading] = useState(false);
  const [notice, setNotice] = useState('');

  // 拉列表；未完成的行再用 getTask 刷新单条状态
  const refreshTasks = React.useCallback(async () => {
    setTasksLoading(true);
    try {
      const res = await listTasks(50);
      const items = res.items || [];
      const mapped: Task[] = items.map((row) => ({
        id: row.task_id,
        submitTime: row.submitTime || row.created_at || '',
        completeTime: row.completeTime || row.finished_at || '',
        contentType: contentTypeLabel(row.content_type),
        status: mapStatus(row.status),
        reportId: row.report_id,
        errorCode: row.error_code || null,
      }));
      const activeRows = items.filter((row) => row.status !== 'done' && row.status !== 'failed');
      await Promise.all(
        activeRows.map(async (row) => {
          try {
            const detail = await getTask(row.task_id);
            const index = mapped.findIndex((item) => item.id === row.task_id);
            if (index >= 0) {
              mapped[index] = {
                ...mapped[index],
                status: mapStatus(detail.status),
                reportId: detail.report_id || null,
                errorCode: detail.error_code || null,
                completeTime: detail.finished_at || '',
              };
            }
          } catch {
            /* 单条刷新失败不覆盖列表 */
          }
        })
      );
      setTasks(mapped);
      setTasksError('');
    } catch (error) {
      setTasksError(
        error instanceof ApiError
          ? `任务列表加载失败：${error.message}（${error.code}）`
          : '任务列表加载失败：网络错误，请确认 VITE_API_BASE_URL 与网关状态'
      );
    } finally {
      setTasksLoading(false);
    }
  }, []);

  // 轮询：递归 setTimeout（不用 setInterval），页面卸载即停
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let cancelled = false;
    const tick = async () => {
      await refreshTasks();
      if (!cancelled) timer = setTimeout(tick, 5000);
    };
    tick();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [refreshTasks]);

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '司法检测后台 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const handleFileSelection = (files: FileList | null) => {
    if (!files) return;
    let seq = 0;
    const newFiles: FileUpload[] = Array.from(files).map((file) => {
      seq += 1;
      return { file, id: `${Date.now().toString(36)}-${seq}-${file.name}` };
    });
    const room = Math.max(0, MAX_FILES - selectedFiles.length);
    const accepted = newFiles.slice(0, room);
    if (newFiles.length > accepted.length) {
      setNotice(`单次最多 ${MAX_FILES} 个证据文件，${newFiles.length - accepted.length} 个未加入队列`);
    }
    if (accepted.length > 0) {
      setSelectedFiles((prev) => [...prev, ...accepted]);
    }
  };

  const removeFile = (fileId: string) => {
    setSelectedFiles((prev) => prev.filter((f) => f.id !== fileId));
  };

  const handleUploadAreaClick = () => {
    if (!isUploading) fileInputRef.current?.click();
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    handleFileSelection(e.target.files);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    handleFileSelection(e.dataTransfer.files);
  };

  const handleDetectionTypeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { value, checked } = e.target;
    if (checked) {
      setDetectionTypes((prev) => [...prev, value]);
    } else {
      setDetectionTypes((prev) => prev.filter((type) => type !== value));
    }
  };

  // 提交：按文件真实类型逐个调用 /v1/detect/*；图像单类型仍走 detectBatch
  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice('');

    if (selectedFiles.length === 0) {
      setNotice('请选择要上传的文件');
      return;
    }

    if (detectionTypes.length === 0) {
      setNotice('请至少选择一种检测类型');
      return;
    }

    const files = selectedFiles.map((item) => item.file);
    const onlyImageBatch =
      detectionTypes.length === 1 &&
      detectionTypes[0] === 'image' &&
      files.every((file) => IMAGE_EXT.test(file.name.toLowerCase()));

    setIsUploading(true);
    setUploadProgress(0);
    try {
      if (onlyImageBatch) {
        const batch = await detectBatch(files, 'judicial', undefined, (percent) => setUploadProgress(percent));
        setNotice(`检测任务已提交：batch_id=${batch.batch_id}，共 ${batch.count} 个任务`);
      } else {
        let ok = 0;
        const failures: string[] = [];
        for (const file of files) {
          const name = file.name.toLowerCase();
          try {
            if (IMAGE_EXT.test(name)) {
              if (detectionTypes.includes('image')) {
                await detectImage(file, 'judicial');
                ok += 1;
              }
              if (detectionTypes.includes('deepfake')) {
                await detectDeepfake(file);
                ok += 1;
              }
              if (!detectionTypes.includes('image') && !detectionTypes.includes('deepfake')) {
                failures.push(`${file.name} 需勾选“图像伪造/深度伪造”`);
              }
            } else if (VIDEO_EXT.test(name)) {
              if (!detectionTypes.includes('video')) failures.push(`${file.name} 需勾选“视频篡改”`);
              else {
                await detectVideo(file, 'judicial');
                ok += 1;
              }
            } else if (AUDIO_EXT.test(name)) {
              if (!detectionTypes.includes('audio')) failures.push(`${file.name} 需勾选“音频合成”`);
              else {
                await detectAudio(file);
                ok += 1;
              }
            } else if (TEXT_EXT.test(name)) {
              if (!detectionTypes.includes('text')) failures.push(`${file.name} 需勾选文本检测`);
              else {
                const raw = await file.text();
                if (!raw.trim()) throw new Error('文本文件为空');
                await detectText(raw, 'judicial');
                ok += 1;
              }
            } else {
              failures.push(`${file.name} 类型不支持（音频仅 WAV；文本仅 .txt/.md）`);
            }
          } catch (error) {
            failures.push(
              `${file.name}: ${error instanceof ApiError ? `${error.message}（${error.code}）` : '网络错误'}`
            );
          }
        }
        setNotice(
          `检测完成 ${ok} 次${failures.length ? `；未完成 ${failures.length} 项：${failures.join('；')}` : ''}`
        );
      }
      setSelectedFiles([]);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      await refreshTasks();
    } catch (error) {
      setNotice(
        error instanceof ApiError
          ? `检测失败：${error.message}（${error.code}）`
          : '检测失败：网络错误，请确认后端与网关状态'
      );
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
    }
  };

  const filteredTasks = statusFilter ? tasks.filter((task) => task.status === statusFilter) : tasks;

  const handleViewReport = (reportId: string) => {
    navigate(`/report-detail?report_id=${reportId}`);
  };

  const handleApplyReview = (taskId: string, reportId: string | null) => {
    setCurrentTaskId(taskId);
    setCurrentReportId(reportId ?? '');
    setReviewReason('');
    setShowReviewModal(true);
  };

  const closeReviewModal = () => {
    setShowReviewModal(false);
    setCurrentTaskId('');
    setCurrentReportId('');
    setReviewReason('');
  };

  const handleReviewSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewReason.trim()) {
      alert('请填写复核理由');
      return;
    }
    const query = new URLSearchParams({ taskId: currentTaskId, reason: reviewReason.trim(), type: 'expert_review' });
    if (currentReportId) query.set('report_id', currentReportId);
    closeReviewModal();
    navigate(`/objection-handle?${query.toString()}`);
  };

  const handleDeleteTask = (taskId: string) => {
    setCurrentTaskId(taskId);
    setShowDeleteModal(true);
  };

  const closeDeleteModal = () => {
    setShowDeleteModal(false);
    setCurrentTaskId('');
  };

  // 后端未实现任务删除（无 DELETE /v1/task）；这里只从当前列表移除，不伪造删除成功
  const handleDeleteConfirm = () => {
    setTasks((prev) => prev.filter((task) => task.id !== currentTaskId));
    setNotice('后端暂无任务删除接口，已仅从当前列表移除该行；轮询刷新后可能重新出现');
    closeDeleteModal();
  };

  // 下载报告：真实调用 GET /v1/report/{id}?format=html 并另存（PDF 后端 501，X-16）
  const handleDownloadReport = async (reportId: string) => {
    try {
      const html = await getReport(reportId, 'html');
      if (typeof html !== 'string') throw new Error('HTML 报告格式异常');
      const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `dg-report-${reportId}.html`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      alert(
        error instanceof ApiError
          ? `报告下载失败：${error.message}（${error.code}）`
          : '报告下载失败：网络错误'
      );
    }
  };

  const handleRefreshTasks = () => {
    refreshTasks();
  };

  return (
    <DeskShell
      title="司法检测"
      meta="多文件证据 · 四类检测 · 任务与报告　｜　GET /v1/tasks 每 5 秒轮询"
      actions={<Btn to="/user-center" variant="outline-invert" size="sm">检测记录</Btn>}
    >
      {/* 提交区 */}
      <section className="dg-card">
        <div
          className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4"
          style={{ borderColor: 'var(--dg-desk-line)' }}
        >
          <div>
            <div className="dg-label">提交区 · SUBMISSION</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>多文件证据上传</h2>
          </div>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            队列 {selectedFiles.length}/{MAX_FILES} · 图片 / 视频 / WAV / TXT
          </span>
        </div>

        <form onSubmit={handleFormSubmit} className="px-6 py-5">
          <div
            role="button"
            tabIndex={0}
            aria-label="选择证据文件"
            aria-disabled={isUploading}
            onClick={handleUploadAreaClick}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                handleUploadAreaClick();
              }
            }}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            className="flex flex-col items-center justify-center gap-2 px-6 py-8 text-center"
            style={{
              border: '1px dashed ' + (isDragOver ? 'var(--dg-desk-accent)' : 'var(--dg-desk-line)'),
              borderRadius: 'var(--dg-r)',
              background: isDragOver ? 'rgba(216,162,74,0.06)' : 'transparent',
              cursor: isUploading ? 'progress' : 'pointer',
            }}
          >
            <input
              type="file"
              ref={fileInputRef}
              className="hidden"
              multiple
              accept="image/*,video/*,audio/*,text/*"
              onChange={handleFileInputChange}
            />
            {isUploading ? (
              <div className="w-full max-w-[440px]">
                <div className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>正在提交证据…</div>
                <div className="dg-bar mt-3">
                  <i style={{ width: Math.max(3, uploadProgress) + '%' }} />
                </div>
                <div className="dg-num mt-2 text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  上传进度 {uploadProgress}% · 批量图像经 XHR onprogress 回报
                </div>
              </div>
            ) : (
              <>
                <svg
                  width="26"
                  height="26"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.3"
                  style={{ color: 'var(--dg-desk-text-2)' }}
                  aria-hidden="true"
                >
                  <path d="M4 8V4h4M20 8V4h-4M4 16v4h4M20 16v4h-4" />
                  <path d="M12 8.5v7M8.5 12h7" />
                </svg>
                <span className="text-[13.5px]" style={{ color: 'var(--dg-desk-text)' }}>
                  拖拽证据文件到此，或点击选择
                </span>
                <span className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  JPG / PNG / BMP / WEBP / TIFF · MP4 / AVI / MOV / MKV / WEBM · WAV · TXT / MD
                </span>
              </>
            )}
          </div>

          {selectedFiles.length > 0 ? (
            <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-5">
              {selectedFiles.map((item) => (
                <div
                  key={item.id}
                  className="min-w-0 px-3 py-2.5"
                  style={{
                    border: '1px solid var(--dg-desk-line)',
                    borderRadius: 'var(--dg-r)',
                    background: 'var(--dg-desk)',
                  }}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span
                      className="dg-num min-w-0 truncate text-[11.5px]"
                      title={item.file.name}
                      style={{ color: 'var(--dg-desk-text)' }}
                    >
                      {item.file.name}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        removeFile(item.id);
                      }}
                      aria-label={'移除 ' + item.file.name}
                      className="shrink-0 text-[14px] leading-none"
                      style={{ color: 'var(--dg-desk-text-2)' }}
                    >
                      ×
                    </button>
                  </div>
                  <div className="mt-1.5 flex items-baseline justify-between gap-2">
                    <span className="text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                      {fileKind(item.file.name)}
                    </span>
                    <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                      {formatFileSize(item.file.size)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-3 text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              尚未选择文件；单次最多 {MAX_FILES} 个，超出部分不会加入队列。
            </p>
          )}

          <div
            className="mt-6 grid gap-5 border-t pt-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,320px)]"
            style={{ borderColor: 'var(--dg-desk-line)' }}
          >
            <div>
              <div className="dg-label">检测类型 · 至少选一项</div>
              <div className="mt-2 flex flex-wrap gap-2">
                {DETECTION_TYPES.map((type) => {
                  const on = detectionTypes.includes(type.value);
                  return (
                    <label
                      key={type.value}
                      className="flex cursor-pointer items-center gap-2.5 px-3 py-2"
                      style={{
                        border: '1px solid ' + (on ? 'var(--dg-desk-accent)' : 'var(--dg-desk-line)'),
                        borderRadius: 'var(--dg-r)',
                        color: on ? 'var(--dg-desk-text)' : 'var(--dg-desk-text-2)',
                      }}
                    >
                      <input
                        type="checkbox"
                        name="detection-types"
                        value={type.value}
                        checked={on}
                        onChange={handleDetectionTypeChange}
                        className="h-3.5 w-3.5"
                        style={{ accentColor: 'var(--dg-desk-accent)' }}
                      />
                      <span className="text-[12.5px]">{type.label}</span>
                    </label>
                  );
                })}
              </div>
              <p className="mt-2 text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
                路由：图片 → 图像 / 深度伪造；视频 → 视频篡改；WAV → 音频合成；TXT/MD → 文本。单勾「图像」且全部为图片时走 POST /v1/detect/batch。
              </p>

              <label
                className="mt-4 flex w-fit cursor-pointer items-center gap-2.5 px-3 py-2"
                style={{
                  border: '1px solid ' + (isLegalReport ? 'var(--dg-desk-accent)' : 'var(--dg-desk-line)'),
                  borderRadius: 'var(--dg-r)',
                  color: isLegalReport ? 'var(--dg-desk-text)' : 'var(--dg-desk-text-2)',
                }}
              >
                <input
                  type="checkbox"
                  name="legal-report"
                  value="true"
                  checked={isLegalReport}
                  onChange={(e) => setIsLegalReport(e.target.checked)}
                  className="h-3.5 w-3.5"
                  style={{ accentColor: 'var(--dg-desk-accent)' }}
                />
                <span className="text-[12.5px]">生成具备法律效力的专业报告</span>
              </label>
              <p className="mt-1.5 text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                报告由后端按任务统一生成；该选项不改变接口参数。
              </p>
            </div>

            <div className="flex flex-col justify-between gap-4">
              <p className="text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
                提交后按文件真实类型逐个调用 /v1/detect/*；任务号进入下方列表，完成后生成 report_id。
              </p>
              <div className="flex items-center justify-between gap-3">
                <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  {selectedFiles.length} 个文件待提交
                </span>
                <Btn type="submit" variant="invert" disabled={isUploading} className="disabled:opacity-60">
                  {isUploading ? '提交中…' : '开始检测'}
                </Btn>
              </div>
            </div>
          </div>

          {notice ? (
            <div
              className="mt-4 border-l-2 pl-3 text-[12px] leading-relaxed"
              style={{ borderColor: 'var(--dg-desk-accent)', color: 'var(--dg-desk-text-2)' }}
            >
              {notice}
            </div>
          ) : null}
        </form>
      </section>

      {/* 任务列表 */}
      <section className="dg-card mt-6 overflow-hidden">
        <div
          className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4"
          style={{ borderColor: 'var(--dg-desk-line)' }}
        >
          <div>
            <div className="dg-label">任务 · TASKS</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>检测任务列表</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="按状态筛选任务"
              className="h-9 bg-transparent px-2 text-[12.5px] outline-none"
              style={FIELD}
            >
              <option value="" style={OPTION}>全部状态</option>
              {(Object.keys(STATUS) as Task['status'][]).map((status) => (
                <option key={status} value={status} style={OPTION}>{STATUS[status].text}</option>
              ))}
            </select>
            <Btn variant="outline-invert" size="sm" onClick={handleRefreshTasks}>刷新</Btn>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="dg-table" style={DESK_TABLE}>
            <thead>
              <tr>
                <th>任务号</th>
                <th>提交时间</th>
                <th>类型</th>
                <th>状态</th>
                <th>报告</th>
                <th style={{ textAlign: 'right' }}>操作</th>
              </tr>
            </thead>
            <tbody>
              {tasksError ? (
                <tr>
                  <td colSpan={6} className="text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    <span className="border-l-2 pl-3" style={{ borderColor: 'var(--dg-forged)' }}>
                      {tasksError}　·　请确认网关状态与登录态
                    </span>
                  </td>
                </tr>
              ) : filteredTasks.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    {tasksLoading ? '正在读取 GET /v1/tasks…' : '暂无检测任务。提交证据后，任务会出现在这里。'}
                  </td>
                </tr>
              ) : (
                filteredTasks.map((task) => (
                  <tr key={task.id}>
                    <td>
                      <span
                        className="dg-num block max-w-[240px] truncate text-[12px]"
                        title={task.id}
                        style={{ color: 'var(--dg-desk-text)' }}
                      >
                        {task.id}
                      </span>
                    </td>
                    <td>
                      <span className="dg-num whitespace-nowrap text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                        {formatTime(task.submitTime)}
                      </span>
                    </td>
                    <td className="text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>{task.contentType}</td>
                    <td>
                      <Pill tone={STATUS[task.status].tone}>{STATUS[task.status].text}</Pill>
                      {task.errorCode ? (
                        <span className="dg-num mt-1 block text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                          错误码 {task.errorCode}
                        </span>
                      ) : null}
                    </td>
                    <td>
                      {task.reportId ? (
                        <button
                          type="button"
                          onClick={() => handleViewReport(task.reportId as string)}
                          className="dg-num block max-w-[220px] truncate text-left text-[11.5px] underline decoration-1 underline-offset-2"
                          title={task.reportId}
                          style={{ color: 'var(--dg-desk-text)' }}
                        >
                          {task.reportId}
                        </button>
                      ) : (
                        <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>—</span>
                      )}
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <div className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1">
                        {task.reportId ? (
                          <button
                            type="button"
                            onClick={() => handleDownloadReport(task.reportId as string)}
                            className="text-[12px] underline decoration-1 underline-offset-2"
                            style={{ color: 'var(--dg-desk-text)' }}
                          >
                            HTML
                          </button>
                        ) : null}
                        {task.status === 'completed' ? (
                          <button
                            type="button"
                            onClick={() => handleApplyReview(task.id, task.reportId)}
                            className="text-[12px]"
                            style={{ color: 'var(--dg-desk-text-2)' }}
                          >
                            申请复核
                          </button>
                        ) : null}
                        <button
                          type="button"
                          onClick={() => handleDeleteTask(task.id)}
                          className="text-[12px]"
                          style={{ color: 'var(--dg-desk-text-2)' }}
                        >
                          移除
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div
          className="flex flex-wrap items-center justify-between gap-3 border-t px-6 py-3"
          style={{ borderColor: 'var(--dg-desk-line)' }}
        >
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            {tasksLoading
              ? 'GET /v1/tasks · 每 5 秒轮询'
              : '共 ' + filteredTasks.length + ' 条 · GET /v1/tasks（单页最多 50 条，每 5 秒轮询）'}
          </span>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            {statusFilter ? '筛选：' + (STATUS[statusFilter as Task['status']]?.text ?? statusFilter) : '全部状态'}
          </span>
        </div>
      </section>

      <p className="mt-4 text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
        任务与报告来自 GET /v1/tasks；报告查看走 /report-detail，下载走 GET /v1/report/{'{id}'}?format=html（PDF 后端 501）。
        状态与错误码按接口原值展示，不做前端二次判定；后端未提供任务删除接口，「移除」只作用于当前列表。
      </p>

      {/* 申请复核 */}
      {showReviewModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(6,10,14,0.72)' }}>
          <div
            className="w-full max-w-md p-6"
            style={{ background: 'var(--dg-desk-2)', border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="dg-label">复核 · REVIEW</div>
                <h3 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>申请专家复核</h3>
              </div>
              <button
                type="button"
                onClick={closeReviewModal}
                aria-label="关闭"
                className="text-[15px] leading-none"
                style={{ color: 'var(--dg-desk-text-2)' }}
              >
                ×
              </button>
            </div>
            <form onSubmit={handleReviewSubmit} className="mt-4">
              <input type="hidden" value={currentTaskId} readOnly />
              <label htmlFor="review-reason" className="block text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                复核理由（必填）
              </label>
              <textarea
                id="review-reason"
                rows={4}
                value={reviewReason}
                onChange={(e) => setReviewReason(e.target.value)}
                placeholder="说明需要复核的疑点与依据…"
                className="mt-1.5 w-full resize-none px-3 py-2 text-[13px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
                style={FIELD}
              />
              <div className="mt-4 flex justify-end gap-2">
                <Btn variant="outline-invert" size="sm" onClick={closeReviewModal}>取消</Btn>
                <Btn type="submit" variant="invert" size="sm">转至异议处理</Btn>
              </div>
            </form>
          </div>
        </div>
      ) : null}

      {/* 从列表移除确认 */}
      {showDeleteModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(6,10,14,0.72)' }}>
          <div
            className="w-full max-w-sm p-6"
            style={{ background: 'var(--dg-desk-2)', border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}
          >
            <div className="dg-label">列表 · LIST</div>
            <h3 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>从当前列表移除</h3>
            <p className="mt-2 text-[12px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
              后端暂无任务删除接口；确认后仅从本页列表移除该行，轮询刷新后可能重新出现。
            </p>
            <p className="dg-num mt-3 truncate text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              TASK {currentTaskId}
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Btn variant="outline-invert" size="sm" onClick={closeDeleteModal}>取消</Btn>
              <Btn variant="invert" size="sm" onClick={handleDeleteConfirm}>移除</Btn>
            </div>
          </div>
        </div>
      ) : null}
    </DeskShell>
  );
};

export default JudicialDetectPage;
