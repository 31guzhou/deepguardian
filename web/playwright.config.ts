import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  fullyParallel: false,
  reporter: [['list']],
  // 多 project 后默认模板会插入 -chromium/...，钉回旧模板让 8 张 *-win32.png 基线继续命中。
  snapshotPathTemplate: '{snapshotDir}/{testFileDir}/{testFileName}-snapshots/{arg}{-snapshotSuffix}{ext}',
  use: {
    baseURL: 'http://localhost:4173',
    headless: true,
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'chromium' },
    // 视觉基线只有 chromium/win32：另两个浏览器不跑像素快照。
    { name: 'firefox', testIgnore: /visual\.spec\.ts/, use: { browserName: 'firefox' } },
    { name: 'webkit', testIgnore: /visual\.spec\.ts/, use: { browserName: 'webkit' } },
  ],
  webServer: {
    command: 'node node_modules/vite/bin/vite.js --port 4173 --strictPort',
    url: 'http://localhost:4173',
    reuseExistingServer: true,
    timeout: 120_000,
    env: { VITE_API_BASE_URL: 'same-origin' },
  },
});