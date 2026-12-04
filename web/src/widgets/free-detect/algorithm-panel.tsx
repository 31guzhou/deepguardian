import type { RefObject } from 'react';
import { Link } from 'react-router-dom';
import { formatFileSize } from './format';

interface AlgorithmPanelProps {
  file: File | null;
  /** 上传区皮肤类（页面 CSS module 的 uploadArea）。 */
  areaClassName: string;
  inputRef: RefObject<HTMLInputElement | null>;
  algorithmName: string;
  algorithmDescription: string;
  algorithmType: string;
  onSelect: (file: File) => void;
  onRemove: () => void;
  onNameChange: (value: string) => void;
  onDescriptionChange: (value: string) => void;
  onTypeChange: (value: string) => void;
  onIntegrate: () => void;
}

/** 自定义算法集成卡片（后端 501，页面只做表单与提示）。 */
export default function AlgorithmPanel({
  file,
  areaClassName,
  inputRef,
  algorithmName,
  algorithmDescription,
  algorithmType,
  onSelect,
  onRemove,
  onNameChange,
  onDescriptionChange,
  onTypeChange,
  onIntegrate,
}: AlgorithmPanelProps) {
  return (
    <div className="dg-card  p-8">
      <h3 className="text-xl font-bold text-[#14181d] mb-6">自定义算法集成</h3>
      <p className="text-[#6d757e] mb-6">上传您自己的检测算法，与DeepGuardian系统集成使用</p>

      {/* 算法上传区域 */}
      <div className={`${areaClassName} rounded-[2px] p-8 text-center mb-6`}>
        <input
          type="file"
          ref={inputRef}
          accept=".py,.zip,.tar.gz"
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
              <p className="text-lg font-medium text-[#14181d] mb-2">上传您的自定义算法</p>
              <p className="text-sm text-[#6d757e]">支持 Python 文件(.py)或压缩包(.zip, .tar.gz)，最大 20MB</p>
            </div>
            <button
              onClick={() => inputRef.current?.click()}
              className="dg-btn dg-btn--ghost"
            >
              选择算法文件
            </button>
          </div>
        ) : (
          <div>
            <div className="bg-[#ece8e1] rounded-lg p-4 max-w-md mx-auto">
              <div className="flex items-center space-x-4">
                <div className="w-12 h-12 bg-[#14181d]/[0.06] rounded-lg flex items-center justify-center">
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
                移除算法
              </button>
            </div>
          </div>
        )}
      </div>

      {/* 算法配置区域 */}
      {file && (
        <div className="mb-6">
          <h4 className="font-medium text-[#14181d] mb-3">算法配置</h4>
          <div className="space-y-4">
            <div>
              <label htmlFor="algorithm-name" className="block text-sm font-medium text-[#14181d] mb-1">算法名称</label>
              <input
                type="text"
                id="algorithm-name"
                value={algorithmName}
                onChange={(e) => onNameChange(e.target.value)}
                className="w-full px-4 py-2 border border-[#ddd8d0] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#14181d] focus:border-transparent"
                placeholder="请输入算法名称"
              />
            </div>
            <div>
              <label htmlFor="algorithm-description" className="block text-sm font-medium text-[#14181d] mb-1">算法描述</label>
              <textarea
                id="algorithm-description"
                rows={3}
                value={algorithmDescription}
                onChange={(e) => onDescriptionChange(e.target.value)}
                className="w-full px-4 py-2 border border-[#ddd8d0] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#14181d] focus:border-transparent"
                placeholder="请简要描述算法功能和用途"
              />
            </div>
            <div>
              <label htmlFor="algorithm-type" className="block text-sm font-medium text-[#14181d] mb-1">算法类型</label>
              <select
                id="algorithm-type"
                value={algorithmType}
                onChange={(e) => onTypeChange(e.target.value)}
                className="w-full px-4 py-2 border border-[#ddd8d0] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#14181d] focus:border-transparent"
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
          onClick={onIntegrate}
          disabled={!file || !algorithmName.trim()}
          className="dg-btn dg-btn--ghost"
        >
          集成算法
        </button>
      </div>

      {/* 集成说明 */}
      <div className="mt-8 bg-[#ece8e1] rounded-lg p-6">
        <h4 className="font-medium text-[#14181d] mb-3">集成说明</h4>
        <ul className="text-[#6d757e] space-y-2">
          <li className="flex items-start">
            <span>Python算法需实现标准接口，详情请参考<Link to="/api-doc" className="text-[#14181d] hover:underline">API文档</Link></span>
          </li>
          <li className="flex items-start">
            <span>算法集成后，您可以在检测任务中选择使用自定义算法</span>
          </li>
          <li className="flex items-start">
            <span>企业用户可联系技术支持获取更多集成帮助</span>
          </li>
        </ul>
      </div>
    </div>
  );
}