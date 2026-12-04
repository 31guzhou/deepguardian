import { type CSSProperties, type KeyboardEvent, type SyntheticEvent } from 'react';
import { Link } from 'react-router-dom';
import { Btn } from '../../design/ui';
import type { LoginFormData } from './types';

export interface LoginFormProps {
  formData: LoginFormData;
  usernameError: string;
  passwordError: string;
  isPasswordVisible: boolean;
  isLoading: boolean;
  loginMessage: string;
  isLoginMessageSuccess: boolean;
  onInputChange: (field: keyof LoginFormData, value: string | boolean) => void;
  onInputBlur: (field: 'username' | 'password') => void;
  onKeyDown: (e: KeyboardEvent<Element>) => void;
  onTogglePasswordVisibility: () => void;
  onSubmit: (e: SyntheticEvent) => void;
}

const FIELD = 'h-11 w-full bg-white px-3 text-[14px] outline-none transition-colors';

const fieldStyle = (invalid: boolean): CSSProperties => ({
  border: '1px solid ' + (invalid ? 'var(--dg-forged)' : 'var(--dg-line-2)'),
  borderRadius: 'var(--dg-r-sm)',
});

export default function LoginForm({
  formData,
  usernameError,
  passwordError,
  isPasswordVisible,
  isLoading,
  loginMessage,
  isLoginMessageSuccess,
  onInputChange,
  onInputBlur,
  onKeyDown,
  onTogglePasswordVisibility,
  onSubmit,
}: LoginFormProps) {
  return (
    <section className="flex flex-col justify-center py-12 lg:py-16 lg:pl-16">
      <div className="w-full max-w-[380px]">
        <div className="dg-card p-7">
          <div className="dg-label">登录 · SIGN IN</div>
          <h2 className="dg-h3 mt-2">登录取证工作台</h2>
          <p className="dg-small mt-1.5">使用平台账号登录；登录后回到检测记录。</p>

          <form onSubmit={onSubmit} className="mt-6">
            {/* 用户名/邮箱/手机号 */}
            <div className="mb-4">
              <div className="mb-1.5 flex items-baseline justify-between">
                <label htmlFor="username" className="text-[12.5px] font-medium">用户名 / 邮箱 / 手机号</label>
                <span className="dg-label">≥ 3 字符</span>
              </div>
              <input
                type="text"
                id="username"
                name="username"
                value={formData.username}
                onChange={(e) => onInputChange('username', e.target.value)}
                onBlur={() => onInputBlur('username')}
                onKeyDown={onKeyDown}
                className={FIELD}
                style={fieldStyle(Boolean(usernameError))}
                placeholder="用户名、邮箱或手机号"
                autoComplete="username"
                required
              />
              {usernameError ? (
                <p className="mt-1.5 text-[12px]" style={{ color: 'var(--dg-forged)' }}>{usernameError}</p>
              ) : null}
            </div>

            {/* 密码 */}
            <div className="mb-1">
              <div className="mb-1.5 flex items-baseline justify-between">
                <label htmlFor="password" className="text-[12.5px] font-medium">口令</label>
                <span className="dg-label">≥ 6 位</span>
              </div>
              <div className="relative">
                <input
                  type={isPasswordVisible ? 'text' : 'password'}
                  id="password"
                  name="password"
                  value={formData.password}
                  onChange={(e) => onInputChange('password', e.target.value)}
                  onBlur={() => onInputBlur('password')}
                  onKeyDown={onKeyDown}
                  className={FIELD + ' pr-14'}
                  style={fieldStyle(Boolean(passwordError))}
                  placeholder="请输入密码"
                  autoComplete="current-password"
                  required
                />
                <button
                  type="button"
                  onClick={onTogglePasswordVisibility}
                  className="absolute right-0 top-0 h-11 px-3 text-[12px]"
                  style={{ color: 'var(--dg-ink-3)' }}
                >
                  {isPasswordVisible ? '隐藏' : '显示'}
                </button>
              </div>
              {passwordError ? (
                <p className="mt-1.5 text-[12px]" style={{ color: 'var(--dg-forged)' }}>{passwordError}</p>
              ) : null}
            </div>

            {/* 记住账号 / 忘记密码 */}
            <div className="mt-4 flex items-center justify-between">
              <label className="flex cursor-pointer items-center gap-2 text-[12.5px]" style={{ color: 'var(--dg-ink-2)' }}>
                <input
                  type="checkbox"
                  checked={formData.rememberMe}
                  onChange={(e) => onInputChange('rememberMe', e.target.checked)}
                  className="h-3.5 w-3.5"
                  style={{ accentColor: 'var(--dg-ink)' }}
                />
                记住账号
              </label>
              <Link
                to="/forgot-password"
                className="text-[12.5px] underline decoration-1 underline-offset-4"
                style={{ color: 'var(--dg-ink)' }}
              >
                忘记密码
              </Link>
            </div>

            <Btn type="submit" disabled={isLoading} className="mt-6 w-full disabled:opacity-60">
              {isLoading ? '登录中…' : '登录'}
            </Btn>

            {loginMessage ? (
              <div
                className="mt-4 border-l-2 pl-3"
                style={{ borderColor: isLoginMessageSuccess ? 'var(--dg-clear)' : 'var(--dg-forged)' }}
              >
                <p className="text-[12.5px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>{loginMessage}</p>
              </div>
            ) : null}
          </form>

          <div className="mt-6 flex items-center justify-between border-t pt-4" style={{ borderColor: 'var(--dg-line)' }}>
            <span className="dg-small">还没有账号</span>
            <Link to="/register" className="text-[13px] font-medium underline decoration-1 underline-offset-4">
              注册账号 →
            </Link>
          </div>
        </div>

        <p className="dg-num mt-4 text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
          POST /v1/auth/login · token → sessionStorage · dg_token
        </p>
      </div>
    </section>
  );
}