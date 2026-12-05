/**
 * 能力层：免费检测的用户动作（v2 §3 features）。
 * 页面只负责组合；上传、检测、历史刷新、算法集成都在这里。
 */
import { useEffect, useRef, useState, type RefObject } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  detectAudio,
  detectDeepfake,
  detectImage,
  detectText,
  detectVideo,
  type DetectionData,
} from '../../services/api';
import { tasksQuery } from '../../entities/task/queries';
import type { TaskRow } from '../../entities/task/types.gen';
import type { TabType } from '../../shared/types/detect';

const guardUpload = (limitMB: number, message: string, set: (file: File) => void) =>
  (file: File) => {
    if (file.size > limitMB * 1024 * 1024) { alert(message); return; }
    set(file);
  };

export interface DetectionFeature {
  activeTab: TabType;
  showDetectionResult: boolean;
  detectionData: DetectionData | null;
  detectError: unknown;
  isDetecting: boolean;
  imageFile: File | null;
  deepfakeFile: File | null;
  audioFile: File | null;
  videoFile: File | null;
  algorithmFile: File | null;
  textContent: string;
  isDragOver: boolean;
  algorithmName: string;
  algorithmDescription: string;
  algorithmType: string;
  imageInputRef: RefObject<HTMLInputElement | null>;
  deepfakeInputRef: RefObject<HTMLInputElement | null>;
  audioInputRef: RefObject<HTMLInputElement | null>;
  videoInputRef: RefObject<HTMLInputElement | null>;
  algorithmInputRef: RefObject<HTMLInputElement | null>;
  recentTasks: TaskRow[];
  recentTasksError: unknown;
  handleTabChange: (tab: TabType) => void;
  handleDragOver: (e: React.DragEvent) => void;
  handleDragLeave: (e: React.DragEvent) => void;
  handleDrop: (e: React.DragEvent) => void;
  handleImageUpload: (file: File) => void;
  handleDeepfakeUpload: (file: File) => void;
  handleAudioUpload: (file: File) => void;
  handleVideoUpload: (file: File) => void;
  handleAlgorithmUpload: (file: File) => void;
  handleRemoveImage: () => void;
  handleRemoveDeepfake: () => void;
  handleRemoveAudio: () => void;
  handleRemoveVideo: () => void;
  handleRemoveAlgorithm: () => void;
  handleTextChange: (e: React.ChangeEvent<HTMLTextAreaElement>) => void;
  handleStartDetection: () => Promise<void>;
  handleIntegrateAlgorithm: () => void;
  handleStartNew: () => void;
  setShowDetectionResult: (next: boolean) => void;
  setAlgorithmName: (next: string) => void;
  setAlgorithmDescription: (next: string) => void;
  setAlgorithmType: (next: string) => void;
}

export function useDetection(): DetectionFeature {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<TabType>('image');
  const [showDetectionResult, setShowDetectionResult] = useState(false);
  // 结果全部来自 /v1/detect/{模态} 的 data 段，页面不再自造真假/置信度/耗时
  const [detectionData, setDetectionData] = useState<DetectionData | null>(null);
  const [detectError, setDetectError] = useState<unknown>(null);
  const [isDetecting, setIsDetecting] = useState(false);
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [deepfakeFile, setDeepfakeFile] = useState<File | null>(null);
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [algorithmFile, setAlgorithmFile] = useState<File | null>(null);
  const [textContent, setTextContent] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);
  const [algorithmName, setAlgorithmName] = useState('');
  const [algorithmDescription, setAlgorithmDescription] = useState('');
  const [algorithmType, setAlgorithmType] = useState('image');
  const imageInputRef = useRef<HTMLInputElement>(null);
  const deepfakeInputRef = useRef<HTMLInputElement>(null);
  const audioInputRef = useRef<HTMLInputElement>(null);
  const videoInputRef = useRef<HTMLInputElement>(null);
  const algorithmInputRef = useRef<HTMLInputElement>(null);

  // 检测历史全部来自 GET /v1/tasks（不再有静态假行）
  const tasksResult = useQuery(tasksQuery(10));
  const recentTasks = tasksResult.data ?? [];
  const recentTasksError = tasksResult.isError ? tasksResult.error : null;

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '免费检测工具 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const handleTabChange = (tab: TabType) => {
    setActiveTab(tab);
    setShowDetectionResult(false);
  };

  const handleDragOver = (e: React.DragEvent) => { e.preventDefault(); setIsDragOver(true); };
  const handleDragLeave = (e: React.DragEvent) => { e.preventDefault(); setIsDragOver(false); };

  const handleImageUpload = guardUpload(10, '文件大小不能超过10MB', setImageFile);
  const handleDeepfakeUpload = guardUpload(10, '文件大小不能超过10MB', setDeepfakeFile);
  const handleAudioUpload = guardUpload(50, '文件大小不能超过50MB', setAudioFile);
  const handleVideoUpload = guardUpload(200, '文件大小不能超过200MB', setVideoFile);
  const handleAlgorithmUpload = guardUpload(20, '文件大小不能超过20MB', setAlgorithmFile);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file && activeTab === 'image' && file.type.startsWith('image/')) {
      handleImageUpload(file);
    }
  };

  const resetInput = (ref: RefObject<HTMLInputElement | null>) => {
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

  const handleTextChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    if (e.target.value.length <= 10000) { setTextContent(e.target.value); }
  };

  // 开始检测：五个模态各走 /v1/detect/{image,deepfake,audio,video,text}；结果统一来自接口
  const handleStartDetection = async () => {
    setDetectError(null);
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
      await queryClient.invalidateQueries({ queryKey: ['tasks'] });
    } catch (error) {
      setDetectError(error);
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

  return {
    activeTab,
    showDetectionResult,
    detectionData,
    detectError,
    isDetecting,
    imageFile,
    deepfakeFile,
    audioFile,
    videoFile,
    algorithmFile,
    textContent,
    isDragOver,
    algorithmName,
    algorithmDescription,
    algorithmType,
    imageInputRef,
    deepfakeInputRef,
    audioInputRef,
    videoInputRef,
    algorithmInputRef,
    recentTasks,
    recentTasksError,
    handleTabChange,
    handleDragOver,
    handleDragLeave,
    handleDrop,
    handleImageUpload,
    handleDeepfakeUpload,
    handleAudioUpload,
    handleVideoUpload,
    handleAlgorithmUpload,
    handleRemoveImage,
    handleRemoveDeepfake,
    handleRemoveAudio,
    handleRemoveVideo,
    handleRemoveAlgorithm,
    handleTextChange,
    handleStartDetection,
    handleIntegrateAlgorithm,
    handleStartNew,
    setShowDetectionResult,
    setAlgorithmName,
    setAlgorithmDescription,
    setAlgorithmType,
  };
}