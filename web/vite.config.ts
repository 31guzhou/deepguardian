import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// 同源托管：网关 :8080 出 dist 并代理 /v1；构建期 VITE_API_BASE_URL=same-origin。
export default defineConfig({
  plugins: [react()],
  server: {
    allowedHosts: true,
    hmr: { path: '/ws' },
  },
  build: {
    target: 'es2022',
    // 预算见 scripts/check_bundle_budget.mjs（W0 基线，W4 起强制）。
    chunkSizeWarningLimit: 900,
  },
});