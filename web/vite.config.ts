import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';

// CSP 只在生产构建注入（dev 的 HMR/inline script 需要 script-src 'unsafe-inline'，不注入即行为不变）。
// - connect-src 默认 'self'；若构建期 VITE_API_BASE_URL 是绝对地址（例如 http://127.0.0.1:8080），
//  追加其 origin，避免"裸 npm run build + 非同源托管"时 API 被 CSP 拦掉。
// - 不含 frame-ancestors：meta 传递时浏览器忽略并打印 error 级控制台消息；该指令应由部署层响应头下发。
function cspContent(): string {
  const base = (process.env.VITE_API_BASE_URL ?? '').trim();
  let connectSrc = "'self'";
  if (/^https?:\/\//i.test(base)) {
    try {
      connectSrc += ' ' + new URL(base).origin;
    } catch {
      /* 非法基址：保持 'self' */
    }
  }
  return `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src ${connectSrc}; media-src 'self' blob:; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'`;
}

function cspPlugin(): Plugin {
  return {
    name: 'dg-csp-meta',
    apply: 'build',
    transformIndexHtml(html) {
      const charset = /<meta charset="[^"]*"\s*\/?>/i;
      if (!charset.test(html)) throw new Error('index.html 缺少 charset meta，无法在其后注入 CSP');
      const meta = `<meta http-equiv="Content-Security-Policy" content="${cspContent()}" />`;
      return html.replace(charset, (tag) => `${tag}\n    ${meta}`);
    },
  };
}

// 同源托管：网关 :8080 出 dist 并代理 /v1；构建期 VITE_API_BASE_URL=same-origin。
export default defineConfig({
  plugins: [react(), cspPlugin()],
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