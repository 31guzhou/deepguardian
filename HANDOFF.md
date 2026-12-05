# DeepGuardian — 交接（前端架构 v2 改造后）

> 更新：2026-12-05 13:40（Asia/Shanghai）。代码状态：`origin/main = d1da17f`，工作树干净。
> 本轮做的是**架构/质量**（契约、状态、口径、预算、测试），不是视觉改版；视觉基线仍是 2026-11-30 的《鉴真档案》设计系统。

## 1. 一分钟上手

```powershell
cd D:\DG\web
npm ci                     # 锁文件在仓库内，不再依赖外部 app 目录
npm run build              # tsc -b && vite build（dist 已退库，不进 git）
pwsh -File D:\DG\web\scripts\ci_gates.ps1   # 8 步全门禁（含 Playwright）
```

- 前端唯一源：`D:\DG\web`（`package.json` + `package-lock.json` 已入库）。
- 产物：`D:\DG\web\dist`（构建生成、gitignored）；网关 :8080 同源托管。
- 后端/中间件（**2026-12-05 09:30 机器重启后全部停止**）：MySQL 3306 / Redis 6379 / SeaweedFS S3 8333 / 推理 8081 / 网关 8080。启动方式见 `docs/DEPLOY.md §1.1`（Windows 原生二进制）。
- Python 校验统一用 `D:\DG\.venv\Scripts\python.exe`；node 在 `D:\tools\node`（跑 check_docs/构建前把 `D:\tools\node` 加进 PATH）。

## 2. 本轮已完成（全部有门禁验证）

| 提交 | 内容 |
|---|---|
| `19777e0` | W0：仓库内 `package.json`/lock、tsconfig/vite、ESLint 边界（I1）+反模式（I5）、Vitest、体积脚本；dist 退库 |
| `69603b4` | W1：6 份 `contracts/*.schema.json` → 生成 TS/Zod；契约测试；`shared/api/http.ts`（Request-Id/超时/重试/取消） |
| `fc8cc09` | W2：`presentVerdict`、异议状态机、Claim Registry、`ClaimGate` + 16 用例 |
| `c8ae733` | W3：Query Provider、契约化查询、报告页/自由检测页结论单一出口（修 README #18） |
| `e7e53ca` | W4a：17 页路由懒加载；入口 gzip 210→101 KB；预算转 enforce |
| `ce6a3a1` | W3b：`services/api.ts` 600→402 行，HTTP 全收敛到 `shared/api/http`；报告页改 Query |
| `a80586c` | W4b 前置：页面行数门禁（250 行） |
| `18e93c4` | W3c：异议页 Query + 状态机 `allowedActions`，668→160 行 |
| `b46d42a` | W4b 批次 1–3（13 页）；jsdom axe/集成测试；Radix Dialog；CI 等价脚本 |
| `98ca584` | W4b 收尾（17/17 ≤250）；Playwright 5 流 + 4 页 axe；Radix Tabs；`@ts-nocheck` 清零 |
| `d1da17f` | W5：LCP<2s、颜色对比度 serious=0；判词/次级文字 token 校正；组件文档 |

最终数字：入口 **98.6 KB gzip**、chunk ≤60、页面 **17/17 ≤250**、vitest **36**、Playwright **11**、axe **critical 0 / serious 0**、LCP **<2s（实验室）**、契约 no drift、`verify_no_fake` 全 0。

## 3. 现在的架构（实际，不是设计稿）

```text
src/
  app/         providers/QueryProvider（TanStack Query，唯一服务端缓存）
  pages/       17 页，全部 ≤250 行，只做数据+布局+交互组合
  widgets/     页面级展示组件（objection-*/report-*/home/…/free-detect/judicial-detect/…）
  entities/    report/task/objection/provenance/capability/stats
               （types.gen.ts + schema.gen.ts 由契约生成；model.ts 领域规则；queries.ts 查询）
  claims/      registry.ts + ClaimGate.tsx（口径门控）
  shared/      api/http.ts（唯一 HTTP 出口）、lib/format.ts、ui/{field,dialog}.tsx
  contracts/   *.schema.json —— 唯一真源
```

## 4. 还没做 / 已知缺口（按优先级，别当成已完成）

**P0 架构半成品**
1. **ClaimGate 没有接进任何页面**：组件和单测在，但页面文案仍未受门控（报告页只用了 `presentVerdict` 的 caveat；关于/技术/定价页仍有自由表述的“准确率/跨模态”类文案）。
2. **`features/` 能力层未创建**：v2 设计的“用户动作层”缺失，页面仍直接持有请求/上传逻辑；`services/api.ts` 仍是页面事实 DTO（只是 HTTP 实现已收敛）。
3. **多数页面未 Query 化**：只有报告页、异议页用了 Query；用户中心/API 管理/司法/自由检测仍 `useEffect + useState` 自建缓存（新写的展示组件不背这个债，但页面还背）。
4. **后端无 OpenAPI**：`contracts/*.schema.json` 与 fixture 是人工审定，非真实响应导出。

**P1 外部阻塞/未验证**
5. **GitHub Actions 未入库**：OAuth token 缺 `workflow` scope，GitHub 拒绝 `.github/workflows/**`；替代是 `docs/CI.md`（可粘贴 YAML）+ `web/scripts/ci_gates.ps1`（本机 8 步全绿）。**不能宣称 CI 已强制。**
6. **E2E 全是 route stub**：5 条流未对真实网关跑；真实后端联调一次都没做。
7. **INP/CLS 未测**、Web Vitals 未上报；后端 `/v1/client-error` 不存在，`claim_blocked` 无落点。
8. **口径覆盖缺口**：`real-dataset` claim 没有单测；`cross_modal_applied` 依赖 `metrics.cross_modal_applied`，后端未确认该字段（当前恒 false，宁少断言）。

**P2 打磨**
9. token 全量语义化未完成（存量仍有 `#14181d` 等硬编码）；字体/图标未子集化（~1.1 MB）。
10. 视觉回归无像素基线；子代理拆页用“逐字搬运 + 旧构建产物比对”保证等价，未截图。
11. `dist` 退库后，全新 clone 必须先 `npm ci && npm run build` 才能出页面。

## 5. 硬约束（别踩）

- 只改 `web/src`；不要直接改旧 app 工作区（`D:\all\2-DG\app\...` 已不再是构建源）。
- 新页面 >250 行会让 `check:size` 红；先拆 `widgets/`。
- 契约先改 `contracts/*.schema.json` 再 `npm run gen:contracts`；手改 `*.gen.ts` 会被 `verify:contracts` 抓。
- 禁止 `querySelector/innerHTML/dangerouslySetInnerHTML`（ESLint I5）；依赖方向由 `import/no-restricted-paths` 拦。
- 判定色/文案只走 `presentVerdict`；不要新增“真实/正品/已标定”表述。
- Playwright 浏览器：官方 CDN 不通，用
  `PLAYWRIGHT_DOWNLOAD_HOST=https://registry.npmmirror.com/-/binary/playwright` 装（本机已装 chromium 1255）。
- **Windows 上 Vite dev 只绑 `localhost`(::1)，`127.0.0.1` 连不上**；Playwright `baseURL` 必须用 localhost。
- push 需要 `git -c "http.https://github.com/.proxy=" -c "http.https://api.github.com/.proxy=" push origin main`（仓库里配的 17890 代理已停）。
- 不能推 `.github/workflows/**`（token 无 workflow scope）。

## 6. 下一步第一步（建议顺序）

1. 把 `ClaimGate` 接进报告页/技术页/定价页，并给 `real-dataset` 补用例（半天，纯前端）。
2. 建 `features/`：先把“检测上传”“异议提交”“溯源”三类动作从页面搬进去（1–2 天，注意 `check:size`）。
3. 其余页面 Query 化 + 删 `services/api.ts` 的页面 DTO（2–3 天）。
4. 接真实网关跑一次 5 条 E2E，再谈 CI/观测。