# DG 前端组件与设计系统（W6）

> 状态：随代码同步。范围：`web/src/widgets/**`、`web/src/shared/ui/**`、`web/src/design/**`。
> 规则：组件自有、不锁运行时；原语优先（Radix），样式走 `var(--dg-*)` token。

## 1. 原语（shared/ui）

| 组件 | 文件 | 说明 |
|---|---|---|
| `Dialog` / `DialogContent` / `DialogDescription` / `DialogClose` | `src/shared/ui/dialog.tsx` | Radix Dialog 包装：焦点陷阱、ESC、aria 由原语负责；Overlay/Content 样式用 token |
| `FIELD` / `OPTION` | `src/shared/ui/field.ts` | 表单控件与 option 的共享样式对象（仍是 inline style，W6 已集中，未全量改 CSS 变量） |
| `formatTime` | `src/shared/lib/format.ts` | 时间展示纯函数 |

Tabs 当前在 `widgets/free-detect/tab-bar.tsx` 内直接用 `@radix-ui/react-tabs`（单点使用，未抽全局）。

## 2. 通用 widget

| widget | 用途 | 关键 props |
|---|---|---|
| `objection-list` | 异议列表 + 搜索 + 分页 | `rows/selectedId/onSelect/isLoading/error` |
| `objection-detail` | 异议详情 + 处置（状态机动作） | `row/onHandle/isHandling/error` |
| `objection-form` | 异议提交表单（URL 预填） | `reportIdParam/reasonParam/reviewMode/onSubmit/isSubmitting/error` |
| `report-banner` | 判定横幅 + 存证卡 | `payload/presentation/verdictTone` |
| `report-evidence` | 证据主视图（缩放/框叠加） | `images/boxes` 等 |
| `report-metrics` | 仲裁指标/耗时/CRAF | `metrics/timings/craf` |
| `report-graph` | CRAF 证据图谱 | `graph/mode/tone` |
| `report-chain` | 判定依据 + 证据链 | `rationale/chain/isTampered` |
| `report-provenance` | 内容溯源卡 | `prov/provMeta/aiHints` |

## 3. 页面级 widget 命名

`widgets/<page>/` 与页面一一对应：`home`、`about-us`、`tech-adv`、`solution`、`pricing`、`login`、`register`、`forgot-password`、`user-center`、`api-manage`、`api-doc`、`free-detect`、`judicial-detect`、`ent-consult`、`smart-consult`。

## 4. 使用约束

- 页面只组合 widget；widget 不导入 `pages/**`（ESLint 边界）。需要样式类名时由页面以 prop 传入（free-detect 的 CSS module 即如此）。
- 判定色/文案只能由 `presentVerdict` + `ClaimGate` 决定，widget 不新增颜色语义。
- 新组件必须有显式 `Props` interface（无 props 的纯静态组件除外）；禁止 `any`。
- 新增原语前先查 Radix；新增依赖必须写 ADR（体积增量/替代方案）。

## 5. 未完成（诚实记录）

- token 语义化只做到"新组件用 `var(--dg-*)`、表单样式集中"；存量页面仍有硬编码色值（如 `#14181d`、`#ad3529`），未全量替换为语义 token。
- 字体/图标未子集化（~1.1 MB），预算目前达标是因为路由拆分，不等于字体问题解决。
- 组件文档页是 Markdown（本文件），不是应用内页面。