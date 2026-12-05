# 前端架构 v2 —— 一页摘要

> 2026-12-05。范围：`D:\DG\web`。状态：W0–W5 完成、W6 部分、CI 等价方案。
> 详细过程见 [WORKLOG.md](WORKLOG.md)，实施细节见 [FRONTEND_BUILD.md](FRONTEND_BUILD.md)，设计目标见 [FRONTEND_V2.md](FRONTEND_V2.md)。

## 一句话

把前端从“页面堆业务 + 靠自觉”改成“契约生成 + 领域规则 + 机器门禁”：代码写错会红，文案夸大也会红（后半句尚未完全接线，见缺口）。

## 做了什么

| 层 | 结果 |
|---|---|
| 工程 | `web/package.json`+lock、dist 退库、`build_web.ps1` 仓库内构建、8 步 `ci_gates.ps1` |
| 契约 | 6 类 schema → 生成 TS+Zod；CI 比对无漂移；fixture 契约测试 |
| 数据 | 唯一 HTTP 出口（Request-Id/超时/GET 重试/上传取消）；Query 接管报告与异议；异议状态机 |
| 页面 | 17/17 ≤250 行（原最大 1026）；`widgets/` 按页面拆分；路由懒加载 |
| 口径 | `presentVerdict` 单一出口（修 #18）；Claim Registry + ClaimGate（**未接线**） |
| 质量 | vitest 36；Playwright 11（5 流 + 4 页 axe + LCP/对比度）；a11y critical 0 / serious 0 |
| 设计系统 | Radix Dialog/Tabs；判词/次级文字 token 按对比度校正 |

## 关键数字（本机实测）

入口 JS **98.6 KB gzip**（原 201.9）· 最大路由 chunk ≤60 KB · 最大页面 **242 行**（原 1026）· LCP **<2.0 s**（实验室） · 测试 **36 + 11** · 契约漂移 **0** · 假数据 **0**。

## 主要缺口（详见 HANDOFF §4）

1. **ClaimGate 未接进页面**——口径门控只有组件和测试，文案仍自由。
2. **`features/` 能力层未建**；15 个页面仍 `useEffect+useState`，`services/api.ts` 的 DTO 未退役。
3. **CI 未入库**（token 无 workflow scope）；E2E 未对真实网关跑。
4. INP/CLS 未测；字体未子集化；token 未全量语义化。
5. 后端无 OpenAPI，契约 schema/fixture 为人工审定。

## 验收对照（FRONTEND_V2 §14）

✅ 仓库内构建 · ✅ 依赖方向 lint · ✅ 契约无漂移 · ✅ 0 原生 DOM 注入 · ✅ 页面 ≤250 · ✅ 首屏 ≤180 KB · ✅ 路由 chunk ≤60 KB · ✅ LCP ≤2.0 s · ✅ axe 0 critical · ✅ E2E 5/5 · ✅ dist 策略 · ⚠️ Claim Gate 用例齐全但未接入页面 · ⚠️ 生产 `claim_blocked` 上报无后端落点。