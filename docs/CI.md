# DG 前端 CI（等价方案）

> 状态：**未接入 GitHub Actions**。2026-12-05 16:07 已实际创建 `.github/workflows/web.yml` 并推送，GitHub 仍拒绝（refusing to allow an OAuth App to create or update workflow `.github/workflows/web.yml` without `workflow` scope），提交已撤回。workflow YAML 未入库，改由本文档 + 本地脚本承载同一组门禁；接入只需用户用带 `workflow` scope 的 token 推送，或在 GitHub UI 粘贴下面 YAML。

## 1. 门禁清单（本地已验证）

```powershell
pwsh -File D:\DG\web\scripts\ci_gates.ps1
```

顺序：`tsc -b → eslint src --max-warnings 0 → gen_contracts --check → vitest → check_page_size → vite build → budget --enforce + verify_no_fake → Playwright E2E + axe + perf`。
本机结果（2026-12-05 16:05）：全绿（vitest 54；Playwright 23 条＝5 流 + 4 页 axe + LCP/CLS/INP/对比度 + 8 页视觉快照 + 1 条真实网关；无后端时真实用例跳过；entry 98.9 KB gzip；17/17 页 ≤250）。

## 2. 可直接粘贴到 GitHub UI 的 workflow

```yaml
name: web
on:
  push:
    paths: ['web/**']
  pull_request:
    paths: ['web/**']
jobs:
  gates:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: web
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
          cache-dependency-path: web/package-lock.json
      - run: npm ci --no-audit --no-fund
      - run: npm run typecheck
      - run: npm run lint
      - run: npm run verify:contracts
      - run: npm test
      - run: npm run check:size
      - run: npm run build
      - run: npm run budget
      - run: node scripts/verify_no_fake.mjs
      - run: npx playwright install --with-deps chromium
      - run: npm run e2e
        env:
          DG_VISUAL: '0'
```

说明：CI 上 Playwright 从官方 CDN 安装；Linux 无 `win32` 视觉基线，故 E2E 步骤设 `DG_VISUAL=0` 跳过 8 条像素快照；真实网关用例默认也跳过。本机因 `cdn.playwright.dev` 被阻断，改用 `PLAYWRIGHT_DOWNLOAD_HOST=https://registry.npmmirror.com/-/binary/playwright` 安装 chromium 1255。

## 3. 未验证

- GitHub Actions 的真实运行未观察过（本机无 runner、workflow 未入库）。
- Linux runner 上的 E2E 字体/截图差异未测；用例只断言文本、角色与 a11y，不依赖像素。