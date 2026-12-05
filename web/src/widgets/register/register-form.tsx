import type { CSSProperties, FormEvent, MouseEvent } from 'react';
import { Link } from 'react-router-dom';
import { Btn } from '../../design/ui';
import type { FormData, FormErrors } from './validation';

interface Props {
  formData: FormData;
  formErrors: FormErrors;
  showPassword: boolean;
  showConfirmPassword: boolean;
  isSubmitting: boolean;
  captchaCountdown: number;
  onChange: (field: keyof FormData, value: string | boolean) => void;
  onBlur: (field: keyof FormData) => void;
  onTogglePassword: () => void;
  onToggleConfirmPassword: () => void;
  onGetCaptcha: () => void;
  onSubmit: (e: FormEvent) => void;
  onAgreementLinkClick: (e: MouseEvent) => void;
}

const FIELD = 'h-10 w-full bg-white px-3 text-[13.5px] outline-none transition-colors';

const fieldStyle = (invalid: boolean): CSSProperties => ({
  border: '1px solid ' + (invalid ? 'var(--dg-forged)' : 'var(--dg-line-2)'),
  borderRadius: 'var(--dg-r-sm)',
});

export default function RegisterForm({
  formData,
  formErrors,
  showPassword,
  showConfirmPassword,
  isSubmitting,
  captchaCountdown,
  onChange,
  onBlur,
  onTogglePassword,
  onToggleConfirmPassword,
  onGetCaptcha,
  onSubmit,
  onAgreementLinkClick,
}: Props) {
  return (
    <div className="dg-card p-6">
      <div className="dg-label">注册 · CREATE ACCOUNT</div>
      <h2 className="dg-h3 mt-2">注册账号</h2>
      <p className="dg-small mt-1.5">字段按下列规则校验；提交为本地流程。</p>

      <form onSubmit={onSubmit} className="mt-5">
        {/* 用户名 */}
        <div className="mb-3">
          <div className="mb-1 flex items-baseline justify-between">
            <label htmlFor="username" className="text-[12.5px] font-medium">用户名</label>
            <span className="dg-label">3–20 字符</span>
          </div>
          <input
            type="text"
            id="username"
            name="username"
            value={formData.username}
            onChange={(e) => onChange('username', e.target.value)}
            onBlur={() => onBlur('username')}
            className={FIELD}
            style={fieldStyle(Boolean(formErrors.username))}
            placeholder="中文、字母、数字或下划线"
            autoComplete="username"
            required
          />
          {formErrors.username ? (
            <p className="mt-1 text-[11.5px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.username}</p>
          ) : null}
        </div>

        {/* 邮箱/手机号 */}
        <div className="mb-3">
          <div className="mb-1 flex items-baseline justify-between">
            <label htmlFor="contact" className="text-[12.5px] font-medium">邮箱 / 手机号</label>
            <span className="dg-label">用于接收验证码</span>
          </div>
          <input
            type="text"
            id="contact"
            name="contact"
            value={formData.contact}
            onChange={(e) => onChange('contact', e.target.value)}
            onBlur={() => onBlur('contact')}
            className={FIELD}
            style={fieldStyle(Boolean(formErrors.contact))}
            placeholder="name@example.com 或 11 位手机号"
            required
          />
          {formErrors.contact ? (
            <p className="mt-1 text-[11.5px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.contact}</p>
          ) : null}
        </div>

        {/* 密码 */}
        <div className="mb-3">
          <div className="mb-1 flex items-baseline justify-between">
            <label htmlFor="password" className="text-[12.5px] font-medium">口令</label>
            <span className="dg-label">≥ 8 位 · 大小写 + 数字</span>
          </div>
          <div className="relative">
            <input
              type={showPassword ? 'text' : 'password'}
              id="password"
              name="password"
              value={formData.password}
              onChange={(e) => onChange('password', e.target.value)}
              onBlur={() => onBlur('password')}
              className={FIELD + ' pr-14'}
              style={fieldStyle(Boolean(formErrors.password))}
              placeholder="至少 8 位"
              autoComplete="new-password"
              required
              minLength={8}
            />
            <button
              type="button"
              onClick={onTogglePassword}
              className="absolute right-0 top-0 h-10 px-3 text-[11.5px]"
              style={{ color: 'var(--dg-ink-3)' }}
            >
              {showPassword ? '隐藏' : '显示'}
            </button>
          </div>
          {formErrors.password ? (
            <p className="mt-1 text-[11.5px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.password}</p>
          ) : null}
        </div>

        {/* 确认密码 */}
        <div className="mb-3">
          <div className="mb-1 flex items-baseline justify-between">
            <label htmlFor="confirm-password" className="text-[12.5px] font-medium">确认口令</label>
            <span className="dg-label">与上行一致</span>
          </div>
          <div className="relative">
            <input
              type={showConfirmPassword ? 'text' : 'password'}
              id="confirm-password"
              name="confirm-password"
              value={formData.confirmPassword}
              onChange={(e) => onChange('confirmPassword', e.target.value)}
              onBlur={() => onBlur('confirmPassword')}
              className={FIELD + ' pr-14'}
              style={fieldStyle(Boolean(formErrors.confirmPassword))}
              placeholder="再次输入口令"
              autoComplete="new-password"
              required
            />
            <button
              type="button"
              onClick={onToggleConfirmPassword}
              className="absolute right-0 top-0 h-10 px-3 text-[11.5px]"
              style={{ color: 'var(--dg-ink-3)' }}
            >
              {showConfirmPassword ? '隐藏' : '显示'}
            </button>
          </div>
          {formErrors.confirmPassword ? (
            <p className="mt-1 text-[11.5px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.confirmPassword}</p>
          ) : null}
        </div>

        {/* 验证码 */}
        <div className="mb-3">
          <div className="mb-1 flex items-baseline justify-between">
            <label htmlFor="captcha" className="text-[12.5px] font-medium">验证码</label>
            <span className="dg-label">6 位数字</span>
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              id="captcha"
              name="captcha"
              value={formData.captcha}
              onChange={(e) => onChange('captcha', e.target.value)}
              onBlur={() => onBlur('captcha')}
              className={FIELD + ' min-w-0 flex-1'}
              style={fieldStyle(Boolean(formErrors.captcha))}
              placeholder="6 位数字"
              required
              maxLength={6}
            />
            <Btn
              type="button"
              variant="ghost"
              size="sm"
              onClick={onGetCaptcha}
              disabled={captchaCountdown > 0}
              className="h-10 shrink-0 px-3 disabled:opacity-50"
            >
              {captchaCountdown > 0 ? captchaCountdown + ' 秒后重发' : '获取验证码'}
            </Btn>
          </div>
          {formErrors.captcha ? (
            <p className="mt-1 text-[11.5px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.captcha}</p>
          ) : null}
        </div>

        {/* 用户协议 */}
        <div className="mt-4">
          <label className="flex cursor-pointer items-start gap-2.5">
            <input
              type="checkbox"
              id="agreement"
              name="agreement"
              checked={formData.agreement}
              onChange={(e) => onChange('agreement', e.target.checked)}
              onBlur={() => onBlur('agreement')}
              className="mt-[3px] h-3.5 w-3.5 shrink-0"
              style={{ accentColor: 'var(--dg-ink)' }}
              required
            />
            <span className="text-[12px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>
              我已阅读并同意
              <a href="#" onClick={onAgreementLinkClick} className="underline decoration-1 underline-offset-2">《用户协议》</a>
              和
              <a href="#" onClick={onAgreementLinkClick} className="underline decoration-1 underline-offset-2">《隐私政策》</a>
            </span>
          </label>
          {formErrors.agreement ? (
            <p className="mt-1 text-[11.5px]" style={{ color: 'var(--dg-forged)' }}>{formErrors.agreement}</p>
          ) : null}
        </div>

        <Btn type="submit" disabled={isSubmitting} className="mt-5 w-full disabled:opacity-60">
          {isSubmitting ? '注册中…' : '注册'}
        </Btn>
      </form>

      <div className="mt-5 flex items-center justify-between border-t pt-4" style={{ borderColor: 'var(--dg-line)' }}>
        <span className="dg-small">已有账号</span>
        <Link to="/login" className="text-[13px] font-medium underline decoration-1 underline-offset-4">
          去登录 →
        </Link>
      </div>
    </div>
  );
}