import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { login, setToken, ApiError } from '../../services/api';
import LoginBrandAside from '../../widgets/login/BrandAside';
import LoginForm from '../../widgets/login/LoginForm';
import type { LoginFormData } from '../../widgets/login/types';

interface ValidationResult {
  valid: boolean;
  message?: string;
}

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
  const handleSubmit = async (e: React.SyntheticEvent) => {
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
      handleSubmit(e);
    }
  };

  return (
    <div className="min-h-screen" style={{ background: 'var(--dg-paper)' }}>
      <div className="mx-auto grid min-h-screen w-full max-w-[1180px] px-10 lg:grid-cols-[minmax(0,1fr)_380px]">
        {/* 左：品牌 + 一句话价值 */}
        <LoginBrandAside />

        {/* 右：380px 表单卡 */}
        <LoginForm
          formData={formData}
          usernameError={usernameError}
          passwordError={passwordError}
          isPasswordVisible={isPasswordVisible}
          isLoading={isLoading}
          loginMessage={loginMessage}
          isLoginMessageSuccess={isLoginMessageSuccess}
          onInputChange={handleInputChange}
          onInputBlur={handleInputBlur}
          onKeyDown={handleKeyDown}
          onTogglePasswordVisibility={togglePasswordVisibility}
          onSubmit={handleSubmit}
        />
      </div>
    </div>
  );
};

export default LoginPage;