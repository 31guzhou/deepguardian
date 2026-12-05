import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { QueryProvider } from './app/providers/QueryProvider';
import { initVitals } from './shared/lib/vitals';
import './index.css';

initVitals();

// 全局兜底只在 DEV 打日志：生产排障走 error boundary + request_id（后端 client-error 未实现）。
window.addEventListener('error', (event) => {
  if (!import.meta.env.DEV) return;
  console.error('[global error]', event.message, event.filename, event.error);
});

window.addEventListener('unhandledrejection', (event) => {
  if (!import.meta.env.DEV) return;
  console.error('[unhandledrejection]', event.reason);
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryProvider>
      <App />
    </QueryProvider>
  </StrictMode>,
);