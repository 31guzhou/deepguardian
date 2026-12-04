import React from 'react';
import { Metrics, RationaleItem } from '../services/api';

export interface MetricPanelProps {
  metrics?: Metrics | null;
  rationale?: RationaleItem[] | null;
}

/** 后端 stage 枚举 -> 中文（dgcommon/types.py STAGE_ZH 同源）。 */
export const STAGE_ZH: Record<string, string> = {
  consistent: '一致',
  weighted_disagreement: '加权分歧',
  conflict: '冲突',
  insufficient_traditional: '传统通道不可用',
  insufficient_deep: '深度通道不可用',
};

const DASH = '—';

const num = (value: unknown, digits = 2): string => {
  const parsed = typeof value === 'number' ? value : Number(value);
  return Number.isFinite(parsed) ? parsed.toFixed(digits) : DASH;
};

interface Badge {
  label: string;
  value: string;
}

/** 指标面板：s1/s2/w/divergence/stage 徽标 + 未校准提示 + rationale 列表。 */
const MetricPanel: React.FC<MetricPanelProps> = ({ metrics, rationale }) => {
  const calibrated = metrics ? metrics.calibrated === true : false;
  const stage = metrics && metrics.stage ? STAGE_ZH[metrics.stage] || metrics.stage : DASH;
  const badges: Badge[] = [
    { label: 's1 深度', value: metrics ? num(metrics.s1) : DASH },
    { label: 's2 传统', value: metrics ? num(metrics.s2) : DASH },
    { label: 'w 权重', value: metrics ? num(metrics.w) : DASH },
    { label: '分歧度', value: metrics ? num(metrics.divergence) : DASH },
    { label: '阶段', value: stage },
  ];
  const items = Array.isArray(rationale) ? rationale : [];

  return (
    <div className="bg-white rounded-2xl shadow-card p-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-bold text-text-primary">仲裁指标</h3>
        {!calibrated && metrics ? (
          <span className="px-2 py-1 rounded bg-warning/10 text-warning text-xs font-medium">未校准</span>
        ) : null}
      </div>

      <div className="flex flex-wrap gap-2 mb-4">
        {badges.map((badge) => (
          <span
            key={badge.label}
            className="px-2 py-1 rounded bg-bg-secondary text-xs text-text-secondary"
          >
            {badge.label}: <span className="font-medium text-text-primary">{badge.value}</span>
          </span>
        ))}
      </div>

      {metrics && metrics.branch ? (
        <p className="text-xs text-text-secondary mb-4">分支：{metrics.branch}</p>
      ) : null}

      <h4 className="font-medium text-text-primary mb-2">判定依据</h4>
      {items.length > 0 ? (
        <ul className="space-y-2">
          {items.map((item, index) => (
            <li key={`${item.code || 'R'}-${index}`} className="text-sm text-text-secondary">
              <code className="text-xs text-primary mr-2">{item.code || '-'}</code>
              {item.text || DASH}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-text-secondary">{DASH}</p>
      )}
    </div>
  );
};

export default MetricPanel;
