import type { RefObject } from 'react';

interface DeepfakePanelProps {
  file: File | null;
  /** 上传区皮肤类（页面 CSS module 的 uploadArea）。 */
  areaClassName: string;
  isDetecting: boolean;
  inputRef: RefObject<HTMLInputElement | null>;
  onSelect: (file: File) => void;
  onRemove: () => void;
  onStart: () => void;
}

/** 深度伪造检测卡片（基线：肤色人脸候选 + 经典取证特征）。 */
export default function DeepfakePanel({
  file,
  areaClassName,
  isDetecting,
  inputRef,
  onSelect,
  onRemove,
  onStart,
}: DeepfakePanelProps) {
  return (
    <div className="dg-card  p-8">
      <h3 className="text-xl font-bold text-[#14181d] mb-6">深度伪造检测</h3>
      <p className="text-[#6d757e] mb-6">
        上传含人脸的图片，检测换脸/合成痕迹（肤色人脸候选 + 高通残差/8×8 块效应/色度高频）。
        这是基线启发式，不是 deepfake 模型，阈值未校准。
      </p>

      <div className={`${areaClassName} rounded-[2px] p-8 text-center mb-6`}>
        <input
          type="file"
          ref={inputRef}
          accept="image/*"
          className="hidden"
          onChange={(e) => e.target.files?.[0] && onSelect(e.target.files[0])}
        />
        {!file ? (
          <div className="space-y-4">
            <div className="w-16 h-16 bg-[#14181d]/10 rounded-full flex items-center justify-center mx-auto">
            </div>
            <div>
              <p className="text-lg font-medium text-[#14181d] mb-2">拖拽人脸图片到此处或点击上传</p>
              <p className="text-sm text-[#6d757e]">支持 JPG、PNG、WEBP，最大 10MB</p>
            </div>
            <button
              onClick={() => inputRef.current?.click()}
              className="dg-btn dg-btn--primary"
            >
              选择人脸图片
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
              <button onClick={onRemove} className="text-[#ad3529] hover:underline mt-2">
                移除图片
              </button>
            </div>
          </div>
        )}
      </div>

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