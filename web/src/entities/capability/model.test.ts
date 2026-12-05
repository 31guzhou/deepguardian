import { describe, it, expect } from 'vitest';
import { claimContextFromCapabilities, claimVisibility } from './model';
import { CLAIMS } from '../../claims/registry';
import type { CapabilitiesPayload } from './types.gen';

const payload = (cross_modal: Record<string, unknown> = {}): CapabilitiesPayload => ({
  content_types: {},
  cross_modal: cross_modal as CapabilitiesPayload['cross_modal'],
});

describe('Claim 条件推导（I4）', () => {
  it('calibrated=false → calibrated claim 不可见', () => {
    const ctx = claimContextFromCapabilities(payload({ mode: 'report_only', calibration: { calibrated: false } }));
    expect(claimVisibility(CLAIMS.calibrated, ctx, false)).toBe('hidden');
    expect(claimVisibility(CLAIMS.calibrated, ctx, true)).toBe('throw');
  });

  it('已标定且 adjudicate → 交叉验证可见', () => {
    const ctx = claimContextFromCapabilities(payload({ mode: 'adjudicate', calibration: { calibrated: true } }));
    expect(claimVisibility(CLAIMS['cross-modal'], ctx, false)).toBe('visible');
  });

  it('report_only 时交叉验证恒不可见（不覆盖单路结论）', () => {
    const ctx = claimContextFromCapabilities(payload({ mode: 'report_only', calibration: { calibrated: true } }));
    expect(claimVisibility(CLAIMS['cross-modal'], ctx, false)).toBe('hidden');
  });

  it('C2PA 验签未实现 → 恒不可见；sample_n<200 → accuracy 不可见', () => {
    const ctx = claimContextFromCapabilities(
      payload({ mode: 'adjudicate', calibration: { calibrated: true, sample_n: 199 } }),
    );
    expect(ctx.c2paVerification).toBe(false);
    expect(claimVisibility(CLAIMS['provenance-verified'], ctx, false)).toBe('hidden');
    expect(claimVisibility(CLAIMS.accuracy, ctx, false)).toBe('hidden');
  });

  it('sample_n>=200 且已标定 → accuracy 可见', () => {
    const ctx = claimContextFromCapabilities(
      payload({ mode: 'adjudicate', calibration: { calibrated: true, sample_n: 200 } }),
    );
    expect(claimVisibility(CLAIMS.accuracy, ctx, false)).toBe('visible');
  });
});