# 前端架构 v2 —— 一页摘要

> 2026-12-05 15:15。范围：`D:\DG\web`。状态：W0–W5 完成、W6 大部分、P0 补强进行中、CI 等价方案。
> 详细过程见 [WORKLOG.md](WORKLOG.md)，实施细节见 [FRONTEND_BUILD.md](FRONTEND_BUILD.md)，设计目标见 [FRONTEND_V2.md](FRONTEND_V2.md)。

## 一句话

把前端从“页面堆业务 + 靠自觉”改成“契约生成 + 领域规则 + 机器门禁”：代码写错会红，文案夸大也会红（口径门控已接一半，仍未覆盖全部强断言）。

## 做了什么

| 层 | 结果 |
|---|---|
| 工程 | `web/package.json`+lock、dist 退库、`build_web.ps1` 仓库内构建、8 步 `ci_gates.ps1` |
| 契约 | **8 类** schema（report/task/objection/provenance/capability/stats/key/audit）→ 生成 TS+Zod；CI 无漂移；fixture 契约测试 |
| 数据 | 唯一 HTTP 出口；Query 接管报告、异议、个人中心、自由检测、司法检测、API 管理；异议状态机 |
| 页面 | 17/17 ≤250 行（原最大 1026）；`widgets/` 按页面拆分；路由懒加载 |
| 能力层 | `features/detect/useDetection`：免费检测的上传/检测/历史刷新/算法集成 |
| 口径 | `presentVerdict` 单一出口（修 #18）；Claim Registry + ClaimGate **已接 about/tech 的 F1 断言**；5 claim 用例齐全 |
| 质量 | vitest **54**；Playwright **12**（5 流 + 4 页 axe + LCP + CLS + 对比度）；a11y critical 0 / serious 0 |
| 设计系统 | Radix Dialog/Tabs；10 个内联 SVG 替 Font Awesome（删 1.15 MB 字体）；判词/次级文字 token 校正 |

## 关键数字（本机实测）

入口 JS **98.6 KB gzip**（原 201.9）· 最大路由 chunk 42.2 KB · CSS **7.6 KB gzip**（原 29.4）· 最大页面 **242 行**（原 1026）· LCP **<2.0 s** · CLS **<0.1**（均实验室）· 测试 **54 + 12** · 契约漂移 **0** · 假数据 **0**。

## 主要缺口（详见 HANDOFF §4）

1. **ClaimGate 只接一半**——about/tech 的 F1 数字已入门禁；报告页走 `presentVerdict` caveat；定价页无强断言可挂；`claim_blocked` 仍无后端落点。
2. **`features/` 只有 detect 一个**；异议/管理/咨询动作仍在页面或 widget；`use-judicial` 仍是 widget 级 hook。
3. **四个数据页已 Query 化**；咨询/登录/注册仍是提交动作；`services/api.ts` 检测 DTO 未退役。
4. **CI 未入库**（token 无 workflow scope）；12 条 E2E 全用 route stub，未对真实网关跑。
5. INP/Web Vitals 未测/未上报；字体（~0.7 MB）未子集化；token 未全量语义化；无像素视觉回归。
6. 后端无 OpenAPI，8 份 schema/fixture 为人工审定。

## 验收对照（FRONTEND_V2 §14）

✅ 仓库内构建 · ✅ 依赖方向 lint · ✅ 契约无漂移 · ✅ 0 原生 DOM 注入 · ✅ 页面 ≤250 · ✅ 首屏 ≤180 KB · ✅ 路由 chunk ≤60 KB · ✅ LCP ≤2.0 s · ✅ CLS <0.1 · ✅ axe 0 critical · ✅ E2E 5/5 · ✅ dist 策略 · ⚠️ Claim Gate 已接线但未覆盖全部强断言 · ⚠️ 生产 `claim_blocked` 上报无后端落点 · ⚠️ INP 未测。