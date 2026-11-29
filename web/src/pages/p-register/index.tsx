

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';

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

const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  
  // 表单数据状态
  const [formData, setFormData] = useState<FormData>({
    username: '',
    contact: '',
    password: '',
    confirmPassword: '',
    captcha: '',
    agreement: false
  });

  // 错误信息状态
  const [formErrors, setFormErrors] = useState<FormErrors>({
    username: '',
    contact: '',
    password: '',
    confirmPassword: '',
    captcha: '',
    agreement: ''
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

  // 显示错误信息
  const showError = (field: keyof FormErrors, message: string) => {
    setFormErrors(prev => ({
      ...prev,
      [field]: message
    }));
  };

  // 隐藏错误信息
  const hideError = (field: keyof FormErrors) => {
    setFormErrors(prev => ({
      ...prev,
      [field]: ''
    }));
  };

  // 输入框变化处理
  const handleInputChange = (field: keyof FormData, value: string | boolean) => {
    setFormData(prev => ({
      ...prev,
      [field]: value
    }));

    // 清除对应字段的错误信息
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

  // 获取验证码
  const handleGetCaptcha = () => {
    const contactError = validateContact(formData.contact);
    if (contactError) {
      showError('contact', contactError);
      return;
    }

    // 模拟发送验证码
    console.log('发送验证码到:', formData.contact);

    // 开始倒计时
    setCaptchaCountdown(60);

    // 模拟验证码发送成功提示
    showError('contact', '');
    setTimeout(() => {
      hideError('contact');
    }, 3000);
  };

  // 表单提交
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    // 验证所有字段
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
        agreement: agreementError
      });
      return;
    }

    // 显示加载状态
    setIsSubmitting(true);

    // 模拟注册请求
    setTimeout(() => {
      console.log('注册数据:', {
        username: formData.username.trim(),
        contact: formData.contact.trim(),
        password: formData.password,
        captcha: formData.captcha.trim()
      });

      // 显示成功模态框
      setShowSuccessModal(true);

      // 3秒后跳转到个人中心
      setTimeout(() => {
        navigate('/user-center');
      }, 3000);

    }, 2000);
  };

  // 协议链接处理
  const handleAgreementLinkClick = (e: React.MouseEvent) => {
    e.preventDefault();
    alert('用户协议和隐私政策页面');
  };

  return (
    <div className={styles.pageWrapper}>
      {/* 注册表单容器 */}
      <div className="w-full max-w-md animate-fade-in">
        {/* Logo区域 */}
        <div className="text-center mb-8">
          <div className="flex items-center justify-center space-x-3 mb-4">
            <div className="w-12 h-12 bg-gradient-to-br from-primary to-secondary rounded-xl flex items-center justify-center">
              <i className="fas fa-shield-alt text-white text-xl"></i>
            </div>
            <span className="text-2xl font-bold text-text-primary">DeepGuardian</span>
          </div>
          <h1 className="text-2xl font-bold text-text-primary mb-2">注册账号</h1>
          <p className="text-text-secondary">加入智能媒体真伪检测平台</p>
        </div>

        {/* 注册表单 */}
        <form onSubmit={handleSubmit} className="bg-white rounded-2xl shadow-card p-8 space-y-6">
          {/* 用户名 */}
          <div className="space-y-2">
            <label htmlFor="username" className="block text-sm font-medium text-text-primary">用户名 *</label>
            <div className="relative">
              <input
                type="text"
                id="username"
                name="username"
                value={formData.username}
                onChange={(e) => handleInputChange('username', e.target.value)}
                onBlur={() => handleInputBlur('username')}
                className={`w-full px-4 py-3 border rounded-xl transition-all ${styles.formInputFocus} ${
                  formErrors.username ? 'border-danger' : 'border-border-light'
                }`}
                placeholder="请输入用户名"
                required
              />
              <i className="fas fa-user absolute right-4 top-1/2 transform -translate-y-1/2 text-text-secondary"></i>
            </div>
            {formErrors.username && (
              <div className={styles.errorMessage}>{formErrors.username}</div>
            )}
          </div>

          {/* 邮箱/手机号 */}
          <div className="space-y-2">
            <label htmlFor="contact" className="block text-sm font-medium text-text-primary">邮箱/手机号 *</label>
            <div className="relative">
              <input
                type="text"
                id="contact"
                name="contact"
                value={formData.contact}
                onChange={(e) => handleInputChange('contact', e.target.value)}
                onBlur={() => handleInputBlur('contact')}
                className={`w-full px-4 py-3 border rounded-xl transition-all ${styles.formInputFocus} ${
                  formErrors.contact ? 'border-danger' : 'border-border-light'
                }`}
                placeholder="请输入邮箱或手机号"
                required
              />
              <i className="fas fa-envelope absolute right-4 top-1/2 transform -translate-y-1/2 text-text-secondary"></i>
            </div>
            {formErrors.contact && (
              <div className={styles.errorMessage}>{formErrors.contact}</div>
            )}
          </div>

          {/* 密码 */}
          <div className="space-y-2">
            <label htmlFor="password" className="block text-sm font-medium text-text-primary">密码 *</label>
            <div className="relative">
              <input
                type={showPassword ? 'text' : 'password'}
                id="password"
                name="password"
                value={formData.password}
                onChange={(e) => handleInputChange('password', e.target.value)}
                onBlur={() => handleInputBlur('password')}
                className={`w-full px-4 py-3 border rounded-xl transition-all pr-12 ${styles.formInputFocus} ${
                  formErrors.password ? 'border-danger' : 'border-border-light'
                }`}
                placeholder="请输入密码（至少8位）"
                required
                minLength={8}
              />
              <button
                type="button"
                onClick={togglePasswordVisibility}
                className="absolute right-4 top-1/2 transform -translate-y-1/2 text-text-secondary hover:text-primary"
              >
                <i className={`fas ${showPassword ? 'fa-eye-slash' : 'fa-eye'}`}></i>
              </button>
            </div>
            {formErrors.password && (
              <div className={styles.errorMessage}>{formErrors.password}</div>
            )}
          </div>

          {/* 确认密码 */}
          <div className="space-y-2">
            <label htmlFor="confirm-password" className="block text-sm font-medium text-text-primary">确认密码 *</label>
            <div className="relative">
              <input
                type={showConfirmPassword ? 'text' : 'password'}
                id="confirm-password"
                name="confirm-password"
                value={formData.confirmPassword}
                onChange={(e) => handleInputChange('confirmPassword', e.target.value)}
                onBlur={() => handleInputBlur('confirmPassword')}
                className={`w-full px-4 py-3 border rounded-xl transition-all pr-12 ${styles.formInputFocus} ${
                  formErrors.confirmPassword ? 'border-danger' : 'border-border-light'
                }`}
                placeholder="请再次输入密码"
                required
              />
              <button
                type="button"
                onClick={toggleConfirmPasswordVisibility}
                className="absolute right-4 top-1/2 transform -translate-y-1/2 text-text-secondary hover:text-primary"
              >
                <i className={`fas ${showConfirmPassword ? 'fa-eye-slash' : 'fa-eye'}`}></i>
              </button>
            </div>
            {formErrors.confirmPassword && (
              <div className={styles.errorMessage}>{formErrors.confirmPassword}</div>
            )}
          </div>

          {/* 验证码 */}
          <div className="space-y-2">
            <label htmlFor="captcha" className="block text-sm font-medium text-text-primary">验证码 *</label>
            <div className="flex space-x-3">
              <input
                type="text"
                id="captcha"
                name="captcha"
                value={formData.captcha}
                onChange={(e) => handleInputChange('captcha', e.target.value)}
                onBlur={() => handleInputBlur('captcha')}
                className={`flex-1 px-4 py-3 border rounded-xl transition-all ${styles.formInputFocus} ${
                  formErrors.captcha ? 'border-danger' : 'border-border-light'
                }`}
                placeholder="请输入验证码"
                required
                maxLength={6}
              />
              <button
                type="button"
                onClick={handleGetCaptcha}
                disabled={captchaCountdown > 0}
                className="px-4 py-3 bg-primary text-white rounded-xl font-medium hover:bg-blue-600 transition-colors whitespace-nowrap disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {captchaCountdown > 0 ? `${captchaCountdown}秒后重发` : '获取验证码'}
              </button>
            </div>
            {formErrors.captcha && (
              <div className={styles.errorMessage}>{formErrors.captcha}</div>
            )}
          </div>

          {/* 用户协议 */}
          <div className="space-y-2">
            <label className="flex items-start space-x-3 cursor-pointer">
              <input
                type="checkbox"
                id="agreement"
                name="agreement"
                checked={formData.agreement}
                onChange={(e) => handleInputChange('agreement', e.target.checked)}
                onBlur={() => handleInputBlur('agreement')}
                className="mt-1 w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                required
              />
              <span className="text-sm text-text-secondary leading-relaxed">
                我已阅读并同意
                <a href="#" onClick={handleAgreementLinkClick} className="text-primary hover:underline">《用户协议》</a>
                和
                <a href="#" onClick={handleAgreementLinkClick} className="text-primary hover:underline">《隐私政策》</a>
              </span>
            </label>
            {formErrors.agreement && (
              <div className={styles.errorMessage}>{formErrors.agreement}</div>
            )}
          </div>

          {/* 注册按钮 */}
          <button
            type="submit"
            disabled={isSubmitting}
            className={`w-full text-white py-3 rounded-xl font-semibold text-lg flex items-center justify-center space-x-2 ${styles.btnPrimary}`}
          >
            <span>{isSubmitting ? '注册中...' : '注册'}</span>
            {isSubmitting && (
              <div className={styles.loadingSpinner}></div>
            )}
          </button>

          {/* 登录链接 */}
          <div className="text-center">
            <span className="text-text-secondary">已有账号？</span>
            <Link to="/login" className="text-primary hover:underline font-medium ml-1">立即登录</Link>
          </div>
        </form>

        {/* 成功提示 */}
        {showSuccessModal && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
            <div className="bg-white rounded-2xl p-8 max-w-sm w-full mx-4 text-center">
              <div className="w-16 h-16 bg-success/10 rounded-full flex items-center justify-center mx-auto mb-4">
                <i className="fas fa-check text-success text-2xl"></i>
              </div>
              <h3 className="text-xl font-bold text-text-primary mb-2">注册成功！</h3>
              <p className="text-text-secondary mb-6">您的账号已成功注册，正在为您跳转...</p>
              <div className={`${styles.loadingSpinner} mx-auto`}></div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default RegisterPage;

