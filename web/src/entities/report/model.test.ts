import { describe, it, expect } from 'vitest';
import { presentVerdict } from './model';

describe('presentVerdict（结论单一出口）', () => {
  it('fake + 已标定 + 跨模态参与 → 红色、阻断、带置信度', () => {
    const v = presentVerdict({ verdict: 'fake', confidence: 0.93, calibrated: true, crossModalApplied: true });
    expect(v.tone).toBe('red');
    expect(v.blocking).toBe(true);
    expect(v.confidenceText).toContain('93.0%');
    expect(v.caveat).toBeUndefined();
  });

  it('fake 未标定 → 文案带"判据未标定"且不阻断', () => {
    const v = presentVerdict({ verdict: 'fake', confidence: 0.9, calibrated: false, crossModalApplied: false });
    expect(v.label).toContain('判据未标定');
    expect(v.blocking).toBe(false);
    expect(v.caveat).toBeTruthy();
  });

  it('suspicious 永远琥珀、不阻断（修掉套绿缺陷）', () => {
    const v = presentVerdict({ verdict: 'suspicious', confidence: 0.5, calibrated: true, crossModalApplied: true });
    expect(v.tone).toBe('amber');
    expect(v.blocking).toBe(false);
    expect(v.label).not.toContain('伪造');
  });

  it('undetermined 灰色且禁止绿色对勾', () => {
    const v = presentVerdict({ verdict: 'undetermined', confidence: 0, calibrated: true, crossModalApplied: true });
    expect(v.tone).toBe('gray');
    expect(v.label).toBe('无法判定');
  });

  it('real 未标定 → 禁用"真实/正品"，且不给绿色', () => {
    const v = presentVerdict({ verdict: 'real', confidence: 0.8, calibrated: false, crossModalApplied: false });
    expect(v.label).toContain('未发现伪造证据');
    expect(v.label).not.toMatch(/真实|正品/);
    expect(v.tone).toBe('gray');
  });
});