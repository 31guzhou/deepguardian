import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ClaimGate } from './ClaimGate';
import type { ClaimContext } from '../entities/capability/model';

const ctx = (patch: Partial<ClaimContext> = {}): ClaimContext => ({
  calibrated: false,
  adjudicate: false,
  crossValidation: false,
  c2paVerification: false,
  realDataset: false,
  sampleN: 0,
  ...patch,
});

describe('ClaimGate（I4 口径门控）', () => {
  it('条件满足 → 渲染断言', () => {
    render(
      <ClaimGate claim="calibrated" context={ctx({ calibrated: true })}>
        <p>已标定</p>
      </ClaimGate>,
    );
    expect(screen.getByText('已标定')).toBeInTheDocument();
  });

  it('dev 条件不满足 → 抛错逼改文案', () => {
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
});