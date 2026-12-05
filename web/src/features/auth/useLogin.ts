/**
 * 能力层：登录提交（v2 §3 features）。
 * 真实调用 POST /v1/auth/login，token 写 sessionStorage；页面只做表单状态与错误文案。
 */
import { useMutation } from '@tanstack/react-query';
import { login, setToken } from '../../services/api';
import type { LoginResult } from '../../services/api';

export interface LoginInput {
  username: string;
  password: string;
  rememberMe: boolean;
}

export function useLogin() {
  return useMutation({
    mutationFn: async (input: LoginInput): Promise<LoginResult> => {
      const result = await login(input.username, input.password);
      setToken(result.token);
      if (typeof window !== 'undefined') {
        if (input.rememberMe) {
          localStorage.setItem('rememberMe', 'true');
          localStorage.setItem('username', input.username);
        } else {
          localStorage.removeItem('rememberMe');
          localStorage.removeItem('username');
        }
      }
      return result;
    },
  });
}