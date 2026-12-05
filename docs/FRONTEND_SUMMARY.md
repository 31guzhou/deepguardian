# 前端架构 v2 —— 一页摘要

> 2026-12-05 16:08。范围：`D:\DG\web`。状态：W0–W5 完成、W6 大部分、P0 补强进行中、CI 等价方案。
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
| 能力层 | `features/` 五个动作域：detect、judicial、objection、api-manage、auth（登录） |
| 口径 | `presentVerdict` 单一出口（修 #18）；Claim Registry + ClaimGate **已接 about/tech 的 F1 断言**；5 claim 用例齐全 |
| 质量 | vitest **55**；Playwright chromium **36**（5 流 + **17 页 axe** + LCP + CLS + INP 代理 + 对比度 + 8 页视觉快照 + 1 条真实网关）；`e2e:cross` 覆盖 firefox/webkit；a11y critical 0 / serious 0 |
| 安全 | 生产构建注入 CSP（`script-src 'self'`，dev 不注入）；智能咨询走同源 `/v1/consult`，前端不再持有/泄露任何 LLM 密钥 |
| 设计系统 | Radix Dialog/Tabs；10 个内联 SVG 替 Font Awesome（删 1.15 MB 字体）；64 个 legacy 色值并入 `--dg-c-*` tokens |

## 关键数字（本机实测）

入口 JS **98.9 KB gzip**（原 201.9）· 最大路由 chunk 42.3 KB · CSS **7.9 KB gzip**（原 29.4）· 最大页面 **249 行**（原 1026）· LCP **<2.0 s** · CLS **<0.1**（均 Chromium 实验室）· 测试 **55 + 36**（+ 跨浏览器 `e2e:cross` 79 过 13 跳过 0 失败）· INP 代理 **<200ms** · 视觉基线 **8 页** · 契约漂移 **0** · 假数据 **0** · axe **17 页 0 critical**。

## 主要缺口（详见 HANDOFF §4）

1. **ClaimGate 只接一半**——about/tech 的 F1 数字已入门禁；报告页走 `presentVerdict` caveat；定价页无强断言可挂；`claim_blocked` 已接 `POST /v1/client-error`。
2. **`features/` 覆盖检测/司法/异议/API 管理/登录**；注册/忘记密码/企业咨询仍是模拟提交（后端接口不存在）；智能咨询已收口到同源 `/v1/consult`，后端未实现时明确禁用。
3. **四个数据页已 Query 化**；咨询/登录/注册仍是提交动作；`services/api.ts` 报告 DTO 已收敛到契约生成物，检测 `DetectionData` 仍手写。
4. **CI 决定不接**（本地 `ci_gates.ps1` 为准）；真实网关只跑 1 条冒烟，其余 E2E 仍是 stub。
5. INP 只有实验室代理值（性能预算只对 chromium 标定）；`VITE_VITALS_ENDPOINT` 未配；字体子集化实测仅省 2% 未应用；视觉基线 8 页但为 win32；CSP 的 `frame-ancestors` 需部署层响应头。
6. 后端无 OpenAPI，8 份 schema/fixture 为人工审定（`report` 段已补全到报告页实际读取的嵌套字段）。

## 验收对照（FRONTEND_V2 §14）

✅ 仓库内构建 · ✅ 依赖方向 lint · ✅ 契约无漂移 · ✅ 0 原生 DOM 注入 · ✅ 页面 ≤250 · ✅ 首屏 ≤180 KB · ✅ 路由 chunk ≤60 KB · ✅ LCP ≤2.0 s · ✅ CLS <0.1 · ✅ axe 0 critical（17 页）· ✅ E2E 5/5 · ✅ dist 策略 · ✅ CSP（生产构建） · ⚠️ Claim Gate 已接线但未覆盖全部强断言 · ⚠️ INP 未测（只有 Chromium 实验室代理）。