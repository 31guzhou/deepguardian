import React from 'react';
import { DeskShell } from '../../components/AppShell';
import { Btn } from '../../design/ui';
import { useJudicial } from '../../widgets/judicial-detect/use-judicial';
import { SubmitPanel } from '../../widgets/judicial-detect/submit-panel';
import { TaskList } from '../../widgets/judicial-detect/task-list';
import { ReviewModal } from '../../widgets/judicial-detect/review-modal';
import { RemoveModal } from '../../widgets/judicial-detect/remove-modal';

const JudicialDetectPage: React.FC = () => {
  const {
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
  } = useJudicial();

  return (
    <DeskShell
      title="司法检测"
      meta="多文件证据 · 四类检测 · 任务与报告　｜　GET /v1/tasks 每 5 秒轮询"
      actions={<Btn to="/user-center" variant="outline-invert" size="sm">检测记录</Btn>}
    >
      {/* 提交区 */}
      <SubmitPanel
        selectedFiles={selectedFiles}
        isUploading={isUploading}
        uploadProgress={uploadProgress}
        detectionTypes={detectionTypes}
        isLegalReport={isLegalReport}
        notice={notice}
        isDragOver={isDragOver}
        fileInputRef={fileInputRef}
        handleFormSubmit={handleFormSubmit}
        handleUploadAreaClick={handleUploadAreaClick}
        handleFileInputChange={handleFileInputChange}
        handleDragOver={handleDragOver}
        handleDragLeave={handleDragLeave}
        handleDrop={handleDrop}
        handleDetectionTypeChange={handleDetectionTypeChange}
        removeFile={removeFile}
        setIsLegalReport={setIsLegalReport}
      />

      {/* 任务列表 */}
      <TaskList
        tasks={tasks}
        tasksError={tasksError}
        tasksLoading={tasksLoading}
        statusFilter={statusFilter}
        setStatusFilter={setStatusFilter}
        handleRefreshTasks={handleRefreshTasks}
        handleViewReport={handleViewReport}
        handleDownloadReport={handleDownloadReport}
        handleApplyReview={handleApplyReview}
        handleDeleteTask={handleDeleteTask}
      />

      {/* 申请复核 */}
      {showReviewModal ? (
        <ReviewModal
          currentTaskId={currentTaskId}
          reviewReason={reviewReason}
          setReviewReason={setReviewReason}
          closeReviewModal={closeReviewModal}
          handleReviewSubmit={handleReviewSubmit}
        />
      ) : null}

      {/* 从列表移除确认 */}
      {showDeleteModal ? (
        <RemoveModal
          currentTaskId={currentTaskId}
          closeDeleteModal={closeDeleteModal}
          handleDeleteConfirm={handleDeleteConfirm}
        />
      ) : null}
    </DeskShell>
  );
};

export default JudicialDetectPage;