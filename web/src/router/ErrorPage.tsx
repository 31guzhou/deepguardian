// src/pages/ErrorPage.tsx
import { useRouteError, useNavigate } from 'react-router-dom';
import { useEffect, type CSSProperties } from 'react';

interface RouteError {
  statusText?: string;
  message?: string;
  stack?: string;
}

export default function ErrorPage() {
  const error = useRouteError() as RouteError;
  const navigate = useNavigate();
  console.error(error);

  useEffect(() => {
    if (!import.meta.env.DEV) return;
    // 只打日志，不向第三方窗口发送错误内容（旧实现向外部域 postMessage，已移除）。
    console.error('[route error]', error.message || error.statusText);
  }, [error]);

  const goBack = () => {
    navigate(-1);
  };

  const containerStyle: CSSProperties = {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    height: '100vh',
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, 'Noto Sans', sans-serif",
    background: 'linear-gradient(180deg, var(--dg-c-f3f5ff) 0%, var(--dg-c-ffffff) 100%)',
    color: 'var(--dg-c-2d3748)',
    textAlign: 'center',
    padding: '1rem',
  };

  const headingStyle: CSSProperties = {
    fontSize: '8rem',
    fontWeight: '900',
    margin: '0',
    color: 'var(--dg-c-4a5568)',
    textShadow: '0 4px 8px rgba(0,0,0,0.05)',
  };

  const textStyle: CSSProperties = {
    fontSize: '1.5rem',
    fontWeight: '500',
    marginTop: '-1rem',
    marginBottom: '1rem',
    color: 'var(--dg-c-4a5568)',
  };

  const subTextStyle: CSSProperties = {
    fontSize: '1rem',
    color: 'var(--dg-c-718096)',
    marginBottom: '2rem',
    maxWidth: '400px',
  };

  const buttonStyle: CSSProperties = {
    padding: '12px 24px',
    fontSize: '1rem',
    fontWeight: '600',
    color: 'var(--dg-c-ffffff)',
    backgroundColor: 'var(--dg-c-6366f1)',
    border: 'none',
    borderRadius: '9999px',
    cursor: 'pointer',
    textDecoration: 'none',
    boxShadow: '0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05)',
  };

  return (
    <div style={containerStyle}>
      <h1 style={headingStyle}>出错了!</h1>
      <p style={textStyle}>抱歉，发生了错误，页面无法显示。</p>
      <p style={subTextStyle}>{error.statusText || error.message}</p>
      <button onClick={goBack} style={buttonStyle}>返回上一页</button>
    </div>
  );
}