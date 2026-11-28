

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';
import { login, setToken, ApiError } from '../../services/api';

interface LoginFormData {
  username: string;
  password: string;
  rememberMe: boolean;
}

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
    rememberMe: false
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
            rememberMe: true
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
    } else {
      return { valid: false, message: '请输入有效的用户名、邮箱或手机号' };
    }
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
      [field]: value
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
      if (!validation.valid) {
        setUsernameError(validation.message || '');
      } else {
        setUsernameError('');
      }
    } else if (field === 'password') {
      const validation = validatePassword(formData.password);
      if (!validation.valid) {
        setPasswordError(validation.message || '');
      } else {
        setPasswordError('');
      }
    }
  };

  // 切换密码显示
  const togglePasswordVisibility = () => {
    setIsPasswordVisible(!isPasswordVisible);
  };

  // 处理表单提交：真实调用 POST /v1/auth/login，token 存 sessionStorage
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    // 清除之前的消息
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

      showLoginMessage('登录成功，正在跳转...', true);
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
          showLoginMessage(`登录失败：${error.message}（${error.code}）`, false);
        }
      } else {
        showLoginMessage('登录失败：网络错误，请确认 VITE_API_BASE_URL 与网关状态', false);
      }
    } finally {
      setIsLoading(false);
    }
  };

  // 处理第三方登录
  const handleSocialLogin = (platform: string) => {
    console.log(`${platform}登录功能需要第三方SDK支持`);
    showLoginMessage(`${platform}登录功能开发中...`);
  };

  // 处理键盘事件
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSubmit(e as any);
    }
  };

  return (
    <div className={styles.pageWrapper}>
      {/* 登录容器 */}
      <div className="w-full max-w-md animate-fade-in">
        {/* Logo和标题区域 */}
        <div className="text-center mb-8 animate-slide-up">
          <div className="flex items-center justify-center space-x-3 mb-4">
            <div className="w-12 h-12 bg-gradient-to-br from-primary to-secondary rounded-xl flex items-center justify-center">
              <i className="fas fa-shield-alt text-white text-xl"></i>
            </div>
            <span className="text-2xl font-bold text-text-primary">DeepGuardian</span>
          </div>
          <h1 className="text-2xl font-bold text-text-primary mb-2">欢迎登录</h1>
          <p className="text-text-secondary">智能媒体真伪检测平台</p>
        </div>

        {/* 登录表单 */}
        <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.slideUpDelay1}`}>
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* 用户名/邮箱/手机号输入框 */}
            <div className="space-y-2">
              <label htmlFor="username" className="block text-sm font-medium text-text-primary">
                用户名/邮箱/手机号
              </label>
              <div className="relative">
                <input 
                  type="text" 
                  id="username" 
                  name="username" 
                  value={formData.username}
                  onChange={(e) => handleInputChange('username', e.target.value)}
                  onBlur={() => handleInputBlur('username')}
                  onKeyDown={handleKeyDown}
                  className={`w-full px-4 py-3 border border-border-light rounded-xl ${styles.formInputFocus} transition-all`}
                  placeholder="请输入用户名、邮箱或手机号"
                  required
                />
                <div className="absolute right-3 top-1/2 transform -translate-y-1/2 text-text-secondary">
                  <i className="fas fa-user"></i>
                </div>
              </div>
              {usernameError && (
                <div className={styles.errorMessage}>{usernameError}</div>
              )}
            </div>

            {/* 密码输入框 */}
            <div className="space-y-2">
              <label htmlFor="password" className="block text-sm font-medium text-text-primary">
                密码
              </label>
              <div className="relative">
                <input 
                  type={isPasswordVisible ? 'text' : 'password'}
                  id="password" 
                  name="password" 
                  value={formData.password}
                  onChange={(e) => handleInputChange('password', e.target.value)}
                  onBlur={() => handleInputBlur('password')}
                  onKeyDown={handleKeyDown}
                  className={`w-full px-4 py-3 pr-12 border border-border-light rounded-xl ${styles.formInputFocus} transition-all`}
                  placeholder="请输入密码"
                  required
                />
                <button 
                  type="button" 
                  onClick={togglePasswordVisibility}
                  className="absolute right-3 top-1/2 transform -translate-y-1/2 text-text-secondary hover:text-primary transition-colors"
                >
                  <i className={`fas ${isPasswordVisible ? 'fa-eye-slash' : 'fa-eye'}`}></i>
                </button>
              </div>
              {passwordError && (
                <div className={styles.errorMessage}>{passwordError}</div>
              )}
            </div>

            {/* 记住密码和忘记密码 */}
            <div className="flex items-center justify-between">
              <label className="flex items-center space-x-2 cursor-pointer">
                <input 
                  type="checkbox" 
                  checked={formData.rememberMe}
                  onChange={(e) => handleInputChange('rememberMe', e.target.checked)}
                  className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                />
                <span className="text-sm text-text-secondary">记住密码</span>
              </label>
              <Link to="/forgot-password" className={`text-sm text-primary ${styles.linkHover}`}>
                忘记密码？
              </Link>
            </div>

            {/* 登录按钮 */}
            <button 
              type="submit" 
              disabled={isLoading}
              className={`w-full ${styles.btnPrimary} text-white py-3 px-4 rounded-xl font-semibold text-lg shadow-lg`}
            >
              <span>{isLoading ? '登录中...' : '登录'}</span>
              {isLoading && (
                <i className="fas fa-spinner fa-spin ml-2"></i>
              )}
            </button>

            {/* 登录状态提示 */}
            {loginMessage && (
              <div className={`text-center ${isLoginMessageSuccess ? styles.successMessage : styles.errorMessage}`}>
                {loginMessage}
              </div>
            )}
          </form>

          {/* 注册链接 */}
          <div className="mt-6 text-center">
            <p className="text-text-secondary">
              还没有账号？
              <Link to="/register" className={`text-primary font-medium ${styles.linkHover}`}>
                立即注册
              </Link>
            </p>
          </div>

          {/* 第三方登录 */}
          <div className="mt-8">
            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-border-light"></div>
              </div>
              <div className="relative flex justify-center text-sm">
                <span className="px-4 bg-white text-text-secondary">或使用以下方式登录</span>
              </div>
            </div>
            <div className="mt-6 flex justify-center space-x-4">
              <button 
                onClick={() => handleSocialLogin('微信')}
                className="w-10 h-10 bg-success rounded-lg flex items-center justify-center text-white hover:bg-green-600 transition-colors"
              >
                <i className="fab fa-weixin"></i>
              </button>
              <button 
                onClick={() => handleSocialLogin('QQ')}
                className="w-10 h-10 bg-info rounded-lg flex items-center justify-center text-white hover:bg-blue-600 transition-colors"
              >
                <i className="fab fa-qq"></i>
              </button>
              <button 
                onClick={() => handleSocialLogin('微博')}
                className="w-10 h-10 bg-danger rounded-lg flex items-center justify-center text-white hover:bg-red-600 transition-colors"
              >
                <i className="fab fa-weibo"></i>
              </button>
            </div>
          </div>
        </div>

        {/* 页脚 */}
        <div className={`text-center mt-8 ${styles.slideUpDelay2}`}>
          <p className="text-sm text-text-secondary">
            © 2024 DeepGuardian. 保留所有权利。
          </p>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;

