/**
 * 口径注册表（v2 I4）：任何强断言必须声明 requires；ClaimGate 只按这里判定。
 * 文案本身不是事实——事实由能力接口决定。
 */
export type Requirement =
  | 'calibrated'
  | 'adjudicate'
  | 'c2pa-verification'
  | 'real-dataset'
  | 'cross-validation'
  | 'sample-n>=200';

export interface Claim {
  id: string;
  text: string;
  requires: Requirement[];
}

export const CLAIMS = {
  accuracy: {
    id: 'accuracy',
    text: '准确率',
    requires: ['calibrated', 'sample-n>=200'],
  },
  'cross-modal': {
    id: 'cross-modal',
    text: '跨模态交叉验证',
    requires: ['cross-validation', 'adjudicate'],
  },
  'provenance-verified': {
    id: 'provenance-verified',
    text: '来源已验证',
    requires: ['c2pa-verification'],
  },
  'real-dataset': {
    id: 'real-dataset',
    text: '真实数据集评测',
    requires: ['real-dataset'],
  },
  calibrated: {
    id: 'calibrated',
    text: '已标定',
    requires: ['calibrated'],
  },
} as const satisfies Record<string, Claim>;

export type ClaimId = keyof typeof CLAIMS;