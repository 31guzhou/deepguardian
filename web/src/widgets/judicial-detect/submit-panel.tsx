import type { ChangeEvent, DragEvent, Dispatch, FormEvent, RefObject, SetStateAction } from 'react';
import { Btn } from '../../design/ui';
import { MAX_FILES } from './constants';
import { DETECTION_TYPES, fileKind, formatFileSize } from './helpers';
import type { FileUpload } from './types';

interface SubmitPanelProps {
  selectedFiles: FileUpload[];
  isUploading: boolean;
  uploadProgress: number;
  detectionTypes: string[];
  isLegalReport: boolean;
  notice: string;
  isDragOver: boolean;
  fileInputRef: RefObject<HTMLInputElement | null>;
  handleFormSubmit: (event: FormEvent) => void;
  handleUploadAreaClick: () => void;
  handleFileInputChange: (event: ChangeEvent<HTMLInputElement>) => void;
  handleDragOver: (event: DragEvent) => void;
  handleDragLeave: (event: DragEvent) => void;
  handleDrop: (event: DragEvent) => void;
  handleDetectionTypeChange: (event: ChangeEvent<HTMLInputElement>) => void;
  removeFile: (fileId: string) => void;
  setIsLegalReport: Dispatch<SetStateAction<boolean>>;
}

export const SubmitPanel = ({
  selectedFiles,
  isUploading,
  uploadProgress,
  detectionTypes,
  isLegalReport,
  notice,
  isDragOver,
  fileInputRef,
  handleFormSubmit,
  handleUploadAreaClick,
  handleFileInputChange,
  handleDragOver,
  handleDragLeave,
  handleDrop,
  handleDetectionTypeChange,
  removeFile,
  setIsLegalReport,
}: SubmitPanelProps) => (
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
);