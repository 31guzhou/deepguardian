import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ClaimGate, visibilityFor } from './ClaimGate';
import { CLAIMS, type ClaimId } from './registry';
import { claimVisibility, type ClaimContext } from '../entities/capability/model';

const ctx = (patch: Partial<ClaimContext> = {}): ClaimContext => ({
  calibrated: false,
  adjudicate: false,
  crossValidation: false,
  c2paVerification: false,
  realDataset: false,
  sampleN: 0,
  ...patch,
});

const satisfyingContext = (claim: ClaimId): ClaimContext => {
  switch (claim) {
    case 'accuracy':
      return ctx({ calibrated: true, sampleN: 200 });
    case 'cross-modal':
      return ctx({ crossValidation: true, adjudicate: true });
    case 'provenance-verified':
      return ctx({ c2paVerification: true });
    case 'real-dataset':
      return ctx({ realDataset: true });
    case 'calibrated':
      return ctx({ calibrated: true });
    default: {
      const _exhaustive: never = claim;
      return _exhaustive;
    }
  }
};

describe('ClaimGate（I4 口径门控）', () => {
  it('条件满足 → 渲染断言', () => {
    render(
      <ClaimGate claim="calibrated" context={ctx({ calibrated: true })}>
        <p>已标定</p>
      </ClaimGate>,
    );
    expect(screen.getByText('已标定')).toBeInTheDocument();
  });

  it('dev 条件不满足且无 fallback → 抛错逼改文案', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    expect(() =>
      render(
        <ClaimGate claim="cross-modal" context={ctx()}>
          <p>跨模态交叉验证通过</p>
        </ClaimGate>,
      ),
    ).toThrow(/ClaimGate/);
    spy.mockRestore();
  });

  it('条件不满足但给了 fallback → 渲染 fallback，不抛错', () => {
    render(
      <ClaimGate claim="accuracy" context={ctx()} fallback={<p>未标定，不展示数字</p>}>
        <p>准确率 99%</p>
      </ClaimGate>,
    );
    expect(screen.getByText('未标定，不展示数字')).toBeInTheDocument();
    expect(screen.queryByText('准确率 99%')).not.toBeInTheDocument();
  });

  it.each(Object.keys(CLAIMS) as ClaimId[])('每个 claim 未满足时不可见（prod）', (claim) => {
    expect(claimVisibility(CLAIMS[claim], ctx(), false)).toBe('hidden');
  });

  it.each(Object.keys(CLAIMS) as ClaimId[])('每个 claim 满足时可见', (claim) => {
    expect(visibilityFor(claim, satisfyingContext(claim))).toBe('visible');
  });

  it('real-dataset 未满足时不因 calibrated=true 而放行', () => {
    expect(claimVisibility(CLAIMS['real-dataset'], ctx({ calibrated: true, sampleN: 1000 }), false)).toBe('hidden');
  });
});