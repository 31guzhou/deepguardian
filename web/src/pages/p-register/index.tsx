import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import RegisterBrandPanel from '../../widgets/register/brand-panel';
import RegisterForm from '../../widgets/register/register-form';
import RegisterSuccessModal from '../../widgets/register/success-modal';
import {
  type FormData,
  type FormErrors,
  validateUsername,
  validateContact,
  validatePassword,
  validateConfirmPassword,
  validateCaptcha,
  validateAgreement,
} from '../../widgets/register/validation';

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
        <RegisterBrandPanel />

        {/* 右：380px 表单卡 */}
        <section className="flex flex-col justify-center py-10 lg:py-14 lg:pl-16">
          <div className="w-full max-w-[380px]">
            <RegisterForm
              formData={formData}
              formErrors={formErrors}
              showPassword={showPassword}
              showConfirmPassword={showConfirmPassword}
              isSubmitting={isSubmitting}
              captchaCountdown={captchaCountdown}
              onChange={handleInputChange}
              onBlur={handleInputBlur}
              onTogglePassword={togglePasswordVisibility}
              onToggleConfirmPassword={toggleConfirmPasswordVisibility}
              onGetCaptcha={handleGetCaptcha}
              onSubmit={handleSubmit}
              onAgreementLinkClick={handleAgreementLinkClick}
            />

            <p className="dg-num mt-4 text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
              注册接口未接入（未实现 · 501）· 表单校验与提交仅在本地完成
            </p>
          </div>
        </section>
      </div>

      {/* 提交结果 */}
      <RegisterSuccessModal open={showSuccessModal} />
    </div>
  );
};

export default RegisterPage;