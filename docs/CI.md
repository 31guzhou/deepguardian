# DG 前端 CI（等价方案）

> 状态：**决定不接入 GitHub Actions**。2026-12-05 16:07 已实际创建 `.github/workflows/web.yml` 并推送，GitHub 拒绝（`refusing to allow an OAuth App to create or update workflow ... without 'workflow' scope`；这是 token scope 限制，与仓库是否私有无关），提交已撤回。结论：本地 `web/scripts/ci_gates.ps1` 覆盖同一组门禁，单人私仓没有 PR review 流程，且远端 Linux 跑不了 win32 视觉基线（`DG_VISUAL=0` 跳过），收益不抵成本，**不接入**。下面 YAML 仅作备查；将来若要接入，用带 `workflow` scope 的 PAT 或 GitHub UI 粘贴即可。

## 1. 门禁清单（本地已验证）

```powershell
pwsh -File D:\DG\web\scripts\ci_gates.ps1
```

顺序：`tsc -b → eslint src --max-warnings 0 → gen_contracts --check → vitest → check_page_size → vite build → budget --enforce + verify_no_fake + verify_dist（含 CSP） → Playwright E2E + axe + perf（chromium；跨浏览器另跑 e2e:cross）`。
本机结果（2026-12-05 17:10）：全绿（vitest **55**；Playwright chromium **36 条＝35 过 1 跳过**：5 流 + **17 页 axe** + LCP/CLS/INP/对比度 + 8 页视觉快照 + 1 条真实网关；`e2e:cross` 79 过 13 跳过 0 失败；entry 98.9 KB gzip；最大 chunk 42.3 KB；17/17 页 ≤250；`verify_dist` 含 CSP 四条断言）。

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