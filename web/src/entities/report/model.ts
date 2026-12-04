/**
 * 结论呈现单一出口（v2 §4.3）：页面不得各自决定颜色/文案。
 * 同时修掉已知缺陷：suspicious 不得套绿色对勾、未标定不得写"真实/正品"。
 */
export type Verdict = 'real' | 'fake' | 'suspicious' | 'undetermined';
export type Tone = 'green' | 'amber' | 'red' | 'gray';

export interface VerdictInput {
  verdict: Verdict;
  confidence: number;
  calibrated: boolean;
  crossModalApplied: boolean;
}

export interface VerdictPresentation {
  label: string;
  tone: Tone;
  caveat?: string;
  confidenceText?: string;
  blocking: boolean;
}

const pct = (confidence: number) => `${(confidence * 100).toFixed(1)}%`;

export function presentVerdict(input: VerdictInput): VerdictPresentation {
  const { verdict, confidence, calibrated, crossModalApplied } = input;
  const calibratedSuffix = calibrated ? '' : '（判据未标定）';
  const caveat = calibrated ? undefined : '判据未标定，置信度仅供参考，不构成真伪结论';

  switch (verdict) {
    case 'fake':
      return {
        label: `疑似伪造${calibratedSuffix}`,
        tone: 'red',
        caveat,
        confidenceText: `置信度 ${pct(confidence)}`,
        blocking: calibrated && crossModalApplied,
      };
    case 'suspicious':
      return {
        label: '需人工复核',
        tone: 'amber',
        caveat,
        confidenceText: `置信度 ${pct(confidence)}`,
        blocking: false,
      };
    case 'undetermined':
      return {
        label: '无法判定',
        tone: 'gray',
        caveat: caveat ?? '证据不足，不得以颜色暗示通过',
        confidenceText: `置信度 ${pct(confidence)}`,
        blocking: false,
      };
    case 'real':
      // "未发现伪造证据" ≠ "真实/正品"；未标定时连绿色都不给。
      return {
        label: `未发现伪造证据${calibratedSuffix}`,
        tone: calibrated ? 'green' : 'gray',
        caveat,
        confidenceText: `置信度 ${pct(confidence)}`,
        blocking: false,
      };
    default: {
      const _exhaustive: never = verdict;
      return _exhaustive;
    }
  }
}