export interface FormData {
  username: string;
  contact: string;
  password: string;
  confirmPassword: string;
  captcha: string;
  agreement: boolean;
}

export interface FormErrors {
  username: string;
  contact: string;
  password: string;
  confirmPassword: string;
  captcha: string;
  agreement: string;
}

export const validateUsername = (value: string): string => {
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

export const validateContact = (value: string): string => {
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

export const validatePassword = (value: string): string => {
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

export const validateConfirmPassword = (password: string, confirmPassword: string): string => {
  if (!confirmPassword) {
    return '请确认密码';
  }
  if (password !== confirmPassword) {
    return '两次输入的密码不一致';
  }
  return '';
};

export const validateCaptcha = (value: string): string => {
  if (!value.trim()) {
    return '请输入验证码';
  }
  if (value.length !== 6) {
    return '验证码应为6位数字';
  }
  return '';
};

export const validateAgreement = (checked: boolean): string => {
  if (!checked) {
    return '请同意用户协议和隐私政策';
  }
  return '';
};