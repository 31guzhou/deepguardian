# DG 前端架构设计（目标态）

> 状态：**设计稿，未实施**。文中"应/将/建议"均为目标态，不构成已实现声明；实施进度以代码与 README 能力表为准。
> 适用范围：`web/src`（React 18 + Vite，同源托管在网关 :8080）。核对日期：2026-12-05。

## 0. 一句话结论

现状不是"视图层/逻辑层/数据层"的三层架构，而是"页面组件 + 手写 fetch + 页面内业务逻辑"；
也没有任何 `document.querySelector` 注入（全仓 0 处），ESLint 也没接进前端构建。
高端的标志不是堆框架，而是**把边界变成可执行的约束**：类型边界、依赖方向、契约校验、性能预算、测试门禁。
本设计给出可落地、可分阶段验收的目标架构。

## 1. 现状核验（描述 vs 代码）

| 描述 | 实际 | 证据 |
|---|---|---|
| 视图层 React 函数组件 | 成立 | `web/src/pages/*`、`components/*` |
| 标签页切换多模态 | 成立 | `p-free_detect/index.tsx:23,347`（`role="tablist"`，6 个 Tab，含 custom-algorithm） |
| 拖拽上传 | 成立 | 同文件 `handleDrop` 与 `onDragOver/onDrop`（:130,381-383） |
| 逻辑层封装（表单校验/请求/解析） | **部分成立**：HTTP 封装在 `services/api.ts`，但校验与业务流程仍在页面内 | 最大页面 44 KB（`p-free_detect` 44,060 B；`p-report_detail` 40,776 B），单文件 `useState/useEffect` 十余个 |
| 数据层 RESTful JSON | 成立 | `services/api.ts` 手写 fetch/XHR，统一包裹 `{code,message,request_id,data}` |
| 动态区域用 `document.querySelector` 注入 | **不成立**：0 处 | `querySelector/innerHTML/dangerouslySetInnerHTML` 均 0 命中 |
| 核心交互靠 React 状态驱动 | 成立 | 全部 `useState/useEffect`；无状态库 |
| TypeScript 强类型 | **打折**：tsc 可过，但存在 `// @ts-nocheck`；无 strict 门禁清单 | `ErrorBoundary.tsx`、`main.tsx:1,31`（见 README 已知问题 #7） |
| ESLint 自动化规范 | **不成立**：仓库无 eslint 配置；外部 app 目录虽有 eslint 包但未接 web 源 | `web/` 下无 `package.json`、无 `eslint.config.*` |
| 可测试性 | **不成立**：前端 0 测试 | 无 vitest/playwright/MSW 依赖与用例 |
| 性能 | **未治理**：单 chunk 692.6 KB（gzip 205 KB）+ CSS 106 KB（gzip 29.7 KB），无拆包 | `web/dist/assets/index-*.js` |

补充事实：`web/` 没有 `package.json`，构建靠仓库外工作区 `robocopy /MIR` 同步到
`D:\all\2-DG\app\app\app_571097930754` 再 `tsc -b && vite build`（README 已知问题 #27）；
npm registry 当前可达（200），新增依赖可行但必须先把清单落进仓库。

## 2. 参考项目评估

### 2.1 给定链接的核验结果（重要）

| 链接 | 结果 |
|---|---|
| `VANexus/rak-ui` | **404 不存在** |
| `VANexus/rak-auth` | **404 不存在** |
| `VANexus/tact` | **404 不存在** |
| `VANexus/flowmind-ui` | **404 不存在** |
| `VANexus/pack-studio` | **404 不存在** |

`VANexus` 组织确实存在，但实际仓库是：`rak`（Jetson/ROS2 机器人，Python，1★）、
`rak-flowmind`（MCP 技能 SDK，Python，3★）、`rak-runtime`、`rak-control`（微信小程序，TS，0★）等，
**没有 Web 前端架构可供参考**。因此这五个链接不能作为设计依据；下面的参考全部是公开、可核验的项目。

### 2.2 可用的参考项目（star 为 2026-12-05 抓取）

| 项目 | 能借什么 | 不借什么 |
|---|---|---|
| alan2207/bulletproof-react（36.1k★） | 按 feature 分目录、绝对导入、依赖方向规则；最接近"能落地的纪律" | 示例规模偏小 |
| TanStack/query（50.8k★） | 服务端状态：缓存、失效、重试、乐观更新 | 不用它管表单/URL 状态 |
| TanStack/router（15.5k★） | 类型安全路由与 search params | 不换掉现有 React Router 做全站迁移，可选 |
| shadcn-ui/ui（130k★） | 组件"复制进仓库"而非依赖锁死；Radix 底座 | 不整套照搬视觉风格 |
| radix-ui/primitives（19.8k★） | 可访问性（焦点/键盘/ARIA）基座 | — |
| twentyhq/twenty（61.9k★）、makeplane/plane（63.7k★） | 大型产品的前端分层、状态与性能组织（选读） | 不照搬业务抽象 |
| dubinc/dub、calcom/cal.com | 表单/预约类交互与 API 层实践 | 不照搬其 Next.js/SSR 形态 |
| pmndrs/zustand（59.2k★） | 极轻客户端状态（UI 开关/队列） | 不把服务端数据塞进去 |
| colinhacks/zod（44.6k★） | 运行时契约校验 | 不在渲染热路径做重校验 |
| react-hook-form/react-hook-form（44.9k★） | 表单状态与错误 | — |
| mswjs/msw（18.4k★）、vitest-dev/vitest（17.7k★）、microsoft/playwright（101.8k★） | API mock、单测、E2E | — |
| （网站）feature-sliced.design | 分层依赖方向（shared→entities→features→widgets→pages→app） | 不引入其目录生成器等重工具 |

结论：采用 **FSD-lite 目录 + bulletproof-react 的边界纪律 + TanStack Query 的服务端状态 + Radix/shadcn 的 UI 基座**；
不引入微前端、不引入 SSR、不引入 Redux。

## 3. 设计原则（可验证）

1. **服务端状态与客户端状态分离**：接口数据只进 Query 缓存；全局 store 只放 UI 状态。
2. **依赖方向单向**：`shared ← entities ← features ← widgets ← pages ← app`，由 ESLint 边界规则强制，CI 失败。
3. **契约先行**：每个响应有 DTO 类型 + Zod 校验；测试用 fixture 做契约回归，后端字段改动会红。
4. **错误边界化**：路由级 ErrorBoundary + 面板级 Suspense/边界；错误按类型映射为可读文案与下一步动作。
5. **性能预算化**：初始 JS gzip ≤ 220 KB、单路由 chunk gzip ≤ 80 KB、LCP ≤ 2.5 s（本机同源），超预算 CI 失败。
6. **反模式零容忍**：`querySelector` / `innerHTML` / 新增 `any` / `@ts-nocheck` 白名单只减不增。

## 4. 目标目录

```text
web/
  package.json  package-lock.json  tsconfig.json  vite.config.ts  eslint.config.js
  src/
    app/            # providers（QueryClient/Theme/ErrorBoundary）、router、全局样式
    pages/          # 路由级薄壳：布局 + 组合 widget，不放业务算法
    widgets/        # 跨 feature 的界面块：report-viewer、upload-panel、objection-table
    features/       # 用户动作：detect-image / detect-video / detect-audio / detect-text /
                    #   detect-deepfake / submit-objection / handle-objection / trace-content
    entities/       # 领域：report / task / objection / provenance / capability（DTO+zod+mapper+query）
    shared/         # ui/（primitive 封装）、api/（http 客户端）、lib/（格式化/纯函数）、config
```

## 5. 状态分类（先分类型，再选工具）

| 类别 | 例子 | 归属 | 工具 |
|---|---|---|---|
| 服务端状态 | 报告、任务列表、异议、溯源、capabilities、stats | `entities/*/queries.ts` | TanStack Query（`staleTime`：report 30s、tasks/objections 0） |
| 客户端 UI | 当前 Tab、上传队列、弹窗、Toast、筛选草稿 | `features/*/store.ts` | Zustand（按 feature 切 slice） |
| 表单 | 异议提交/处置、登录 | `features/*/form.ts` | React Hook Form + Zod resolver |
| URL 状态 | `report_id`、`tab`、分页、筛选 | 路由 search params | React Router（或 TanStack Router） |
| 派生状态 | 结论色/标签、证据排序、耗时格式化 | `entities/*/model.ts` | 纯函数 + `useMemo`，可单测 |

禁止：把 `report` 对象复制进 Zustand；用 `useEffect` 同步两份状态；在渲染中发请求。

## 6. 数据流（以单图检测为例）

```text
UploadPanel ──(blob)──▶ useDetectImage (mutation)
                          │ XHR: POST /v1/detect/image（进度回调）
                          ▼
                    shared/api/http.ts（超时/Abort/request_id/错误归一）
                          │ 200 {data}
                          ▼
              zod 校验 DTO ──▶ entities/report mapper ──▶ Query 缓存（queryKey: ['report', id]）
                          │
                          ▼
                 navigate(`/report-detail?report_id=…`)
                          ▼
             useReport(id) ──▶ ReportViewer（Suspense 骨架屏）
                          ├─ 证据图（lazy + 404 占位）
                          ├─ 存证链（纯展示）
                          ├─ 溯源块（provider 缺失也渲染"不可用"）
                          └─ 异议入口（提交后 invalidate ['objections']）
```

关键点：页面不直接 `fetch`；mutation 成功后只做 **navigate + invalidate**，不在本地"拼"一份报告。

## 7. API 契约层

- `shared/api/http.ts` 统一：`baseURL = same-origin`；`X-Request-Id`（`crypto.randomUUID`）；`AbortController` 超时 30 s；
  解析统一包裹；非 2xx 抛 `ApiError{code,status,message,details,requestId}`。
- 重试策略：仅 GET 的 502/503/504 重试 ≤2 次（指数退避 + 抖动）；**检测类 POST 不自动重试**（避免重复扣配额/重复任务）。
- 上传：`detect/video|audio|deepfake` 用 XHR（需要 `upload.onprogress`），单图/文本用 fetch。
- 契约测试：`entities/*/__fixtures__/*.json` 来自真实响应（脱敏），Zod `parse` 必须通过；字段新增允许，字段消失必红。
- 后端当前无 OpenAPI：**不伪造**，用 fixture + `docs/API.md` 字段表对齐；后续可补 OpenAPI 生成。

## 8. 错误与降级

| 类型 | 触发 | 表现 | 边界 |
|---|---|---|---|
| 网络/离线 | fetch reject、超时 | 面板内联重试（保留已填表单） | 面板级 |
| 400/422 | 参数/文件问题 | 字段级错误文案 | 表单/上传区 |
| 401 | 登录过期 | 跳登录并回填 `next` | 路由级 |
| 403 | 角色不足（如非 admin 处置） | 禁用入口 + 说明"需要 admin"，不显示空白页 | 面板级 |
| 404 | 报告/异议不存在 | 空态页（说明可能已过期/越权不可见） | 路由级 |
| 409 | 异议状态被改 | Toast + 自动刷新列表 | 面板级 |
| 413/415 | 超大/不支持 | 明确指出上限与支持类型 | 上传区 |
| 429 | 配额/限流 | 显示 `Retry-After` 倒计时 | 面板级 |
| 503/降级 | 后端未就绪 | 全局降级横幅（读 `/healthz`），检测按钮禁用 | App 级 |
| 契约不符 | Zod 失败 | "响应格式不符" + request_id，便于排障 | 面板级 |
| 渲染异常 | 组件 throw | ErrorBoundary 兜底 UI（当前实现恒返回 children，需重写） | 路由/面板 |

## 9. UI 系统

- 令牌：沿用 `design/tokens.css`，新增语义层（`--dg-verdict-fake/suspect/clear`），禁止组件硬编码色值。
- 基座：Radix Primitives（Dialog/Tabs/Tooltip/Toast/Select/Progress）+ 自研薄封装；不引入完整 UI 库锁死。
- 组件规范：每个 primitive 有 `variant/size/tone` 三轴；交互状态（hover/focus/disabled/loading）齐全；焦点环不可去。
- 空态/骨架/错误态是组件的一等状态：任何异步区块必须三态齐全，禁止 `null` 返回冒充"加载中"。

## 10. 路由、拆包与性能

- 路由级 `React.lazy` + `Suspense`；入口只保留 shell + 路由表。
- 拆包目标：初始 gzip ≤ 220 KB（现状 205 KB JS + 30 KB CSS = 235 KB，需先减字体/图标再达标）；
  `report-detail`、`api-doc`、`user-center` 各自独立 chunk。
- 大表/长列表虚拟化（>100 行）；证据图 `loading="lazy"` + `decoding="async"`；字体子集化（现有 4 个字体文件共约 1.1 MB）。
- 判定：`bundle-budget` 脚本在 CI 读取 `dist/assets` 实测值，超预算即失败。

## 11. 可访问性

- 键盘可达：Tab 顺序、Tabs 组件方向键、上传区可回车打开文件选择。
- 异步结果 `aria-live="polite"`；错误用 `role="alert"`；证据图有 `alt`（描述来源与类型）。
- 对比度：正文 ≥ 4.5:1；判定色不单靠颜色传达（同时给文字标签）。
- 走查：axe 扫描 4 个主页面 0 critical；键盘走查清单纳入验收。

## 12. 可观测性

- 前端错误：ErrorBoundary 上报 `{message,stack,route,request_id}` 到网关新增的 `/v1/client-error`（限流）；
- Web Vitals（LCP/INP/CLS）采样 10% 上报；与后端 request_id 对齐，排障不靠时间戳猜。
- 注意：该端点属于**待实现**，实施前不得宣称已具备。

## 13. 安全

- Token 不进 URL；优先 HttpOnly Cookie（需网关支持），否则内存态 + 刷新换新，禁止落 localStorage 长期存储。
- 前端只做展示层转义（React 默认），禁止 `dangerouslySetInnerHTML`；报告 HTML 另行在独立域/沙箱 iframe 打开。
- CSP 头由网关下发（`default-src 'self'`；`img-src 'self' data:`），上线前用 report-only 观察一周。

## 14. 测试矩阵

| 层级 | 工具 | 覆盖 | 门禁 |
|---|---|---|---|
| 纯函数/映射 | Vitest | `shared/lib`、`entities/*/model` | 分支覆盖 ≥ 70% |
| 组件 | Vitest + Testing Library | 上传区、报告块、异议表/处置 | 关键交互 ≥ 1 用例 |
| 契约 | Vitest + Zod fixtures | 每个接口响应 | 全部通过 |
| 集成/接口 | MSW | 页面级数据流 | 无真实网络 |
| E2E | Playwright | 上传→检测→报告→异议→处置、溯源查询 | 5 条关键流全绿 |
| 可访问性 | axe-core（Playwright 内） | 4 页面 | 0 critical |

## 15. 工程化与 CI 门禁

```text
npm run lint     # eslint + typescript-eslint + 边界规则，0 error
npm run typecheck# tsc --noEmit，0 error（新增文件禁止 @ts-nocheck）
npm run test     # vitest run
npm run e2e      # playwright（stub 后端）
npm run build    # vite build + bundle-budget
```

ESLint 边界规则（示意，需 `eslint-plugin-boundaries`）：

```js
settings: { 'boundaries/elements': [
  { type: 'app', pattern: 'src/app/*' }, { type: 'pages', pattern: 'src/pages/*' },
  { type: 'widgets', pattern: 'src/widgets/*' }, { type: 'features', pattern: 'src/features/*' },
  { type: 'entities', pattern: 'src/entities/*' }, { type: 'shared', pattern: 'src/shared/*' },
]},
rules: { 'boundaries/element-types': ['error', { default: 'disallow', rules: [
  { from: 'app', allow: ['pages','widgets','features','entities','shared'] },
  { from: 'pages', allow: ['widgets','features','entities','shared'] },
  { from: 'features', allow: ['entities','shared'] },
  { from: 'entities', allow: ['shared'] },
  { from: 'shared', allow: [] },
]}]}
```

反模式门禁：`no-restricted-syntax` 禁止 `document.querySelector`、`innerHTML`、`dangerouslySetInnerHTML`；
`no-explicit-any` 设为 error（存量用 `eslint --fix-dry-run` 列表逐项偿还）。

## 16. 迁移过程（P0–P6，每阶段可回滚）

| 阶段 | 工作 | 交付/验收 | 估时 |
|---|---|---|---|
| P0 基线化 | 把 `package.json`/lock/tsconfig/eslint/vitest 落进仓库；构建脱离外部 app 目录 | `npm ci && npm run build` 在干净目录成功；修掉 #27 | 1–2 d |
| P1 契约层 | 建 `shared/api/http.ts` + entities DTO/Zod/fixtures；页面暂不改 | 现有 6 个接口全部有类型与 fixture 契约测试 | 3–4 d |
| P2 服务端状态 | 逐页把 `useEffect+fetch` 换成 Query hooks；删除重复缓存与 loading 状态 | 页面行为不变，重复请求减少；`staleTime` 有测试 | 4–5 d |
| P3 骨架与拆包 | 路由 lazy、ErrorBoundary 重写、全局降级横幅、Suspense 三态 | 初始 chunk ≤ 220 KB gzip；错误页有兜底 | 3–4 d |
| P4 功能迁移 | detect 五模态、report、objection、trace 按 feature 抽出；表单换 RHF+Zod | 页面文件 ≤ 150 行；0 querySelector；表单校验用例通过 | 1–2 w |
| P5 设计系统与 a11y | primitives 收敛、token 语义化、axe 走查 | 4 页面 axe 0 critical；键盘走查通过 | 1 w |
| P6 质量收口 | Playwright 5 条流、budget、Web Vitals、CSP report-only | CI 全绿；性能与错误可观测 | 3–5 d |

回滚策略：每阶段独立提交，构建产物仍走现有 `web/dist` 同源托管；P0–P2 不改视觉，出问题可单提交 revert。

## 17. 验收清单（可勾选）

- [ ] `web/package.json` 存在，`npm ci` 可复现构建（不再依赖外部 app 目录）
- [ ] ESLint 边界规则生效，跨层导入 CI 失败
- [ ] 0 处 `querySelector`/`innerHTML`/`dangerouslySetInnerHTML`
- [ ] 每个接口有 DTO + Zod + fixture 契约测试
- [ ] 页面组件平均 ≤ 150 行，最大 ≤ 250 行
- [ ] 初始 gzip ≤ 220 KB，路由 chunk ≤ 80 KB
- [ ] 4 个主页面 axe 0 critical，键盘全流程可走
- [ ] 5 条 E2E 流通过（含异议处置与溯源）
- [ ] 错误边界兜底 UI 可用（当前 `ErrorBoundary` 恒返回 children，必须重写）

## 18. 明确不做

- 不引入微前端（单体前端足够，网关同源，收益为负）。
- 不引入 SSR/Next.js（本系统是登录后工具，SEO 无价值，部署复杂度上升）。
- 不引入 Redux（服务端状态归 Query，客户端状态轻）。
- 不替换现有设计语言，不自研组件库全套（只做薄封装）。
- 不在本轮实施（本文档仅设计；改动前需先做 P0）。

## 19. 风险与开放问题

1. 后端无 OpenAPI：契约只能靠 fixture 维护，字段漂移靠测试兜底，短期成本高但必要。
2. 当前关键组件带 `// @ts-nocheck`，P0 需要先立"只减不增"的清单，否则 strict 门禁无法开启。
3. 字体与图标（约 1.1 MB）是当前体积主因，达标前必须先做子集化，否则预算不可能通过。
4. 团队若只有 1 人维护前端，P4 按 feature 迁移的收益需要 2–3 周后才显现，需接受短期减速。
5. 网关当前无 CSP 与 client-error 端点，可观测性和安全项需要后端配合，属于跨端任务。

## 附录 A：参考仓库源码核验（2026-12-05）

本设计的每条“借什么”都做了源码级核验，副本在**仓库外** `D:\data\refs`（分支 tarball 快照，无 git 历史；
第三方源码不提交进本仓库，避免体积与许可问题）。总计 9 个目录、约 157 MB、27 千余文件：

| 目录 | 来源（分支） | 文件数/体积 | 关键核验点 |
|---|---|---|---|
| `bulletproof-react-master` | alan2207/bulletproof-react（master） | 535 / 2.5 MB | `apps/react-vite/src/{app,components,features,hooks,lib,types,utils,testing}`；`.eslintrc.cjs` 用 `import/no-restricted-paths` 同时禁跨 feature 与反向依赖；`docs/{project-structure,api-layer,error-handling,performance,security}.md`；最大组件 200 行 |
| `query-main` | TanStack/query（main） | 5,582 / 34.8 MB | `packages/query-core`（queryClient/queryCache/mutation/retryer，框架无关）+ `packages/react-query`（useQuery/useMutation/QueryClientProvider/HydrationBoundary）；文档明说“server state 与 client state 不同” |
| `router-main` | TanStack/router（main） | 12,598 / 43.6 MB | `packages/router-core`（path/location/history/manifest/load-client）+ `packages/react-router` 适配层；`RoutePaths<TRouter['routeTree']>` 类型化路由 |
| `ui-main` | shadcn-ui/ui（main） | 6,580 / 50.1 MB | `templates/{vite-app,react-router-app,next-app,…}`；`packages/registry/src/{registry,schema,transformers}`（组件以 files+content 下发）；README 原话“Use this to build your own component library” |
| `primitives-main` | radix-ui/primitives（main） | 703 / 4.0 MB | `packages/react` 下 59 个原语包；`dialog/src/dialog.tsx` 25 KB 实现 + `dialog.test.tsx` 40 KB 测试（可访问性成本证据） |
| `zustand-main` | pmndrs/zustand（main） | 101 / 1.4 MB | `src/vanilla.ts`（StoreApi/setState/subscribe）+ `src/react.ts`（React 绑定）+ `src/middleware/*` + `tests/*.test.tsx` |
| `zod-main` | colinhacks/zod（main） | 742 / 14.9 MB | `packages/zod`、`packages/mini`、`packages/bench`；schema-first 校验 |
| `react-hook-form-master` | react-hook-form（master） | 517 / 6.0 MB | `src/{logic,utils,types}` + `src/form.tsx/useController.ts/fieldArray.tsx`；`__tests__/__typetest__` 并存 |
| `trees` | 上述仓库的 Git Trees API 快照 | 6 / 7.8 MB | 用于确认目录结构，无需全量克隆 |

**对设计的直接影响（证据 → 结论）：**

1. 目录结构与依赖方向不是拍脑袋：bulletproof-react 的 `import/no-restricted-paths` 原文就是
   “跨 feature 禁止互引 + 单向依赖 + 共享层不可反向引 app/features”，本文 §1/§15 直接对应。
2. 服务端状态独立成层有出处：TanStack Query 把 `query-core` 与 React 适配层分离，
   并在文档里把 “server state / client state” 分开论述，对应本文 §2 的状态分类。
3. 组件“自有”模式可验证：shadcn 以 registry 下发 `files+content` 而不是发布运行时组件库，
   Radix 一个 Dialog 就要 25 KB 实现 + 40 KB 测试，说明可访问性不值得自研，对应本文 §9。
4. 轻客户端状态有实现依据：zustand 的 `vanilla.ts` 不依赖 React，`react.ts` 只做绑定，
   对应本文“Zustand 只管 UI 状态、不塞服务端数据”。
5. 体量差距是设计理由：参考实现最大组件 200 行；本项目最大页面 949 行（`p-free_detect`），
   次大 803 行，证明“按 feature 拆分”不是风格偏好而是必要。

**未做/边界**：本轮只做只读核验，未在参考仓库跑构建或测试；快照无提交历史，无法做版本演进对比；
如后续要更严格，可对 `bulletproof-react` 的 lint 配置与 `shadcn` registry schema 做逐文件差异表。