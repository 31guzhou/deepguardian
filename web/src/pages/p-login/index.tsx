import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { login, setToken, ApiError } from '../../services/api';
import { Btn } from '../../design/ui';

interface LoginFormData {
  username: string;
  password: string;
  rememberMe: boolean;
}

interface ValidationResult {
  valid: boolean;
  message?: string;
}

function Mark() {
  return (
    <svg width="30" height="30" viewBox="0 0 26 26" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
      <path d="M1.5 6.5V1.5h5M24.5 6.5V1.5h-5M1.5 19.5v5h5M24.5 19.5v5h-5" />
      <circle cx="13" cy="13" r="5.6" />
      <circle cx="13" cy="13" r="1.9" fill="currentColor" stroke="none" />
    </svg>
  );
}

const FIELD = 'h-11 w-full bg-white px-3 text-[14px] outline-none transition-colors';

const fieldStyle = (invalid: boolean): React.CSSProperties => ({
  border: '1px solid ' + (invalid ? 'var(--dg-forged)' : 'var(--dg-line-2)'),
  borderRadius: 'var(--dg-r-sm)',
});

const LOGIN_FACTS: Array<[string, string]> = [
  ['检测记录', 'GET /v1/tasks 返回的任务、类型与状态'],
  ['证据与报告', '六件套证据、报告号、sha256 与任务号'],
  ['配额与用量', 'GET /v1/stats 的调用量、成功与失败'],
];

const LoginPage: React.FC = () => {
  const navigate = useNavigate();

  // 表单状态
  const [formData, setFormData] = useState<LoginFormData>({
    username: '',
    password: '',
    rememberMe: false,
  });

  // UI状态
  const [isPasswordVisible, setIsPasswordVisible] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [loginMessage, setLoginMessage] = useState('');
  const [isLoginMessageSuccess, setIsLoginMessageSuccess] = useState(false);
  const [usernameError, setUsernameError] = useState('');
  const [passwordError, setPasswordError] = useState('');

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '登录 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 检查是否有记住的用户名
  useEffect(() => {
    if (typeof window !== 'undefined') {
      if (localStorage.getItem('rememberMe') === 'true') {
        const savedUsername = localStorage.getItem('username');
        if (savedUsername) {
          setFormData(prev => ({
            ...prev,
            username: savedUsername,
            rememberMe: true,
          }));
        }
      }
    }
  }, []);

  // 验证函数
  const validateUsername = (username: string): ValidationResult => {
    if (!username.trim()) {
      return { valid: false, message: '请输入用户名、邮箱或手机号' };
    }

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    const phoneRegex = /^1[3-9]\d{9}$/;

    if (username.length >= 3 || emailRegex.test(username) || phoneRegex.test(username)) {
      return { valid: true };
    }
    return { valid: false, message: '请输入有效的用户名、邮箱或手机号' };
  };

  const validatePassword = (password: string): ValidationResult => {
    if (!password.trim()) {
      return { valid: false, message: '密码不能为空' };
    }
    if (password.length < 6) {
      return { valid: false, message: '密码长度至少6位' };
    }
    return { valid: true };
  };

  // 显示登录消息
  const showLoginMessage = (message: string, isSuccess: boolean = false) => {
    setLoginMessage(message);
    setIsLoginMessageSuccess(isSuccess);
  };

  // 隐藏登录消息
  const hideLoginMessage = () => {
    setLoginMessage('');
    setIsLoginMessageSuccess(false);
  };

  // 处理输入变化
  const handleInputChange = (field: keyof LoginFormData, value: string | boolean) => {
    setFormData(prev => ({
      ...prev,
      [field]: value,
    }));

    // 输入时清除错误信息
    if (field === 'username') {
      setUsernameError('');
      hideLoginMessage();
    } else if (field === 'password') {
      setPasswordError('');
      hideLoginMessage();
    }
  };

  // 处理输入框失去焦点
  const handleInputBlur = (field: 'username' | 'password') => {
    if (field === 'username') {
      const validation = validateUsername(formData.username);
      setUsernameError(validation.valid ? '' : (validation.message || ''));
    } else if (field === 'password') {
      const validation = validatePassword(formData.password);
      setPasswordError(validation.valid ? '' : (validation.message || ''));
    }
  };

  // 切换密码显示
  const togglePasswordVisibility = () => {
    setIsPasswordVisible(!isPasswordVisible);
  };

  // 处理表单提交：真实调用 POST /v1/auth/login，token 存 sessionStorage
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    hideLoginMessage();

    // 验证表单
    const usernameValidation = validateUsername(formData.username);
    const passwordValidation = validatePassword(formData.password);

    let hasError = false;

    if (!usernameValidation.valid) {
      setUsernameError(usernameValidation.message || '');
      hasError = true;
    } else {
      setUsernameError('');
    }

    if (!passwordValidation.valid) {
      setPasswordError(passwordValidation.message || '');
      hasError = true;
    } else {
      setPasswordError('');
    }

    if (hasError) {
      return;
    }

    setIsLoading(true);
    try {
      const result = await login(formData.username, formData.password);
      setToken(result.token);

      if (typeof window !== 'undefined') {
        if (formData.rememberMe) {
          localStorage.setItem('rememberMe', 'true');
          localStorage.setItem('username', formData.username);
        } else {
          localStorage.removeItem('rememberMe');
          localStorage.removeItem('username');
        }
      }

      showLoginMessage('登录成功，正在跳转…', true);
      setTimeout(() => {
        navigate('/user-center');
      }, 800);
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.code === 401) {
          setPasswordError('用户名或口令错误');
          showLoginMessage('用户名或口令错误（401 unauthorized）', false);
        } else if (error.code === 429) {
          showLoginMessage('尝试过于频繁，请稍后再试（429 rate_limited）', false);
        } else {
          showLoginMessage('登录失败：' + error.message + '（' + error.code + '）', false);
        }
      } else {
        showLoginMessage('登录失败：网络错误，请确认 VITE_API_BASE_URL 与网关状态', false);
      }
    } finally {
      setIsLoading(false);
    }
  };

  // 处理键盘事件
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSubmit(e as any);
    }
  };

  return (
    <div className="min-h-screen" style={{ background: 'var(--dg-paper)' }}>
      <div className="mx-auto grid min-h-screen w-full max-w-[1180px] px-10 lg:grid-cols-[minmax(0,1fr)_380px]">
        {/* 左：品牌 + 一句话价值 */}
        <section
          className="flex flex-col justify-between border-b py-12 lg:border-b-0 lg:border-r lg:py-16 lg:pr-16"
          style={{ borderColor: 'var(--dg-line)' }}
        >
          <div>
            <Link to="/home" className="inline-flex items-center gap-3" style={{ color: 'var(--dg-ink)' }}>
              <Mark />
              <span className="leading-none">
                <span className="block text-[16px] font-semibold tracking-[-0.02em]">DeepGuardian</span>
                <span className="dg-num mt-1.5 block text-[10.5px] tracking-[0.06em]" style={{ color: 'var(--dg-ink-3)' }}>
                  数字材料鉴伪引擎
                </span>
              </span>
            </Link>

            <h1 className="dg-h2 mt-12 max-w-[420px]">登录，接着看上次那份材料</h1>
            <p className="dg-body mt-5 max-w-[400px]">
              检出记录、证据图、报告编号与哈希都在账号下；一份材料从提交到结论，路径可回放。
            </p>

            <dl className="mt-10 max-w-[440px]">
              {LOGIN_FACTS.map(([key, text]) => (
                <div
                  key={key}
                  className="grid grid-cols-[96px_minmax(0,1fr)] gap-4 border-t py-3"
                  style={{ borderColor: 'var(--dg-line)' }}
                >
                  <dt className="dg-label pt-[2px]">{key}</dt>
                  <dd className="text-[13px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>{text}</dd>
                </div>
              ))}
            </dl>
          </div>

          <p className="dg-num mt-10 text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
            本地化部署 · 材料不出域 · 阈值未完成生产标定
          </p>
        </section>

        {/* 右：380px 表单卡 */}
        <section className="flex flex-col justify-center py-12 lg:py-16 lg:pl-16">
          <div className="w-full max-w-[380px]">
            <div className="dg-card p-7">
              <div className="dg-label">登录 · SIGN IN</div>
              <h2 className="dg-h3 mt-2">登录取证工作台</h2>
              <p className="dg-small mt-1.5">使用平台账号登录；登录后回到检测记录。</p>

              <form onSubmit={handleSubmit} className="mt-6">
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
                    onChange={(e) => handleInputChange('username', e.target.value)}
                    onBlur={() => handleInputBlur('username')}
                    onKeyDown={handleKeyDown}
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
                      onChange={(e) => handleInputChange('password', e.target.value)}
                      onBlur={() => handleInputBlur('password')}
                      onKeyDown={handleKeyDown}
                      className={FIELD + ' pr-14'}
                      style={fieldStyle(Boolean(passwordError))}
                      placeholder="请输入密码"
                      autoComplete="current-password"
                      required
                    />
                    <button
                      type="button"
                      onClick={togglePasswordVisibility}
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
                      onChange={(e) => handleInputChange('rememberMe', e.target.checked)}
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
      </div>
    </div>
  );
};

export default LoginPage;
