import React, { useState } from "react";
import { apiUrl, EvidenceImage } from "../services/api";

export type EvidenceImages = Record<string, EvidenceImage>;

export interface EvidenceGridProps {
  /** evidence.images：键为 original/deep_mask/... */
  images: EvidenceImages;
  /** 只渲染指定通道；缺省为六件套全量。 */
  keys?: string[];
}

export const EVIDENCE_KEYS = [
  "original",
  "deep_mask",
  "deep_heatmap",
  "deep_overlay",
  "trad_mask",
  "trad_lines",
] as const;

export const EVIDENCE_LABELS: Record<string, string> = {
  original: "原图",
  deep_mask: "深度掩膜",
  deep_heatmap: "深度热力图",
  deep_overlay: "深度叠加",
  trad_mask: "传统簇掩膜",
  trad_lines: "匹配线图",
};

const ZOOM_LEVELS = [1, 2, 4];

/** 六件套证据网格：单图点击循环 1x/2x/4x，缺图显示“该通道不可用”。 */
const EvidenceGrid: React.FC<EvidenceGridProps> = ({ images, keys }) => {
  const [zoom, setZoom] = useState<Record<string, number>>({});
  const channelKeys = keys && keys.length > 0 ? keys : [...EVIDENCE_KEYS];

  const cycleZoom = (key: string) => {
    setZoom((prev) => {
      const current = prev[key] || 1;
      const next = ZOOM_LEVELS[(ZOOM_LEVELS.indexOf(current) + 1) % ZOOM_LEVELS.length];
      return { ...prev, [key]: next };
    });
  };

  return (
    <div className="bg-white rounded-2xl shadow-card p-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-bold text-text-primary">证据可视化</h3>
        <span className="text-xs text-text-secondary">点击图片切换 1x / 2x / 4x</span>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {channelKeys.map((key) => {
          const image = images ? images[key] : undefined;
          const level = zoom[key] || 1;
          const label = EVIDENCE_LABELS[key] || key;
          return (
            <div key={key} className="bg-bg-secondary rounded-xl p-3">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-text-primary">{label}</span>
                {image ? (
                  <button
                    type="button"
                    onClick={() => cycleZoom(key)}
                    className="text-xs text-primary hover:underline"
                    title="切换放大倍数"
                  >
                    {level}x
                  </button>
                ) : null}
              </div>
              {image ? (
                <div className="overflow-auto max-h-80">
                  <img
                    src={apiUrl(image.url)}
                    alt={label}
                    className="rounded-lg cursor-zoom-in"
                    style={{ width: `${level * 100}%`, maxWidth: "none" }}
                    onClick={() => cycleZoom(key)}
                  />
                </div>
              ) : (
                <div className="h-24 flex items-center justify-center text-sm text-text-secondary border border-dashed border-border-light rounded-lg">
                  该通道不可用
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default EvidenceGrid;
