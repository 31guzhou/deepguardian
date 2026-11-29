import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Btn } from '../../design/ui';

interface FormData {
  contact: string;
  verificationCode: string;
  newPassword: string;
  confirmPassword: string;
}

interface FormErrors {
  contact: string;
  verificationCode: string;
  newPassword: string;
  confirmPassword: string;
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

const RULES: Array<[string, string]> = [
  ['验证码', '6 位数字，60 秒内可重发'],
  ['新口令', '8–20 位，含字母与数字'],
  ['完成后', '自动返回登录，重新签发会话令牌'],
];

const ForgotPasswordPage: React.FC = () => {
  const navigate = useNavigate();

  // 表单状态
  const [formData, setFormData] = useState<FormData>({
    contact: '',
    verificationCode: '',
    newPassword: '',
    confirmPassword: '',
  });

  const [formErrors, setFormErrors] = useState<FormErrors>({
    contact: '',
    verificationCode: '',
    newPassword: '',
    confirmPassword: '',
  });

  // UI状态
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showSuccessMessage, setShowSuccessMessage] = useState(false);
  const [countdownSeconds, setCountdownSeconds] = useState(0);
  const [isGetCodeDisabled, setIsGetCodeDisabled] = useState(false);

  // Refs
  const countdownTimerRef = useRef<number | null>(null);

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '找回密码 - DeepGuardian';
    return () => {
      document.title = originalTitle;
    };
  }, []);

  // 卸载时清理计时器
  useEffect(() => {
    return () => {
      if (countdownTimerRef.current) {
        clearInterval(countdownTimerRef.current);
      }
    };
  }, []);

  // 校验正则
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  const phoneRegex = /^1[3-9]\d{9}$/;
  const passwordRegex = /^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d@$!%*#?&]{8,20}$/;

  // 校验函数
  const validateContact = (value: string): string => {
    if (!value.trim()) {
      return '请输入邮箱或手机号';
    }
    if (!emailRegex.test(value) && !phoneRegex.test(value)) {
      return '请输入正确的邮箱或手机号格式';
    }
    return '';
  };

  const validateVerificationCode = (value: string): string => {
    if (!value.trim()) {
      return '请输入验证码';
    }
    if (!/^\d{6}$/.test(value)) {
      return '验证码应为6位数字';
    }
    return '';
  };

  const validatePassword = (value: string): string => {
    if (!value) {
      return '请输入新密码';
    }
    if (!passwordRegex.test(value)) {
      return '密码长度应为8-20位，包含字母和数字';
    }
    return '';
  };

  const validateConfirmPassword = (value: string, password: string): string => {
    if (!value) {
      return '请确认新密码';
    }
    if (value !== password) {
      return '两次输入的密码不一致';
    }
    return '';
  };

  // 输入变化
  const handleInputChange = (field: keyof FormData, value: string) => {
    setFormData(prev => ({ ...prev, [field]: value }));

    if (formErrors[field]) {
      setFormErrors(prev => ({ ...prev, [field]: '' }));
    }
  };

  // 失焦校验
  const handleInputBlur = (field: keyof FormData) => {
    let error = '';
    const value = formData[field];

    switch (field) {
      case 'contact':
        error = validateContact(value);
        break;
      case 'verificationCode':
        error = validateVerificationCode(value);
        break;
      case 'newPassword':
        error = validatePassword(value);
        break;
      case 'confirmPassword':
        error = validateConfirmPassword(value, formData.newPassword);
        break;
    }

    setFormErrors(prev => ({ ...prev, [field]: error }));
  };

  // 开始倒计时
  const startCountdown = () => {
    setCountdownSeconds(60);
    setIsGetCodeDisabled(true);

    countdownTimerRef.current = window.setInterval(() => {
      setCountdownSeconds(prev => {
        if (prev <= 1) {
          setIsGetCodeDisabled(false);
          if (countdownTimerRef.current) {
            clearInterval(countdownTimerRef.current);
            countdownTimerRef.current = null;
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
  };

  // 获取验证码（本地倒计时；发码接口未接入）
  const handleGetVerificationCode = () => {
    const contactError = validateContact(formData.contact);

    if (contactError) {
      setFormErrors(prev => ({ ...prev, contact: contactError }));
      return;
    }

    startCountdown();
  };

  // 表单提交（本地流程；重置接口未接入）
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    const contactError = validateContact(formData.contact);
    const verificationCodeError = validateVerificationCode(formData.verificationCode);
    const newPasswordError = validatePassword(formData.newPassword);
    const confirmPasswordError = validateConfirmPassword(formData.confirmPassword, formData.newPassword);

    const hasError = contactError || verificationCodeError || newPasswordError || confirmPasswordError;

    setFormErrors({
      contact: contactError,
      verificationCode: verificationCodeError,
      newPassword: newPasswordError,
      confirmPassword: confirmPasswordError,
    });

    if (hasError) {
      return;
    }

    setIsSubmitting(true);

    try {
      await new Promise(resolve => setTimeout(resolve, 2000));

      setShowSuccessMessage(true);

      setTimeout(() => {
        navigate('/login');
      }, 3000);
    } catch (error) {
      console.error('重置密码失败:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  // 回车跳转下一个字段
  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>, nextFieldId?: string) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (nextFieldId) {
        const nextElement = document.getElementById(nextFieldId);
        if (nextElement) {
          nextElement.focus();
        }
      } else {
        const submitButton = document.getElementById('submit-btn');
        if (submitButton) {
          submitButton.focus();
        }
      }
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

            <h1 className="dg-h2 mt-12 max-w-[420px]">换一把钥匙，记录还在</h1>
            <p className="dg-body mt-5 max-w-[400px]">
              用注册邮箱或手机号接收验证码，重置口令后回到登录；账号下的检测记录、报告与哈希不随口令变动。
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
            本地化部署 · 材料不出域 · 阈值未完成生产标定
          </p>
        </section>

        {/* 右：380px 表单卡 */}
        <section className="flex flex-col justify-center py-12 lg:py-16 lg:pl-16">
          <div className="w-full max-w-[380px]">
            <div className="dg-card p-7">
              <div className="dg-label">找回密码 · RESET</div>
              <h2 className="dg-h3 mt-2">重置口令</h2>
              <p className="dg-small mt-1.5">验证码与重置接口未接入（未实现 · 501），本页只做本地校验。</p>

              <form onSubmit={handleSubmit} className="mt-5">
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
                    onChange={(e) => handleInputChange('contact', e.target.value)}
                    onBlur={() => handleInputBlur('contact')}
                    onKeyDown={(e) => handleKeyDown(e, 'verification-code')}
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
                      onChange={(e) => handleInputChange('verificationCode', e.target.value)}
                      onBlur={() => handleInputBlur('verificationCode')}
                      onKeyDown={(e) => handleKeyDown(e, 'new-password')}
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
                      onClick={handleGetVerificationCode}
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
                      onChange={(e) => handleInputChange('newPassword', e.target.value)}
                      onBlur={() => handleInputBlur('newPassword')}
                      onKeyDown={(e) => handleKeyDown(e, 'confirm-password')}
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
                      onClick={() => setShowNewPassword(!showNewPassword)}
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
                      onChange={(e) => handleInputChange('confirmPassword', e.target.value)}
                      onBlur={() => handleInputBlur('confirmPassword')}
                      onKeyDown={(e) => handleKeyDown(e)}
                      className={FIELD + ' pr-14'}
                      style={fieldStyle(Boolean(formErrors.confirmPassword))}
                      placeholder="再次输入新口令"
                      autoComplete="new-password"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirmPassword(!showConfirmPassword)}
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
      </div>
    </div>
  );
};

export default ForgotPasswordPage;
