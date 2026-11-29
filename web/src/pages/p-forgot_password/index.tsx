

import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';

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

const ForgotPasswordPage: React.FC = () => {
  const navigate = useNavigate();
  
  // Form data state
  const [formData, setFormData] = useState<FormData>({
    contact: '',
    verificationCode: '',
    newPassword: '',
    confirmPassword: ''
  });

  // Form errors state
  const [formErrors, setFormErrors] = useState<FormErrors>({
    contact: '',
    verificationCode: '',
    newPassword: '',
    confirmPassword: ''
  });

  // UI state
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showSuccessMessage, setShowSuccessMessage] = useState(false);
  const [countdownSeconds, setCountdownSeconds] = useState(0);
  const [isGetCodeDisabled, setIsGetCodeDisabled] = useState(false);

  // Refs
  const countdownTimerRef = useRef<number | null>(null);

  // Set page title
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '找回密码 - DeepGuardian';
    return () => { 
      document.title = originalTitle; 
    };
  }, []);

  // Cleanup timer on unmount
  useEffect(() => {
    return () => {
      if (countdownTimerRef.current) {
        clearInterval(countdownTimerRef.current);
      }
    };
  }, []);

  // Validation regex
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  const phoneRegex = /^1[3-9]\d{9}$/;
  const passwordRegex = /^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d@$!%*#?&]{8,20}$/;

  // Validation functions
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

  // Handle input change
  const handleInputChange = (field: keyof FormData, value: string) => {
    setFormData(prev => ({ ...prev, [field]: value }));
    
    // Clear error when user starts typing
    if (formErrors[field]) {
      setFormErrors(prev => ({ ...prev, [field]: '' }));
    }
  };

  // Handle input blur (validation)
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

  // Start countdown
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

  // Handle get verification code
  const handleGetVerificationCode = () => {
    const contactError = validateContact(formData.contact);
    
    if (contactError) {
      setFormErrors(prev => ({ ...prev, contact: contactError }));
      return;
    }

    // Simulate sending verification code
    console.log('发送验证码到:', formData.contact);
    startCountdown();
  };

  // Handle form submit
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    // Validate all fields
    const contactError = validateContact(formData.contact);
    const verificationCodeError = validateVerificationCode(formData.verificationCode);
    const newPasswordError = validatePassword(formData.newPassword);
    const confirmPasswordError = validateConfirmPassword(formData.confirmPassword, formData.newPassword);

    const hasError = contactError || verificationCodeError || newPasswordError || confirmPasswordError;

    setFormErrors({
      contact: contactError,
      verificationCode: verificationCodeError,
      newPassword: newPasswordError,
      confirmPassword: confirmPasswordError
    });

    if (hasError) {
      return;
    }

    // Submit form
    setIsSubmitting(true);

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 2000));
      console.log('重置密码成功');

      // Show success message
      setShowSuccessMessage(true);

      // Redirect to login after 3 seconds
      setTimeout(() => {
        navigate('/login');
      }, 3000);
    } catch (error) {
      console.error('重置密码失败:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  // Handle keyboard navigation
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
    <div className={styles.pageWrapper}>
      <main className="min-h-screen flex items-center justify-center p-4">
        <div className="w-full max-w-md animate-fade-in">
          {/* Logo区域 */}
          <div className="text-center mb-8">
            <div className="flex items-center justify-center space-x-3 mb-4">
              <div className="w-12 h-12 bg-gradient-to-br from-primary to-secondary rounded-lg flex items-center justify-center">
                <i className="fas fa-shield-alt text-white text-xl"></i>
              </div>
              <span className="text-2xl font-bold text-text-primary">DeepGuardian</span>
            </div>
            <h1 className="text-2xl font-bold text-text-primary mb-2">找回密码</h1>
            <p className="text-text-secondary">请输入您的邮箱或手机号，我们将发送验证码帮助您重置密码</p>
          </div>
          
          {/* 找回密码表单 */}
          <div className="bg-white rounded-2xl shadow-card p-8 animate-slide-up">
            <form onSubmit={handleSubmit} className="space-y-6">
              {/* 邮箱/手机号输入 */}
              <div className="space-y-2">
                <label htmlFor="contact" className="block text-sm font-medium text-text-primary">
                  邮箱或手机号 *
                </label>
                <input 
                  type="text" 
                  id="contact" 
                  name="contact" 
                  value={formData.contact}
                  onChange={(e) => handleInputChange('contact', e.target.value)}
                  onBlur={() => handleInputBlur('contact')}
                  onKeyDown={(e) => handleKeyDown(e, 'verification-code')}
                  className={`w-full px-4 py-3 border rounded-lg transition-all ${styles.formInputFocus} ${
                    formErrors.contact ? 'border-red-500' : 'border-border-light'
                  }`}
                  placeholder="请输入邮箱或手机号"
                  required
                />
                {formErrors.contact && (
                  <div className={styles.errorMessage}>{formErrors.contact}</div>
                )}
              </div>
              
              {/* 验证码输入 */}
              <div className="space-y-2">
                <label htmlFor="verification-code" className="block text-sm font-medium text-text-primary">
                  验证码 *
                </label>
                <div className="flex space-x-3">
                  <input 
                    type="text" 
                    id="verification-code" 
                    name="verification-code" 
                    value={formData.verificationCode}
                    onChange={(e) => handleInputChange('verificationCode', e.target.value)}
                    onBlur={() => handleInputBlur('verificationCode')}
                    onKeyDown={(e) => handleKeyDown(e, 'new-password')}
                    className={`flex-1 px-4 py-3 border rounded-lg transition-all ${styles.formInputFocus} ${
                      formErrors.verificationCode ? 'border-red-500' : 'border-border-light'
                    }`}
                    placeholder="请输入验证码"
                    maxLength={6}
                    required
                  />
                  <button 
                    type="button" 
                    onClick={handleGetVerificationCode}
                    disabled={isGetCodeDisabled}
                    className={`px-6 py-3 rounded-lg font-medium transition-colors whitespace-nowrap ${
                      isGetCodeDisabled 
                        ? styles.countdownBtn 
                        : 'bg-primary text-white hover:bg-blue-600'
                    }`}
                  >
                    {countdownSeconds > 0 ? `${countdownSeconds}秒后重试` : '获取验证码'}
                  </button>
                </div>
                {formErrors.verificationCode && (
                  <div className={styles.errorMessage}>{formErrors.verificationCode}</div>
                )}
              </div>
              
              {/* 新密码输入 */}
              <div className="space-y-2">
                <label htmlFor="new-password" className="block text-sm font-medium text-text-primary">
                  新密码 *
                </label>
                <div className="relative">
                  <input 
                    type={showNewPassword ? 'text' : 'password'}
                    id="new-password" 
                    name="new-password" 
                    value={formData.newPassword}
                    onChange={(e) => handleInputChange('newPassword', e.target.value)}
                    onBlur={() => handleInputBlur('newPassword')}
                    onKeyDown={(e) => handleKeyDown(e, 'confirm-password')}
                    className={`w-full px-4 py-3 pr-12 border rounded-lg transition-all ${styles.formInputFocus} ${
                      formErrors.newPassword ? 'border-red-500' : 'border-border-light'
                    }`}
                    placeholder="请输入新密码（8-20位，包含字母和数字）"
                    minLength={8}
                    maxLength={20}
                    required
                  />
                  <button 
                    type="button" 
                    onClick={() => setShowNewPassword(!showNewPassword)}
                    className="absolute right-3 top-1/2 transform -translate-y-1/2 text-text-secondary hover:text-text-primary transition-colors"
                  >
                    <i className={`fas ${showNewPassword ? 'fa-eye-slash' : 'fa-eye'}`}></i>
                  </button>
                </div>
                {formErrors.newPassword && (
                  <div className={styles.errorMessage}>{formErrors.newPassword}</div>
                )}
              </div>
              
              {/* 确认密码输入 */}
              <div className="space-y-2">
                <label htmlFor="confirm-password" className="block text-sm font-medium text-text-primary">
                  确认新密码 *
                </label>
                <div className="relative">
                  <input 
                    type={showConfirmPassword ? 'text' : 'password'}
                    id="confirm-password" 
                    name="confirm-password" 
                    value={formData.confirmPassword}
                    onChange={(e) => handleInputChange('confirmPassword', e.target.value)}
                    onBlur={() => handleInputBlur('confirmPassword')}
                    onKeyDown={(e) => handleKeyDown(e)}
                    className={`w-full px-4 py-3 pr-12 border rounded-lg transition-all ${styles.formInputFocus} ${
                      formErrors.confirmPassword ? 'border-red-500' : 'border-border-light'
                    }`}
                    placeholder="请再次输入新密码"
                    required
                  />
                  <button 
                    type="button" 
                    onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                    className="absolute right-3 top-1/2 transform -translate-y-1/2 text-text-secondary hover:text-text-primary transition-colors"
                  >
                    <i className={`fas ${showConfirmPassword ? 'fa-eye-slash' : 'fa-eye'}`}></i>
                  </button>
                </div>
                {formErrors.confirmPassword && (
                  <div className={styles.errorMessage}>{formErrors.confirmPassword}</div>
                )}
              </div>
              
              {/* 提交按钮 */}
              <button 
                type="submit" 
                id="submit-btn" 
                disabled={isSubmitting}
                className={`w-full text-white py-3 rounded-lg font-medium text-lg ${styles.btnPrimary}`}
              >
                {isSubmitting ? (
                  <>
                    <i className="fas fa-spinner fa-spin mr-2"></i>
                    重置中...
                  </>
                ) : (
                  <>
                    <i className="fas fa-key mr-2"></i>
                    重置密码
                  </>
                )}
              </button>
              
              {/* 成功提示 */}
              {showSuccessMessage && (
                <div className={`${styles.successMessage} text-center`}>
                  <i className="fas fa-check-circle mr-2"></i>
                  密码重置成功，正在跳转到登录页面...
                </div>
              )}
            </form>
            
            {/* 返回登录链接 */}
            <div className="text-center mt-6">
              <Link 
                to="/login" 
                className="text-primary hover:text-blue-600 font-medium transition-colors inline-flex items-center"
              >
                <i className="fas fa-arrow-left mr-2"></i>
                返回登录
              </Link>
            </div>
          </div>
          
          {/* 帮助信息 */}
          <div className="text-center mt-6">
            <p className="text-text-secondary text-sm">
              遇到问题？请联系客服：
              <a href="mailto:support@deepguardian.com" className="text-primary hover:text-blue-600">
                support@deepguardian.com
              </a>
            </p>
          </div>
        </div>
      </main>
    </div>
  );
};

export default ForgotPasswordPage;

