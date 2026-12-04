import type { RefObject } from 'react';
import { formatFileSize } from './format';

interface AudioPanelProps {
  file: File | null;
  /** 上传区皮肤类（页面 CSS module 的 uploadArea）。 */
  areaClassName: string;
  isDetecting: boolean;
  inputRef: RefObject<HTMLInputElement | null>;
  onSelect: (file: File) => void;
  onRemove: () => void;
  onStart: () => void;
}

/** 音频检测卡片（仅 WAV PCM）。 */
export default function AudioPanel({
  file,
  areaClassName,
  isDetecting,
  inputRef,
  onSelect,
  onRemove,
  onStart,
}: AudioPanelProps) {
  return (
    <div className="dg-card  p-8">
      <h3 className="text-xl font-bold text-[#14181d] mb-6">音频检测</h3>
      <p className="text-[#6d757e] mb-6">
        仅支持 WAV PCM（无 ffmpeg，MP3/FLAC 请先转 WAV）；检测复制段与拼接突变（基线，阈值未校准）。
      </p>

      {/* 上传区域 */}
      <div className={`${areaClassName} rounded-[2px] p-8 text-center mb-6`}>
        <input
          type="file"
          ref={inputRef}
          accept="audio/*"
          className="hidden"
          onChange={(e) => e.target.files?.[0] && onSelect(e.target.files[0])}
        />
        {!file ? (
          <div className="space-y-4">
            <div className="w-16 h-16 bg-[#14181d]/10 rounded-full flex items-center justify-center mx-auto">
            </div>
            <div>
              <p className="text-lg font-medium text-[#14181d] mb-2">拖拽音频到此处或点击上传</p>
              <p className="text-sm text-[#6d757e]">仅 WAV PCM，最大 50MB</p>
            </div>
            <button
              onClick={() => inputRef.current?.click()}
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
                  <p className="font-medium text-[#14181d]">{file.name}</p>
                  <p className="text-sm text-[#6d757e]">{formatFileSize(file.size)}</p>
                </div>
              </div>
            </div>
            <div className="mt-4">
              <button
                onClick={onRemove}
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