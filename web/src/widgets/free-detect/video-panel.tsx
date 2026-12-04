import type { RefObject } from 'react';

interface VideoPanelProps {
  file: File | null;
  /** 上传区皮肤类（页面 CSS module 的 uploadArea）。 */
  areaClassName: string;
  isDetecting: boolean;
  inputRef: RefObject<HTMLInputElement | null>;
  onSelect: (file: File) => void;
  onRemove: () => void;
  onStart: () => void;
}

/** 视频检测卡片（1fps 最多抽 6 帧复用图像通道）。 */
export default function VideoPanel({
  file,
  areaClassName,
  isDetecting,
  inputRef,
  onSelect,
  onRemove,
  onStart,
}: VideoPanelProps) {
  return (
    <div className="dg-card  p-8">
      <h3 className="text-xl font-bold text-[#14181d] mb-6">视频检测</h3>
      <p className="text-[#6d757e] mb-6">
        支持 MP4、AVI、MOV 等格式（本机 cv2 解码）；按 1fps 最多抽 6 帧复用图像通道（基线，未校准），不覆盖时序拼接/帧率异常。
      </p>

      {/* 上传区域 */}
      <div className={`${areaClassName} rounded-[2px] p-8 text-center mb-6`}>
        <input
          type="file"
          ref={inputRef}
          accept="video/*"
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
              <p className="text-lg font-medium text-[#14181d] mb-2">拖拽视频到此处或点击上传</p>
              <p className="text-sm text-[#6d757e]">支持 MP4、AVI、MOV 格式，最大 200MB</p>
            </div>
            <button
              onClick={() => inputRef.current?.click()}
              className="dg-btn dg-btn--ghost"
            >
              选择视频文件
            </button>
          </div>
        ) : (
          <div>
            <div className="max-w-md mx-auto">
              <video
                src={URL.createObjectURL(file)}
                controls
                className="w-full rounded-lg shadow-sm"
              />
            </div>
            <div className="mt-4">
              <p className="text-sm text-[#6d757e]">{file.name}</p>
              <button
                onClick={onRemove}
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
          onClick={onStart}
          disabled={!file || isDetecting}
          className="dg-btn dg-btn--ghost"
        >
          开始检测
        </button>
      </div>
    </div>
  );
}