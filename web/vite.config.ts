import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// 同源托管：网关 :8080 出 dist 并代理 /v1；构建期 VITE_API_BASE_URL=same-origin。
export default defineConfig({
  plugins: [react()],
  server: {
    allowedHosts: true,
    hmr: { path: '/ws' },
    // 同源开发/真实联调：页面走相对 /v1，由 dev server 转发到网关。
    proxy: { '/v1': { target: 'http://127.0.0.1:8080', changeOrigin: true } },
  },
  build: {
    target: 'es2022',
    // 预算见 scripts/check_bundle_budget.mjs（W0 基线，W4 起强制）。
    chunkSizeWarningLimit: 900,
  },
});