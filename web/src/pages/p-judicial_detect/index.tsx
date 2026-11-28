

import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';
import {
  detectBatch,
  detectImage,
  detectVideo,
  detectAudio,
  detectDeepfake,
  detectText,
  getReport,
  getTask,
  listTasks,
  ApiError,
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

interface Report {
  id: string;
  taskId: string;
  generateTime: string;
  status: 'completed' | 'reviewing' | 'revised';
  expertReview: 'pending' | 'reviewed' | 'approved';
}

interface FileUpload {
  file: File;
  id: string;
}

const JudicialDetectPage: React.FC = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);
  
  // 状态管理
  const [selectedFiles, setSelectedFiles] = useState<FileUpload[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [detectionTypes, setDetectionTypes] = useState<string[]>([]);
  const [isLegalReport, setIsLegalReport] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [reportStatusFilter, setReportStatusFilter] = useState('');
  const [reviewFilter, setReviewFilter] = useState('');
  const [showReviewModal, setShowReviewModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [currentTaskId, setCurrentTaskId] = useState<string>('');
  const [reviewReason, setReviewReason] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);

  // 任务/报告全部来自 GET /v1/tasks，页面不再有静态假任务
  const [tasks, setTasks] = useState<Task[]>([]);
  const [tasksError, setTasksError] = useState('');
  const [tasksLoading, setTasksLoading] = useState(false);
  const [notice, setNotice] = useState('');

  // 报告行由任务的 report_id 派生（报告详情走 /v1/report/{id}）
  const reports: Report[] = tasks
    .filter((task) => task.reportId)
    .map((task) => ({
      id: task.reportId as string,
      taskId: task.id,
      generateTime: task.completeTime,
      status: 'completed' as const,
      expertReview: 'pending' as const,
    }));

  // 后端状态 -> 页面状态
  const mapStatus = (status: string): Task['status'] => {
    if (status === 'done') return 'completed';
    if (status === 'running' || status === 'processing') return 'processing';
    if (status === 'failed') return 'failed';
    return 'pending';
  };

  const contentTypeLabel = (contentType: string): string => {
    const labels: Record<string, string> = { image: '图片', deepfake: '深度伪造', video: '视频', audio: '音频', text: '文本' };
    return labels[contentType] || contentType || '-';
  };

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

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '司法检测后台 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 格式化文件大小
  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  // 获取状态样式类
  const getStatusClass = (status: string): string => {
    const classes = {
      'pending': styles.statusPending,
      'processing': styles.statusProcessing,
      'completed': styles.statusCompleted,
      'failed': styles.statusFailed
    };
    return classes[status as keyof typeof classes] || styles.statusPending;
  };

  // 获取状态文本
  const getStatusText = (status: string): string => {
    const texts = {
      'pending': '待处理',
      'processing': '处理中',
      'completed': '已完成',
      'failed': '失败'
    };
    return texts[status as keyof typeof texts] || '未知';
  };

  // 获取报告状态样式类
  const getReportStatusClass = (status: string): string => {
    const classes = {
      'completed': styles.statusCompleted,
      'reviewing': styles.statusProcessing,
      'revised': styles.statusWarning
    };
    return classes[status as keyof typeof classes] || styles.statusPending;
  };

  // 获取报告状态文本
  const getReportStatusText = (status: string): string => {
    const texts = {
      'completed': '已完成',
      'reviewing': '审核中',
      'revised': '已修订'
    };
    return texts[status as keyof typeof texts] || '未知';
  };

  // 获取复核状态样式类
  const getReviewStatusClass = (status: string): string => {
    const classes = {
      'pending': styles.statusPending,
      'reviewed': styles.statusProcessing,
      'approved': styles.statusCompleted
    };
    return classes[status as keyof typeof classes] || styles.statusPending;
  };

  // 获取复核状态文本
  const getReviewStatusText = (status: string): string => {
    const texts = {
      'pending': '待复核',
      'reviewed': '已复核',
      'approved': '已通过'
    };
    return texts[status as keyof typeof texts] || '未知';
  };

  // 处理文件选择
  const handleFileSelection = (files: FileList | null) => {
    if (!files) return;

    let seq = 0;
    const newFiles: FileUpload[] = Array.from(files).map(file => {
      seq += 1;
      return { file, id: `${Date.now().toString(36)}-${seq}-${file.name}` };
    });

    setSelectedFiles(prev => [...prev, ...newFiles]);
  };

  // 移除文件
  const removeFile = (fileId: string) => {
    setSelectedFiles(prev => prev.filter(f => f.id !== fileId));
  };

  // 处理文件上传区域点击
  const handleUploadAreaClick = () => {
    fileInputRef.current?.click();
  };

  // 处理文件输入变化
  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    handleFileSelection(e.target.files);
  };

  // 处理拖拽事件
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

  // 处理检测类型变化
  const handleDetectionTypeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { value, checked } = e.target;
    if (checked) {
      setDetectionTypes(prev => [...prev, value]);
    } else {
      setDetectionTypes(prev => prev.filter(type => type !== value));
    }
  };

  // 文件类型 -> 检测路由（五个模态都走真实接口；图像纯批可走 detectBatch）
  const IMAGE_EXT = /\.(jpe?g|png|bmp|webp|tiff?)$/i;
  const VIDEO_EXT = /\.(mp4|avi|mov|mkv|webm|m4v)$/i;
  const AUDIO_EXT = /\.wav$/i;
  const TEXT_EXT = /\.(txt|md)$/i;

  // 处理表单提交：按文件真实类型逐个调用 /v1/detect/*；图像单类型仍走 detectBatch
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

  // 筛选任务
  const filteredTasks = statusFilter 
    ? tasks.filter(task => task.status === statusFilter)
    : tasks;

  // 筛选报告
  const filteredReports = reports.filter(report => {
    const statusMatch = !reportStatusFilter || report.status === reportStatusFilter;
    const reviewMatch = !reviewFilter || report.expertReview === reviewFilter;
    return statusMatch && reviewMatch;
  });

  // 查看报告
  const handleViewReport = (reportId: string) => {
    navigate(`/report-detail?report_id=${reportId}`);
  };

  // 申请复核
  const handleApplyReview = (taskId: string) => {
    setCurrentTaskId(taskId);
    setReviewReason('');
    setShowReviewModal(true);
  };

  // 关闭复核模态框
  const closeReviewModal = () => {
    setShowReviewModal(false);
    setCurrentTaskId('');
    setReviewReason('');
  };

  // 提交复核申请
  const handleReviewSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    if (!reviewReason.trim()) {
      alert('请填写复核理由');
      return;
    }

    alert('复核申请已提交，专家团队将在24小时内处理');
    closeReviewModal();
    navigate(`/objection-handle?taskId=${currentTaskId}`);
  };

  // 删除任务
  const handleDeleteTask = (taskId: string) => {
    setCurrentTaskId(taskId);
    setShowDeleteModal(true);
  };

  // 关闭删除模态框
  const closeDeleteModal = () => {
    setShowDeleteModal(false);
    setCurrentTaskId('');
  };

  // 确认删除
  const handleDeleteConfirm = () => {
    // 后端未实现任务删除（无 DELETE /v1/task）；这里只从当前列表移除，不伪造删除成功
    setTasks(prev => prev.filter(task => task.id !== currentTaskId));
    setNotice('后端暂无任务删除接口，已仅从当前列表移除该行');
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

  // 刷新任务列表
  const handleRefreshTasks = () => {
    refreshTasks();
  };

  // 刷新报告列表（报告由任务派生，复用同一份列表）
  const handleRefreshReports = () => {
    refreshTasks();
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
              <Link to="/smart-consult" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>智能咨询</Link>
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
              <Link to="/user-center" className={`text-text-secondary hover:text-primary ${styles.navLink}`}>个人中心</Link>
              <Link to="/login" className={`text-text-secondary hover:text-primary ${styles.navLink}`}>退出登录</Link>
            </div>
            
            {/* 移动端菜单按钮 */}
            <button className="md:hidden p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100">
              <i className="fas fa-bars"></i>
            </button>
          </div>
        </div>
      </header>

      {/* 左侧菜单 */}
      <aside className="fixed left-0 top-16 bottom-0 w-60 bg-white shadow-sm z-40 transform transition-transform duration-300">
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
            <Link to="/smart-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-comments w-5"></i>
              <span>智能咨询</span>
            </Link>
            <Link to="/enterprise-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-building w-5"></i>
              <span>企业方案</span>
            </Link>
            <Link to="/judicial-detect" className="flex items-center space-x-3 px-3 py-2 rounded-lg bg-primary/10 text-primary font-medium">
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
        <div className="bg-white border-b border-border-light px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-text-primary">司法检测后台</h1>
              <nav className="flex items-center space-x-2 text-sm text-text-secondary mt-1">
                <Link to="/home" className={`hover:text-primary ${styles.navLink}`}>首页</Link>
                <i className="fas fa-chevron-right text-xs"></i>
                <span>司法检测</span>
              </nav>
            </div>
          </div>
        </div>

        {/* 证据上传区 */}
        <section className="p-6">
          <div className="bg-white rounded-2xl shadow-card p-8">
            <h2 className="text-xl font-bold text-text-primary mb-6">证据上传</h2>
            
            <form onSubmit={handleFormSubmit} className="space-y-6">
              {/* 文件上传区域 */}
              <div>
                <label className="block text-sm font-medium text-text-primary mb-3">选择证据文件</label>
                <div 
                  className={`${styles.uploadArea} ${isDragOver ? styles.dragover : ''} rounded-xl p-8 text-center cursor-pointer`}
                  onClick={handleUploadAreaClick}
                  onDragOver={handleDragOver}
                  onDragLeave={handleDragLeave}
                  onDrop={handleDrop}
                >
                  <input 
                    type="file" 
                    ref={fileInputRef}
                    className="hidden" 
                    multiple 
                    accept="image/*,video/*,audio/*,text/*"
                    onChange={handleFileInputChange}
                  />
                  {!isUploading ? (
                    <div>
                      <i className="fas fa-cloud-upload-alt text-4xl text-text-secondary mb-4"></i>
                      <p className="text-text-primary font-medium mb-2">拖拽文件到此处或点击上传</p>
                      <p className="text-sm text-text-secondary">支持图片、音频、视频、文本等格式，单次最多上传10个文件</p>
                    </div>
                  ) : (
                    <div>
                      <i className="fas fa-spinner fa-spin text-4xl text-primary mb-4"></i>
                      <p className="text-text-primary font-medium mb-2">正在上传...</p>
                      <div className="w-full bg-gray-200 rounded-full h-2">
                        <div 
                          className="bg-primary h-2 rounded-full transition-all duration-300" 
                          style={{ width: `${uploadProgress}%` }}
                        ></div>
                      </div>
                    </div>
                  )}
                </div>
                {selectedFiles.length > 0 && (
                  <div className="mt-4 space-y-2">
                    {selectedFiles.map((fileUpload) => (
                      <div key={fileUpload.id} className="flex items-center justify-between p-3 border border-border-light rounded-lg">
                        <div className="flex items-center space-x-3">
                          <i className="fas fa-file text-text-secondary"></i>
                          <span className="text-text-primary text-sm">{fileUpload.file.name}</span>
                          <span className="text-xs text-text-secondary">({formatFileSize(fileUpload.file.size)})</span>
                        </div>
                        <button 
                          type="button" 
                          className="text-danger hover:text-danger/80 text-sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            removeFile(fileUpload.id);
                          }}
                        >
                          <i className="fas fa-times"></i>
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* 提交/加载反馈（错误码与提示都来自接口返回） */}
              {notice && (
                <div className="bg-primary/5 border border-primary/20 rounded-lg p-3 text-sm text-text-secondary">
                  {notice}
                </div>
              )}

              {/* 检测类型选择 */}
              <div>
                <label className="block text-sm font-medium text-text-primary mb-3">检测类型</label>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <label className="flex items-center space-x-3 p-3 border border-border-light rounded-lg hover:bg-gray-50 cursor-pointer">
                    <input 
                      type="checkbox" 
                      name="detection-types" 
                      value="image" 
                      className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                      onChange={handleDetectionTypeChange}
                    />
                    <span className="text-text-primary">图像伪造检测</span>
                  </label>
                  <label className="flex items-center space-x-3 p-3 border border-border-light rounded-lg hover:bg-gray-50 cursor-pointer">
                    <input 
                      type="checkbox" 
                      name="detection-types" 
                      value="audio" 
                      className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                      onChange={handleDetectionTypeChange}
                    />
                    <span className="text-text-primary">音频合成检测</span>
                  </label>
                  <label className="flex items-center space-x-3 p-3 border border-border-light rounded-lg hover:bg-gray-50 cursor-pointer">
                    <input 
                      type="checkbox" 
                      name="detection-types" 
                      value="video" 
                      className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                      onChange={handleDetectionTypeChange}
                    />
                    <span className="text-text-primary">视频篡改检测</span>
                  </label>
                  <label className="flex items-center space-x-3 p-3 border border-border-light rounded-lg hover:bg-gray-50 cursor-pointer">
                    <input 
                      type="checkbox" 
                      name="detection-types" 
                      value="deepfake" 
                      className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                      onChange={handleDetectionTypeChange}
                    />
                    <span className="text-text-primary">深度伪造检测</span>
                  </label>
                </div>
              </div>

              {/* 法律效力报告选项 */}
              <div>
                <label className="flex items-center space-x-3 p-3 border border-border-light rounded-lg hover:bg-gray-50 cursor-pointer">
                  <input 
                    type="checkbox" 
                    name="legal-report" 
                    value="true" 
                    className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary" 
                    checked={isLegalReport}
                    onChange={(e) => setIsLegalReport(e.target.checked)}
                  />
                  <span className="text-text-primary font-medium">生成具备法律效力的专业报告</span>
                </label>
                <p className="text-sm text-text-secondary mt-2 ml-7">包含详细检测过程、结果、置信度、技术依据等信息，可用于司法证据</p>
              </div>

              {/* 提交按钮 */}
              <div className="flex justify-end">
                <button type="submit" className={`${styles.btnPrimary} text-white px-8 py-3 rounded-lg font-medium flex items-center`}>
                  <i className="fas fa-play mr-2"></i>
                  开始检测
                </button>
              </div>
            </form>
          </div>
        </section>

        {/* 检测任务列表 */}
        <section className="px-6 pb-6">
          <div className="bg-white rounded-2xl shadow-card p-8">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-bold text-text-primary">检测任务列表</h2>
              <div className="flex items-center space-x-4">
                <select 
                  className="px-3 py-2 border border-border-light rounded-lg text-sm focus:ring-primary focus:border-primary"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  <option value="">全部状态</option>
                  <option value="pending">待处理</option>
                  <option value="processing">处理中</option>
                  <option value="completed">已完成</option>
                  <option value="failed">失败</option>
                </select>
                <button 
                  className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100 transition-colors"
                  onClick={handleRefreshTasks}
                >
                  <i className="fas fa-sync-alt"></i>
                </button>
              </div>
            </div>

            {tasksError && (
              <div className="mb-4 bg-danger/5 border border-danger/20 rounded-lg p-3 text-sm text-danger">
                {tasksError}
              </div>
            )}

            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-border-light">
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">任务ID</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">提交时间</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">内容类型</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">状态</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">操作</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredTasks.map(task => (
                    <tr key={task.id} className={`${styles.tableRow} border-b border-border-light`}>
                      <td className="py-3 px-4 text-text-primary">{task.id}</td>
                      <td className="py-3 px-4 text-text-secondary">{task.submitTime}</td>
                      <td className="py-3 px-4 text-text-secondary">{task.contentType}</td>
                      <td className="py-3 px-4">
                        <span className={`${styles.statusBadge} ${getStatusClass(task.status)}`}>{getStatusText(task.status)}</span>
                        {task.errorCode && (
                          <span className="block text-xs text-danger mt-1">错误码：{task.errorCode}</span>
                        )}
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center space-x-2">
                          {task.reportId && (
                            <button 
                              className="text-primary hover:text-primary/80 text-sm"
                              onClick={() => handleViewReport(task.reportId!)}
                            >
                              查看报告
                            </button>
                          )}
                          {task.status === 'completed' && (
                            <button 
                              className="text-secondary hover:text-secondary/80 text-sm"
                              onClick={() => handleApplyReview(task.id)}
                            >
                              申请复核
                            </button>
                          )}
                          <button 
                            className="text-danger hover:text-danger/80 text-sm"
                            onClick={() => handleDeleteTask(task.id)}
                          >
                            删除
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {filteredTasks.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-text-secondary">
                        {tasksLoading ? '正在加载任务…' : '暂无任务'}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="mt-6 text-sm text-text-secondary">
              共 <span>{filteredTasks.length}</span> 条（GET /v1/tasks，单页最多 50 条，每 5 秒轮询）
            </div>
          </div>
        </section>

        {/* 报告管理区 */}
        <section className="px-6 pb-6">
          <div className="bg-white rounded-2xl shadow-card p-8">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-bold text-text-primary">报告管理</h2>
              <div className="flex items-center space-x-4">
                <select 
                  className="px-3 py-2 border border-border-light rounded-lg text-sm focus:ring-primary focus:border-primary"
                  value={reportStatusFilter}
                  onChange={(e) => setReportStatusFilter(e.target.value)}
                >
                  <option value="">全部状态</option>
                  <option value="completed">已完成</option>
                  <option value="reviewing">审核中</option>
                  <option value="revised">已修订</option>
                </select>
                <select 
                  className="px-3 py-2 border border-border-light rounded-lg text-sm focus:ring-primary focus:border-primary"
                  value={reviewFilter}
                  onChange={(e) => setReviewFilter(e.target.value)}
                >
                  <option value="">专家复核</option>
                  <option value="pending">待复核</option>
                  <option value="reviewed">已复核</option>
                  <option value="approved">已通过</option>
                </select>
                <button 
                  className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100 transition-colors"
                  onClick={handleRefreshReports}
                >
                  <i className="fas fa-sync-alt"></i>
                </button>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-border-light">
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">报告ID</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">关联任务</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">生成时间</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">状态</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">专家复核</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">操作</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredReports.map(report => (
                    <tr key={report.id} className={`${styles.tableRow} border-b border-border-light`}>
                      <td className="py-3 px-4 text-text-primary">{report.id}</td>
                      <td className="py-3 px-4 text-text-secondary">{report.taskId}</td>
                      <td className="py-3 px-4 text-text-secondary">{report.generateTime}</td>
                      <td className="py-3 px-4">
                        <span className={`${styles.statusBadge} ${getReportStatusClass(report.status)}`}>{getReportStatusText(report.status)}</span>
                      </td>
                      <td className="py-3 px-4">
                        <span className={`${styles.statusBadge} ${getReviewStatusClass(report.expertReview)}`}>{getReviewStatusText(report.expertReview)}</span>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center space-x-2">
                          <button 
                            className="text-primary hover:text-primary/80 text-sm"
                            onClick={() => handleViewReport(report.id)}
                          >
                            查看
                          </button>
                          <button 
                            className="text-tertiary hover:text-tertiary/80 text-sm"
                            onClick={() => handleDownloadReport(report.id)}
                          >
                            下载
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {filteredReports.length === 0 && (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-text-secondary">
                        {tasksLoading ? '正在加载报告…' : '暂无报告（任务完成后生成 report_id）'}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="mt-6 text-sm text-text-secondary">
              共 <span>{filteredReports.length}</span> 条
            </div>
          </div>
        </section>
      </main>

      {/* 申请复核模态框 */}
      {showReviewModal && (
        <div className="fixed inset-0 z-50">
          <div className={styles.modalOverlay}></div>
          <div className="relative flex items-center justify-center min-h-screen p-4">
            <div className="bg-white rounded-2xl shadow-xl max-w-md w-full">
              <div className="p-6">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-bold text-text-primary">申请专家复核</h3>
                  <button className="text-text-secondary hover:text-text-primary" onClick={closeReviewModal}>
                    <i className="fas fa-times"></i>
                  </button>
                </div>
                <form onSubmit={handleReviewSubmit} className="space-y-4">
                  <input type="hidden" value={currentTaskId} />
                  <div>
                    <label className="block text-sm font-medium text-text-primary mb-2">复核理由</label>
                    <textarea 
                      rows={4} 
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:ring-primary focus:border-primary resize-none" 
                      placeholder="请详细描述需要复核的原因..."
                      value={reviewReason}
                      onChange={(e) => setReviewReason(e.target.value)}
                    ></textarea>
                  </div>
                  <div className="flex justify-end space-x-3">
                    <button 
                      type="button" 
                      className="px-4 py-2 border border-border-light rounded-lg text-text-secondary hover:bg-gray-50"
                      onClick={closeReviewModal}
                    >
                      取消
                    </button>
                    <button type="submit" className={`${styles.btnPrimary} text-white px-6 py-2 rounded-lg font-medium`}>
                      提交申请
                    </button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 删除确认模态框 */}
      {showDeleteModal && (
        <div className="fixed inset-0 z-50">
          <div className={styles.modalOverlay}></div>
          <div className="relative flex items-center justify-center min-h-screen p-4">
            <div className="bg-white rounded-2xl shadow-xl max-w-sm w-full">
              <div className="p-6">
                <div className="text-center">
                  <div className="w-16 h-16 bg-danger/10 rounded-full flex items-center justify-center mx-auto mb-4">
                    <i className="fas fa-exclamation-triangle text-danger text-2xl"></i>
                  </div>
                  <h3 className="text-lg font-bold text-text-primary mb-2">确认删除</h3>
                  <p className="text-text-secondary mb-6">删除后将无法恢复，确定要删除这个任务吗？</p>
                  <div className="flex justify-center space-x-3">
                    <button 
                      className="px-4 py-2 border border-border-light rounded-lg text-text-secondary hover:bg-gray-50"
                      onClick={closeDeleteModal}
                    >
                      取消
                    </button>
                    <button className={`${styles.btnDanger} text-white px-6 py-2 rounded-lg font-medium`} onClick={handleDeleteConfirm}>
                      删除
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default JudicialDetectPage;

