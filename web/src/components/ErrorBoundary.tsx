// src/components/ErrorBoundary.tsx
// I6：错误可恢复——兜底 UI 必须给出"重试/回列表"两条路，不能白屏返回 children。

import { Component, type ErrorInfo, type ReactNode } from 'react';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = { hasError: false, error: null };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, _errorInfo: ErrorInfo) {
    if (!import.meta.env.DEV) return;
    console.error('[ErrorBoundary]', error.message);
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div role="alert" style={{ maxWidth: 560, margin: '80px auto', padding: 24 }}>
          <h1 style={{ fontSize: 20, marginBottom: 8 }}>页面遇到错误</h1>
          <p style={{ color: 'var(--dg-c-6b7280)', marginBottom: 16 }}>
            {this.state.error?.message || '未知错误'}
          </p>
          <button
            type="button"
            onClick={() => this.setState({ hasError: false, error: null })}
            style={{ marginRight: 12, padding: '8px 16px', cursor: 'pointer' }}
          >
            重试
          </button>
          <a href="/home">回首页</a>
        </div>
      );
    }
    return this.props.children;
  }
}