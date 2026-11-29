import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Btn } from '../../design/ui';

interface FormData {
  username: string;
  contact: string;
  password: string;
  confirmPassword: string;
  captcha: string;
  agreement: boolean;
}

interface FormErrors {
  username: string;
  contact: string;
  password: string;
  confirmPassword: string;
  captcha: string;
  agreement: string;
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

const FIELD = 'h-10 w-full bg-white px-3 text-[13.5px] outline-none transition-colors';

const fieldStyle = (invalid: boolean): React.CSSProperties => ({
  border: '1px solid ' + (invalid ? 'var(--dg-forged)' : 'var(--dg-line-2)'),
  borderRadius: 'var(--dg-r-sm)',
});

const RULES: Array<[string, string]> = [
  ['用户名', '3–20 个字符，中文 / 字母 / 数字 / 下划线'],
  ['口令', '8 位以上，含大写、小写字母与数字'],
  ['验证码', '6 位数字，60 秒内可重发'],
];

const RegisterPage: React.FC = () => {
  const navigate = useNavigate();

  // 表单数据状态
  const [formData, setFormData] = useState<FormData>({
    username: '',
    contact: '',
    password: '',
    confirmPassword: '',
    captcha: '',
    agreement: false,
  });

  // 错误信息状态
  const [formErrors, setFormErrors] = useState<FormErrors>({
    username: '',
    contact: '',
    password: '',
    confirmPassword: '',
    captcha: '',
    agreement: '',
  });

  // UI状态
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showSuccessModal, setShowSuccessModal] = useState(false);
  const [captchaCountdown, setCaptchaCountdown] = useState(0);

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '注册 DeepGuardian 账号 - 智能媒体真伪检测平台';
    return () => { document.title = originalTitle; };
  }, []);

  // 验证码倒计时
  useEffect(() => {
    let interval: number | null = null;
    if (captchaCountdown > 0) {
      interval = window.setInterval(() => {
        setCaptchaCountdown(prev => prev - 1);
      }, 1000);
    }
    return () => {
      if (interval) {
        clearInterval(interval);
      }
    };
  }, [captchaCountdown]);

  // 表单验证函数
  const validateUsername = (value: string): string => {
    if (!value.trim()) {
      return '请输入用户名';
    }
    if (value.length < 3 || value.length > 20) {
      return '用户名长度应为3-20个字符';
    }
    if (!/^[a-zA-Z0-9_\u4e00-\u9fa5]+$/.test(value)) {
      return '用户名只能包含中文、字母、数字和下划线';
    }
    return '';
  };

  const validateContact = (value: string): string => {
    if (!value.trim()) {
      return '请输入邮箱或手机号';
    }
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    const phoneRegex = /^1[3-9]\d{9}$/;
    if (!emailRegex.test(value) && !phoneRegex.test(value)) {
      return '请输入正确的邮箱或手机号格式';
    }
    return '';
  };

  const validatePassword = (value: string): string => {
    if (!value) {
      return '请输入密码';
    }
    if (value.length < 8) {
      return '密码长度至少8位';
    }
    if (!/(?=.*[a-z])(?=.*[A-Z])(?=.*\d)/.test(value)) {
      return '密码必须包含大小写字母和数字';
    }
    return '';
  };

  const validateConfirmPassword = (password: string, confirmPassword: string): string => {
    if (!confirmPassword) {
      return '请确认密码';
    }
    if (password !== confirmPassword) {
      return '两次输入的密码不一致';
    }
    return '';
  };

  const validateCaptcha = (value: string): string => {
    if (!value.trim()) {
      return '请输入验证码';
    }
    if (value.length !== 6) {
      return '验证码应为6位数字';
    }
    return '';
  };

  const validateAgreement = (checked: boolean): string => {
    if (!checked) {
      return '请同意用户协议和隐私政策';
    }
    return '';
  };

  // 显示 / 隐藏错误信息
  const showError = (field: keyof FormErrors, message: string) => {
    setFormErrors(prev => ({ ...prev, [field]: message }));
  };

  const hideError = (field: keyof FormErrors) => {
    setFormErrors(prev => ({ ...prev, [field]: '' }));
  };

  // 输入框变化处理
  const handleInputChange = (field: keyof FormData, value: string | boolean) => {
    setFormData(prev => ({ ...prev, [field]: value }));

    if (formErrors[field as keyof FormErrors]) {
      hideError(field as keyof FormErrors);
    }
  };

  // 输入框失焦验证
  const handleInputBlur = (field: keyof FormData) => {
    let error = '';
    const value = formData[field];

    switch (field) {
      case 'username':
        error = validateUsername(value as string);
        break;
      case 'contact':
        error = validateContact(value as string);
        break;
      case 'password':
        error = validatePassword(value as string);
        break;
      case 'confirmPassword':
        error = validateConfirmPassword(formData.password, value as string);
        break;
      case 'captcha':
        error = validateCaptcha(value as string);
        break;
      case 'agreement':
        error = validateAgreement(value as boolean);
        break;
    }

    if (error) {
      showError(field, error);
    } else {
      hideError(field);
    }
  };

  // 密码显示切换
  const togglePasswordVisibility = () => {
    setShowPassword(!showPassword);
  };

  const toggleConfirmPasswordVisibility = () => {
    setShowConfirmPassword(!showConfirmPassword);
  };

  // 获取验证码（本地倒计时；发码接口未接入）
  const handleGetCaptcha = () => {
    const contactError = validateContact(formData.contact);
    if (contactError) {
      showError('contact', contactError);
      return;
    }

    setCaptchaCountdown(60);

    showError('contact', '');
    setTimeout(() => {
      hideError('contact');
    }, 3000);
  };

  // 表单提交（本地流程；注册接口未接入）
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    const usernameError = validateUsername(formData.username);
    const contactError = validateContact(formData.contact);
    const passwordError = validatePassword(formData.password);
    const confirmPasswordError = validateConfirmPassword(formData.password, formData.confirmPassword);
    const captchaError = validateCaptcha(formData.captcha);
    const agreementError = validateAgreement(formData.agreement);

    const hasErrors = usernameError || contactError || passwordError || confirmPasswordError || captchaError || agreementError;

    if (hasErrors) {
      setFormErrors({
        username: usernameError,
        contact: contactError,
        password: passwordError,
        confirmPassword: confirmPasswordError,
        captcha: captchaError,
        agreement: agreementError,
      });
      return;
    }

    setIsSubmitting(true);

    setTimeout(() => {
      setShowSuccessModal(true);

      setTimeout(() => {
        navigate('/user-center');
      }, 3000);
    }, 2000);
  };

  // 协议链接处理
  const handleAgreementLinkClick = (e: React.MouseEvent) => {
    e.preventDefault();
    alert('用户协议与隐私政策页面未接入（未实现 · 501）');
  };

  return (
    <div className="min-h-screen" style={{ background: 'var(--dg-paper)' }}>
      <div className="mx-auto grid min-h-screen w-full max-w-[1180px] px-10 lg:grid-cols-[minmax(0,1fr)_380px]">
        {/* 左：品牌 + 校验规则 */}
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

            <h1 className="dg-h2 mt-12 max-w-[420px]">建一个账号，把材料留在域内</h1>
            <p className="dg-body mt-5 max-w-[400px]">
              账号用于沉淀检测记录、报告与异议；材料只在本地下域网关内处理，不出域。
            </p>

            <dl className="mt-10 max-w-[440px]">
              {RULES.map(([key, text]) => (
                <div
                  key={key}
                  className="grid grid-cols-[72px_minmax(0,1fr)] gap-4 border-t py-3"
                  style={{ borderColor: 'var(--dg-line)' }}
                >
                  <dt className="dg-label pt-[2px]">{key}</dt>
                  <dd className="text-[13px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>{text}</dd>
                </div>
              ))}
            </dl>
          </div>

          <p className="dg-num mt-10 text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
            本地化部署 · 材料不出域 · 账号资料由网关侧维护
          </p>
        </section>

        {/* 右：380px 表单卡 */}
        <section className="flex flex-col justify-center py-10 lg:py-14 lg:pl-16">
          <div className="w-full max-w-[380px]">
            <div className="dg-card p-6">
              <div className="dg-label">注册 · CREATE ACCOUNT</div>
              <h2 className="dg-h3 mt-2">注册账号</h2>
              <p className="dg-small mt-1.5">字段按下列规则校验；提交为本地流程。</p>

              <form onSubmit={handleSubmit} className="mt-5">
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
                    onChange={(e) => handleInputChange('username', e.target.value)}
                    onBlur={() => handleInputBlur('username')}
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
                    onChange={(e) => handleInputChange('contact', e.target.value)}
                    onBlur={() => handleInputBlur('contact')}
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
                      onChange={(e) => handleInputChange('password', e.target.value)}
                      onBlur={() => handleInputBlur('password')}
                      className={FIELD + ' pr-14'}
                      style={fieldStyle(Boolean(formErrors.password))}
                      placeholder="至少 8 位"
                      autoComplete="new-password"
                      required
                      minLength={8}
                    />
                    <button
                      type="button"
                      onClick={togglePasswordVisibility}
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
                      onChange={(e) => handleInputChange('confirmPassword', e.target.value)}
                      onBlur={() => handleInputBlur('confirmPassword')}
                      className={FIELD + ' pr-14'}
                      style={fieldStyle(Boolean(formErrors.confirmPassword))}
                      placeholder="再次输入口令"
                      autoComplete="new-password"
                      required
                    />
                    <button
                      type="button"
                      onClick={toggleConfirmPasswordVisibility}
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
                      onChange={(e) => handleInputChange('captcha', e.target.value)}
                      onBlur={() => handleInputBlur('captcha')}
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
                      onClick={handleGetCaptcha}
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
                      onChange={(e) => handleInputChange('agreement', e.target.checked)}
                      onBlur={() => handleInputBlur('agreement')}
                      className="mt-[3px] h-3.5 w-3.5 shrink-0"
                      style={{ accentColor: 'var(--dg-ink)' }}
                      required
                    />
                    <span className="text-[12px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>
                      我已阅读并同意
                      <a href="#" onClick={handleAgreementLinkClick} className="underline decoration-1 underline-offset-2">《用户协议》</a>
                      和
                      <a href="#" onClick={handleAgreementLinkClick} className="underline decoration-1 underline-offset-2">《隐私政策》</a>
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

            <p className="dg-num mt-4 text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
              注册接口未接入（未实现 · 501）· 表单校验与提交仅在本地完成
            </p>
          </div>
        </section>
      </div>

      {/* 提交结果 */}
      {showSuccessModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center px-4">
          <div className="absolute inset-0" style={{ background: 'rgba(14,21,27,0.5)' }} />
          <div className="dg-card relative w-[380px] max-w-full p-7">
            <div className="dg-label">注册 · 本地提交</div>
            <h3 className="dg-h3 mt-2">字段校验已通过</h3>
            <p className="dg-small mt-3">
              注册接口未接入（未实现 · 501）：本次提交不会写入后端，也不会创建账号。3 秒后前往个人中心。
            </p>
            <div className="mt-5 border-t pt-3" style={{ borderColor: 'var(--dg-line)' }}>
              <p className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>→ /user-center · 3 秒</p>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
};

export default RegisterPage;
