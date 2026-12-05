# 工作日志 —— 前端架构 v2（2026-12-05）

> 记录本次会话做了什么、为什么、踩了什么坑、怎么验证。实现细节进 [FRONTEND_BUILD.md](FRONTEND_BUILD.md)，一页摘要进 [FRONTEND_SUMMARY.md](FRONTEND_SUMMARY.md)。

## 1. 时间线

| 时间（+08:00） | 动作 | 提交 |
|---|---|---|
| 02:50 前 | 写 v2 重构方案（四界一横/8 不变量/六波迁移） | `331f55a` |
| 02:56–03:03 | W0 基线：仓库内 package/lock、tsconfig/vite、ESLint 边界+反模式、Vitest、预算脚本、dist 退库、构建脚本改造 | `19777e0` |
| 03:03–03:06 | W1 契约：6 份 schema、生成器、契约 fixture/测试、`shared/api/http` | `69603b4` |
| 03:06–03:08 | W2 领域：`presentVerdict`、异议状态机、Claim Registry/ClaimGate + 16 用例 | `fc8cc09` |
| 03:08–03:11 | W3：Query Provider、report/capability 查询、报告页与自由检测页接 `presentVerdict`（修 #18） | `c8ae733` |
| 03:11–03:13 | W4a：17 页 `React.lazy`；入口 210→101 KB；预算 enforce | `e7e53ca` |
| 03:17–03:19 | W3b：api.ts 600→402（HTTP 收敛）、报告页改 Query | `ce6a3a1` |
| 03:19–03:21 | W4b 前置：页面行数门禁（250 行 + 17 页冻结） | `a80586c` |
| 03:23–03:26 | W3c：异议页 Query+状态机，拆三 widget（668→160） | `18e93c4` |
| 03:27–03:45 | W4b 批次 1–3：4+4+4 页并行子代理拆分；jsdom axe/集成测试；Radix Dialog；CI 脚本 | `b46d42a` |
| 03:44–04:00 | W4b 批次 4（free/judicial/api_manage/api_doc）→ 17/17 ≤250；Playwright 5 流 + 4 页 axe；Tabs；`@ts-nocheck` 清零 | `98ca584` |
| 04:00–04:04 | W5 收尾：LCP、对比度 serious 31/6/17→0；token 校正；组件文档 | `d1da17f` |
| 09:30 | 机器重启（所有本地服务停止） | — |
| 13:35– | 交接/日志/摘要文档（本次） | 待提交 |

## 2. 关键决策

1. **dist 退库**：日常 PR 不再带产物，构建/发布产出；代价是全新 clone 必须先 build（已写进 HANDOFF/README）。
2. **契约先手写 schema**：后端无 OpenAPI，用 6 份人工审定 schema 生成 TS/Zod，CI 只保证“schema 与生成物一致”，无法保证与后端一致——已知缺口。
3. **判定单一出口**：`presentVerdict` 吃掉 verdict/calibrated/cross-modal，页面不再自选颜色文案；修掉 README #18。
4. **口径门控做成组件 + 纯函数**：`claimVisibility(claim, ctx, dev)` 可测三态（可见/隐藏/抛错），但**没接页面**（见缺口）。
5. **拆页用并行子代理**：16 个页面分 4 批、每批 4 个，文件互不重叠；我做最终门禁与提交。
6. **E2E 用 `page.route` stub 后端**：先验证前端行为与 a11y，真实网关联调留作下一步。
7. **对比度问题用 token 修**：`--dg-ink-3 #6d757e→#5f6670`、`--dg-forged #ad3529→#a02f24`、`--dg-suspect #9a6a16→#8a5d10`，深底占位文案改 `--dg-desk-text-2`。

## 3. 踩坑与规避（重要，别人会再踩）

| 坑 | 表现 | 规避 |
|---|---|---|
| npm 装 esbuild | postinstall 找不到 `node`，install 退出 1 | 先把 `D:\tools\node` 加到 PATH 再 `npm install/ci` |
| Vitest 无 globals | Testing Library 不自动 cleanup，DOM 跨用例叠加 | `src/test/setup.ts` 里手动 `afterEach(cleanup)` |
| Vitest 下 `import.meta.url` | 不是 `file:` URL，`fileURLToPath` 抛错 | 测试里用 `process.cwd()` 拼 fixture 路径 |
| 并发子代理 + Vite dev | 原子写产生 `*.tmpdir/*.tmp`，Vite watcher 报 EBUSY | 不要在子代理写文件时跑 dev server/E2E |
| Windows Vite 绑定 | 只监听 `localhost`(::1)，`127.0.0.1:4173` 连不上 | Playwright `baseURL`/`webServer.url` 用 `http://localhost:4173` |
| Playwright 浏览器下载 | `cdn.playwright.dev` 0% 卡死 | `PLAYWRIGHT_DOWNLOAD_HOST=https://registry.npmmirror.com/-/binary/playwright` |
| GitHub 推送 | 仓库配的 `127.0.0.1:17890` 代理已停；DNS 返回的 IP 偶发 TLS 重置 | `git -c "http.https://github.com/.proxy=" ... push`，失败重试 |
| GitHub workflow 文件 | 推送被拒：OAuth token 缺 `workflow` scope | workflow 不入库，改 `docs/CI.md` + 本地脚本 |
| axe 在 jsdom | color-contrast 无法计算 | jsdom 里关闭该规则；真实 Chromium 里开启后再修 token |
| PowerShell 5.1 读新文件 | UTF-8 无 BOM 的中文显示乱码，但文件本身正确 | 用 node 读取核对；不要据此判断编码损坏 |
| ESLint `--fix` | 一次格式化改了 ~295 处，提交含噪声 | W0 之后不再混格式改动 |

## 4. 最终验证（一次全量，本机）

```
pwsh -File D:\DG\web\scripts\ci_gates.ps1
[1/8] typecheck          0 error
[2/8] lint               0 error / 0 warning
[3/8] contracts          no drift
[4/8] vitest             36 passed
[5/8] page size          17/17 ≤250（0 超限）
[6/8] build              PASS
[7/8] budget enforce     entry 98.6 KB / chunk ≤60 / css ≤40；verify_no_fake 全 0
[8/8] Playwright         11 passed（5 流 + 4 页 axe + LCP/对比度）
CI gates: PASS
```

补充：`npm ci` 在干净 node_modules 上实测通过（610 packages）；`check_docs.py`（`.venv` python + node PATH）PASS；`git status` 干净。

## 5. 未完成（不重复包装，按 HANDOFF §4）

- ClaimGate 未接页面；`real-dataset` claim 无用例；`claim_blocked` 无上报落点。
- `features/` 未建；15 页未 Query 化；`services/api.ts` DTO 未退役。
- GitHub Actions 未入库；E2E 未对真实网关跑；INP/CLS 未测。
- token 未全量语义化；字体未子集化；无像素级视觉回归。
- 后端无 OpenAPI；6 份 schema 与 fixture 均为人工审定。

## 6. 风险清单

1. **拆页等价性**：并行子代理按“逐字搬运 + 旧构建产物字面量/元素树比对”验证，非浏览器截图；建议人工过一遍全站（尤其 free-detect 结果卡、judicial 上传/轮询、api-manage 图表）。
2. **对比度 token 调整改变了全站灰字深度**（更实），判词琥珀更深；如果设计方不接受，回滚点集中在 `tokens.css` 三行。
3. **E2E 只在 stub 下绿**：真实后端字段/时序（轮询、报告生成）未验证，接真后端时可能暴露契约不符。
4. **口径层只完成一半**：最容易出事的“文案夸大”目前仍靠人；ClaimGate 不接线，这个风险仍在。
5. **单机验证**：所有数字来自本机 Windows，Linux CI/低端机未测。