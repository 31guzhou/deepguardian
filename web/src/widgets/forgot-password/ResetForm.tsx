import { type CSSProperties, type FormEvent, type KeyboardEvent } from 'react';
import { Link } from 'react-router-dom';
import { Btn } from '../../design/ui';
import type { FormData, FormErrors } from './types';

interface Props {
  formData: FormData;
  formErrors: FormErrors;
  showNewPassword: boolean;
  showConfirmPassword: boolean;
  isSubmitting: boolean;
  showSuccessMessage: boolean;
  countdownSeconds: number;
  isGetCodeDisabled: boolean;
  onInputChange: (field: keyof FormData, value: string) => void;
  onInputBlur: (field: keyof FormData) => void;
  onKeyDown: (e: KeyboardEvent<HTMLInputElement>, nextFieldId?: string) => void;
  onGetVerificationCode: () => void;
  onSubmit: (e: FormEvent) => void;
  onToggleNewPassword: () => void;
  onToggleConfirmPassword: () => void;
}

const FIELD = 'h-11 w-full bg-white px-3 text-[14px] outline-none transition-colors';

const fieldStyle = (invalid: boolean): CSSProperties => ({
  border: '1px solid ' + (invalid ? 'var(--dg-forged)' : 'var(--dg-line-2)'),
  borderRadius: 'var(--dg-r-sm)',
});

export default function ForgotPasswordResetForm({
  formData,
  formErrors,
  showNewPassword,
  showConfirmPassword,
  isSubmitting,
  showSuccessMessage,
  countdownSeconds,
  isGetCodeDisabled,
  onInputChange,
  onInputBlur,
  onKeyDown,
  onGetVerificationCode,
  onSubmit,
  onToggleNewPassword,
  onToggleConfirmPassword,
}: Props) {
  return (
    <section className="flex flex-col justify-center py-12 lg:py-16 lg:pl-16">
      <div className="w-full max-w-[380px]">
        <div className="dg-card p-7">
          <div className="dg-label">找回密码 · RESET</div>
          <h2 className="dg-h3 mt-2">重置口令</h2>
          <p className="dg-small mt-1.5">验证码与重置接口未接入（未实现 · 501），本页只做本地校验。</p>

          <form onSubmit={onSubmit} className="mt-5">
            {/* 邮箱/手机号 */}
            <div className="mb-4">
              <div className="mb-1.5 flex items-baseline justify-between">
                <label htmlFor="contact" className="text-[12.5px] font-medium">邮箱 / 手机号</label>
                <span className="dg-label">注册时填写</span>
              </div>
              <input
                type="text"
                id="contact"
                name="contact"
                value={formData.contact}
                onChange={(e) => onInputChange('contact', e.target.value)}
                onBlur={() => onInputBlur('contact')}
                onKeyDown={(e) => onKeyDown(e, 'verification-code')}
                className={FIELD}
                style={fieldStyle(Boolean(formErrors.contact))}
                placeholder="name@example.com 或 11 位手机号"
                autoComplete="username"
                required
              />
              {formErrors.contact ? (
                <p className="mt-1.5 text-[12px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.contact}</p>
              ) : null}
            </div>

            {/* 验证码 */}
            <div className="mb-4">
              <div className="mb-1.5 flex items-baseline justify-between">
                <label htmlFor="verification-code" className="text-[12.5px] font-medium">验证码</label>
                <span className="dg-label">6 位数字</span>
              </div>
              <div className="flex gap-2">
                <input
                  type="text"
                  id="verification-code"
                  name="verification-code"
                  value={formData.verificationCode}
                  onChange={(e) => onInputChange('verificationCode', e.target.value)}
                  onBlur={() => onInputBlur('verificationCode')}
                  onKeyDown={(e) => onKeyDown(e, 'new-password')}
                  className={FIELD + ' min-w-0 flex-1'}
                  style={fieldStyle(Boolean(formErrors.verificationCode))}
                  placeholder="6 位数字"
                  maxLength={6}
                  required
                />
                <Btn
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={onGetVerificationCode}
                  disabled={isGetCodeDisabled}
                  className="h-11 shrink-0 px-3 disabled:opacity-50"
                >
                  {countdownSeconds > 0 ? countdownSeconds + ' 秒后重试' : '获取验证码'}
                </Btn>
              </div>
              {formErrors.verificationCode ? (
                <p className="mt-1.5 text-[12px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.verificationCode}</p>
              ) : null}
            </div>

            {/* 新密码 */}
            <div className="mb-4">
              <div className="mb-1.5 flex items-baseline justify-between">
                <label htmlFor="new-password" className="text-[12.5px] font-medium">新口令</label>
                <span className="dg-label">8–20 位 · 字母 + 数字</span>
              </div>
              <div className="relative">
                <input
                  type={showNewPassword ? 'text' : 'password'}
                  id="new-password"
                  name="new-password"
                  value={formData.newPassword}
                  onChange={(e) => onInputChange('newPassword', e.target.value)}
                  onBlur={() => onInputBlur('newPassword')}
                  onKeyDown={(e) => onKeyDown(e, 'confirm-password')}
                  className={FIELD + ' pr-14'}
                  style={fieldStyle(Boolean(formErrors.newPassword))}
                  placeholder="8–20 位，含字母和数字"
                  autoComplete="new-password"
                  minLength={8}
                  maxLength={20}
                  required
                />
                <button
                  type="button"
                  onClick={onToggleNewPassword}
                  className="absolute right-0 top-0 h-11 px-3 text-[12px]"
                  style={{ color: 'var(--dg-ink-3)' }}
                >
                  {showNewPassword ? '隐藏' : '显示'}
                </button>
              </div>
              {formErrors.newPassword ? (
                <p className="mt-1.5 text-[12px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.newPassword}</p>
              ) : null}
            </div>

            {/* 确认密码 */}
            <div>
              <div className="mb-1.5 flex items-baseline justify-between">
                <label htmlFor="confirm-password" className="text-[12.5px] font-medium">确认新口令</label>
                <span className="dg-label">与上行一致</span>
              </div>
              <div className="relative">
                <input
                  type={showConfirmPassword ? 'text' : 'password'}
                  id="confirm-password"
                  name="confirm-password"
                  value={formData.confirmPassword}
                  onChange={(e) => onInputChange('confirmPassword', e.target.value)}
                  onBlur={() => onInputBlur('confirmPassword')}
                  onKeyDown={(e) => onKeyDown(e)}
                  className={FIELD + ' pr-14'}
                  style={fieldStyle(Boolean(formErrors.confirmPassword))}
                  placeholder="再次输入新口令"
                  autoComplete="new-password"
                  required
                />
                <button
                  type="button"
                  onClick={onToggleConfirmPassword}
                  className="absolute right-0 top-0 h-11 px-3 text-[12px]"
                  style={{ color: 'var(--dg-ink-3)' }}
                >
                  {showConfirmPassword ? '隐藏' : '显示'}
                </button>
              </div>
              {formErrors.confirmPassword ? (
                <p className="mt-1.5 text-[12px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.confirmPassword}</p>
              ) : null}
            </div>

            <Btn type="submit" disabled={isSubmitting} className="mt-6 w-full disabled:opacity-60">
              {isSubmitting ? '重置中…' : '重置口令'}
            </Btn>

            {showSuccessMessage ? (
              <div className="mt-4 border-l-2 pl-3" style={{ borderColor: 'var(--dg-clear)' }}>
                <p className="text-[12.5px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>
                  本地流程已完成；重置接口未接入（未实现 · 501），后端口令不会被修改。3 秒后返回登录。
                </p>
              </div>
            ) : null}
          </form>

          <div className="mt-6 flex items-center justify-between border-t pt-4" style={{ borderColor: 'var(--dg-line)' }}>
            <Link to="/login" className="text-[12.5px] underline decoration-1 underline-offset-4" style={{ color: 'var(--dg-ink-2)' }}>
              ← 返回登录
            </Link>
            <Link to="/register" className="text-[12.5px] underline decoration-1 underline-offset-4" style={{ color: 'var(--dg-ink-2)' }}>
              注册账号
            </Link>
          </div>
        </div>

        <p className="dg-num mt-4 text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
          遇到问题请联系平台管理员 · 口令重置为离线流程
        </p>
      </div>
    </section>
  );
}