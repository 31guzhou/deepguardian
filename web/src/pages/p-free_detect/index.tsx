import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import styles from './styles.module.css';
import { PublicShell } from '../../components/AppShell';
import {
  detectImage,
  detectText,
  detectAudio,
  detectVideo,
  detectDeepfake,
  listTasks,
} from '../../services/api';
import type { DetectionData } from '../../services/api';
import {
  AlgorithmPanel, AudioPanel, DeepfakePanel, DetectErrorCard, FreeDetectHero, FreeDetectTabBar,
  HistoryTable, ImagePanel, ResultCard, TextPanel, VideoPanel, type RecentTask, type TabType,
} from '../../widgets/free-detect';
import { describeDetectError, describeTasksError, toRecentTask } from '../../widgets/free-detect/format';

// 上传体积门禁：超限弹原提示并丢弃（文案与阈值同原页面）。
const guardUpload = (limitMB: number, message: string, set: (file: File) => void) =>
  (file: File) => {
    if (file.size > limitMB * 1024 * 1024) { alert(message); return; }
    set(file);
  };

const FreeDetectorPage: React.FC = () => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<TabType>('image');
  const [showDetectionResult, setShowDetectionResult] = useState(false);
  // 结果全部来自 /v1/detect/{模态} 的 data 段，页面不再自造真假/置信度/耗时
  const [detectionData, setDetectionData] = useState<DetectionData | null>(null);
  const [detectError, setDetectError] = useState('');
  const [isDetecting, setIsDetecting] = useState(false);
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
  const [algorithmName, setAlgorithmName] = useState('');
  const [algorithmDescription, setAlgorithmDescription] = useState('');
  const [algorithmType, setAlgorithmType] = useState('image');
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
      setRecentTasks((res.items || []).map(toRecentTask));
      setRecentError('');
    } catch (error) {
      setRecentError(describeTasksError(error));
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
  const handleDragOver = (e: React.DragEvent) => { e.preventDefault(); setIsDragOver(true); };
  const handleDragLeave = (e: React.DragEvent) => { e.preventDefault(); setIsDragOver(false); };
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file && activeTab === 'image' && file.type.startsWith('image/')) {
      handleImageUpload(file);
    }
  };

  const handleImageUpload = guardUpload(10, '文件大小不能超过10MB', setImageFile);
  const handleDeepfakeUpload = guardUpload(10, '文件大小不能超过10MB', setDeepfakeFile);
  const handleAudioUpload = guardUpload(50, '文件大小不能超过50MB', setAudioFile);
  const handleVideoUpload = guardUpload(200, '文件大小不能超过200MB', setVideoFile);
  const handleAlgorithmUpload = guardUpload(20, '文件大小不能超过20MB', setAlgorithmFile);

  const resetInput = (ref: React.RefObject<HTMLInputElement | null>) => {
    if (ref.current) { ref.current.value = ''; }
  };
  const handleRemoveImage = () => { setImageFile(null); resetInput(imageInputRef); };
  const handleRemoveDeepfake = () => { setDeepfakeFile(null); resetInput(deepfakeInputRef); };
  const handleRemoveAudio = () => { setAudioFile(null); resetInput(audioInputRef); };
  const handleRemoveVideo = () => { setVideoFile(null); resetInput(videoInputRef); };
  const handleRemoveAlgorithm = () => {
    setAlgorithmFile(null); setAlgorithmName(''); setAlgorithmDescription(''); setAlgorithmType('image');
    resetInput(algorithmInputRef);
  };

  // 文本输入处理
  const handleTextChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    if (e.target.value.length <= 10000) { setTextContent(e.target.value); }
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
      if (activeTab === 'image' && imageFile) data = await detectImage(imageFile, 'free');
      else if (activeTab === 'deepfake' && deepfakeFile) data = await detectDeepfake(deepfakeFile);
      else if (activeTab === 'audio' && audioFile) data = await detectAudio(audioFile);
      else if (activeTab === 'video' && videoFile) data = await detectVideo(videoFile, 'free');
      else if (activeTab === 'text' && textContent) data = await detectText(textContent);
      if (!data) return;
      setDetectionData(data);
      setShowDetectionResult(true);
      await loadRecentTasks();
    } catch (error) {
      setDetectError(describeDetectError(error));
    } finally {
      setIsDetecting(false);
    }
  };

  // 算法集成
  const handleIntegrateAlgorithm = () => {
    if (!algorithmName.trim()) { alert('请输入算法名称'); return; }
    alert('自定义算法能力暂不支持（后端返回 501 not_implemented）：首版仅支持平台内置算法，无需上传 .py。');
    navigate('/api-doc');
  };

  // 开始新的检测
  const handleStartNew = () => {
    setShowDetectionResult(false);
    handleRemoveImage();
    handleRemoveDeepfake();
    handleRemoveAudio();
    handleRemoveVideo();
    setTextContent('');
  };

  return (
    <PublicShell>
      <FreeDetectHero />
      <div className="dg-wrap py-10">
        <div className="space-y-8">
          <FreeDetectTabBar activeTab={activeTab} onTabChange={handleTabChange} />

          {/* 检测内容区域 */}
          <div className="space-y-6">
            {activeTab === 'image' && (
              <ImagePanel
                file={imageFile} areaClassName={`${styles.uploadArea}${isDragOver ? ' ' + styles.uploadAreaDragover : ''}`}
                isDetecting={isDetecting} inputRef={imageInputRef}
                onDragOver={handleDragOver} onDragLeave={handleDragLeave} onDrop={handleDrop}
                onSelect={handleImageUpload} onRemove={handleRemoveImage} onStart={handleStartDetection}
              />
            )}
            {activeTab === 'deepfake' && (
              <DeepfakePanel
                file={deepfakeFile} areaClassName={styles.uploadArea}
                isDetecting={isDetecting} inputRef={deepfakeInputRef}
                onSelect={handleDeepfakeUpload} onRemove={handleRemoveDeepfake}
                onStart={handleStartDetection}
              />
            )}
            {activeTab === 'audio' && (
              <AudioPanel
                file={audioFile} areaClassName={styles.uploadArea}
                isDetecting={isDetecting} inputRef={audioInputRef}
                onSelect={handleAudioUpload} onRemove={handleRemoveAudio}
                onStart={handleStartDetection}
              />
            )}
            {activeTab === 'video' && (
              <VideoPanel
                file={videoFile} areaClassName={styles.uploadArea}
                isDetecting={isDetecting} inputRef={videoInputRef}
                onSelect={handleVideoUpload} onRemove={handleRemoveVideo}
                onStart={handleStartDetection}
              />
            )}
            {activeTab === 'text' && (
              <TextPanel
                value={textContent} isDetecting={isDetecting}
                onChange={handleTextChange} onStart={handleStartDetection}
              />
            )}
            {activeTab === 'custom-algorithm' && (
              <AlgorithmPanel
                file={algorithmFile} areaClassName={styles.uploadArea} inputRef={algorithmInputRef}
                algorithmName={algorithmName} algorithmDescription={algorithmDescription}
                algorithmType={algorithmType}
                onSelect={handleAlgorithmUpload} onRemove={handleRemoveAlgorithm}
                onNameChange={setAlgorithmName} onDescriptionChange={setAlgorithmDescription}
                onTypeChange={setAlgorithmType} onIntegrate={handleIntegrateAlgorithm}
              />
            )}
          </div>

          {detectError && <DetectErrorCard message={detectError} />}

          {showDetectionResult && detectionData && (
            <ResultCard
              detectionData={detectionData}
              resultCardClassName={styles.resultCard}
              onClose={() => setShowDetectionResult(false)}
              onStartNew={handleStartNew}
            />
          )}

          <HistoryTable tasks={recentTasks} error={recentError} />
        </div>
      </div>
    </PublicShell>
  );
};

export default FreeDetectorPage;