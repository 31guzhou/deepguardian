/**
 * 能力 → 口径上下文（v2 §8）：只从 GET /v1/agent/capabilities 的 payload 推条件。
 * 未知/缺字段一律视为"不满足"，绝不默认放行。
 */
import type { CapabilitiesPayload } from './types.gen';
import type { Claim, Requirement } from '../../claims/registry';

export interface ClaimContext {
  calibrated: boolean;
  adjudicate: boolean;
  crossValidation: boolean;
  c2paVerification: boolean;
  realDataset: boolean;
  sampleN: number;
}

const asRecord = (value: unknown): Record<string, unknown> =>
  value && typeof value === 'object' ? (value as Record<string, unknown>) : {};

export function claimContextFromCapabilities(payload: CapabilitiesPayload): ClaimContext {
  const crossModal = asRecord(payload.cross_modal);
  const calibration = asRecord(crossModal.calibration);
  const independent = asRecord(payload.independent);
  const calibrated = calibration.calibrated === true;
  const mode = crossModal.mode;
  return {
    calibrated,
    adjudicate: mode === 'adjudicate',
    // 交叉验证要求：已完成标定且跨模态确实参与裁决，两者缺一不可。
    crossValidation: calibrated && mode === 'adjudicate',
    // C2PA 验签后端未实现，恒不满足（探测到存在 ≠ 验签通过）。
    c2paVerification: false,
    realDataset: independent.real_dataset === true,
    sampleN: typeof calibration.sample_n === 'number' ? calibration.sample_n : 0,
  };
}

export function meets(ctx: ClaimContext, requirement: Requirement): boolean {
  switch (requirement) {
    case 'calibrated':
      return ctx.calibrated;
    case 'adjudicate':
      return ctx.adjudicate;
    case 'cross-validation':
      return ctx.crossValidation;
    case 'c2pa-verification':
      return ctx.c2paVerification;
    case 'real-dataset':
      return ctx.realDataset;
    case 'sample-n>=200':
      return ctx.sampleN >= 200;
    default: {
      const _exhaustive: never = requirement;
      return _exhaustive;
    }
  }
}

export type ClaimVisibility = 'visible' | 'hidden' | 'throw';

/** 纯函数，便于测试三种环境行为（dev 抛错 / prod 隐藏 / 满足可见）。 */
export function claimVisibility(claim: Claim, ctx: ClaimContext, dev: boolean): ClaimVisibility {
  const unmet = claim.requires.filter((req) => !meets(ctx, req));
  if (unmet.length === 0) return 'visible';
  if (dev) return 'throw';
  return 'hidden';
}