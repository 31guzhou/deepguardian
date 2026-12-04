import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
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
import { AUDIO_EXT, IMAGE_EXT, MAX_FILES, TEXT_EXT, VIDEO_EXT } from './constants';
import { contentTypeLabel, mapStatus } from './helpers';
import type { FileUpload, Task } from './types';

export interface UseJudicialResult {
  selectedFiles: FileUpload[];
  isUploading: boolean;
  uploadProgress: number;
  detectionTypes: string[];
  isLegalReport: boolean;
  notice: string;
  isDragOver: boolean;
  statusFilter: string;
  showReviewModal: boolean;
  showDeleteModal: boolean;
  currentTaskId: string;
  reviewReason: string;
  tasks: Task[];
  tasksError: string;
  tasksLoading: boolean;
  fileInputRef: React.RefObject<HTMLInputElement | null>;
  handleFormSubmit: (event: React.FormEvent) => void;
  handleUploadAreaClick: () => void;
  handleFileInputChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
  handleDragOver: (event: React.DragEvent) => void;
  handleDragLeave: (event: React.DragEvent) => void;
  handleDrop: (event: React.DragEvent) => void;
  handleDetectionTypeChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
  removeFile: (fileId: string) => void;
  handleViewReport: (reportId: string) => void;
  handleDownloadReport: (reportId: string) => void;
  handleApplyReview: (taskId: string, reportId: string | null) => void;
  handleDeleteTask: (taskId: string) => void;
  closeReviewModal: () => void;
  handleReviewSubmit: (event: React.FormEvent) => void;
  closeDeleteModal: () => void;
  handleDeleteConfirm: () => void;
  handleRefreshTasks: () => void;
  setStatusFilter: React.Dispatch<React.SetStateAction<string>>;
  setIsLegalReport: React.Dispatch<React.SetStateAction<boolean>>;
  setReviewReason: React.Dispatch<React.SetStateAction<string>>;
}

export const useJudicial = (): UseJudicialResult => {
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

  return {
    selectedFiles,
    isUploading,
    uploadProgress,
    detectionTypes,
    isLegalReport,
    notice,
    isDragOver,
    statusFilter,
    showReviewModal,
    showDeleteModal,
    currentTaskId,
    reviewReason,
    tasks,
    tasksError,
    tasksLoading,
    fileInputRef,
    handleFormSubmit,
    handleUploadAreaClick,
    handleFileInputChange,
    handleDragOver,
    handleDragLeave,
    handleDrop,
    handleDetectionTypeChange,
    removeFile,
    handleViewReport,
    handleDownloadReport,
    handleApplyReview,
    handleDeleteTask,
    closeReviewModal,
    handleReviewSubmit,
    closeDeleteModal,
    handleDeleteConfirm,
    handleRefreshTasks,
    setStatusFilter,
    setIsLegalReport,
    setReviewReason,
  };
};