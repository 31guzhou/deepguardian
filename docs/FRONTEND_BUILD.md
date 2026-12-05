# DG 前端实施设计文档（随代码同步）

> 状态：**活文档**。方案见 [FRONTEND_V2.md](FRONTEND_V2.md)；本文只记"实际做了什么、基线是多少、和方案差在哪、下一步怎么接"。
> 规则：每完成一个 Wave，先改本文再提交；数字必须来自本机实测，不能抄目标值。

## 1. W0 基线（已实施）

### 1.1 落地内容

| 项 | 文件 | 说明 |
|---|---|---|
| 包与锁 | `web/package.json`、`web/package-lock.json` | 仓库内一等公民，`npm ci` 可复现；不再依赖外部 app 目录 |
| 构建 | `web/vite.config.ts`、`web/scripts/build_web.ps1` | 仓库内 `tsc -b && vite build`，删除 robocopy 双向同步 |
| 类型 | `web/tsconfig{,.app,.node}.json` | `strict`、`noEmit`、bundler resolution；`vite.config.ts`/`vitest.config.ts` 单独 node 工程 |
| 边界门禁 | `web/eslint.config.js` | I1：`import/no-restricted-paths` zones（app→pages→widgets→features→entities→shared） |
| 反模式门禁 | 同上 | I5：`no-restricted-syntax` 禁 `querySelector`/`innerHTML`/`dangerouslySetInnerHTML` |
| 单测 | `web/vitest.config.ts`、`web/src/test/setup.ts` | jsdom + Testing Library；覆盖率门槛先配 shared/entities/claims ≥70% |
| 体积预算 | `web/scripts/check_bundle_budget.mjs` | report 模式打印基线；`--enforce` 预留给 W4 |
| 产物校验 | `web/scripts/verify_dist.mjs`、`verify_no_fake.mjs` | 构建脚本自动跑；verify_no_fake 仍为 0 |
| dist 策略 | `web/.gitignore` | **dist 不再入库**（`git rm -r --cached web/dist`），由构建/发布产出 |

构建命令（在 `web/`）：

```powershell
npm ci
npm run typecheck   # tsc -b
npm run lint        # eslint src --max-warnings 0
npm test            # vitest run
npm run build       # tsc -b && vite build
npm run budget      # 体积基线报告
```

### 1.2 本机实测基线（2026-12-05）

| 指标 | 实测 | v2 目标 | 状态 |
|---|---|---|---|
| 首屏 JS gzip（入口） | **100.9 KB**（W0 基线 201.9） | ≤180 KB | 达标（W4a 路由懒加载） |
| 单 chunk gzip | **42.7 KB**（最大 `p-smart_consult`；20+ 路由 chunk） | ≤60 KB | 达标（W4a） |
| CSS gzip | 28.4 KB | ≤40 KB | 达标 |
| 最大页面行数 | **242**（`p-api_manage`） | ≤250 | 达标（W4b 全部拆完） |
| 前端测试 | 1 用例（ErrorBoundary） | ≥60 | 36（W3c+W5 后） |
| ESLint | 0 error / 0 warning | 0 | 达标 |
| tsc strict | 0 error | 0 | 达标 |
| verify_no_fake | 全 0 | 0 | 达标 |
| E2E（5 流） | 0 | 5/5 | 达标 |
| axe 4 页 | 未测 | critical 0 / serious 0 | 达标（含对比度） |
| LCP（实验室） | 未测 | 4 页 < 2.0 s | 达标（非 field） |
| INP / CLS | CLS **< 0.1（4 页，实验室）** / INP 未测 | ≤200 ms / 稳定 | CLS 达标；INP 仍需 field 数据 |

### 1.3 存量豁免（只减不增）

W0 为了让门禁"先绿再收紧"，曾显式关闭四条规则；W4b 收尾时已收回两条：

| 规则 | 现状 |
|---|---|
| `@typescript-eslint/ban-ts-comment` | **已开启**（全仓 0 处 `@ts-nocheck`） |
| `@typescript-eslint/no-explicit-any` | **已开启**（`ErrorPage`/`p-login` 已清） |
| `no-irregular-whitespace` | 仍关闭（中文全角空白会误报） |
| `react-hooks/exhaustive-deps` | 仍关闭（存量 effect 依赖不完整；W3 未全量清理） |

### 1.4 与方案的偏差（必须记录）

1. **ESLint 自动修复了一次全量格式**（引号/分号/缩进，约 295 处），W0 提交含格式噪声；之后提交不再混格式改动。
2. **`import/no-restricted-paths` 目前是"预防性生效"**：分层目录尚未建立，规则暂时扫描不到跨层导入；W1/W4 建目录后才是真门禁。
3. **预算脚本 gzip 用 level 9**，比 Vite 报告的 gzip 略小（201.9 vs 207.3 KB），以脚本为准保持可比。
4. **`dist` 退库**是行为变更：全新 clone 后必须先 `npm ci && npm run build` 才能由网关出页面；部署文档已同步。

## 2. W1 契约（已实施）

```text
contracts/*.schema.json ──gen_contracts.mjs──▶ src/entities/<name>/{types.gen.ts,schema.gen.ts}
CI: node scripts/gen_contracts.mjs --check → 有漂移 exit 1
```

### 2.1 落地内容

| 项 | 文件 | 说明 |
|---|---|---|
| 8 份 schema | `web/contracts/{report,task,objection,provenance,capability,stats,key,audit}.schema.json` | 单一来源；人工按后端实际 DTO 审定（后端无 OpenAPI）。W1 为 6 份，2026-12-05 补 `key`、`audit` |
| 生成器 | `web/scripts/gen_contracts.mjs` | 同时产出 TS 类型与 Zod；`--check` 比对不写盘；文件头标 GENERATED |
| 生成物 | `web/src/entities/*/{types.gen.ts,schema.gen.ts}` | 12 个文件；ESLint 忽略生成物，tsc 仍严格检查 |
| 契约测试 | `web/src/contracts/contracts.test.ts` | 8 份 fixture + 1 条缺必填用例；删字段/改类型红，新增可选字段允许 |
| HTTP 出口 | `web/src/shared/api/http.ts` | `X-Request-Id`、30s 超时、Abort、`ApiError`、GET 502/503/504 重试≤2、检测 POST 不重试、XHR 上传进度/取消 |
| HTTP 测试 | `web/src/shared/api/http.test.ts` | 解包/错误保留 requestId/POST 不重试/GET 重试/非 JSON，5 条 |

### 2.2 与方案的偏差

1. **引入了两个 codegen 依赖**（`json-schema-to-typescript`、`json-schema-to-zod`），均为 devDependency；方案说"不引重型 codegen"，实际这两个只做 schema→TS/Zod 的确定性转换，未引入运行时依赖。
2. **fixture 是人工审定的契约样例，不是脱敏真实响应**（后端未起）。W3 起用真实响应替换，并把差异记在本节。
3. **`services/api.ts` 仍是旧 HTTP 实现**：`shared/api/http.ts` 已就绪，页面迁移在 W3；迁移前存在两份实现，属于计划内过渡。
4. **契约测试读 fixture 用 `process.cwd()`**：Vitest 下 `import.meta.url` 不是 file: URL，改用 cwd 固定为 `web/`。
5. **生成物放在 `entities/<name>/` 而非独立 `contracts/`**：W2 在同一目录补 `model.ts`/`queries.ts`，避免二次搬运。

### 2.3 门禁结果（本机）

```text
node scripts/gen_contracts.mjs --check  → 8 份 schema 生成物一致（no drift）
npm test                                → 13 passed（契约 7 + ErrorBoundary 1 + http 5）
tsc -b / eslint                         → 0 error / 0 warning
```

## 2A. W2 领域与口径（已实施）

### 2A.1 落地内容

| 模块 | 文件 | 规则 |
|---|---|---|
| 结论出口 | `src/entities/report/model.ts` | `presentVerdict({verdict,confidence,calibrated,crossModalApplied})`；suspicious 恒琥珀、undetermined 灰、real 未标定不给绿且禁用"真实/正品" |
| 异议状态机 | `src/entities/objection/model.ts` | 可判别联合 `pending/processing/completed`；`completed` 必须 reply+handled_at，否则返回 null；动作由状态推导 |
| 口径推导 | `src/entities/capability/model.ts` | 能力 payload → `ClaimContext`；`claimVisibility(claim,ctx,dev)` 纯函数：可见/隐藏/抛错 |
| 口径注册表 | `src/claims/registry.ts` | 5 个 claim 与 requires；`calibrated`/`cross-validation`/`c2pa-verification`/`real-dataset`/`sample-n>=200` |
| 口径门控 | `src/claims/ClaimGate.tsx` | 两种用法：显式 `context` 走纯函数（dev 不满足抛错）；不传 `context` 自动读能力查询（加载中不渲染、失败渲染 fallback）。给了 `fallback` 即视为"改文案"，dev 不再抛错 |
| 能力上下文 | `src/claims/useClaimContext.ts` | `useQuery(capabilityQuery())` → `claimContextFromCapabilities`；查询失败返回 `unavailable`，不默认放行、不炸页面 |

### 2A.2 与方案的偏差

1. ~~`ClaimContext` 目前以 prop 传入，未接全局能力缓存~~ **已解决（2026-12-05）**：`useClaimContext` 接 `/v1/agent/capabilities`；`ClaimGate` 不传 context 时自动取数。纯 `context` 用法保留给单测与强约束调用点。
2. **`c2pa-verification` 恒 false**：后端只探测 C2PA 存在、未实现验签（`inference/evidence/provenance.py` 注释已声明）。这是"诚实"而非缺陷，验签实现后改 `claimContextFromCapabilities` 一处即可。
3. **`real-dataset` 读 `independent.real_dataset`**：当前能力 payload 若不提供该字段则恒不满足（默认拒绝）。
4. **`presentVerdict` 不读页面对象**：只吃四个布尔/数值，避免领域层依赖页面 DTO；页面适配在 W3。

### 2A.3 门禁结果（本机）

```text
npm test  → 54 passed（契约 9 + http 5 + report 5 + objection 4 + capability 5 + ClaimGate 14 + ErrorBoundary 1 + 页面 3 + queries 6 + feature 2）
tsc -b    → 0 error
eslint    → 0 error / 0 warning
```

### 2A.4 ClaimGate 接线（2026-12-05）

| 页面/组件 | 接线方式 | 降级行为 |
|---|---|---|
| 关于页 `widgets/about-us/metrics` | `claim="accuracy"` 套住 0.906 F1 卡片 | fallback 显示 `—` + "阈值未完成生产标定，F1 数字不展示" |
| 技术优势页 `widgets/tech-adv/evaluation` | `claim="accuracy"` 只套平台自测/可复现脚本行；论文协议行不挂门 | fallback `<tr>` 说明未标定；不隐藏论文口径 |
| 技术优势页 `differentiation` / 关于页 `what-we-do` / 定价页 `private-deploy` | **不挂门**：原文是"不作承诺"的免责声明，不是强断言；挂门反而会隐藏免责声明 | — |
| 单测 | 5 个 claim 各一条"未满足不可见 / 满足可见"，另加 fallback 与 real-dataset 交叉用例 | 共 14 条 |

未接 `claim_blocked` 上报：调用点留了 `onBlocked` 回调，但后端 `/v1/client-error` 不存在，接一个打空的回调没有验证价值；等后端接口落地再接。

## 2B. W3 状态层（部分已实施）

### 2B.1 落地内容

| 项 | 文件 | 说明 |
|---|---|---|
| Query Provider | `src/app/providers/QueryProvider.tsx` | 全局唯一 QueryClient：staleTime 30s、gcTime 5min、retry 1、关闭窗口聚焦重取；`main.tsx` 包裹 App（I2） |
| 报告查询 | `src/entities/report/queries.ts` | `queryOptions` + `ReportPayloadSchema.parse`，页面拿到的即契约类型 |
| 能力查询 | `src/entities/capability/queries.ts` | `['capability']` 预热用，供 Claim Gate 条件（W3b 接线） |
| 报告页结论 | `src/pages/p-report_detail/index.tsx` | 弃用页内 `tone()/VERDICT_ZH`，改 `presentVerdict`；未标定附加 caveat |
| 自由检测页结论 | `src/pages/p-free_detect/index.tsx` | 图标/底色/文案/置信度颜色全部由 `presentVerdict` 派生；**修掉 README #18**（suspicious/undetermined 不再套绿色对勾） |
| 删不实文案 | 报告页 | 移除写死的"材料仅存于本地"（无能力依据） |

### 2B.2 尚未做（W3b）

1. 列表/异议/管理页仍用 `useEffect + useState` 自建缓存，未换 Query。
2. `services/api.ts` 仍是旧 HTTP 实现，页面未迁到 `shared/api/http.ts`。
3. 异议页未接 `entities/objection/model.ts` 的 `allowedActions`（页面仍自行判断可提交动作）。
4. 页面级测试（MSW + 四态）未补；E2E 在 W5。

### 2B.3 与方案的偏差 / 代价

1. **首屏 gzip 201.9 → 210.0 KB**（+8.1 KB，引入 `@tanstack/react-query` 运行时）。W4 路由懒加载是抵消项；当前仍 report 模式不阻断。
2. **`crossModalApplied` 读 `metrics.cross_modal_applied`**：后端若未输出该字段则恒为 false → `presentVerdict` 不阻断（宁可少断言，不可多断言）。
3. **`@ts-nocheck` 的 `main.tsx` 未清理**，只在其中加了 Provider 包裹；清理留 W4。

## 2C. W4a 路由懒加载（已实施）

### 2C.1 落地内容

| 项 | 文件 | 说明 |
|---|---|---|
| 路由级懒加载 | `src/router/index.tsx` | 17 个页面改 `React.lazy`，`Suspense` 兜底"页面加载中"；`ErrorBoundary` 保留在 Suspense 内 |
| 预算强制 | `web/scripts/check_bundle_budget.mjs`、`package.json`、`build_web.ps1` | 预算达标后 `--enforce` 打开：entry≤180 / chunk≤60 / css≤40 KB gzip，超了构建立即失败 |
| 清理 | `src/router/index.tsx` | 删除每次路由变化都打印的 `console.log`（并移除对父窗口的重复 postMessage 调试输出） |

### 2C.2 实测（本机，`vite build` + gzip level 9）

| 指标 | W3 | W4a | 目标 |
|---|---|---|---|
| 入口 JS gzip | 210.0 KB | **100.9 KB** | ≤180 ✅ |
| 最大路由 chunk gzip | —（单 chunk） | **42.7 KB**（`p-smart_consult`） | ≤60 ✅ |
| CSS gzip | 28.5 KB | 29.3 KB | ≤40 ✅ |
| 产物体积校验 | PASS | PASS（38 个 assets） | — |
| 假数据校验 | PASS | PASS（全 0） | — |

`npm run budget` 现为 enforce，构建脚本第 3 步超预算即 throw。

### 2C.3 后续（W4b 已完成，见 §2H–§2L）

1. ~~页面行数未降~~：W4b 已完成，17/17 页 ≤250（最大 242）。
2. 未做意图预取（hover/focus preload），首进每页多一次小 chunk 请求。
3. LCP/INP 仍未测（W5 未包含 Web Vitals 上报）。

## 2B-补. W3b（已实施：HTTP 收敛 + 报告页 Query）

| 项 | 文件 | 说明 |
|---|---|---|
| 单一 HTTP 实现 | `src/services/api.ts` | 600→402 行：删除重复的 ApiError/存储/request/requestText/uploadXHR，全部由 `shared/api/http.ts` 提供并原样导出；页面 import 路径不变 |
| 报告页 Query 化 | `src/pages/p-report_detail/index.tsx` | 删 `payload/chain/loadError/isLoading` 四份 useState 与整段 `useEffect` 请求；改 `useQuery(reportQuery)`；loading/error/空/成功四态保留，错误卡新增"重试"（`refetch`） |
| 查询测试 | `src/entities/report/queries.test.ts` | 2 条：契约内解包成功；不符合契约在边界抛错（不污染缓存） |

仍未做：异议页/列表页仍是 `useEffect + useState`；异议页未接 `allowedActions`；`services/api.ts` 的 DTO 仍是页面事实类型（生成物类型收窄留到页面重构）。

## 2B-补2. features/ 能力层首个落地（2026-12-05）

| 项 | 文件 | 说明 |
|---|---|---|
| 能力层目录 | `src/features/detect/useDetection.ts` | 免费检测页的全部用户动作：上传体积门禁、拖拽、五个模态检测、历史刷新、算法集成、重开检测；页面不再持有一个请求/一个 `useState` |
| 任务查询 | `src/entities/task/queries.ts` | `tasksQuery(10)` + `TaskListSchema`；检测成功后 `invalidate(['tasks'])`，替代 `loadRecentTasks` 手写缓存 |
| 共享类型 | `src/shared/types/detect.ts` | `TabType` 从 widget 提到 shared，features 与 widgets 都向下依赖，避免跨层反向 import |
| DTO 收窄 | `src/widgets/free-detect/format.ts` | `toRecentTask` 改吃 `entities/task/types.gen` 的 `TaskRow`（`report_id ?? null`），不再依赖 `services/api` 的同名 DTO |
| 页面 | `src/pages/p-free_detect/index.tsx` | 239 → **94 行**；只保留布局 + 组合 + 错误文案格式化 |
| 测试 | `src/features/detect/useDetection.test.tsx` | 2 条：自定义算法直接 501 不发请求；文本检测成功写结果并刷新历史 |

门禁：50 passed、tsc/lint 0、build/budget/size PASS；E2E 首跑 LCP 因 vite dev 冷启动 4924ms 失败，单独重跑 `e2e/perf.spec.ts` 2/2 通过（实验室值，非 field）。

## 2B-补3. 个人中心 Query 化 + key 契约（2026-12-05）

| 项 | 文件 | 说明 |
|---|---|---|
| 任务列表 | `entities/task/queries.ts`（复用 `tasksQuery(50)`） | 页面 `listTasks(50)` + `useEffect` + `alive` 标志删除 |
| 统计 | `entities/stats/queries.ts` | `statsQuery(30)` + `StatsPayloadSchema.parse`，30s staleTime |
| 密钥 | `contracts/key.schema.json`、`entities/key/queries.ts` | 新增第 7 份契约（fixture + 契约测试）；`keysQuery()`/`useCreateKey()`，`quota_month` 等字段由生成类型约束 |
| 页面 | `pages/p-user_center/index.tsx` | 6 份 `useState`（tasks/stats/keys 及三组 error/loading）收敛为 3 个 `useQuery`；列表筛选/分页仍是本地 UI 状态 |
| Widget DTO 收窄 | `widgets/user-center/*` | `ProfileCard/QuotaCard/TaskHistory` 改吃 `entities/{key,stats,task}/types.gen`，`task.submitTime` 假字段退役 |

门禁：`51 passed`、tsc/lint 0、build/budget/size/契约 no drift 全 PASS。未做：`p-api_manage`/`p-judicial_detect` 仍是旧缓存；`services/api.ts` 的 DTO 仍有页面在用。

## 2B-补4. 司法检测 Query 化（2026-12-05）

| 项 | 文件 | 说明 |
|---|---|---|
| 列表+活动行详情 | `entities/task/queries.ts` `taskListWithDetailsQuery(50)` | `GET /v1/tasks` 后只对 pending/running 行调 `GET /v1/task/{id}`；单条失败保留原行。原来这段逻辑在页面 hook 里 |
| 轮询 | `widgets/judicial-detect/use-judicial.ts` | 手写 `refreshTasks` + 递归 `setTimeout(5000)` 删除；改 Query `refetchInterval: 5000`（Tab 隐藏时自动暂停，比旧实现少打请求） |
| 本地移除 | 同上 | 仍不伪造 DELETE；改为 `removedIds` 本页隐藏，轮询结果不再覆盖操作 |
| 测试 | `entities/task/queries.test.ts` | 2 条：活动行补状态；单条 500 保留原行 |

门禁：`53 passed`、tsc/lint 0、build/budget/size PASS。偏差：`use-judicial` 仍是 409 行的 widget 级 hook，尚未搬进 `features/`（它 import 了 widgets 的 constants/helpers/types；要先把这些提到 shared 才能干净搬迁）。

## 2B-补5. API 管理 Query 化（2026-12-05）

| 项 | 文件 | 说明 |
|---|---|---|
| 密钥/统计 | `entities/{key,stats}/queries.ts` | 与个人中心共用 `['keys']` / `['stats',30]` 缓存 |
| 调用日志 | `contracts/audit.schema.json`、`entities/audit/queries.ts` | 新增第 8 份契约（fixture + 契约测试）；`logsQuery(100)`，筛选仍在前端、刷新走 Query |
| 页面 | `pages/p-api_manage/index.tsx` | `loadStats/loadKeys/loadLogs` 三段手写 async + 6 份 state 收敛为 3 个 `useQuery`；生成密钥/密钥启停改 `invalidateQueries(['keys'])` |
| Widget DTO 收窄 | `widgets/api-manage/*` | 改吃 `entities/{key,stats,audit}/types.gen`；`ApiKeyCreated` 由 `entities/key/types.ts` 定义 |

门禁：`54 passed`、tsc/lint 0、build/budget/size/契约 no drift 全 PASS。未做：咨询/表单页仍 `useEffect+useState`（提交动作，不是服务端缓存）；`services/api.ts` 仍有检测函数与旧 DTO。

## 2D. W4b 行数门禁（完成）

## 2D. W4b 行数门禁（完成）

| 项 | 文件 | 说明 |
|---|---|---|
| 行数门禁 | `web/scripts/check_page_size.mjs`、`npm run check:size`、`build_web.ps1` 第 4 步 | 上限 250 行；曾用 17 页冻结基线防恶化，17/17 拆完后清单已清空 |

实测：0/17 页超 250（最大 `p-api_manage` 242）；W4b 完成，行数门禁清单已清空。

## 2E. W3c 异议页（已实施，同时完成一个 W4b 拆页）

| 项 | 文件 | 说明 |
|---|---|---|
| 实体查询 | `src/entities/objection/queries.ts` | `objectionsQuery`（列表 Zod 校验）；`useSubmitObjection`/`useHandleObjection` 成功后只 `invalidate(['objections'])`，不在前端改状态 |
| 状态机接线 | `src/widgets/objection-detail/index.tsx` | 动作选项由 `allowedActions(toObjectionStatus(row))` 推导；completed 无动作时显示"无可用动作"，不再手写 status 判断 |
| 拆页 | `src/widgets/{objection-list,objection-detail,objection-form}/` | 原 669 行页面拆为 3 个 widget + 薄页面（~160 行）；列表搜索/分页收敛进 widget |
| 共享小件 | `src/shared/lib/format.ts`、`src/shared/ui/field.ts`、`src/entities/objection/view.ts` | 时间格式化、表单样式、状态文案/配色映射集中 |
| 测试 | `src/entities/objection/queries.test.ts` | 2 条：列表解包；非法 status 在边界被拒 |

页面行数：`p-objection_handle` 668 → **~160**（行数冻结条目已删除）。前端测试 33。

## 2F. W5 质量门禁（已实施）

| 项 | 文件 | 结果 |
|---|---|---|
| 单测/集成 | `vitest`（10 个文件） | **36 passed** |
| jsdom a11y | `src/test/a11y.ts` + 异议页测试 | critical=0（`color-contrast` 关闭，jsdom 无颜色计算） |
| Playwright E2E | `web/e2e/flows.spec.ts` | **5/5 passed**（真实 Chromium 1255；后端用 `page.route` stub）：首页、登录校验/口令显隐、异议列表→详情→completed 无动作、异议提交→受理对话框、报告页结论+溯源 |
| 浏览器 axe | `web/e2e/a11y.spec.ts` | **4 页 critical=0**（首页/登录/异议/报告） |
| 颜色对比度 | `web/e2e/perf.spec.ts` | axe `color-contrast` 开启后重新测：4 页 **serious=0**（初测 home 31 / login 6 / report 17，通过调深 `--dg-ink-3`/`--dg-forged`/`--dg-suspect` 与深底占位文案修复） |
| LCP（实验室） | `web/e2e/perf.spec.ts` | 4 页 **< 2.0s**（本机 headless Chromium，非 field 数据） |
| 浏览器安装 | 本机 | 官方 CDN 被阻断，改用 npmmirror 下载 chromium 1255 + ffmpeg + headless shell，成功 |

仍未做：INP 实测与 Web Vitals 上报（INP 需真实交互与 field 数据；后端 `/v1/client-error` 不存在）；视觉快照回归。

### 2F-补. CLS 实测（2026-12-05）

`e2e/perf.spec.ts` 新增第 12 条用例：4 主页面用 `PerformanceObserver('layout-shift')` 累计非用户输入的布局偏移，断言 CLS < 0.1。首测报告页 **0.425**：加载态只有一行“正在读取报告…”，报告内容到达后把页脚整体下推。给加载容器预留 `min-h-[1200px]` 后复测通过。CLS 是实验室值（本机 headless Chromium），非 field 数据。

## 2G. CI（等价方案，未接 GitHub Actions）

| 项 | 文件 | 说明 |
|---|---|---|
| 本地门禁 | `web/scripts/ci_gates.ps1` | 8 步：typecheck→lint→contracts→test→size→build→budget+verify→E2E/a11y，本机全绿 |
| GitHub Actions 方案 | `docs/CI.md` | 因 OAuth token 缺 `workflow` scope，`.github/workflows/**` 被 GitHub 拒绝入库；YAML 可粘贴到 GitHub UI，含 Playwright 安装步骤 |

**未验证**：GitHub Actions 实际运行（无 runner、workflow 未入库）；Linux E2E 未测。

## 2H. W4b 批次 1（4 页已拆，并行执行）

| 页面 | 前 | 后 | 新 widget |
|---|---|---|---|
| `p-enterprise_consult` | 602 | **209** | `widgets/ent-consult/`（3 段 + types） |
| `p-smart_consult` | 580 | **250** | `widgets/smart-consult/`（对话/侧栏/hero + 缓存/附件纯函数） |
| `p-register` | 553 | **225** | `widgets/register/`（品牌区/表单/成功模态 + 校验纯函数） |
| `p-forgot_password` | 476 | **243** | `widgets/forgot-password/`（品牌区/重置表单 + 表单类型） |

验证：`tsc -b` / `eslint src --max-warnings 0` / `vitest 36 passed` / `check_page_size` PASS（12/17 仍超限）；构建与预算 PASS。视觉一致性是"逐字保留 JSX/类名/inline style"的静态保证，未做浏览器截图比对（记为风险）。

## 2I. W4b 批次 2（4 页已拆，并行执行）

| 页面 | 前 | 后 | 新 widget |
|---|---|---|---|
| `p-report_detail` | 450 | **167** | `widgets/report-{banner,evidence,metrics,graph,chain,provenance}/` |
| `p-user_center` | 416 | **168** | `widgets/user-center/`（资料卡/配额卡/检测记录） |
| `p-login` | 391 | **224** | `widgets/login/`（品牌区/表单 + 类型） |
| `p-pricing` | 383 | **44** | `widgets/pricing/`（7 个 Section 组件） |

`p-report_detail` 的 `activeEvidence` 状态下沉到 `report-evidence`；判定色仍由 `presentVerdict` + `toneToPill` 唯一决定。验证：tsc/eslint/vitest 36/check_page_size（8/17 仍超限）/build/budget 全绿。视觉等价性依据逐行搬运 + 旧构建产物比对（user_center），非像素级截图。

## 2J. W6（Radix 原语 + 组件文档，部分完成）

| 项 | 文件 | 说明 |
|---|---|---|
| Radix 依赖 | `package.json` | `@radix-ui/react-dialog`、`@radix-ui/react-tabs` |
| Dialog 原语 | `src/shared/ui/dialog.tsx` | 统一 Overlay/Content/Title/Description/Close；焦点陷阱、ESC、aria 由原语负责 |
| Dialog 替换 | `src/pages/p-objection_handle/index.tsx` | 受理成功模态改 Radix Dialog；页面测试 + 浏览器 axe 通过 |
| Tabs 替换 | `src/widgets/free-detect/tab-bar.tsx` | 6 个 tab 改 Radix Tabs（键盘左右切换/aria 由原语负责），样式与选中态不变 |
| 组件文档 | `docs/FRONTEND_COMPONENTS.md` | 原语、通用 widget、页面级 widget 命名与使用约束 |

### 2W6-补. 图标去整包（2026-12-05）

全站只用了 10 个图标，却引入了整包 `@fortawesome/fontawesome-free`（构建产出 6 个字体文件、~1.1 MB）。改为 `shared/ui/icon.tsx` 的 10 条内联 SVG 路径：

| 指标 | 前 | 后 |
|---|---|---|
| CSS gzip | 29.4 KB | **7.6 KB** |
| 产出字体文件 | 6 个（woff2/ttf，~1.15 MB） | **0** |
| 构建 assets | 42 | 27 |

依赖已从 `package.json` / `package-lock.json` 移除（`npm uninstall`，644 packages）；`result-card`/`history-table` 的 `fa-*` 类替换为 `<Icon>`。E2E 11/11、axe 4 页 0 critical 复跑通过。

未完成：token 语义化做到"判词/次级文字 token 按对比度校正 + 新组件用 token"，存量页面仍有硬编码色值（如 `#14181d`）未全量替换；图标已去整包（见 §2W6-补），字体（dgsans/dgserif ~0.7 MB）仍未子集化；组件文档是 Markdown 而非应用内页面；`@ts-nocheck` 已清零、`no-explicit-any` 已开启（见 §1.3）。

## 2K. W4b 批次 3（4 页已拆，并行执行）

| 页面 | 前 | 后 | 新 widget |
|---|---|---|---|
| `p-home` | 380 | **49** | `widgets/home/`（hero/capability/technology/evidence） |
| `p-about_us` | 360 | **33** | `widgets/about-us/`（9 个分区组件） |
| `p-tech_adv` | 342 | **55** | `widgets/tech-adv/`（7 个 section） |
| `p-solution` | 334 | **57** | `widgets/solution/`（场景数据 + 7 个展示组件） |

子代理给出的等价性证据：home/about 用旧生产 chunk 做规范化元素树/字符多重集比对（equal:true）；solution 做字符串字面量对照。仍非浏览器像素级截图。验证：tsc/eslint/36 tests/build/budget 全绿，页面行数 4/17 仍超限。

## 2L. W4b 完成（批次 4 + 收尾，17/17 已 ≤250）

| 页面 | 前 | 后 | 拆分方式 |
|---|---|---|---|
| `p-free_detect` | 1026 | **239** | `widgets/free-detect/` 14 文件（五模态面板/结果卡/历史/格式化/barrel） |
| `p-judicial_detect` | 873 | **114** | 4 个展示组件 + `helpers.ts` + `use-judicial.ts`（406 行自定义 hook 承接状态/轮询/请求） |
| `p-api_manage` | 831 | **242** | `widgets/api-manage/` 9 文件（统计/密钥/图表/日志/弹层/抽屉） |
| `p-api_doc` | 653 | **205** | `widgets/api-doc/` 8 文件（数据/面板/导航/侧栏/右栏） |

行数门禁 `GRANDFATHER` 已清空：17/17 页全部 ≤250，新增超限即失败。验证：tsc/eslint/36 tests/contracts/size/build/budget 全绿。

## 3. 已知技术债清单（W0 冻结）

| 项 | 位置 | 处理 Wave |
|---|---|---|
| ~~`@ts-nocheck` 文件~~ | 已清零（0 处，规则已开启） | ✅ |
| 最大页面 242 行（17/17 ≤250） | `p-api_manage` 为当前最大 | W4b 完成；`check_page_size` 清单为空 |
| 页面内自建 loading/缓存 | 多个页面 `useState` | W3b 换 Query |
| ~~单入口 chunk 无路由拆分~~ | 已由 W4a 路由懒加载解决 | ✅ |
| 字体 ~0.7 MB | `src/assets/fonts` | 已去掉 Font Awesome；dgsans/dgserif 仍未子集化 |
| CSP 需 `unsafe-inline` | 大量 inline style | W6 token 化 |

## 4. 验收门禁（当前可跑）

```powershell
cd web
npm run typecheck        # tsc -b
npm run lint             # eslint src --max-warnings 0（I1 边界 + I5 反模式）
npm run verify:contracts # 契约生成物无漂移
npm test                 # vitest run（54 用例）
npm run build            # tsc -b && vite build
npm run budget           # --enforce：entry≤180/chunk≤60/css≤40 KB gzip
npm run check:size       # 页面行数：17/17 ≤250，新增超限即失败
npm run e2e              # Playwright：5 流 + 4 页 axe + LCP/CLS/对比度（12 条）（需已装 chromium）
cd ..
node web/scripts/verify_dist.mjs web/dist
node web/scripts/verify_no_fake.mjs
```

当前状态：以上全部绿（E2E 5/5、axe 4 页 0 critical、预算 enforce、行数 0 超限）。
`npm ci && npm run build` 已在干净 node_modules 上实测通过（610 packages）。
CI 等价脚本 `web/scripts/ci_gates.ps1` 已跑通；GitHub Actions 未接入（token 缺 workflow scope，见 `docs/CI.md`）。

## 5. 下一步（未做，按优先级）

| 优先级 | 项 | 说明 |
|---|---|---|
| P0 | ClaimGate 接线 | **已接关于页/技术优势页的 F1 断言**（2A.4）；报告页继续走 `presentVerdict` caveat；定价页只有免责声明，无强断言可挂。`claim_blocked` 上报已实现（匿名 `POST /v1/client-error`，见 §7） |
| P0 | `features/` 能力层 | **四个动作域已落地**：detect / judicial / objection / api-manage；咨询与登录/注册提交仍在页面 |
| P0 | 其余页面 Query 化 | **四个数据页已 Query 化**；登录提交动作已搬 `features/auth`；注册/忘记密码/企业咨询是**模拟提交**（后端无接口，未搬成假 feature）；智能咨询已改同源 `/v1/consult`，后端未接时明确禁用；`services/api.ts` 报告 DTO 已收敛到契约生成物（§8），检测 DTO 仍手写 |
| ~~P1~~ | ~~GitHub Actions~~ | **决定不接入**：本地 `web/scripts/ci_gates.ps1` 已覆盖同样 8 步；单人私仓无 PR 流程；且远端跑不了 win32 视觉基线（Linux 上 `DG_VISUAL=0` 跳过）。YAML 留在 `docs/CI.md` 备查 |
| P1 | 真实后端 E2E | 已跑通 1 条真实链路（能力→图像检测→报告页）；其余 22 条仍为 stub，默认跳过真实用例 |
| P1 | 观测 | CLS、INP 实验室代理、Vitals 采集器已做；`/v1/client-error` 已实现并接 `claim_blocked`；Vitals 仍未配端点 |
| P2 | W6 余项 | ~~token 全量语义化~~ 已完成（64 色 → `--dg-c-*`）；字体子集化实测仅省 2% 未应用；组件文档搬进应用内页面 |
| P2 | 视觉回归 | 8 页有像素基线（win32）；Linux CI 需重建 |
| P2 | 契约真源 | **报告链已收敛**（见 §8）：`contracts/report.schema.json` 补全 evidence/rationale/metrics/craf，`services/api.ts` 的 11 个手写 DTO 改为再导出生成物；检测响应 `DetectionData` 仍手写（`/v1/detect/*` 尚无 schema）；后端导出 OpenAPI 后再切换自动生成 |

## 6. 2026-12-05 15:35 追加（features 扩展 / Vitals / 视觉回归）

| 项 | 文件 | 说明 |
|---|---|---|
| features/judicial | `features/judicial/useJudicial.ts`、`shared/lib/judicial.ts`、`shared/types/judicial.ts` | 司法动作从 widget 搬到能力层；widget 的 constants/helpers/types 改为 shared 门面，避免 features→widgets 反向依赖 |
| features/objection | `features/objection/useObjectionMutations.ts`、`entities/objection/types.ts` | 提交/处置 mutation 从实体层移到能力层；实体层只留查询；输入类型放 entities（widget 可安全 import） |
| features/api-manage | `features/api-manage/useApiKeys.ts` | 密钥创建/启停/删除 mutation 与 `['keys']` 失效移出页面 |
| Web Vitals | `shared/lib/vitals.ts`、`main.tsx` | LCP/CLS/INP 观察器写入 `window.__dgVitals`；`VITE_VITALS_ENDPOINT` 配置时才 `sendBeacon`（默认无端点） |
| INP 代理 | `e2e/perf.spec.ts` | 登录页一次点击的 EventTiming duration < 200ms；EventTiming 默认 `durationThreshold=104ms`，观察器需显式设 16ms，否则测不到快速交互 |
| 视觉回归 | `e2e/visual.spec.ts` + `e2e/visual.spec.ts-snapshots/*.png` | 报告/异议 2 页，固定 fixture、动画关闭、2% 像素容差；基线文件名带 win32，Linux 需自行生成 |
| 字体子集化 | 未应用 | 已装 fontTools + brotli 实测：全站字符集子集后 710→697 KB（-2%），字体本身只有 ~1065 常用字；不抵消动态中文缺字风险，放弃 |

门禁：tsc/lint 0、vitest 54、Playwright **16 passed**、build/budget/size/契约 no drift/verify_no_fake 全 PASS。

## 7. 2026-12-05 16:08 追加（真实联调 / 契约修正 / tokens / 视觉 8 页）

| 项 | 文件 | 说明 |
|---|---|---|
| 同源联调 | `vite.config.ts`、`playwright.config.ts` | dev server 代理 `/v1` → `127.0.0.1:8080`；Playwright 以 `VITE_API_BASE_URL=same-origin` 启动 |
| 真实 E2E | `e2e/real-backend.spec.ts` | 默认跳过；`DG_REAL_GATEWAY=1` 时跑「capabilities + 真实图像检测 + 报告页真实渲染」。本机 8081 Flask + 8080 网关 + MySQL/Redis + CUDA torch 上通过 |
| 契约修正 | `contracts/report.schema.json`、fixture | 真实响应暴露两处漂移：`created_at/is_tampered/tampered_ratio` 实际在 `report` 内；`provenance.version` 实际是 number。按真实响应修正，契约测试通过 |
| claim_blocked | `inference/api/v1.py`、`gateway/src/routes.js`、`web/src/claims/reportBlocked.ts` | 新增匿名 `POST /v1/client-error`（只记固定字段日志，202）；ClaimGate 在 prod 阻断时 `sendBeacon` 上报 |
| tokens | `design/tokens.css`、`tailwind.config.js`、40 个源文件 | 64 个 legacy hex → `--dg-c-*`；Tailwind named palette 也走 token；任意 `[#hex]` 清零。登录/定价/报告/异议 4 页视觉快照逐像素一致 |
| 视觉基线 | `e2e/visual.spec.ts` + snapshots | 扩到 8 页：首页/API 文档/司法/用户中心/登录/定价/报告/异议；`win32` 基线 |
| 登录 feature | `features/auth/useLogin.ts` | 真实 `POST /v1/auth/login` + token/记住账号移出页面 |

门禁：tsc/lint 0、vitest 54、Playwright 23 条（无后端时 22 过 1 跳过）、build/budget/size/契约 no drift/verify_no_fake 全 PASS。字体子集化实测仅 2% 收益，未应用。

## 8. 2026-12-05 17:10 追加（N1–N7 收口）

| 项 | 文件 | 说明 |
|---|---|---|
| N1 智能咨询收口 | `services/llm.ts`、`types/llm.ts`、`vite-env.d.ts`、`pages/p-smart_consult`、`widgets/smart-consult/*` | 原来是**浏览器直连 LLM**：`fetch(${VITE_LLM_API_BASE_URL}/chat/completions)` + `Authorization: Bearer ${VITE_LLM_API_KEY}`，而 VITE_ 变量会原样打进 dist（等于公开密钥），还把 key 前 10 位 `console.log`。改为同源 `POST apiUrl('/v1/consult')` + `X-Request-Id`，无任何密钥；404/501 时页面显示「后端未接入」并禁用发送/快捷问题（重试可解除），不再给人“发成功”的错觉 |
| N3 CSP | `vite.config.ts`、`scripts/verify_dist.mjs` | 仅**生产构建**注入 meta CSP（dev 不注入，否则 HMR inline script 会破）；`script-src 'self'` 不给 unsafe-inline（实测注入的内联 script 被拦），`style-src` 允许 unsafe-inline（React style 属性 + Radix 动态样式）；`connect-src` 默认 `'self'`，构建期 `VITE_API_BASE_URL` 是绝对地址时自动追加其 origin；不含 `frame-ancestors`（meta 传递时浏览器忽略且打 error 日志，应由部署层响应头发）。`verify_dist` 加 4 条断言：缺 meta / 缺 script-src / script-src 含 unsafe-inline / 缺 connect-src 均 FAIL |
| N2 契约真源 | `contracts/report.schema.json`、`entities/report/*.gen.ts`、`services/api.ts`、report widgets | `report` 段补全报告页真正读的嵌套字段（`evidence.images/boxes/timings`、`rationale`、`metrics`、`craf`、`provenance` 细节），用 `definitions` 让生成物导出 `Box/EvidenceImage/Timings/RationaleItem/Metrics/ChainStep/CrafPayload/EvidenceGraph*`；`services/api.ts` 12 个手写 DTO 改为再导出生成物，**删掉旧的 `ReportPayload`**（它把 `created_at/is_tampered` 写成顶层必填，与真实响应不符）。widgets 里两处 `as unknown` 强转随之删除；新增 `report.full.json` 完整样例进契约测试。注意：生成器对 `$ref` 生成的 Zod 是 `z.any()`，嵌套结构运行时校验变松（顶层 report 字段仍校验） |
| N4 a11y | `e2e/api-stubs.ts`、`e2e/a11y.spec.ts` | 4 → **17 页**，每页先断言该页独有文案（防被重定向到 /login 空过）再跑 axe，仍只看 critical、color-contrast 禁用；首轮抓到 2 个 critical 并最小修复：Radix `Tabs.Trigger` 的 `aria-controls` 指向不存在面板（置 `undefined`）、个人中心类型筛选 `select` 缺 accessible name（加 `aria-label`） |
| N5 跨浏览器 | `playwright.config.ts`、`package.json`、`e2e/perf.spec.ts` | chromium（默认门禁）/firefox/webkit 三个 project；ff/webkit `testIgnore` 视觉快照（只有 chromium 基线），并 pin `snapshotPathTemplate` 保住已有 `*-win32.png` 名字；`npm run e2e` 固定 `--project=chromium`，新增 `e2e:cross`。perf 断言 scope 到 chromium，理由写在代码注释里：Firefox 不产生 EventTiming（INP 恒 0）、LCP 语义不同（单跑 2.2s+）、ff/webkit 无 `layout-shift`（CLS 恒 0 是**假通过**） |
| N6 文档漂移 | 本文件 §5、`FRONTEND_COMPONENTS.md §5`、`CI.md` | 改掉已过期的说法：token 未全量替换（已做完）、图标未子集化（已按需引入）、`/v1/client-error` 未实现（已实现）、GitHub Actions 待接（**决定不接**） |
| N7 env | `.env.example` | 补 `VITE_VITALS_ENDPOINT`（留空=只写 `window.__dgVitals`）与“智能咨询不再使用 VITE_LLM_*”的说明 |

门禁（`pwsh -File web/scripts/ci_gates.ps1`）：tsc/lint 0、vitest **55**、Playwright chromium **36 条（35 过 1 跳过）**、`e2e:cross` **79 过 / 13 跳过 / 0 失败**、entry **98.9 KB gzip**、最大 chunk 42.3 KB、CSS 7.9 KB、页面 **17/17 ≤250**、契约 8 份 no drift、`verify_dist`（含 CSP）PASS、`verify_no_fake` 全 0。

仍未做：真实 E2E 仍只有 1 条（其余 stub）；后端 `/v1/consult`、注册/忘记密码/企业咨询接口不存在；CSP 的 `frame-ancestors` 需部署层响应头；`DetectionData` 仍手写（`/v1/detect/*` 无 schema）；Vitals 未配端点；视觉基线仍 win32 专用。

