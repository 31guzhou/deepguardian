import React from 'react';
import styles from './styles.module.css';
import { PublicShell } from '../../components/AppShell';
import {
  AlgorithmPanel, AudioPanel, DeepfakePanel, DetectErrorCard, FreeDetectHero, FreeDetectTabBar,
  HistoryTable, ImagePanel, ResultCard, TextPanel, VideoPanel,
} from '../../widgets/free-detect';
import { describeDetectError, describeTasksError, toRecentTask } from '../../widgets/free-detect/format';
import { useDetection } from '../../features/detect/useDetection';

const FreeDetectorPage: React.FC = () => {
  const detection = useDetection();
  const detectError = detection.detectError
    ? typeof detection.detectError === 'string'
      ? detection.detectError
      : describeDetectError(detection.detectError)
    : '';
  const recentError = detection.recentTasksError
    ? describeTasksError(detection.recentTasksError)
    : '';

  return (
    <PublicShell>
      <FreeDetectHero />
      <div className="dg-wrap py-10">
        <div className="space-y-8">
          <FreeDetectTabBar activeTab={detection.activeTab} onTabChange={detection.handleTabChange} />

          {/* 检测内容区域 */}
          <div className="space-y-6">
            {detection.activeTab === 'image' && (
              <ImagePanel
                file={detection.imageFile}
                areaClassName={`${styles.uploadArea}${detection.isDragOver ? ' ' + styles.uploadAreaDragover : ''}`}
                isDetecting={detection.isDetecting} inputRef={detection.imageInputRef}
                onDragOver={detection.handleDragOver} onDragLeave={detection.handleDragLeave} onDrop={detection.handleDrop}
                onSelect={detection.handleImageUpload} onRemove={detection.handleRemoveImage} onStart={detection.handleStartDetection}
              />
            )}
            {detection.activeTab === 'deepfake' && (
              <DeepfakePanel
                file={detection.deepfakeFile} areaClassName={styles.uploadArea}
                isDetecting={detection.isDetecting} inputRef={detection.deepfakeInputRef}
                onSelect={detection.handleDeepfakeUpload} onRemove={detection.handleRemoveDeepfake}
                onStart={detection.handleStartDetection}
              />
            )}
            {detection.activeTab === 'audio' && (
              <AudioPanel
                file={detection.audioFile} areaClassName={styles.uploadArea}
                isDetecting={detection.isDetecting} inputRef={detection.audioInputRef}
                onSelect={detection.handleAudioUpload} onRemove={detection.handleRemoveAudio}
                onStart={detection.handleStartDetection}
              />
            )}
            {detection.activeTab === 'video' && (
              <VideoPanel
                file={detection.videoFile} areaClassName={styles.uploadArea}
                isDetecting={detection.isDetecting} inputRef={detection.videoInputRef}
                onSelect={detection.handleVideoUpload} onRemove={detection.handleRemoveVideo}
                onStart={detection.handleStartDetection}
              />
            )}
            {detection.activeTab === 'text' && (
              <TextPanel
                value={detection.textContent} isDetecting={detection.isDetecting}
                onChange={detection.handleTextChange} onStart={detection.handleStartDetection}
              />
            )}
            {detection.activeTab === 'custom-algorithm' && (
              <AlgorithmPanel
                file={detection.algorithmFile} areaClassName={styles.uploadArea} inputRef={detection.algorithmInputRef}
                algorithmName={detection.algorithmName} algorithmDescription={detection.algorithmDescription}
                algorithmType={detection.algorithmType}
                onSelect={detection.handleAlgorithmUpload} onRemove={detection.handleRemoveAlgorithm}
                onNameChange={detection.setAlgorithmName} onDescriptionChange={detection.setAlgorithmDescription}
                onTypeChange={detection.setAlgorithmType} onIntegrate={detection.handleIntegrateAlgorithm}
              />
            )}
          </div>

          {detectError && <DetectErrorCard message={detectError} />}

          {detection.showDetectionResult && detection.detectionData && (
            <ResultCard
              detectionData={detection.detectionData}
              resultCardClassName={styles.resultCard}
              onClose={() => detection.setShowDetectionResult(false)}
              onStartNew={detection.handleStartNew}
            />
          )}

          <HistoryTable tasks={detection.recentTasks.map(toRecentTask)} error={recentError} />
        </div>
      </div>
    </PublicShell>
  );
};

export default FreeDetectorPage;