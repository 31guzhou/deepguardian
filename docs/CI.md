name: web

on:
  push:
    paths: ['web/**', '.github/workflows/web.yml']
  pull_request:
    paths: ['web/**', '.github/workflows/web.yml']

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
      - name: Install
        run: npm ci --no-audit --no-fund
      - name: Typecheck
        run: npm run typecheck
      - name: Lint (I1 boundaries + I5 anti-patterns)
        run: npm run lint
      - name: Contracts no drift (I3)
        run: npm run verify:contracts
      - name: Unit tests
        run: npm test
      - name: Page size gate (W4b)
        run: npm run check:size
      - name: Build
        run: npm run build
      - name: Bundle budget (I8, enforce)
        run: npm run budget
      - name: No fake data
        run: node scripts/verify_no_fake.mjs

> 说明：GitHub 推送因 OAuth token 缺 workflow scope 拒绝 .github/workflows/**，本文件是可复制到 GitHub UI 的等价配置。本地用 web/scripts/ci_gates.ps1 跑同一组门禁。
