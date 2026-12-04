

import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';
import { PublicShell } from '../../components/AppShell';
import {
  detectImage,
  detectText,
  detectAudio,
  detectVideo,
  detectDeepfake,
  listTasks,
  ApiError,
  DetectionData,
  EvidenceImage,
  Box,
} from '../../services/api';
import EvidenceGrid from '../../components/EvidenceGrid';
import ImageLayer from '../../components/ImageLayer';
import MetricPanel from '../../components/MetricPanel';
import { presentVerdict } from '../../entities/report/model';

const TABS: Array<{ id: TabType; label: string }> = [
  { id: 'image', label: '图片检测' },
  { id: 'deepfake', label: '深度伪造' },
  { id: 'audio', label: '音频检测' },
  { id: 'video', label: '视频检测' },
  { id: 'text', label: '文本检测' },
  { id: 'custom-algorithm', label: '自定义算法' },
];

type TabType = 'image' | 'deepfake' | 'audio' | 'video' | 'text' | 'custom-algorithm';

interface RecentTask {
  id: string;
  contentType: string;
  submitTime: string;
  status: string;
  reportId: string | null;
  errorCode: string | null;
}

const FreeDetectorPage: React.FC = () => {
  const navigate = useNavigate();
  
  // 状态管理
  const [activeTab, setActiveTab] = useState<TabType>('image');
  const [showDetectionResult, setShowDetectionResult] = useState(false);
  // 结果全部来自 /v1/detect/image 的 data 段，页面不再自造真假/置信度/耗时
  const [detectionData, setDetectionData] = useState<DetectionData | null>(null);
  const [detectError, setDetectError] = useState('');
  const [isDetecting, setIsDetecting] = useState(false);

  // 上传文件状态
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [deepfakeFile, setDeepfakeFile] = useState<File | null>(null);
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [algorithmFile, setAlgorithmFile] = useState<File | null>(null);
  const [textContent, setTextContent] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);
  // 检测历史全部来自 GET /v1/tasks（不再有静态假行）
  const [recentTasks, setRecentTasks] = useState<RecentTask[]>([]);
  const [recentError, setRecentError] = useState('');

  // 算法配置状态
  const [algorithmName, setAlgorithmName] = useState('');
  const [algorithmDescription, setAlgorithmDescription] = useState('');
  const [algorithmType, setAlgorithmType] = useState('image');

  // Refs
  const imageInputRef = useRef<HTMLInputElement>(null);
  const deepfakeInputRef = useRef<HTMLInputElement>(null);
  const audioInputRef = useRef<HTMLInputElement>(null);
  const videoInputRef = useRef<HTMLInputElement>(null);
  const algorithmInputRef = useRef<HTMLInputElement>(null);

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '免费检测工具 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const loadRecentTasks = async () => {
    try {
      const res = await listTasks(10);
      setRecentTasks(
        (res.items || []).map((row) => ({
          id: row.task_id,
          contentType: row.content_type,
          submitTime: row.submitTime || row.created_at || '',
          status: row.status,
          reportId: row.report_id,
          errorCode: row.error_code || null,
        }))
      );
      setRecentError('');
    } catch (error) {
      setRecentError(
        error instanceof ApiError
          ? `检测历史加载失败：${error.message}（${error.code}）`
          : '检测历史加载失败：网络错误，请确认 VITE_API_BASE_URL 与网关状态'
      );
    }
  };

  useEffect(() => {
    loadRecentTasks();
  }, []);


  // 标签页切换
  const handleTabChange = (tab: TabType) => {
    setActiveTab(tab);
    setShowDetectionResult(false);
  };

  // 拖拽处理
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
    const files = e.dataTransfer.files;
    if (files.length > 0 && activeTab === 'image') {
      const file = files[0];
      if (file.type.startsWith('image/')) {
        handleImageUpload(file);
      }
    }
  };

  // 文件上传处理
  const handleImageUpload = (file: File) => {
    if (file.size > 10 * 1024 * 1024) {
      alert('文件大小不能超过10MB');
      return;
    }
    setImageFile(file);
  };

  const handleDeepfakeUpload = (file: File) => {
    if (file.size > 10 * 1024 * 1024) {
      alert('文件大小不能超过10MB');
      return;
    }
    setDeepfakeFile(file);
  };

  const handleAudioUpload = (file: File) => {
    if (file.size > 50 * 1024 * 1024) {
      alert('文件大小不能超过50MB');
      return;
    }
    setAudioFile(file);
  };

  const handleVideoUpload = (file: File) => {
    if (file.size > 200 * 1024 * 1024) {
      alert('文件大小不能超过200MB');
      return;
    }
    setVideoFile(file);
  };

  const handleAlgorithmUpload = (file: File) => {
    if (file.size > 20 * 1024 * 1024) {
      alert('文件大小不能超过20MB');
      return;
    }
    setAlgorithmFile(file);
  };

  // 移除文件
  const handleRemoveImage = () => {
    setImageFile(null);
    if (imageInputRef.current) {
      imageInputRef.current.value = '';
    }
  };

  const handleRemoveDeepfake = () => {
    setDeepfakeFile(null);
    if (deepfakeInputRef.current) {
      deepfakeInputRef.current.value = '';
    }
  };

  const handleRemoveAudio = () => {
    setAudioFile(null);
    if (audioInputRef.current) {
      audioInputRef.current.value = '';
    }
  };

  const handleRemoveVideo = () => {
    setVideoFile(null);
    if (videoInputRef.current) {
      videoInputRef.current.value = '';
    }
  };

  const handleRemoveAlgorithm = () => {
    setAlgorithmFile(null);
    setAlgorithmName('');
    setAlgorithmDescription('');
    setAlgorithmType('image');
    if (algorithmInputRef.current) {
      algorithmInputRef.current.value = '';
    }
  };

  // 文本输入处理
  const handleTextChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const value = e.target.value;
    if (value.length <= 10000) {
      setTextContent(value);
    }
  };

  // 开始检测：五个模态各走 /v1/detect/{image,deepfake,audio,video,text}；结果统一来自接口
  const handleStartDetection = async () => {
    setDetectError('');
    setShowDetectionResult(false);
    setDetectionData(null);

    if (activeTab === 'custom-algorithm') {
      setDetectError('自定义算法能力暂不支持（后端 501，仅支持平台内置算法）');
      return;
    }

    setIsDetecting(true);
    try {
      let data: DetectionData | null = null;
      if (activeTab === 'image') {
        if (!imageFile) return;
        data = await detectImage(imageFile, 'free');
      } else if (activeTab === 'deepfake') {
        if (!deepfakeFile) return;
        data = await detectDeepfake(deepfakeFile);
      } else if (activeTab === 'audio') {
        if (!audioFile) return;
        data = await detectAudio(audioFile);
      } else if (activeTab === 'video') {
        if (!videoFile) return;
        data = await detectVideo(videoFile, 'free');
      } else if (activeTab === 'text') {
        if (!textContent) return;
        data = await detectText(textContent);
      }
      if (!data) return;
      setDetectionData(data);
      setShowDetectionResult(true);
      await loadRecentTasks();
    } catch (error) {
      if (error instanceof ApiError) {
        setDetectError(
          error.code === 415
            ? `文件格式不支持：${error.message}（音频仅 WAV PCM；图片/视频格式以接口说明为准）`
            : error.code === 501
              ? '该检测能力暂不支持（后端 501 not_implemented）'
              : `检测失败：${error.message}（${error.code}）`
        );
      } else {
        setDetectError('网络错误：无法连接后端，请确认 VITE_API_BASE_URL 与网关状态');
      }
    } finally {
      setIsDetecting(false);
    }
  };

  // 算法集成
  const handleIntegrateAlgorithm = () => {
    if (!algorithmName.trim()) {
      alert('请输入算法名称');
      return;
    }
    
    alert('自定义算法能力暂不支持（后端返回 501 not_implemented）：首版仅支持平台内置算法，无需上传 .py。');
    navigate('/api-doc');
  };

  // 格式化文件大小
  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const contentTypeLabel = (ct: string): string =>
    ({ image: '图片', deepfake: '深度伪造', audio: '音频', video: '视频', text: '文本' } as Record<string, string>)[ct] ||
    ct ||
    '未知';
  const contentTypeIcon = (ct: string): string =>
    ({ image: 'fa-image', deepfake: 'fa-user-shield', audio: 'fa-microphone', video: 'fa-video', text: 'fa-file-alt' } as Record<string, string>)[ct] ||
    'fa-file';

  // 展示字段派生：缺失一律显示 —
  const confidenceText =
    detectionData && typeof detectionData.confidence === 'number' ? `${detectionData.confidence}%` : '—';
  const totalMs = detectionData?.evidence?.timings?.total_ms;
  const timeText = typeof totalMs === 'number' ? `${(totalMs / 1000).toFixed(1)}s` : '—';
  const agentsText = detectionData ? String(detectionData.agents?.length || 1) : '—';
  const analysisText = detectionData
    ? detectionData.rationale?.map((item) => item.text).join('；') || '无'
    : '';
  const calibrated = detectionData ? detectionData.metrics?.calibrated === true : false;
  // 结论呈现单一出口：suspicious/undetermined 不再套绿色对勾（README 已知问题 #18）。
  const presentation = detectionData
    ? presentVerdict({
      verdict: detectionData.result,
      confidence: typeof detectionData.confidence === 'number' ? detectionData.confidence / 100 : 0,
      calibrated,
      crossModalApplied: detectionData.metrics?.cross_modal_applied === true,
    })
    : null;
  const tone = presentation?.tone ?? 'gray';
  const toneBg = tone === 'green' ? 'bg-[#e9f2ef]' : tone === 'amber' ? 'bg-[#fbf3e3]' : tone === 'red' ? 'bg-[#f8ebe8]' : 'bg-[#f1f2f4]';
  const toneIcon = tone === 'green' ? 'fa-check text-[#1d6152]' : tone === 'amber' ? 'fa-exclamation-circle text-[#b07d1a]' : tone === 'red' ? 'fa-exclamation-triangle text-[#ad3529]' : 'fa-minus text-[#6d757e]';
  const toneText = tone === 'green' ? 'text-[#1d6152]' : tone === 'amber' ? 'text-[#b07d1a]' : tone === 'red' ? 'text-[#ad3529]' : 'text-[#6d757e]';
  const evidenceImages: Record<string, EvidenceImage> = detectionData?.evidence?.images || {};
  const evidenceBoxes: Box[] = detectionData?.evidence?.boxes || [];
  const overlayImage = evidenceImages.deep_heatmap?.url || evidenceImages.deep_overlay?.url;
  const reportHref = detectionData?.report_id
    ? `/report-detail?report_id=${detectionData.report_id}`
    : '#';

  return (
    <PublicShell>
      <div className="dg-noprint border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
        <div className="dg-wrap flex flex-wrap items-end justify-between gap-4 py-8">
          <div>
            <span className="dg-kicker">免费检测 / FREE DETECT</span>
            <h1 className="dg-h2 mt-4">上传一份材料，看它有没有被改过</h1>
            <p className="dg-body mt-2 max-w-[760px]">
              五模态共用一套判定契约：返回结论、置信度、可定位证据与可追溯记录；材料不出域。
            </p>
          </div>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>calibrated=false · 单图 10–25s</span>
        </div>
      </div>
      <div className="dg-wrap py-10">
        {/* 内容区域 */}
        <div className="space-y-8">
          {/* 内容类型选择标签页 */}
          <div className="mb-8">
            <div className="flex flex-wrap gap-1 border-b" role="tablist" style={{ borderColor: 'var(--dg-line)' }}>
              {TABS.map((t) => {
                const on = activeTab === t.id;
                return (
                  <button
                    key={t.id}
                    onClick={() => handleTabChange(t.id)}
                    role="tab"
                    aria-selected={on}
                    className="-mb-px border-b-2 px-4 py-2.5 text-[13px] transition-colors"
                    style={{
                      borderColor: on ? 'var(--dg-ink)' : 'transparent',
                      color: on ? 'var(--dg-ink)' : 'var(--dg-ink-3)',
                      fontWeight: on ? 600 : 400,
                    }}
                  >
                    {t.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* 检测内容区域 */}
          <div className="space-y-6">
            {/* 图片检测内容 */}
            {activeTab === 'image' && (
              <div className="dg-card  p-8">
                <h3 className="text-xl font-bold text-[#14181d] mb-6">图片检测</h3>
                <p className="text-[#6d757e] mb-6">支持JPG、PNG、WEBP等格式，检测AI生成、PS篡改、图像拼接等伪造痕迹</p>
                
                {/* 上传区域 */}
                <div 
                  className={`${styles.uploadArea} ${isDragOver ? styles.uploadAreaDragover : ''} rounded-[2px] p-8 text-center mb-6`}
                  onDragOver={handleDragOver}
                  onDragLeave={handleDragLeave}
                  onDrop={handleDrop}
                >
                  <input 
                    type="file" 
                    ref={imageInputRef}
                    accept="image/*" 
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleImageUpload(e.target.files[0])}
                  />
                  {!imageFile ? (
                    <div className="space-y-4">
                      <div className="mx-auto flex h-14 w-14 items-center justify-center border" style={{ borderColor: 'var(--dg-line-2)' }}>
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
                          <path d="M12 16V4M7 9l5-5 5 5" />
                          <path d="M4 20h16" />
                        </svg>
                      </div>
                      <div>
                        <p className="text-lg font-medium text-[#14181d] mb-2">拖拽图片到此处或点击上传</p>
                        <p className="text-sm text-[#6d757e]">支持 JPG、PNG、WEBP 格式，最大 10MB</p>
                      </div>
                      <button 
                        onClick={() => imageInputRef.current?.click()}
                        className={'dg-btn dg-btn--primary'}
                      >
                        选择图片文件
                      </button>
                    </div>
                  ) : (
                    <div>
                      <img 
                        src={URL.createObjectURL(imageFile)} 
                        alt="预览图片" 
                        className="max-w-md mx-auto rounded-lg shadow-sm"
                      />
                      <div className="mt-4">
                        <p className="text-sm text-[#6d757e]">{imageFile.name}</p>
                        <button 
                          onClick={handleRemoveImage}
                          className="text-[#ad3529] hover:underline mt-2"
                        >
                          移除图片
                        </button>
                      </div>
                    </div>
                  )}
                </div>
                
                {/* 检测按钮 */}
                <div className="text-center">
                  <button 
                    onClick={handleStartDetection}
                    disabled={!imageFile || isDetecting}
                    className="dg-btn dg-btn--primary"
                  >
                    开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 深度伪造检测内容（基线：肤色人脸候选 + 经典取证特征） */}
            {activeTab === 'deepfake' && (
              <div className="dg-card  p-8">
                <h3 className="text-xl font-bold text-[#14181d] mb-6">深度伪造检测</h3>
                <p className="text-[#6d757e] mb-6">
                  上传含人脸的图片，检测换脸/合成痕迹（肤色人脸候选 + 高通残差/8×8 块效应/色度高频）。
                  这是基线启发式，不是 deepfake 模型，阈值未校准。
                </p>

                <div className={`${styles.uploadArea} rounded-[2px] p-8 text-center mb-6`}>
                  <input
                    type="file"
                    ref={deepfakeInputRef}
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleDeepfakeUpload(e.target.files[0])}
                  />
                  {!deepfakeFile ? (
                    <div className="space-y-4">
                      <div className="w-16 h-16 bg-[#14181d]/10 rounded-full flex items-center justify-center mx-auto">
                      </div>
                      <div>
                        <p className="text-lg font-medium text-[#14181d] mb-2">拖拽人脸图片到此处或点击上传</p>
                        <p className="text-sm text-[#6d757e]">支持 JPG、PNG、WEBP，最大 10MB</p>
                      </div>
                      <button
                        onClick={() => deepfakeInputRef.current?.click()}
                        className="dg-btn dg-btn--primary"
                      >
                        选择人脸图片
                      </button>
                    </div>
                  ) : (
                    <div>
                      <img
                        src={URL.createObjectURL(deepfakeFile)}
                        alt="预览图片"
                        className="max-w-md mx-auto rounded-lg shadow-sm"
                      />
                      <div className="mt-4">
                        <p className="text-sm text-[#6d757e]">{deepfakeFile.name}</p>
                        <button onClick={handleRemoveDeepfake} className="text-[#ad3529] hover:underline mt-2">
                          移除图片
                        </button>
                      </div>
                    </div>
                  )}
                </div>

                <div className="text-center">
                  <button
                    onClick={handleStartDetection}
                    disabled={!deepfakeFile || isDetecting}
                    className="dg-btn dg-btn--primary"
                  >
                    开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 音频检测内容 */}
            {activeTab === 'audio' && (
              <div className="dg-card  p-8">
                <h3 className="text-xl font-bold text-[#14181d] mb-6">音频检测</h3>
                <p className="text-[#6d757e] mb-6">
                  仅支持 WAV PCM（无 ffmpeg，MP3/FLAC 请先转 WAV）；检测复制段与拼接突变（基线，阈值未校准）。
                </p>
                
                {/* 上传区域 */}
                <div className={`${styles.uploadArea} rounded-[2px] p-8 text-center mb-6`}>
                  <input 
                    type="file" 
                    ref={audioInputRef}
                    accept="audio/*" 
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleAudioUpload(e.target.files[0])}
                  />
                  {!audioFile ? (
                    <div className="space-y-4">
                      <div className="w-16 h-16 bg-[#14181d]/10 rounded-full flex items-center justify-center mx-auto">
                      </div>
                      <div>
                        <p className="text-lg font-medium text-[#14181d] mb-2">拖拽音频到此处或点击上传</p>
                        <p className="text-sm text-[#6d757e]">仅 WAV PCM，最大 50MB</p>
                      </div>
                      <button 
                        onClick={() => audioInputRef.current?.click()}
                        className={'dg-btn dg-btn--ghost'}
                      >
                        选择音频文件
                      </button>
                    </div>
                  ) : (
                    <div>
                      <div className="bg-[#ece8e1] rounded-lg p-4 max-w-md mx-auto">
                        <div className="flex items-center space-x-4">
                          <div className="w-12 h-12 bg-[#14181d]/10 rounded-lg flex items-center justify-center">
                          </div>
                          <div className="flex-1 text-left">
                            <p className="font-medium text-[#14181d]">{audioFile.name}</p>
                            <p className="text-sm text-[#6d757e]">{formatFileSize(audioFile.size)}</p>
                          </div>
                        </div>
                      </div>
                      <div className="mt-4">
                        <button 
                          onClick={handleRemoveAudio}
                          className="text-[#ad3529] hover:underline"
                        >
                          移除音频
                        </button>
                      </div>
                    </div>
                  )}
                </div>
                
                {/* 检测按钮 */}
                <div className="text-center">
                  <button 
                    onClick={handleStartDetection}
                    disabled={!audioFile || isDetecting}
                    className="dg-btn dg-btn--ghost"
                  >
                    开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 视频检测内容 */}
            {activeTab === 'video' && (
              <div className="dg-card  p-8">
                <h3 className="text-xl font-bold text-[#14181d] mb-6">视频检测</h3>
                <p className="text-[#6d757e] mb-6">
                  支持 MP4、AVI、MOV 等格式（本机 cv2 解码）；按 1fps 最多抽 6 帧复用图像通道（基线，未校准），不覆盖时序拼接/帧率异常。
                </p>
                
                {/* 上传区域 */}
                <div className={`${styles.uploadArea} rounded-[2px] p-8 text-center mb-6`}>
                  <input 
                    type="file" 
                    ref={videoInputRef}
                    accept="video/*" 
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleVideoUpload(e.target.files[0])}
                  />
                  {!videoFile ? (
                    <div className="space-y-4">
                      <div className="mx-auto flex h-14 w-14 items-center justify-center border" style={{ borderColor: 'var(--dg-line-2)' }}>
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
                          <path d="M12 16V4M7 9l5-5 5 5" />
                          <path d="M4 20h16" />
                        </svg>
                      </div>
                      <div>
                        <p className="text-lg font-medium text-[#14181d] mb-2">拖拽视频到此处或点击上传</p>
                        <p className="text-sm text-[#6d757e]">支持 MP4、AVI、MOV 格式，最大 200MB</p>
                      </div>
                      <button 
                        onClick={() => videoInputRef.current?.click()}
                        className="dg-btn dg-btn--ghost"
                      >
                        选择视频文件
                      </button>
                    </div>
                  ) : (
                    <div>
                      <div className="max-w-md mx-auto">
                        <video 
                          src={URL.createObjectURL(videoFile)} 
                          controls 
                          className="w-full rounded-lg shadow-sm"
                        />
                      </div>
                      <div className="mt-4">
                        <p className="text-sm text-[#6d757e]">{videoFile.name}</p>
                        <button 
                          onClick={handleRemoveVideo}
                          className="text-[#ad3529] hover:underline mt-2"
                        >
                          移除视频
                        </button>
                      </div>
                    </div>
                  )}
                </div>
                
                {/* 检测按钮 */}
                <div className="text-center">
                  <button 
                    onClick={handleStartDetection}
                    disabled={!videoFile || isDetecting}
                    className="dg-btn dg-btn--ghost"
                  >
                    开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 文本检测内容 */}
            {activeTab === 'text' && (
              <div className="dg-card  p-8">
                <h3 className="text-xl font-bold text-[#14181d] mb-6">文本检测</h3>
                <p className="text-[#6d757e] mb-6">
                  检测复制粘贴型重复段落（字符 n-gram；基线，阈值未校准）；不检测 AI 改写、语义或事实错误。
                </p>
                
                {/* 文本输入区域 */}
                <div className="mb-6">
                  <label htmlFor="text-input" className="block text-sm font-medium text-[#14181d] mb-3">请输入或粘贴要检测的文本内容</label>
                  <textarea 
                    id="text-input"
                    rows={8}
                    value={textContent}
                    onChange={handleTextChange}
                    className="w-full px-4 py-3 border border-[#ddd8d0] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#14181d] focus:border-transparent resize-none" 
                    placeholder="在此输入文本内容..."
                  />
                  <div className="flex justify-between items-center mt-2">
                    <p className="text-sm text-[#6d757e]">支持中英文检测，建议文本长度不超过10000字符</p>
                    <span className="text-sm text-[#6d757e]">{textContent.length}/10000</span>
                  </div>
                </div>
                
                {/* 检测按钮 */}
                <div className="text-center">
                  <button 
                    onClick={handleStartDetection}
                    disabled={!textContent || isDetecting}
                    className="dg-btn dg-btn--ghost"
                  >
                    开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 自定义算法内容 */}
            {activeTab === 'custom-algorithm' && (
              <div className="dg-card  p-8">
                <h3 className="text-xl font-bold text-[#14181d] mb-6">自定义算法集成</h3>
                <p className="text-[#6d757e] mb-6">上传您自己的检测算法，与DeepGuardian系统集成使用</p>
                
                {/* 算法上传区域 */}
                <div className={`${styles.uploadArea} rounded-[2px] p-8 text-center mb-6`}>
                  <input 
                    type="file" 
                    ref={algorithmInputRef}
                    accept=".py,.zip,.tar.gz" 
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleAlgorithmUpload(e.target.files[0])}
                  />
                  {!algorithmFile ? (
                    <div className="space-y-4">
                      <div className="mx-auto flex h-14 w-14 items-center justify-center border" style={{ borderColor: 'var(--dg-line-2)' }}>
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
                          <path d="M12 16V4M7 9l5-5 5 5" />
                          <path d="M4 20h16" />
                        </svg>
                      </div>
                      <div>
                        <p className="text-lg font-medium text-[#14181d] mb-2">上传您的自定义算法</p>
                        <p className="text-sm text-[#6d757e]">支持 Python 文件(.py)或压缩包(.zip, .tar.gz)，最大 20MB</p>
                      </div>
                      <button 
                        onClick={() => algorithmInputRef.current?.click()}
                        className="dg-btn dg-btn--ghost"
                      >
                        选择算法文件
                      </button>
                    </div>
                  ) : (
                    <div>
                      <div className="bg-[#ece8e1] rounded-lg p-4 max-w-md mx-auto">
                        <div className="flex items-center space-x-4">
                          <div className="w-12 h-12 bg-[#14181d]/[0.06] rounded-lg flex items-center justify-center">
                          </div>
                          <div className="flex-1 text-left">
                            <p className="font-medium text-[#14181d]">{algorithmFile.name}</p>
                            <p className="text-sm text-[#6d757e]">{formatFileSize(algorithmFile.size)}</p>
                          </div>
                        </div>
                      </div>
                      <div className="mt-4">
                        <button 
                          onClick={handleRemoveAlgorithm}
                          className="text-[#ad3529] hover:underline"
                        >
                          移除算法
                        </button>
                      </div>
                    </div>
                  )}
                </div>
                
                {/* 算法配置区域 */}
                {algorithmFile && (
                  <div className="mb-6">
                    <h4 className="font-medium text-[#14181d] mb-3">算法配置</h4>
                    <div className="space-y-4">
                      <div>
                        <label htmlFor="algorithm-name" className="block text-sm font-medium text-[#14181d] mb-1">算法名称</label>
                        <input 
                          type="text" 
                          id="algorithm-name"
                          value={algorithmName}
                          onChange={(e) => setAlgorithmName(e.target.value)}
                          className="w-full px-4 py-2 border border-[#ddd8d0] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#14181d] focus:border-transparent" 
                          placeholder="请输入算法名称"
                        />
                      </div>
                      <div>
                        <label htmlFor="algorithm-description" className="block text-sm font-medium text-[#14181d] mb-1">算法描述</label>
                        <textarea 
                          id="algorithm-description"
                          rows={3}
                          value={algorithmDescription}
                          onChange={(e) => setAlgorithmDescription(e.target.value)}
                          className="w-full px-4 py-2 border border-[#ddd8d0] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#14181d] focus:border-transparent" 
                          placeholder="请简要描述算法功能和用途"
                        />
                      </div>
                      <div>
                        <label htmlFor="algorithm-type" className="block text-sm font-medium text-[#14181d] mb-1">算法类型</label>
                        <select 
                          id="algorithm-type"
                          value={algorithmType}
                          onChange={(e) => setAlgorithmType(e.target.value)}
                          className="w-full px-4 py-2 border border-[#ddd8d0] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#14181d] focus:border-transparent"
                        >
                          <option value="image">图像检测</option>
                          <option value="audio">音频检测</option>
                          <option value="video">视频检测</option>
                          <option value="text">文本检测</option>
                        </select>
                      </div>
                    </div>
                  </div>
                )}
                
                {/* 集成按钮 */}
                <div className="text-center">
                  <button 
                    onClick={handleIntegrateAlgorithm}
                    disabled={!algorithmFile || !algorithmName.trim()}
                    className="dg-btn dg-btn--ghost"
                  >
                    集成算法
                  </button>
                </div>
                
                {/* 集成说明 */}
                <div className="mt-8 bg-[#ece8e1] rounded-lg p-6">
                  <h4 className="font-medium text-[#14181d] mb-3">集成说明</h4>
                  <ul className="text-[#6d757e] space-y-2">
                    <li className="flex items-start">
                      <span>Python算法需实现标准接口，详情请参考<Link to="/api-doc" className="text-[#14181d] hover:underline">API文档</Link></span>
                    </li>
                    <li className="flex items-start">
                      <span>算法集成后，您可以在检测任务中选择使用自定义算法</span>
                    </li>
                    <li className="flex items-start">
                      <span>企业用户可联系技术支持获取更多集成帮助</span>
                    </li>
                  </ul>
                </div>
              </div>
            )}
          </div>

          {/* 检测失败：只显示错误卡片，不显示真假结论 */}
          {detectError && (
            <div className="mt-6 bg-[#f8ebe8] border border-[#e6ccc6] rounded-[2px] p-6">
              <h3 className="font-semibold text-[#ad3529] mb-2">
                检测未完成
              </h3>
              <p className="text-sm text-[#6d757e]">{detectError}</p>
            </div>
          )}

          {/* 检测结果展示区 */}
          {showDetectionResult && detectionData && (
            <div>
              <div className="dg-card  p-8">
                <div className="flex items-center justify-between mb-6">
                  <h3 className="text-xl font-bold text-[#14181d]">检测结果</h3>
                  <button 
                    onClick={() => setShowDetectionResult(false)}
                    className="text-[#6d757e] text-[#14181d]:text-[#ad3529] transition-colors"
                  >
                  </button>
                </div>
                
                <div className={`${styles.resultCard} rounded-[2px] p-6 mb-6`}>
                  <div className="flex items-center space-x-4 mb-4">
                    <div className={`w-16 h-16 ${toneBg} rounded-full flex items-center justify-center`}>
                      <i className={`fas ${toneIcon} text-2xl`}></i>
                    </div>
                    <div>
                      <h4 className="text-xl font-bold text-[#14181d]">{presentation?.label || '—'}</h4>
                      {presentation?.caveat ? (
                        <p className="text-[12px] text-[#6d757e]">{presentation.caveat}</p>
                      ) : null}
                      <p className="text-[#6d757e]">
                        {detectionData.metrics?.method
                          ? `方法：${String(detectionData.metrics.method)}${calibrated ? '' : '（阈值未校准）'}`
                          : '检测结果来自后端接口'}
                      </p>
                    </div>
                  </div>
                  
                  <div className="grid md:grid-cols-3 gap-6 mb-6">
                    <div className="text-center">
                      <div className={`text-3xl font-bold ${toneText} mb-1`}>
                        {confidenceText}
                      </div>
                      <div className="text-sm text-[#6d757e]">置信度{calibrated ? '' : '（未校准）'}</div>
                    </div>
                    <div className="text-center">
                      <div className="text-3xl font-bold text-[#14181d] mb-1">{timeText}</div>
                      <div className="text-sm text-[#6d757e]">检测时间</div>
                    </div>
                    <div className="text-center">
                      <div className="text-3xl font-bold text-[#6d757e] mb-1">{agentsText}</div>
                      <div className="text-sm text-[#6d757e]">智能体数量</div>
                    </div>
                  </div>
                  
                  <div className="bg-[#ece8e1] rounded-lg p-4">
                    <h5 className="font-medium text-[#14181d] mb-3">检测分析摘要</h5>
                    <p className="text-[#6d757e]">
                      {analysisText}
                    </p>
                  </div>
                </div>

                {/* 证据与依据：图像模态含叠层/框，非图像模态只展示指标与 rationale */}
                <div className="grid md:grid-cols-2 gap-6 mb-6">
                  {evidenceImages.original ? (
                    <ImageLayer
                      original={evidenceImages.original.url}
                      overlay={overlayImage}
                      opacity={0.65}
                      boxes={evidenceBoxes}
                      showBoxes={true}
                    />
                  ) : (
                    <div className="bg-[#ece8e1] rounded-[2px] p-6 text-sm text-[#6d757e] flex items-center">
                      该模态无图像证据图；判定依据与指标见右侧。
                    </div>
                  )}
                  <MetricPanel metrics={detectionData.metrics} rationale={detectionData.rationale} />
                </div>
                {Object.keys(evidenceImages).length > 0 && (
                  <div className="mb-6">
                    <EvidenceGrid images={evidenceImages} />
                  </div>
                )}
                
                <div className="flex flex-col sm:flex-row gap-4 justify-center">
                  {detectionData.report_id ? (
                    <Link 
                      to={reportHref}
                      className="dg-btn dg-btn--primary"
                    >
                      查看详细报告
                    </Link>
                  ) : (
                    <span className="text-sm text-[#6d757e] self-center">本次未生成报告（report_id=null）</span>
                  )}
                  <button 
                    onClick={() => {
                      setShowDetectionResult(false);
                      handleRemoveImage();
                      handleRemoveDeepfake();
                      handleRemoveAudio();
                      handleRemoveVideo();
                      setTextContent('');
                    }}
                    className="border-2 border-[#14181d] text-[#14181d] px-6 py-3 rounded-lg font-medium text-[#14181d]:bg-[#14181d] text-[#14181d]:text-white transition-colors text-center"
                  >
                    开始新的检测
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* 检测历史记录 */}
          <div className="mt-8">
            <div className="dg-card  p-8">
              <div className="flex items-center justify-between mb-6">
                <h3 className="text-xl font-bold text-[#14181d]">检测历史</h3>
                <Link to="/user-center" className="text-[#14181d] text-[#14181d]:text-[#14181d]/80 text-sm font-medium">
                  查看全部 </Link>
              </div>
              
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="border-b border-[#ddd8d0]">
                      <th className="text-left py-3 px-4 font-medium text-[#6d757e]">内容类型</th>
                      <th className="text-left py-3 px-4 font-medium text-[#6d757e]">提交时间</th>
                      <th className="text-left py-3 px-4 font-medium text-[#6d757e]">检测结果</th>
                      <th className="text-left py-3 px-4 font-medium text-[#6d757e]">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentTasks.map((task) => (
                      <tr key={task.id} className="border-b border-[#ddd8d0] text-[#14181d]:bg-[#ece8e1]/50 transition-colors">
                        <td className="py-3 px-4">
                          <div className="flex items-center space-x-2">
                            <i className={`fas ${contentTypeIcon(task.contentType)} text-[#14181d]`}></i>
                            <span>{contentTypeLabel(task.contentType)}</span>
                          </div>
                        </td>
                        <td className="py-3 px-4 text-[#6d757e]">{task.submitTime || '—'}</td>
                        <td className="py-3 px-4">
                          <span
                            className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                              task.status === 'done'
                                ? 'bg-[#1d6152]/10 text-[#1d6152]'
                                : task.status === 'failed'
                                  ? 'bg-[#ad3529]/10 text-[#ad3529]'
                                  : 'bg-[#ece8e1] text-[#6d757e]'
                            }`}
                          >
                            {task.status === 'done'
                              ? '已完成'
                              : task.status === 'failed'
                                ? `失败（${task.errorCode || 'error'}）`
                                : '处理中'}
                          </span>
                        </td>
                        <td className="py-3 px-4">
                          {task.reportId ? (
                            <Link
                              to={`/report-detail?report_id=${task.reportId}`}
                              className="text-[#14181d] text-[#14181d]:text-[#14181d]/80 text-sm font-medium"
                            >
                              查看报告
                            </Link>
                          ) : (
                            <span className="text-sm text-[#6d757e]">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                    {recentTasks.length === 0 && (
                      <tr>
                        <td colSpan={4} className="py-8 text-center text-[#6d757e]">
                          {recentError || '暂无检测记录（登录后检测会写入 /v1/tasks）'}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </div>
    </PublicShell>
  );
};

export default FreeDetectorPage;

