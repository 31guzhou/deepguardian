# DG 前端 CI（等价方案）

> 状态：**未接入 GitHub Actions**。原因：本机 git 推送使用的 OAuth token 缺 `workflow` scope，GitHub 拒绝 `.github/workflows/**`（错误原文：refusing to allow an OAuth App to create or update workflow ... without `workflow` scope）。因此 workflow YAML 未入库，改由本文档 + 本地脚本承载同一组门禁。

## 1. 门禁清单（本地已验证）

```powershell
pwsh -File D:\DG\web\scripts\ci_gates.ps1
```

顺序：`tsc -b → eslint src --max-warnings 0 → gen_contracts --check → vitest → check_page_size → vite build → budget --enforce + verify_no_fake → Playwright E2E + axe + perf`。
本机结果：全绿（vitest 36；Playwright 11 tests＝5 流 + 4 页 axe + LCP/对比度；对比度 serious=0；entry 98.6 KB gzip；17/17 页 ≤250）。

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
```

说明：CI 上 Playwright 从官方 CDN 安装；本机因 `cdn.playwright.dev` 被阻断，改用 `PLAYWRIGHT_DOWNLOAD_HOST=https://registry.npmmirror.com/-/binary/playwright` 安装 chromium 1255（已装，E2E 实跑通过）。

## 3. 未验证

- GitHub Actions 的真实运行未观察过（本机无 runner、workflow 未入库）。
- Linux runner 上的 E2E 字体/截图差异未测；用例只断言文本、角色与 a11y，不依赖像素。