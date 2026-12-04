import type { DragEvent, RefObject } from 'react';

interface ImagePanelProps {
  file: File | null;
  /** 上传区皮肤类（页面 CSS module 的 uploadArea / uploadAreaDragover）。 */
  areaClassName: string;
  isDetecting: boolean;
  inputRef: RefObject<HTMLInputElement | null>;
  onDragOver: (e: DragEvent) => void;
  onDragLeave: (e: DragEvent) => void;
  onDrop: (e: DragEvent) => void;
  onSelect: (file: File) => void;
  onRemove: () => void;
  onStart: () => void;
}

/** 图片检测卡片（纯展示：状态与请求都在页面）。 */
export default function ImagePanel({
  file,
  areaClassName,
  isDetecting,
  inputRef,
  onDragOver,
  onDragLeave,
  onDrop,
  onSelect,
  onRemove,
  onStart,
}: ImagePanelProps) {
  return (
    <div className="dg-card  p-8">
      <h3 className="text-xl font-bold text-[#14181d] mb-6">图片检测</h3>
      <p className="text-[#6d757e] mb-6">支持JPG、PNG、WEBP等格式，检测AI生成、PS篡改、图像拼接等伪造痕迹</p>

      {/* 上传区域 */}
      <div
        className={`${areaClassName} rounded-[2px] p-8 text-center mb-6`}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
      >
        <input
          type="file"
          ref={inputRef}
          accept="image/*"
          className="hidden"
          onChange={(e) => e.target.files?.[0] && onSelect(e.target.files[0])}
        />
        {!file ? (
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
              onClick={() => inputRef.current?.click()}
              className={'dg-btn dg-btn--primary'}
            >
              选择图片文件
            </button>
          </div>
        ) : (
          <div>
            <img
              src={URL.createObjectURL(file)}
              alt="预览图片"
              className="max-w-md mx-auto rounded-lg shadow-sm"
            />
            <div className="mt-4">
              <p className="text-sm text-[#6d757e]">{file.name}</p>
              <button
                onClick={onRemove}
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
          onClick={onStart}
          disabled={!file || isDetecting}
          className="dg-btn dg-btn--primary"
        >
          开始检测
        </button>
      </div>
    </div>
  );
}