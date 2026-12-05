import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import ForgotPasswordBrandAside from '../../widgets/forgot-password/BrandAside';
import ForgotPasswordResetForm from '../../widgets/forgot-password/ResetForm';
import type { FormData, FormErrors } from '../../widgets/forgot-password/types';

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
        <ForgotPasswordBrandAside />
        <ForgotPasswordResetForm
          formData={formData}
          formErrors={formErrors}
          showNewPassword={showNewPassword}
          showConfirmPassword={showConfirmPassword}
          isSubmitting={isSubmitting}
          showSuccessMessage={showSuccessMessage}
          countdownSeconds={countdownSeconds}
          isGetCodeDisabled={isGetCodeDisabled}
          onInputChange={handleInputChange}
          onInputBlur={handleInputBlur}
          onKeyDown={handleKeyDown}
          onGetVerificationCode={handleGetVerificationCode}
          onSubmit={handleSubmit}
          onToggleNewPassword={() => setShowNewPassword(!showNewPassword)}
          onToggleConfirmPassword={() => setShowConfirmPassword(!showConfirmPassword)}
        />
      </div>
    </div>
  );
};

export default ForgotPasswordPage;