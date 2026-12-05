# DG 前端架构 v2（重构方案）

> 状态：**W0–W5 已实施，W6 部分实施（见 [FRONTEND_BUILD.md](FRONTEND_BUILD.md)）**。v1 见 [FRONTEND.md](FRONTEND.md)（含 8 个参考仓库的源码核验附录 A）。
> 实施进度、实测基线与偏差记录见 [FRONTEND_BUILD.md](FRONTEND_BUILD.md)（随代码同步）。
> 本文件回答"重新设计成什么、为什么、按什么顺序落地、每个阶段怎么验收"。
> 基线数据：2026-12-05，`web/src` 37 个源文件，最大页面 949 行，单 chunk 692.6 KB（gzip 205 KB）。

## 0. 结论先行

v1 把前端从"页面堆业务"改成了"分层 + 状态分离 + 契约"，方向对；但还不够狠。
v2 的核心变化只有一句：**把"依赖方向、数据契约、口径诚实、性能预算"从文档承诺变成 CI 会变红的机器约束**，
并用**领域模型 + 状态机**代替"页面里散落的 if/else"。具体是五个新东西：

1. **四界一横**的分层（平台 / 共享 / 领域 / 能力 / 组合 + 一条横向的"口径层"），取代模糊的"视图/逻辑/数据"。
2. **契约单一来源**：JSON Schema → 生成 TS 类型 + Zod 校验器，手写 DTO 视为违规；CI 校验生成物无漂移。
3. **口径门控（Claim Gate）**：任何"准确率/已标定/已交叉验证/C2PA 已验签"类文案，必须挂能力条件，
   dev 未满足即抛错、prod 不渲染。这是本系统最大的对外风险，必须由代码而非自觉来挡。
4. **状态机建模**：异议生命周期、检测任务状态、结论呈现，全部用可判别联合 + 穷尽 switch，非法状态不可表示。
5. **预算化交付**：首屏、路由 chunk、页面行数、契约漂移、可访问性、错误恢复率，都有数字门禁。

## 1. 目标与非目标

**目标（可度量）**

| 指标 | 现状 | v2 目标 |
|---|---|---|
| 首屏 JS（gzip） | 205 KB | ≤ 180 KB |
| 单路由 chunk（gzip） | 无拆分 | ≤ 60 KB |
| 最大页面文件 | 949 行 | ≤ 250 行（页面薄壳 ≤150） |
| 前端测试 | 0 | 单测+组件 ≥ 60 用例，E2E 5 条 |
| 契约漂移 | 不可测 | 生成物 diff 必须为空 |
| 口径违规 | 不可测 | Claim Gate 用例 100% 覆盖 |
| E2E 关键流 | 0 | 5/5 通过 |
| 可访问性 | 未测 | 4 主页面 axe 0 critical |
| LCP（本机同源） | 未测 | ≤ 2.0 s |
| INP | 未测 | ≤ 200 ms |

**非目标（明确不做）**

- 不做 SSR/Next.js（登录后工具、同源托管、无 SEO 收益）。
- 不做微前端/Module Federation（单团队单部署，边界成本大于收益）。
- 不引 Redux（服务端状态归 Query，客户端状态极薄）。
- 不整套引 UI 库（保留现有视觉与令牌，只吸收 Radix 原语）。
- 不做"AI 生成页面/低代码"（本系统的价值在口径与证据，不在编辑器）。

## 2. 架构不变量（8 条，全部可机器强制）

> "高端"不是加了几个库，而是下面每一条都能在 CI 里失败。没有强制手段的一律不写。

| # | 不变量 | 为什么 | 强制方式 |
|---|---|---|---|
| I1 | 依赖单向：`app → pages → widgets → features → entities → shared` | 防 949 行页面继续膨胀；参考 bulletproof 的 `import/no-restricted-paths` | ESLint 边界规则 + CI |
| I2 | 服务端数据只有一个副本：Query 缓存 | 现状页面各自 `useState` 存一份，刷新/失效不同步 | 自定义 lint（禁止在 store 里出现 `Report/Task/Objection` 类型）+ code review 清单 |
| I3 | 契约单一来源：DTO 由 schema 生成 | 后端无 OpenAPI、字段漂移靠人记 | `contracts/*.schema.json` → 生成 `types.gen.ts`/`zod.gen.ts`；CI 重生成比对 |
| I4 | 口径可门控：任何强断言必须挂 `requires` | 阈值未标定、跨模态仅 report_only，容易被文案夸大 | `<ClaimGate>` + Claim Registry；dev 失败即抛，prod 不渲染；用例覆盖每个 claim |
| I5 | 无原生 DOM 注入：`querySelector/innerHTML/dangerouslySetInnerHTML` 为 0 | React 外写 DOM 会与状态树脱节 | grep 门禁 + `no-restricted-syntax` |
| I6 | 错误可恢复：每类错误都有"下一步动作" | 现状 ErrorBoundary 恒返回 children，出错白屏 | 错误分类表 + 路由/面板双层 boundary + 测试断言兜底 UI 存在 |
| I7 | 状态机闭合：异议只能 pending→processing→completed | 后端已强制，前端若自造状态会显示不可能态 | 可判别联合 + 穷尽 `switch`；UI 只渲染服务端状态 |
| I8 | 预算与观测：体积、LCP、request_id 全部可测 | 没有度量就没有架构 | `bundle-budget`、Web Vitals 上报、请求头贯穿 |

## 3. 分层：四界一横

```text
┌──────────────────────────── 口径层（横向，贯穿所有层）────────────────────────────┐
│ claims/  verdict-presenter/  copy-review/            ← 不是"层"，是横切约束          │
└───────────────────────────────────────────────────────────────────────────────────┘
┌ 组合层 app/ + pages/ ── 路由、Provider、布局、薄壳（只组合，不写业务算法）        ┐
├ 能力层 features/    ── 用户可执行的动作：detect-*/ submit-objection/ handle-*/ trace │
├ 领域层 entities/    ── 领域对象与规则：report/ task/ objection/ provenance/ capability │
├ 共享层 shared/      ── 平台无关能力：api/http、ui 原语、lib 纯函数、config             │
└ 平台层（工程）        ── build、lint、test、CI、观测、发布                          ┘
```

与 v1 的差别：**新增"口径层"并把"领域规则"从页面搬到 `entities/*/model.ts`**。
页面只允许做三件事：选数据、给布局、挂交互。

```text
src/
  app/        router/ providers/ boundaries/ layout/
  pages/      free-detect/ judicial-detect/ report-detail/ objection-handle/
              user-center/ api-manage/ api-doc/ auth/
  widgets/    upload-panel/ report-viewer/ evidence-viewer/ chain-viewer/
              provenance-card/ objection-table/ objection-handle-form/
  features/   detect-image/ detect-video/ detect-audio/ detect-text/ detect-deepfake/
              submit-objection/ handle-objection/ trace-content/ auth/
  entities/   report/ task/ objection/ provenance/ capability/ api-key/ stats/
              （每目录：types.gen.ts / schema.gen.ts / model.ts / queries.ts / mapper.ts）
  shared/     api/（http.ts、errors.ts、upload.ts）/ ui/（primitives）/ lib/（纯函数）/ config/
  claims/     registry.ts、ClaimGate.tsx、verdict.ts、__tests__/
  contracts/  *.schema.json（单一来源，生成物不进 hand-edit）
```

## 4. 领域模型与状态机

### 4.1 领域对象与不变量

| 对象 | 关键字段 | 领域不变量（UI 必须尊重） |
|---|---|---|
| Task | status(pending/running/done/failed), content_type, sha256, times | 只有 done 才有 report；failed 必带 error_code |
| Report | verdict(real/fake/suspicious/undetermined), confidence, calibrated, cross_modal{applied,status,fused_p}, provenance | `calibrated=false` 时不得展示"准确率"类文案；`cross_modal.applied=false` 时不得写"已裁决" |
| Objection | status(pending/processing/completed), reply, handled_at | 完成必须有 reply；状态不可逆（除服务端显式允许） |
| Provenance | metadata(c2pa_present, exif_present, ai_generator_hints), fingerprint(phash64) | `c2pa_present=true` ≠ 验签通过；`ai_generator_hints` ≠ 判定为 AI 生成 |
| Capability | maturity(mounted/experimental/unsupported), calibrated | experimental 不得以"已上线"口吻呈现 |

### 4.2 异议状态机（UI 侧只读 + 受限动作）

```ts
type ObjectionStatus =
  | { s: 'pending' }
  | { s: 'processing'; handledAt: string }
  | { s: 'completed'; reply: string; handledAt: string };

// 允许动作由状态推导，页面不允许自己判断
const actions = {
  pending: ['startProcessing', 'complete'],
  processing: ['complete'],
  completed: [],
} as const;
```

渲染层只接受服务端状态；`complete` 动作在 UI 上必须要求 reply 输入，且提交后不本地改状态，只 `invalidate(['objections'])`。
（v1 的坑：`result='待平台处理'` 是前端编的字段，v2 用 Claim/状态机双重禁止。）

### 4.3 结论呈现单一出口

所有页面禁止各自决定颜色/文案，统一走：

```ts
presentVerdict(report, capability): { label, tone, caveat?, blocking? }
```

规则表（节选）：

| verdict | 条件 | 展示 |
|---|---|---|
| fake | calibrated 且 cross_modal 参与 | 红色"疑似伪造"，附置信度 |
| fake | 未标定 | 红色"疑似伪造（阈值未标定）"，置信度旁强制星号说明 |
| suspicious | 任意 | 琥珀色"需人工复核" |
| undetermined | 任意 | 灰色"无法判定"，禁止绿色对勾 |
| real | 未标定 | "未发现伪造证据（判据未标定）"，禁用"真实/正品"表述 |

这同时修掉已知缺陷 #18（`isReal = result !== 'fake'` 把 suspicious 套绿）。

## 5. 契约体系（v2 的重点工程）

### 5.1 管线

```text
contracts/report.schema.json ──(json-schema-to-zod + ts)──▶ entities/report/schema.gen.ts
                                                        └▶ entities/report/types.gen.ts
                                    CI: 重新生成 → git diff 必须为空
```

- 每个接口一份 `*.schema.json`（由后端 DTO 或人工审定，两者都行，但**只有这一份是真源**）。
- 生成物文件头标注"GENERATED，勿手改"。
- 契约测试：用真实响应脱敏成 `__fixtures__/*.json`，`schema.parse` 必须过；新增字段允许，删字段/改类型必红。
- 过渡期：后端没有 OpenAPI 前，schema 由前后端共同评审；后端一旦能导出，切换为自动生成，人工副本删除。

### 5.2 HTTP 客户端（唯一出口）

- single instance，same-origin，`X-Request-Id`，30 s 超时，`AbortController`。
- 统一包裹解析 `{code,message,request_id,data,details}`；非 2xx 抛 `ApiError`（保留 status/code/details/requestId）。
- 重试：仅 GET 502/503/504，≤2 次抖动退避；**检测 POST 永不自动重试**。
- 上传：XHR（progress/cancel），先做客户端预校验（大小/类型/数量），避免"传完才 413"。
- 取消：路由离开/重新选择文件即 abort，防竞态覆盖。

### 5.3 缓存与失效矩阵

| 资源 | queryKey | staleTime | gcTime | 失效触发 |
|---|---|---|---|---|
| report | `['report', id]` | 30 s | 5 min | 检测完成、处置完成 |
| tasks | `['tasks', filter]` | 0 | 5 min | 新建检测、轮询 |
| objections | `['objections', {reportId,status}]` | 0 | 5 min | 提交/处置成功 |
| capability | `['capability']` | 5 min | 30 min | 应用启动、健康检查变化 |
| provenance/trace | `['trace', sha]` | 60 s | 10 min | 新上传 |

轮询仅用于"运行中任务"，`refetchInterval` 在 `done/failed` 后自动停止（用 Query 的 `refetchInterval: (data)=>...`）。

## 6. 状态与数据流

| 状态 | 工具 | 禁止 |
|---|---|---|
| 服务端 | TanStack Query（`queryOptions` 写进 entity） | 复制进 store；页面自建 loading 状态 |
| 客户端 UI | Zustand slice（上传队列、Tab、Toast） | 放 report/task 对象 |
| 表单 | RHF + Zod resolver | 手写受控 state 校验 |
| URL | 路由 search params + Zod codec（`report_id`、`tab`、`page`） | 在组件里 `new URLSearchParams` 裸解析 |
| 派生 | `entities/*/model.ts` 纯函数 + `useMemo` | 在 JSX 里散落条件判断 |

数据流（检测）：`upload → mutation → setQueryData(['report',id]) → navigate → useReport → 展示`。
**mutation 成功后只 navigate + setData/invalidate，不本地拼报告**。

## 7. 渲染与交互

- 路由：`React.lazy` + `Suspense`，每个路由一个 chunk；预取只做"意图预取"（hover/focus `preloadRoute`），不做全量 idle 预取。
- 边界：路由级 ErrorBoundary（有兜底 UI 与"重试/回列表"两条路）+ 面板级边界（报告某块失败不影响整页）。
- 证据查看器：坐标统一归一化（0–1），禁止页面自行换算像素；图片 `decoding=async`、`loading=lazy`；缩放用 CSS transform，不重解码。
- 上传面板：拖拽/点击/粘贴三入口共用同一 `useUploadQueue`；队列可见、可取消、失败可单独重试。
- 大表：>100 行虚拟化；分页组件唯一实现。
- 空态/骨架/错误态：任何异步区块三态齐全，作为组件契约的一部分（缺一即 lint/评审不过）。

## 8. 口径层（Claim Gate）——本系统的"高端"关键

### 8.1 为什么要有

系统里最容易出事的是**文案**，不是代码：把 `report_only` 写成"已裁决"、把合成标定写成"已标定"、
把 C2PA 存在写成"已验证来源"、把 experimental 写成"已上线"。这些错误页面不会崩，但会毁掉可信度。

### 8.2 设计

```ts
type Requirement =
  | 'calibrated' | 'adjudicate' | 'c2pa-verification'
  | 'real-dataset' | 'cross-validation' | 'sample-n>=200';

interface Claim {
  id: string;                 // 'accuracy' | 'cross-modal' | 'provenance-verified' ...
  text: string;               // 展示文案
  requires: Requirement[];    // 全部满足才允许出现
}

// 使用：写在需要"强断言"的位置
<ClaimGate claim="cross-modal">{<p>跨模态交叉验证通过</p>}</ClaimGate>
```

- `ClaimGate` 从 `/v1/agent/capabilities` 推断条件是否满足：`calibrated=false` 即所有 `calibrated` 类 claim 隐藏；
  `cross_modal.applied=false` 即 `cross-validation` 隐藏；`c2pa_present` 仅是"存在"，`c2pa-verification` 恒不满足（未实现验签）。
- 开发/测试环境：条件不满足时 `<ClaimGate>` **抛出**，逼开发者改文案或去掉断言。
- 生产环境：静默不渲染，并上报一次 `claim_blocked` 事件（便于发现"有人偷偷加断言"）。
- 测试：Claim Registry 每个 claim 至少一条"未满足→不可见"与"满足→可见"的用例。

### 8.3 顺带修掉的口径缺陷

| 已知问题 | v2 处理 |
|---|---|
| #18 判定色把 suspicious 套绿 | 统一 `presentVerdict`，suspicious 固定琥珀 |
| 跨模态 fused_p 被当结论 | `applied=false` 时只展示"参考融合分"，并挂 claim |
| 报告页"材料仅存于本地" | 改为由 capability/storage 状态驱动，不写死 |
| 页面自述"未标定"分散 | 集中到 `caveat` 渲染器，避免有的页面写有的不写 |

## 9. 工程化与 CI 门禁

### 9.1 把 `web/` 变成一等公民

- 仓库内 `web/package.json` + lockfile；`npm ci` 即可构建，修掉"依赖外部 app 目录 + robocopy"（README 已知问题 #27）。
- `dist` 策略：**日常 PR 不提交 dist**；发布任务在 CI 构建并回写/上传制品；网关发布时取制品。
  （过渡期若必须提交 dist，至少加"dist 与源码构建一致"的夜间校验任务。）
- 脚本：`dev / build / lint / typecheck / test / e2e / budget / gen:contracts`。

### 9.2 门禁清单（PR 必须全绿）

| 门禁 | 命令 | 失败条件 |
|---|---|---|
| 类型 | `tsc --noEmit` | 任何错误；新文件禁止 `@ts-nocheck` |
| 边界 | `eslint src --max-warnings 0` | 跨层导入、跨 feature、反向依赖 |
| 反模式 | eslint `no-restricted-syntax` + grep | `querySelector/innerHTML/dangerouslySetInnerHTML` 非 0 |
| 契约 | `npm run gen:contracts && git diff --exit-code` | 生成物与 schema 不一致 |
| 单测 | `vitest run --coverage` | 失败或覆盖率低于阈值（shared/entities ≥70%） |
| E2E | `playwright test`（stub 后端） | 5 条关键流任一失败 |
| 可访问性 | axe（E2E 内） | 任一 critical |
| 体积 | `budget` 脚本 | 初始或路由 chunk 超预算 |
| 口径 | `vitest run claims` | 任一 claim 未满足却可见 |

### 9.3 依赖治理

- 依赖准入：新增运行时依赖需 ADR，说明"替代方案、体积增量、维护活跃度"；PR 必须附 bundle delta。
- 禁止清单：整套 UI 库、重型状态框架、moment 类体积大户、未维护包。
- 优先清单：已核验的 Query/Zod/Zustand/RHF/Radix（均已在参考仓库中见过真实用法）。

## 10. 测试与质量

| 层 | 工具 | 覆盖 | 阈值 |
|---|---|---|---|
| 纯函数 | Vitest | `shared/lib`、`entities/*/model`、`claims/verdict` | 分支 ≥70% |
| 组件 | Testing Library + MSW | 上传面板、报告块、异议表/处置、claim gate | 关键交互各 ≥1 |
| 契约 | Zod + fixtures | 全部接口响应 | 100% |
| 集成 | MSW + Router | 页面级数据流（加载/空/错误/成功） | 每页 4 态 |
| E2E | Playwright | 图片→报告；视频；异议提交；admin 处置；溯源 | 5/5 |
| 可访问性 | axe + 键盘脚本 | 4 主页面 | 0 critical |
| 视觉（可选） | Playwright snapshot | 报告页、异议页 | 允许阈值内 |

## 11. 可观测性与安全

- `X-Request-Id` 由前端生成（`crypto.randomUUID`）贯穿所有请求，错误弹窗/日志都带它，排障不靠时间戳猜。
- Web Vitals 采样上报（LCP/INP/CLS），按路由打标签；阈值告警。
- 前端错误上报 `/v1/client-error`（**后端待实现**，未实现前不得宣称已具备）。
- 安全：token 不落 localStorage 长期存储（优先 HttpOnly Cookie）；CSP 由网关下发（`default-src 'self'`，
  因大量 inline style 需 `style-src 'unsafe-inline'`，记录为已知妥协）；报告 HTML 只下载不内嵌；
  禁止 `dangerouslySetInnerHTML`；上传文件名只做展示转义。

## 12. 迁移：六个 Wave（每波可回滚、有门禁）

| Wave | 范围 | 交付 | 门禁 | 估时 |
|---|---|---|---|---|
| W0 基线 | package.json/lock、ESLint（边界+反模式）、Vitest、预算脚本；测出真实基线 | `npm ci && npm run build` 在干净目录成功 | 门禁脚本可跑；基线报告 | 2 d |
| W1 契约 | `contracts/*.schema.json` + 生成器 + fixtures + http 客户端 | 6 类接口有 schema、生成物、契约测试 | 生成 diff 为空；契约测试绿 | 4 d |
| W2 领域 | entities 全部（model/query/mapper）+ claims 注册表 + presentVerdict | 领域规则有单测；claim 用例齐全 | 领域层覆盖 ≥70%；I4/I7 用例通过 | 4 d |
| W3 状态 | 页面改用 Query/URL/Zustand，删除页面内缓存与 loading 状态 | 行为不变、重复请求下降 | 每页 4 态测试；无服务端数据进 store | 5 d |
| W4 拆页 | 5 个最大页面拆到 widgets/features；路由懒加载 | 页面 ≤250 行；首屏 ≤180 KB | 行数、体积门禁；E2E 5/5 | 10 d |
| W5 质量 | Playwright、axe、CSP report-only、Vitals 上报 | 门禁全绿 | a11y 0 critical；预算达标 | 4 d |
| W6 设计系统 | Radix 原语收敛、token 语义化、组件文档页 | 组件清单与用法页 | 无手写 Dialog/Tabs；对比度达标 | 5 d |

**回滚**：每 wave 独立 PR/分支，W0–W3 不改视觉，出问题单提交 revert；W4 采用"新页面并行上线 + 旧页保留一个版本"的绞杀者模式。

## 13. 风险登记

| 风险 | 影响 | 对策 |
|---|---|---|
| 后端无 OpenAPI，schema 靠人工维护 | 契约漂移 | W1 用 fixture 兜底；推动后端导出（跨团队项） |
| 关键组件 `@ts-nocheck` | strict 无法开启 | 只减不增清单；W0 冻结新增；W4 逐步清除 |
| 字体/图标占 1.1 MB | 预算不可能达标 | W0 先做子集化与按需图标，再谈 180 KB |
| 单人维护 | W4 短期减速 | 按"页面价值"排序（报告/异议优先），W4 可拉长 |
| dist 已入库 | 发布流程耦合 | W0 定策略，过渡期夜间一致性校验 |
| CSP 需 inline style | 安全打折 | **已落地（2026-12-05）**：生产构建注入 meta CSP，`script-src` 只 `'self'`（不给 unsafe-inline），`style-src` 保留 unsafe-inline 给 React/Radix inline style；dev 不注入。`frame-ancestors` 由 meta 传递无效，留给部署层响应头 |
| 后端 `client-error` 未实现 | 观测缺口 | **已实现**（匿名 `POST /v1/client-error`，202，固定字段日志），ClaimGate 阻断时 `sendBeacon` 上报 |

## 14. 验收清单（重构完成的定义）

- [ ] `web/package.json` + lock；干净目录 `npm ci && npm run build` 成功
- [ ] 依赖方向 lint 生效；跨层导入 CI 红
- [ ] 契约生成物 diff 为空；AI/人工手改 DTO 被发现即红
- [ ] 每个 Claim 有"未满足不可见"用例；生产上报 `claim_blocked`
- [ ] 0 处 `querySelector/innerHTML/dangerouslySetInnerHTML`
- [ ] 最大页面 ≤250 行；5 个曾超 600 行的页面全部拆完
- [ ] 首屏 ≤180 KB gzip；路由 chunk ≤60 KB；LCP ≤2.0 s
- [ ] 4 主页面 axe 0 critical；键盘可完成"上传→看报告→提异议"
- [ ] E2E 5 条全绿；错误边界兜底 UI 有测试
- [ ] dist 策略落地（PR 不带 dist 或夜间校验通过）

## 15. 参考仓库 → 设计决策映射（源码已核验）

| 参考（仓库外快照） | 核验到的原文/结构 | 落到的决策 |
|---|---|---|
| bulletproof-react `apps/react-vite/.eslintrc.cjs` | `import/no-restricted-paths`：跨 feature 禁止互引、`features` 不可反向引 `app`、共享层不可反向引 features/app | 不变量 I1、§9.2 边界门禁 |
| bulletproof `docs/project-structure.md` | `features/<name>/{api,components,hooks,…}` | §3 目录、§12 W4 拆页 |
| bulletproof `docs/api-layer.md` | 单一 API client + 请求声明（类型/校验/fetcher/hook） | §5.2、entity `queries.ts` |
| TanStack Query `packages/query-core` vs `react-query` | 核心无 React，适配层单独 | §6 服务端/客户端状态分离 |
| TanStack Router `router-core` + `RoutePaths<routeTree>` | 核心与适配分离、类型化路径 | §6 URL 状态与类型化路由（过渡为自建 codec） |
| shadcn `packages/registry/src/{registry,schema,transformers}` | 组件以 files+content 下发，README“build your own component library” | §3 widgets、§12 W6 组件自有 |
| radix `dialog/src/dialog.tsx` 25 KB + `dialog.test.tsx` 40 KB | 可访问性实现+测试成本 | §7 边界与 §10 a11y，不自研原语 |
| zustand `src/vanilla.ts` / `src/react.ts` | 核心不依赖 React，绑定层极薄 | §6 客户端状态极薄 |
| zod `packages/{zod,mini}` | schema-first、可 treeshake | §5 契约与体积 |
| react-hook-form `src/{logic,utils,types}` + `__typetest__` | 逻辑与类型测试分离 | §6 表单、§10 类型测试 |

> 说明：以上为分支 tarball 快照核验，未在参考仓库跑构建；快照无 git 历史。
> 副本在 `D:\data\refs`（仓库外），不提交进本仓库。

## 16. 一句话总结

v1 让前端"看起来分层"；v2 让分层、契约、口径、预算**无法被绕过**——
代码写错会红，文案夸大也会红。这才是这个系统真正需要的"高端"。