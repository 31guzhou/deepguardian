# DeepGuardian — 交接（前端架构 v2 改造后）

> 更新：2026-12-05 15:35（Asia/Shanghai）。代码状态：本地 `main = 766eb0a`（待推送）；已推远端 `043dbab`。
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
- 后端/中间件（**2026-12-05 09:30 机器重启后全部停止**）：MySQL 3306 / Redis 6379 / SeaweedFS S3 8333 / 推理 8081 / 网关 8080。启动方式见 `docs/DEPLOY.md §1.1`。
- Python 校验统一用 `D:\DG\.venv\Scripts\python.exe`；node 在 `D:\tools\node`（跑 check_docs/构建前把 `D:\tools\node` 加进 PATH）。

## 2. 本轮已完成（全部有门禁验证）

| 提交 | 内容 |
|---|---|
| `19777e0` | W0：仓库内 `package.json`/lock、tsconfig/vite、ESLint 边界（I1）+反模式（I5）、Vitest、体积脚本；dist 退库 |
| `69603b4` | W1：6 份 `contracts/*.schema.json` → 生成 TS/Zod；契约测试；`shared/api/http.ts` |
| `fc8cc09` | W2：`presentVerdict`、异议状态机、Claim Registry、`ClaimGate` + 16 用例 |
| `c8ae733` | W3：Query Provider、契约化查询、报告页/自由检测页结论单一出口 |
| `e7e53ca` | W4a：17 页路由懒加载；入口 gzip 210→101 KB；预算转 enforce |
| `ce6a3a1` | W3b：`services/api.ts` 600→402 行，HTTP 全收敛 |
| `a80586c` | W4b 前置：页面行数门禁（250 行） |
| `18e93c4` | W3c：异议页 Query + 状态机 `allowedActions`，668→160 行 |
| `b46d42a` | W4b 批次 1–3（13 页）；jsdom axe；Radix Dialog；CI 等价脚本 |
| `98ca584` | W4b 收尾（17/17 ≤250）；Playwright 5 流 + 4 页 axe；Radix Tabs |
| `d1da17f` | W5：LCP<2s、颜色对比度 serious=0；判词/次级文字 token 校正 |
| `314f37a` | ClaimGate 接线：能力查询自动取数、给了 fallback 即降级；about/tech 的 F1 断言入门禁；5 个 claim 覆盖用例 |
| `f81d137` | 建 `features/` 首个能力层：`features/detect/useDetection`（上传/检测/历史刷新/算法集成）；免费检测页 239→94 行 |
| `ac55fb2` | 个人中心 Query 化：tasks/stats/keys 三查询；新增第 7 份 `key` 契约；淘汰 `submitTime` 假字段 |
| `35827c3` | 图标去整包：10 个内联 SVG 替 Font Awesome；CSS gzip 29.4→7.6 KB、删 1.15 MB 字体 |
| `f4810cb` | 司法检测 Query 化：列表+活动行详情、5s 轮询交给 `refetchInterval`；2 条任务查询测试 |
| `ffe0c28` | API 管理 Query 化：keys/stats/logs 三查询；新增第 8 份 `audit` 契约；密钥创建/启停走缓存失效 |
| `a872b4e` | CLS 门禁：4 页 <0.1；报告页加载态预留高度修 0.425 布局偏移；E2E 12 条 |
| `766eb0a` | features 扩到司法/异议/API 管理写动作（judicial 从 widgets 搬出）；视觉回归 2 页 PNG 基线；Web Vitals 采集 + INP 实验室代理；E2E 16 条 |

最终数字：入口 **98.6 KB gzip**、最大 chunk 42.2 KB、CSS **7.6 KB gzip**、页面 **17/17 ≤250**、vitest **54**、Playwright **16**（5 流 + 4 页 axe + LCP/CLS/INP/对比度 + 2 页视觉快照）、axe **critical 0 / serious 0**、LCP **<2s**、CLS **<0.1**、INP 代理 **<200ms**（均实验室）、契约 **8 份 no drift**、`verify_no_fake` 全 0。

## 3. 现在的架构（实际，不是设计稿）

```text
src/
  app/         providers/QueryProvider（TanStack Query，唯一服务端缓存）
  pages/       17 页，全部 ≤250 行，只做数据+布局+交互组合
  widgets/     页面级展示组件（objection-*/report-*/home/…/free-detect/judicial-detect/…）
  features/    detect/useDetection、judicial/useJudicial、objection/useObjectionMutations、api-manage/useApiKeys
  entities/    report/task/objection/provenance/capability/stats/key/audit
               （types.gen.ts + schema.gen.ts 由契约生成；model.ts 规则；queries.ts 查询）
  claims/      registry.ts + ClaimGate.tsx + useClaimContext.ts（口径门控）
  shared/      api/http.ts（唯一 HTTP 出口）、lib/format.ts、ui/{field,dialog,icon}.tsx、types/detect.ts
  contracts/   *.schema.json —— 唯一真源（8 份）
```

## 4. 还没做 / 已知缺口（按优先级，别当成已完成）

**P0 架构半成品**
1. **ClaimGate 只接了部分**：关于页/技术优势页的 F1 数字已入门禁；报告页继续走 `presentVerdict` caveat；定价页只有免责声明，没有强断言可挂。`claim_blocked` 仍未上报——后端 `/v1/client-error` 不存在。
2. **`features/` 已覆盖四个动作域**（检测/司法/异议/API 管理）；咨询与登录/注册/忘记密码仍是页面内提交逻辑，尚未搬。共享的司法常量/helpers/types 已提到 `shared/lib|types/judicial.ts`。
3. **四个数据页已 Query 化**（个人中心/自由检测/司法检测/API 管理）；咨询页与登录/注册/忘记密码仍是 `useEffect + useState` 的提交动作（不是服务端缓存）。`services/api.ts` 仍留检测函数与旧 DTO。
4. **后端无 OpenAPI**：8 份 schema 与 fixture 仍是人工审定，只能保证“schema ↔ 生成物”一致，不能保证与后端一致。

**P1 外部阻塞/未验证**
5. **GitHub Actions 未入库**：OAuth token 缺 `workflow` scope；替代是 `docs/CI.md` + `web/scripts/ci_gates.ps1`。**不能宣称 CI 已强制。**
6. **E2E 全用 route stub**：12 条 Playwright 未对真实网关跑；真实后端联调一次都没做。
7. **INP 只测了实验室单次点击代理值（<200ms，非 p98）**；Web Vitals 采集器已接（LCP/CLS/INP 写入 `window.__dgVitals`），但 `VITE_VITALS_ENDPOINT` 未配置、后端 `/v1/client-error` 不存在，**没有真实上报**。
8. **口径覆盖**：5 个 claim 已有“未满足不可见 / 满足可见”用例，`real-dataset` 交叉用例已补；`metrics.cross_modal_applied` 仍依赖后端未确认字段（恒 false，宁少断言）。

**P2 打磨**
9. token 全量语义化未完成：存量页面（尤其登录/注册/API 文档）仍有 `#14181d`、`#3b82f6` 等硬编码；Legacy Tailwind 调色板未并入 design tokens。
10. 字体未子集化：已装 fontTools 并实测，按全站字符子集只从 710 KB 降到 697 KB（字体本身只含 ~1065 个常用字），收益不足且会丢动态中文覆盖，**本轮不应用**。
11. 视觉回归已有 **2 页**（报告/异议）像素基线，但基线是 `win32` 平台专用；Linux CI 需重新生成，其他页面未覆盖。
12. `dist` 退库后，全新 clone 必须先 `npm ci && npm run build` 才能出页面。

## 5. 硬约束（别踩）

- 只改 `web/src`；不要直接改旧 app 工作区（`D:\all\2-DG\app\...` 已不再是构建源）。
- 新页面 >250 行会让 `check:size` 红；先拆 `widgets/`。
- 契约先改 `contracts/*.schema.json` 再 `npm run gen:contracts`；手改 `*.gen.ts` 会被 `verify:contracts` 抓。
- 禁止 `querySelector/innerHTML/dangerouslySetInnerHTML`（ESLint I5）；依赖方向由 `import/no-restricted-paths` 拦。
- 判定色/文案只走 `presentVerdict`；不要新增“真实/正品/已标定”表述。
- `ClaimGate` 不传 context 会请求 `/v1/agent/capabilities`；查询未完成不渲染，失败/缺失渲染 fallback，不默认放行。
- Playwright 浏览器：官方 CDN 不通，用
  `PLAYWRIGHT_DOWNLOAD_HOST=https://registry.npmmirror.com/-/binary/playwright` 装（本机已装 chromium 1255）。
- **Windows 上 Vite dev 只绑 `localhost`(::1)，`127.0.0.1` 连不上**；Playwright `baseURL` 必须用 localhost。
- push 需要 `git -c "http.https://github.com/.proxy=" -c "http.https://api.github.com/.proxy=" push origin main`（仓库里配的 17890 代理已停）。
- 不能推 `.github/workflows/**`（token 无 workflow scope）。

## 6. 下一步第一步（建议顺序）

1. 核对远端 `main = 043dbab`（已推送）；如 GitHub DNS 再次解析到不可达 IP，用工作日志 §7.4 的临时代理办法。
2. 把 `use-judicial` 及 constants/helpers/types 干净搬进 `features/`（先提 shared，再搬 hook）。
3. 接真实网关跑一次 12 条 E2E（先按 `docs/DEPLOY.md §1.1` 起服务），把 stub 换成真实响应 fixture。
4. P1 观测：后端补 `/v1/client-error` 后接 `claim_blocked` 与 Web Vitals（INP/CLS field）。
5. P2 视需要再做 token 全量语义化与字体子集化；这两项会动视觉/字体，先要设计方确认。