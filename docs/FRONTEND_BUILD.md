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
| 首屏 JS gzip（入口） | **201.9 KB** | ≤180 KB | 未达标（W4 拆路由/懒加载） |
| 单 chunk gzip | 201.9 KB（当前只有入口） | ≤60 KB | 未达标（W4） |
| CSS gzip | 28.4 KB | ≤40 KB | 达标 |
| 最大页面行数 | 949（`p-free_detect/index.tsx`） | ≤250 | 未达标（W4） |
| 前端测试 | 1 用例（ErrorBoundary） | ≥60 | 29（W2 后） |
| ESLint | 0 error / 0 warning | 0 | 达标 |
| tsc strict | 0 error | 0 | 达标 |
| verify_no_fake | 全 0 | 0 | 达标 |

### 1.3 存量豁免（只减不增）

W0 为了让门禁"先绿再收紧"，显式关闭四条规则；新增代码不得再依赖这些豁免：

| 规则 | 原因 | 清理计划 |
|---|---|---|
| `@typescript-eslint/ban-ts-comment` | 存量文件有 `@ts-nocheck` | W4 按页面清理，清单见 §3 |
| `@typescript-eslint/no-explicit-any` | 存量 2 处 any（`ErrorPage`、`p-login`） | W4 |
| `no-irregular-whitespace` | 中文文案含全角空格/特殊空白 | 长期关闭（会误报中文） |
| `react-hooks/exhaustive-deps` | 存量 effect 依赖不完整 | W3 随 Query 改造清理 |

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
| 6 份 schema | `web/contracts/{report,task,objection,provenance,capability,stats}.schema.json` | 单一来源；人工按后端实际 DTO 审定（后端无 OpenAPI） |
| 生成器 | `web/scripts/gen_contracts.mjs` | 同时产出 TS 类型与 Zod；`--check` 比对不写盘；文件头标 GENERATED |
| 生成物 | `web/src/entities/*/{types.gen.ts,schema.gen.ts}` | 12 个文件；ESLint 忽略生成物，tsc 仍严格检查 |
| 契约测试 | `web/src/contracts/contracts.test.ts` | 6 份 fixture + 1 条缺必填用例；删字段/改类型红，新增可选字段允许 |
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
node scripts/gen_contracts.mjs --check  → 6 份 schema 生成物一致（no drift）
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
| 口径门控 | `src/claims/ClaimGate.tsx` | dev 不满足抛错；prod 隐藏并回调 `onBlocked`（上报缺口，后端 `/v1/client-error` 未实现前不宣称） |

### 2A.2 与方案的偏差

1. **`ClaimContext` 目前以 prop 传入，未接全局能力缓存**；W3 用 Query 拉 `/v1/agent/capabilities` 后由页面注入，W2 保持纯函数可测。
2. **`c2pa-verification` 恒 false**：后端只探测 C2PA 存在、未实现验签（`inference/evidence/provenance.py` 注释已声明）。这是"诚实"而非缺陷，验签实现后改 `claimContextFromCapabilities` 一处即可。
3. **`real-dataset` 读 `independent.real_dataset`**：当前能力 payload 若不提供该字段则恒不满足（默认拒绝）。
4. **`presentVerdict` 不读页面对象**：只吃四个布尔/数值，避免领域层依赖页面 DTO；页面适配在 W3。

### 2A.3 门禁结果（本机）

```text
npm test  → 29 passed（契约 7 + http 5 + report 5 + objection 4 + capability 5 + ClaimGate 2 + ErrorBoundary 1）
tsc -b    → 0 error
eslint    → 0 error / 0 warning
```

## 3. 已知技术债清单（W0 冻结）

| 项 | 位置 | 处理 Wave |
|---|---|---|
| `@ts-nocheck` 文件 | 见 `grep -rl "@ts-nocheck" web/src` | W4 逐页清 |
| 最大页面 949 行 | `p-free_detect`、`p-judicial_detect`、`p-api_manage` | W4 拆 widgets/features |
| 页面内自建 loading/缓存 | 多个页面 `useState` | W3 换 Query |
| 单入口 chunk 无路由拆分 | `router/index.tsx` 全静态 import | W4 `React.lazy` |
| 字体/图标 ~1.1 MB | `src/assets/fonts`、fontawesome | W6 子集化/按需 |
| CSP 需 `unsafe-inline` | 大量 inline style | W6 token 化 |

## 4. 验收门禁（当前可跑）

```powershell
cd web
npm run typecheck
npm run lint
npm test
npm run build
npm run budget
cd ..
node web/scripts/verify_no_fake.mjs
```

W0 状态：以上全部可跑；typecheck/lint/test/build/verify 绿，budget 为 report（超目标但不阻断）。