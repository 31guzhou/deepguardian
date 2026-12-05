import React, { useState } from 'react';

/** 归一化（0-1）边界框，字段与后端 evidence.boxes 一致。 */
export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
  score: number;
  area?: number;
}

export interface BoxOverlayProps {
  boxes: Box[];
  /** 点击框回调：页面可用它高亮对应表格行。 */
  onSelect?: (index: number, box: Box) => void;
}

/**
 * SVG 边界框层：viewBox 用 0-1 坐标系，vector-effect 保证 stroke 恒为 2px 屏幕像素。
 * 不自带尺寸——由 ImageLayer 的 position:relative 容器铺满。
 */
const BoxOverlay: React.FC<BoxOverlayProps> = ({ boxes, onSelect }) => {
  const [active, setActive] = useState<number | null>(null);
  if (!boxes || boxes.length === 0) return null;

  return (
    <svg
      className="absolute inset-0 w-full h-full"
      viewBox="0 0 1 1"
      preserveAspectRatio="none"
      style={{ position: 'absolute', inset: 0 }}
    >
      {boxes.map((box, index) => {
        const isActive = active === index;
        return (
          <g
            key={`box-${index}`}
            style={{ cursor: 'pointer' }}
            onClick={() => {
              setActive(index);
              if (onSelect) onSelect(index, box);
            }}
          >
            <rect
              x={box.x}
              y={box.y}
              width={box.w}
              height={box.h}
              fill={isActive ? 'rgba(245, 158, 11, 0.15)' : 'transparent'}
              stroke={isActive ? 'var(--dg-c-f59e0b)' : 'var(--dg-c-ef4444)'}
              strokeWidth={2}
              vectorEffect="non-scaling-stroke"
            />
            <text
              x={box.x}
              y={Math.max(box.y - 0.012, 0.03)}
              fill="var(--dg-c-ffffff)"
              fontSize={0.035}
              stroke="var(--dg-c-000000)"
              strokeWidth={0.002}
              paintOrder="stroke"
            >
              {typeof box.score === 'number' ? box.score.toFixed(2) : '-'}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

export default BoxOverlay;
