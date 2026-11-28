

import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';
import llmService from '../../services/llm';
import type { ChatMessage as LLMChatMessage } from '../../types/llm';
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

interface Message {
  id: string;
  text: string;
  sender: 'user' | 'ai';
}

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
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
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

  // 移动端菜单切换
  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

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
  const result = detectionData ? detectionData.result : null;
  const isReal = result !== null ? result !== 'fake' : null;
  const confidenceText =
    detectionData && typeof detectionData.confidence === 'number' ? `${detectionData.confidence}%` : '—';
  const totalMs = detectionData?.evidence?.timings?.total_ms;
  const timeText = typeof totalMs === 'number' ? `${(totalMs / 1000).toFixed(1)}s` : '—';
  const agentsText = detectionData ? String(detectionData.agents?.length || 1) : '—';
  const analysisText = detectionData
    ? detectionData.rationale?.map((item) => item.text).join('；') || '无'
    : '';
  const calibrated = detectionData ? detectionData.metrics?.calibrated === true : false;
  const evidenceImages: Record<string, EvidenceImage> = detectionData?.evidence?.images || {};
  const evidenceBoxes: Box[] = detectionData?.evidence?.boxes || [];
  const overlayImage = evidenceImages.deep_heatmap?.url || evidenceImages.deep_overlay?.url;
  const reportHref = detectionData?.report_id
    ? `/report-detail?report_id=${detectionData.report_id}`
    : '#';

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
              <Link to="/home" className="text-text-secondary hover:text-primary py-1">首页</Link>
              <Link to="/free-detect" className="text-primary font-medium border-b-2 border-primary py-1">免费检测</Link>
              <Link to="/smart-consult" className="text-text-secondary hover:text-primary py-1">智能咨询</Link>
              <Link to="/solution" className="text-text-secondary hover:text-primary py-1">解决方案</Link>
              <Link to="/tech-adv" className="text-text-secondary hover:text-primary py-1">技术优势</Link>
              <Link to="/pricing" className="text-text-secondary hover:text-primary py-1">定价</Link>
              <Link to="/api-doc" className="text-text-secondary hover:text-primary py-1">API文档</Link>
              <Link to="/about-us" className="text-text-secondary hover:text-primary py-1">关于我们</Link>
            </nav>
            
            {/* 用户操作区 */}
            <div className="flex items-center space-x-4">
              <button className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100 transition-colors">
                <i className="fas fa-search"></i>
              </button>
              <Link to="/login" className="text-text-secondary hover:text-primary">登录</Link>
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
            <Link to="/free-detect" className="flex items-center space-x-3 px-3 py-2 rounded-lg bg-primary/10 text-primary font-medium">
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
                <h1 className="text-2xl font-bold text-text-primary">免费检测工具</h1>
                <nav className="text-sm text-text-secondary mt-1">
                  <Link to="/home" className="hover:text-primary">首页</Link>
                  <span className="mx-2">/</span>
                  <span>免费检测工具</span>
                </nav>
              </div>
            </div>
          </div>
        </section>

        {/* 内容区域 */}
        <div className="max-w-6xl mx-auto px-6 py-8">
          {/* 内容类型选择标签页 */}
          <div className="mb-8">
            <div className="flex space-x-4" role="tablist">
              <button 
                onClick={() => handleTabChange('image')}
                className={`px-6 py-3 text-sm font-medium rounded-lg focus:outline-none ${activeTab === 'image' ? styles.tabActive : styles.tabInactive}`}
                role="tab"
              >
                <i className="fas fa-image mr-2"></i>图片检测
              </button>
              <button 
                onClick={() => handleTabChange('deepfake')}
                className={`px-6 py-3 text-sm font-medium rounded-lg focus:outline-none ${activeTab === 'deepfake' ? styles.tabActive : styles.tabInactive}`}
                role="tab"
              >
                <i className="fas fa-user-shield mr-2"></i>深度伪造
              </button>
              <button 
                onClick={() => handleTabChange('audio')}
                className={`px-6 py-3 text-sm font-medium rounded-lg focus:outline-none ${activeTab === 'audio' ? styles.tabActive : styles.tabInactive}`}
                role="tab"
              >
                <i className="fas fa-microphone mr-2"></i>音频检测
              </button>
              <button 
                onClick={() => handleTabChange('video')}
                className={`px-6 py-3 text-sm font-medium rounded-lg focus:outline-none ${activeTab === 'video' ? styles.tabActive : styles.tabInactive}`}
                role="tab"
              >
                <i className="fas fa-video mr-2"></i>视频检测
              </button>
              <button 
                onClick={() => handleTabChange('text')}
                className={`px-6 py-3 text-sm font-medium rounded-lg focus:outline-none ${activeTab === 'text' ? styles.tabActive : styles.tabInactive}`}
                role="tab"
              >
                <i className="fas fa-file-alt mr-2"></i>文本检测
              </button>
              <button 
                onClick={() => handleTabChange('custom-algorithm')}
                className={`px-6 py-3 text-sm font-medium rounded-lg focus:outline-none ${activeTab === 'custom-algorithm' ? styles.tabActive : styles.tabInactive}`}
                role="tab"
              >
                <i className="fas fa-code mr-2"></i>自定义算法
              </button>
            </div>
          </div>

          {/* 检测内容区域 */}
          <div className="space-y-6">
            {/* 图片检测内容 */}
            {activeTab === 'image' && (
              <div className="bg-white rounded-2xl shadow-card p-8">
                <h3 className="text-xl font-bold text-text-primary mb-6">图片检测</h3>
                <p className="text-text-secondary mb-6">支持JPG、PNG、WEBP等格式，检测AI生成、PS篡改、图像拼接等伪造痕迹</p>
                
                {/* 上传区域 */}
                <div 
                  className={`${styles.uploadArea} ${isDragOver ? styles.uploadAreaDragover : ''} rounded-xl p-8 text-center mb-6`}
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
                      <div className="w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mx-auto">
                        <i className="fas fa-cloud-upload-alt text-primary text-2xl"></i>
                      </div>
                      <div>
                        <p className="text-lg font-medium text-text-primary mb-2">拖拽图片到此处或点击上传</p>
                        <p className="text-sm text-text-secondary">支持 JPG、PNG、WEBP 格式，最大 10MB</p>
                      </div>
                      <button 
                        onClick={() => imageInputRef.current?.click()}
                        className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg font-medium`}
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
                        <p className="text-sm text-text-secondary">{imageFile.name}</p>
                        <button 
                          onClick={handleRemoveImage}
                          className="text-danger hover:underline mt-2"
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
                    className={`${styles.btnPrimary} text-white px-8 py-3 rounded-lg font-medium disabled:opacity-50 disabled:cursor-not-allowed`}
                  >
                    <i className="fas fa-search mr-2"></i>开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 深度伪造检测内容（基线：肤色人脸候选 + 经典取证特征） */}
            {activeTab === 'deepfake' && (
              <div className="bg-white rounded-2xl shadow-card p-8">
                <h3 className="text-xl font-bold text-text-primary mb-6">深度伪造检测</h3>
                <p className="text-text-secondary mb-6">
                  上传含人脸的图片，检测换脸/合成痕迹（肤色人脸候选 + 高通残差/8×8 块效应/色度高频）。
                  这是基线启发式，不是 deepfake 模型，阈值未校准。
                </p>

                <div className={`${styles.uploadArea} rounded-xl p-8 text-center mb-6`}>
                  <input
                    type="file"
                    ref={deepfakeInputRef}
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleDeepfakeUpload(e.target.files[0])}
                  />
                  {!deepfakeFile ? (
                    <div className="space-y-4">
                      <div className="w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mx-auto">
                        <i className="fas fa-user-shield text-primary text-2xl"></i>
                      </div>
                      <div>
                        <p className="text-lg font-medium text-text-primary mb-2">拖拽人脸图片到此处或点击上传</p>
                        <p className="text-sm text-text-secondary">支持 JPG、PNG、WEBP，最大 10MB</p>
                      </div>
                      <button
                        onClick={() => deepfakeInputRef.current?.click()}
                        className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg font-medium`}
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
                        <p className="text-sm text-text-secondary">{deepfakeFile.name}</p>
                        <button onClick={handleRemoveDeepfake} className="text-danger hover:underline mt-2">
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
                    className={`${styles.btnPrimary} text-white px-8 py-3 rounded-lg font-medium disabled:opacity-50 disabled:cursor-not-allowed`}
                  >
                    <i className="fas fa-search mr-2"></i>开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 音频检测内容 */}
            {activeTab === 'audio' && (
              <div className="bg-white rounded-2xl shadow-card p-8">
                <h3 className="text-xl font-bold text-text-primary mb-6">音频检测</h3>
                <p className="text-text-secondary mb-6">
                  仅支持 WAV PCM（无 ffmpeg，MP3/FLAC 请先转 WAV）；检测复制段与拼接突变（基线，阈值未校准）。
                </p>
                
                {/* 上传区域 */}
                <div className={`${styles.uploadArea} rounded-xl p-8 text-center mb-6`}>
                  <input 
                    type="file" 
                    ref={audioInputRef}
                    accept="audio/*" 
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleAudioUpload(e.target.files[0])}
                  />
                  {!audioFile ? (
                    <div className="space-y-4">
                      <div className="w-16 h-16 bg-secondary/10 rounded-full flex items-center justify-center mx-auto">
                        <i className="fas fa-microphone text-secondary text-2xl"></i>
                      </div>
                      <div>
                        <p className="text-lg font-medium text-text-primary mb-2">拖拽音频到此处或点击上传</p>
                        <p className="text-sm text-text-secondary">仅 WAV PCM，最大 50MB</p>
                      </div>
                      <button 
                        onClick={() => audioInputRef.current?.click()}
                        className={`${styles.btnSecondary} text-white px-6 py-3 rounded-lg font-medium`}
                      >
                        选择音频文件
                      </button>
                    </div>
                  ) : (
                    <div>
                      <div className="bg-bg-secondary rounded-lg p-4 max-w-md mx-auto">
                        <div className="flex items-center space-x-4">
                          <div className="w-12 h-12 bg-secondary/10 rounded-lg flex items-center justify-center">
                            <i className="fas fa-music text-secondary"></i>
                          </div>
                          <div className="flex-1 text-left">
                            <p className="font-medium text-text-primary">{audioFile.name}</p>
                            <p className="text-sm text-text-secondary">{formatFileSize(audioFile.size)}</p>
                          </div>
                        </div>
                      </div>
                      <div className="mt-4">
                        <button 
                          onClick={handleRemoveAudio}
                          className="text-danger hover:underline"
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
                    className={`${styles.btnSecondary} text-white px-8 py-3 rounded-lg font-medium disabled:opacity-50 disabled:cursor-not-allowed`}
                  >
                    <i className="fas fa-search mr-2"></i>开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 视频检测内容 */}
            {activeTab === 'video' && (
              <div className="bg-white rounded-2xl shadow-card p-8">
                <h3 className="text-xl font-bold text-text-primary mb-6">视频检测</h3>
                <p className="text-text-secondary mb-6">
                  支持 MP4、AVI、MOV 等格式（本机 cv2 解码）；按 1fps 最多抽 6 帧复用图像通道（基线，未校准），不覆盖时序拼接/帧率异常。
                </p>
                
                {/* 上传区域 */}
                <div className={`${styles.uploadArea} rounded-xl p-8 text-center mb-6`}>
                  <input 
                    type="file" 
                    ref={videoInputRef}
                    accept="video/*" 
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleVideoUpload(e.target.files[0])}
                  />
                  {!videoFile ? (
                    <div className="space-y-4">
                      <div className="w-16 h-16 bg-tertiary/10 rounded-full flex items-center justify-center mx-auto">
                        <i className="fas fa-video text-tertiary text-2xl"></i>
                      </div>
                      <div>
                        <p className="text-lg font-medium text-text-primary mb-2">拖拽视频到此处或点击上传</p>
                        <p className="text-sm text-text-secondary">支持 MP4、AVI、MOV 格式，最大 200MB</p>
                      </div>
                      <button 
                        onClick={() => videoInputRef.current?.click()}
                        className="bg-gradient-to-r from-tertiary to-primary text-white px-6 py-3 rounded-lg font-medium"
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
                        <p className="text-sm text-text-secondary">{videoFile.name}</p>
                        <button 
                          onClick={handleRemoveVideo}
                          className="text-danger hover:underline mt-2"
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
                    className="bg-gradient-to-r from-tertiary to-primary text-white px-8 py-3 rounded-lg font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <i className="fas fa-search mr-2"></i>开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 文本检测内容 */}
            {activeTab === 'text' && (
              <div className="bg-white rounded-2xl shadow-card p-8">
                <h3 className="text-xl font-bold text-text-primary mb-6">文本检测</h3>
                <p className="text-text-secondary mb-6">
                  检测复制粘贴型重复段落（字符 n-gram；基线，阈值未校准）；不检测 AI 改写、语义或事实错误。
                </p>
                
                {/* 文本输入区域 */}
                <div className="mb-6">
                  <label htmlFor="text-input" className="block text-sm font-medium text-text-primary mb-3">请输入或粘贴要检测的文本内容</label>
                  <textarea 
                    id="text-input"
                    rows={8}
                    value={textContent}
                    onChange={handleTextChange}
                    className="w-full px-4 py-3 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent resize-none" 
                    placeholder="在此输入文本内容..."
                  />
                  <div className="flex justify-between items-center mt-2">
                    <p className="text-sm text-text-secondary">支持中英文检测，建议文本长度不超过10000字符</p>
                    <span className="text-sm text-text-secondary">{textContent.length}/10000</span>
                  </div>
                </div>
                
                {/* 检测按钮 */}
                <div className="text-center">
                  <button 
                    onClick={handleStartDetection}
                    disabled={!textContent || isDetecting}
                    className="bg-gradient-to-r from-warning to-danger text-white px-8 py-3 rounded-lg font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <i className="fas fa-search mr-2"></i>开始检测
                  </button>
                </div>
              </div>
            )}

            {/* 自定义算法内容 */}
            {activeTab === 'custom-algorithm' && (
              <div className="bg-white rounded-2xl shadow-card p-8">
                <h3 className="text-xl font-bold text-text-primary mb-6">自定义算法集成</h3>
                <p className="text-text-secondary mb-6">上传您自己的检测算法，与DeepGuardian系统集成使用</p>
                
                {/* 算法上传区域 */}
                <div className={`${styles.uploadArea} rounded-xl p-8 text-center mb-6`}>
                  <input 
                    type="file" 
                    ref={algorithmInputRef}
                    accept=".py,.zip,.tar.gz" 
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleAlgorithmUpload(e.target.files[0])}
                  />
                  {!algorithmFile ? (
                    <div className="space-y-4">
                      <div className="w-16 h-16 bg-tertiary/10 rounded-full flex items-center justify-center mx-auto">
                        <i className="fas fa-code text-tertiary text-2xl"></i>
                      </div>
                      <div>
                        <p className="text-lg font-medium text-text-primary mb-2">上传您的自定义算法</p>
                        <p className="text-sm text-text-secondary">支持 Python 文件(.py)或压缩包(.zip, .tar.gz)，最大 20MB</p>
                      </div>
                      <button 
                        onClick={() => algorithmInputRef.current?.click()}
                        className="bg-gradient-to-r from-tertiary to-primary text-white px-6 py-3 rounded-lg font-medium"
                      >
                        选择算法文件
                      </button>
                    </div>
                  ) : (
                    <div>
                      <div className="bg-bg-secondary rounded-lg p-4 max-w-md mx-auto">
                        <div className="flex items-center space-x-4">
                          <div className="w-12 h-12 bg-tertiary/10 rounded-lg flex items-center justify-center">
                            <i className="fas fa-file-code text-tertiary"></i>
                          </div>
                          <div className="flex-1 text-left">
                            <p className="font-medium text-text-primary">{algorithmFile.name}</p>
                            <p className="text-sm text-text-secondary">{formatFileSize(algorithmFile.size)}</p>
                          </div>
                        </div>
                      </div>
                      <div className="mt-4">
                        <button 
                          onClick={handleRemoveAlgorithm}
                          className="text-danger hover:underline"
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
                    <h4 className="font-medium text-text-primary mb-3">算法配置</h4>
                    <div className="space-y-4">
                      <div>
                        <label htmlFor="algorithm-name" className="block text-sm font-medium text-text-primary mb-1">算法名称</label>
                        <input 
                          type="text" 
                          id="algorithm-name"
                          value={algorithmName}
                          onChange={(e) => setAlgorithmName(e.target.value)}
                          className="w-full px-4 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent" 
                          placeholder="请输入算法名称"
                        />
                      </div>
                      <div>
                        <label htmlFor="algorithm-description" className="block text-sm font-medium text-text-primary mb-1">算法描述</label>
                        <textarea 
                          id="algorithm-description"
                          rows={3}
                          value={algorithmDescription}
                          onChange={(e) => setAlgorithmDescription(e.target.value)}
                          className="w-full px-4 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent" 
                          placeholder="请简要描述算法功能和用途"
                        />
                      </div>
                      <div>
                        <label htmlFor="algorithm-type" className="block text-sm font-medium text-text-primary mb-1">算法类型</label>
                        <select 
                          id="algorithm-type"
                          value={algorithmType}
                          onChange={(e) => setAlgorithmType(e.target.value)}
                          className="w-full px-4 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent"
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
                    className="bg-gradient-to-r from-tertiary to-primary text-white px-8 py-3 rounded-lg font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <i className="fas fa-plug mr-2"></i>集成算法
                  </button>
                </div>
                
                {/* 集成说明 */}
                <div className="mt-8 bg-bg-secondary rounded-lg p-6">
                  <h4 className="font-medium text-text-primary mb-3">集成说明</h4>
                  <ul className="text-text-secondary space-y-2">
                    <li className="flex items-start">
                      <i className="fas fa-check-circle text-success mt-1 mr-2"></i>
                      <span>Python算法需实现标准接口，详情请参考<Link to="/api-doc" className="text-primary hover:underline">API文档</Link></span>
                    </li>
                    <li className="flex items-start">
                      <i className="fas fa-check-circle text-success mt-1 mr-2"></i>
                      <span>算法集成后，您可以在检测任务中选择使用自定义算法</span>
                    </li>
                    <li className="flex items-start">
                      <i className="fas fa-check-circle text-success mt-1 mr-2"></i>
                      <span>企业用户可联系技术支持获取更多集成帮助</span>
                    </li>
                  </ul>
                </div>
              </div>
            )}
          </div>

          {/* 检测失败：只显示错误卡片，不显示真假结论 */}
          {detectError && (
            <div className="mt-6 bg-danger/5 border border-danger/20 rounded-2xl p-6">
              <h3 className="font-semibold text-danger mb-2">
                <i className="fas fa-exclamation-triangle mr-2"></i>检测未完成
              </h3>
              <p className="text-sm text-text-secondary">{detectError}</p>
            </div>
          )}

          {/* 检测结果展示区 */}
          {showDetectionResult && detectionData && (
            <div>
              <div className="bg-white rounded-2xl shadow-card p-8">
                <div className="flex items-center justify-between mb-6">
                  <h3 className="text-xl font-bold text-text-primary">检测结果</h3>
                  <button 
                    onClick={() => setShowDetectionResult(false)}
                    className="text-text-secondary hover:text-danger transition-colors"
                  >
                    <i className="fas fa-times"></i>
                  </button>
                </div>
                
                <div className={`${styles.resultCard} rounded-xl p-6 mb-6`}>
                  <div className="flex items-center space-x-4 mb-4">
                    <div className={`w-16 h-16 ${isReal ? 'bg-success/10' : 'bg-danger/10'} rounded-full flex items-center justify-center`}>
                      <i className={`fas ${isReal ? 'fa-check text-success' : 'fa-exclamation-triangle text-danger'} text-2xl`}></i>
                    </div>
                    <div>
                      <h4 className="text-xl font-bold text-text-primary">
                        {result === 'real'
                          ? '真实可能性高'
                          : result === 'suspicious'
                          ? '可疑内容'
                          : result === 'undetermined'
                          ? '无法判定'
                          : '伪造可能性高'}
                      </h4>
                      <p className="text-text-secondary">
                        {detectionData.metrics?.method
                          ? `方法：${String(detectionData.metrics.method)}${calibrated ? '' : '（阈值未校准）'}`
                          : '检测结果来自后端接口'}
                      </p>
                    </div>
                  </div>
                  
                  <div className="grid md:grid-cols-3 gap-6 mb-6">
                    <div className="text-center">
                      <div className={`text-3xl font-bold ${isReal ? 'text-success' : 'text-danger'} mb-1`}>
                        {confidenceText}
                      </div>
                      <div className="text-sm text-text-secondary">置信度{calibrated ? '' : '（未校准）'}</div>
                    </div>
                    <div className="text-center">
                      <div className="text-3xl font-bold text-primary mb-1">{timeText}</div>
                      <div className="text-sm text-text-secondary">检测时间</div>
                    </div>
                    <div className="text-center">
                      <div className="text-3xl font-bold text-secondary mb-1">{agentsText}</div>
                      <div className="text-sm text-text-secondary">智能体数量</div>
                    </div>
                  </div>
                  
                  <div className="bg-bg-secondary rounded-lg p-4">
                    <h5 className="font-medium text-text-primary mb-3">检测分析摘要</h5>
                    <p className="text-text-secondary">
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
                    <div className="bg-bg-secondary rounded-xl p-6 text-sm text-text-secondary flex items-center">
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
                      className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg font-medium text-center`}
                    >
                      <i className="fas fa-file-alt mr-2"></i>查看详细报告
                    </Link>
                  ) : (
                    <span className="text-sm text-text-secondary self-center">本次未生成报告（report_id=null）</span>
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
                    className="border-2 border-primary text-primary px-6 py-3 rounded-lg font-medium hover:bg-primary hover:text-white transition-colors text-center"
                  >
                    <i className="fas fa-redo mr-2"></i>开始新的检测
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* 检测历史记录 */}
          <div className="mt-8">
            <div className="bg-white rounded-2xl shadow-card p-8">
              <div className="flex items-center justify-between mb-6">
                <h3 className="text-xl font-bold text-text-primary">检测历史</h3>
                <Link to="/user-center" className="text-primary hover:text-primary/80 text-sm font-medium">
                  查看全部 <i className="fas fa-arrow-right ml-1"></i>
                </Link>
              </div>
              
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="border-b border-border-light">
                      <th className="text-left py-3 px-4 font-medium text-text-secondary">内容类型</th>
                      <th className="text-left py-3 px-4 font-medium text-text-secondary">提交时间</th>
                      <th className="text-left py-3 px-4 font-medium text-text-secondary">检测结果</th>
                      <th className="text-left py-3 px-4 font-medium text-text-secondary">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentTasks.map((task) => (
                      <tr key={task.id} className="border-b border-border-light hover:bg-bg-secondary/50 transition-colors">
                        <td className="py-3 px-4">
                          <div className="flex items-center space-x-2">
                            <i className={`fas ${contentTypeIcon(task.contentType)} text-primary`}></i>
                            <span>{contentTypeLabel(task.contentType)}</span>
                          </div>
                        </td>
                        <td className="py-3 px-4 text-text-secondary">{task.submitTime || '—'}</td>
                        <td className="py-3 px-4">
                          <span
                            className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                              task.status === 'done'
                                ? 'bg-success/10 text-success'
                                : task.status === 'failed'
                                ? 'bg-danger/10 text-danger'
                                : 'bg-bg-secondary text-text-secondary'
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
                              className="text-primary hover:text-primary/80 text-sm font-medium"
                            >
                              查看报告
                            </Link>
                          ) : (
                            <span className="text-sm text-text-secondary">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                    {recentTasks.length === 0 && (
                      <tr>
                        <td colSpan={4} className="py-8 text-center text-text-secondary">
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
      </main>
    </div>
  );
};

export default FreeDetectorPage;

