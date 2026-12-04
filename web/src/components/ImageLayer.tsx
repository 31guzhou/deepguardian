import React from 'react';
import BoxOverlay, { Box } from './BoxOverlay';
import { apiUrl } from '../services/api';

export interface ImageLayerProps {
  /** 底层原图（evidence.images.original.url）。 */
  original: string;
  /** 叠层图（deep_mask / deep_heatmap / deep_overlay / trad_mask / trad_lines）。 */
  overlay?: string;
  /** 叠层透明度 0-1；热力图默认 0.65，掩膜默认 0.45。 */
  opacity?: number;
  /** 叠层混合模式；热力图为 screen。 */
  blendMode?: 'screen' | 'normal' | 'multiply' | 'overlay' | 'lighten';
  /** evidence.boxes（归一化 0-1）。 */
  boxes?: Box[];
  showBoxes?: boolean;
  onSelectBox?: (index: number, box: Box) => void;
  alt?: string;
  className?: string;
}

/** 统一叠层容器：position:relative + 底层 img + 绝对定位叠层 img + SVG 框。 */
const ImageLayer: React.FC<ImageLayerProps> = ({
  original,
  overlay,
  opacity = 0.65,
  blendMode = 'screen',
  boxes,
  showBoxes = true,
  onSelectBox,
  alt = '原图',
  className = '',
}) => {
  return (
    <div
      className={`relative overflow-hidden rounded-lg bg-black ${className}`}
      style={{ position: 'relative' }}
    >
      <img src={apiUrl(original)} alt={alt} className="block w-full h-auto" />
      {overlay ? (
        <img
          src={apiUrl(overlay)}
          alt="证据叠层"
          className="absolute inset-0 w-full h-full pointer-events-none"
          style={{ position: 'absolute', opacity, mixBlendMode: blendMode }}
        />
      ) : null}
      {showBoxes && boxes && boxes.length > 0 ? (
        <BoxOverlay boxes={boxes} onSelect={onSelectBox} />
      ) : null}
    </div>
  );
};

export default ImageLayer;
