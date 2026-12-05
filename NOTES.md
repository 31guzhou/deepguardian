# DeepGuardian 前端 — 结论笔记

> 两段历史：**2026-11-30 视觉重设计**（§1–17，历史结论，其中 §13 构建链路、§14 测试计数、§15 服务、§16 推送已过时）与 **2026-12-05 架构 v2**（§18–24）。
> 当前交接看 [HANDOFF.md](HANDOFF.md)，过程看 [docs/WORKLOG.md](docs/WORKLOG.md)。

> 每条四段：结论 / 依据 / 未验证 / 下一步。去重合并自本轮全过程。

## 1. 前端唯一源
- **结论**：只改 D:\DG\web\src；app 工作区是被构建脚本覆盖的产物区，不是源。
- **依据**：build_web.ps1 每次 /MIR 覆盖 app 目录后构建成功、dist 与 web/src 一致。
- **未验证**：app 目录里是否还有手工改动未回灌。
- **下一步**：后续所有改动只落 web/src，禁止直接改 app 工作区。

## 2. index.css 导入顺序
- **结论**：design/tokens.css 的 @import 必须是 index.css 第一行，否则整页丢令牌。
- **依据**：把 @font-face 放到 @import 之前后全站还原成无令牌样式，调换后恢复。
- **未验证**：无。
- **下一步**：新增全局样式一律加在 @tailwind 之后。

## 3. Tailwind 动态类裁剪
- **结论**：动态拼接的类名会被 purge，组件变体必须用字面量映射表。
- **依据**：dist CSS 里 dg-pill--forged / dg-btn--invert 命中数为 0，改字面量映射后出现。
- **未验证**：其他尚未兜网的拼接点。
- **下一步**：改 ui.tsx/组件时不要写 `${...}` 拼类名。

## 4. 优先级冲突
- **结论**：遗留工具类（px-6/rounded-lg/text-white）会压过组件类，用双类名提权。
- **依据**：加 .dg-btn.dg-btn / .dg-pill.dg-pill 覆写后按钮与胶囊恢复设计。
- **未验证**：无。
- **下一步**：新组件同样用双类名覆写，勿用 !important。

## 5. 思源字体子集
- **结论**：中文字体本地子集：dgsans 308KB + dgserif 401KB，按源码 1076 字裁剪。
- **依据**：build_fonts.py 产出 woff2，@font-face 注册为 DG Sans / DG Serif。
- **未验证**：后续新增文案里出现的生字是否在子集内。
- **下一步**：改文案后重跑 build_fonts.py，否则缺字回退系统字体。

## 6. 设计系统
- **结论**：A《鉴真档案》纸色 #f6f5f2 为全站主线；B《取证台》#0e151b 只给专业/管理页；判词三色 forged #ad3529 / suspect #9a6a16 / clear #1d6152。
- **依据**：tokens.css 与 DESIGN.md 已固化，17 页截图核对通过。
- **未验证**：高分屏与投影下的对比度实测。
- **下一步**：严格零阴影、圆角 2px、无渐变、等宽标签。

## 7. 页面外壳
- **结论**：PublicShell（60px 顶栏 + 1280 容器 + 页脚）与 DeskShell（深色 236px 侧轨）两套壳覆盖 17 页。
- **依据**：AppShell.tsx 单文件实现，各页只传 props。
- **未验证**：无。
- **下一步**：新增页面必须复用两壳之一，不再写内联导航。

## 8. 报告页数据映射
- **结论**：craf.sources 是 string[]，来源分数在 source_scores；旧代码当对象遍历导致来源区永久空白。
- **依据**：对照后端返回与 http_probe_craf.json 后修正。
- **未验证**：其他字段的类型漂移。
- **下一步**：接后端字段前先看真实响应，勿按命名猜结构。

## 9. B6 证据图谱
- **结论**：纯 SVG 分层图谱（质量→路由→内核→证据→判词）已接入报告页，支持点击/键盘选择与入边 why。
- **依据**：真实 craf.evidence_graph 10 节点 7 边；提交 18d0fc4；截图核验。
- **未验证**：无真实服务端到端截图（仅 fixture 预演）。
- **下一步**：图谱节点文案超 18 字需截断的边界再验一次。

## 10. 首页真实素材
- **结论**：首页产品图与 4 张证据图用真实任务 219cb3f1 的 webp 产物，不用占位图。
- **依据**：assets 目录 4 个 webp 由真实运行输出。
- **未验证**：非该任务样本的展示效果。
- **下一步**：换样本只替换 webp，不改版式。

## 11. 去假数据
- **结论**：免费检测/司法/报告页旧的假统计、随机数、假历史全部移除。
- **依据**：verify_no_fake.mjs 9/9 PASS（禁 Math.random / fake hash / 假 RG 编号 / setInterval）。
- **未验证**：无。
- **下一步**：新增页面同样过 verify_no_fake。

## 12. API 管理真接口
- **结论**：api_manage 接真实 listKeys/getStats/logs，删掉静态 demo key。
- **依据**：页面在无服务时显示空态而非伪造数据。
- **未验证**：鉴权失败态的文案表现。
- **下一步**：联调时确认空态/错误态都不回落到假数据。

## 13. 构建链路
- **结论**：web/src →(MIR)→ app → tsc -b → vite build → dist 回镜像 → verify_dist + verify_no_fake。
- **依据**：一次构建 tsc 0 错、vite ~3.6s；dist 约 682KB JS + 105KB CSS + 2 woff2 + 4 webp。
- **未验证**：CI 环境下的构建耗时。
- **下一步**：只允许经 build_web.ps1 出产物，手跑 vite 会漏校验。

## 14. 门禁与解释器
- **结论**：inference 325 OK / skipped 4、bench 22、audit_capabilities PASS、check_docs PASS。
- **依据**：用 D:\DG\.venv\Scripts\python.exe 跑为 PASS；bundled python 少 cv2/pymysql → skip 2 → FAIL。
- **未验证**：无。
- **下一步**：所有校验统一用 .venv 解释器。

## 15. 本地服务
- **结论**：8080 网关 + 8081 推理 + MySQL/Redis/MinIO；MySQL 未起时走内存驱动。
- **依据**：start_all.ps1 与 run_service.ps1 均无法在后台 job 内存活（子进程随 job 退出）。
- **未验证**：真实端到端（上传→结果→报告）从未截到图。
- **下一步**：用前台终端或 Windows 服务方式起服务，再补 e2e 截图。

## 16. Git 与代理
- **结论**：推 origin/main 需绕过已停的代理 127.0.0.1:17890；当前 HEAD 18d0fc4 已推送。
- **依据**：直接 push 报 proxy connect 失败，加 -c http.https://github.com/.proxy= 后 37d3724..18d0fc4 成功。
- **未验证**：代理恢复后这些 -c 覆盖是否还必要。
- **下一步**：开代理或清掉 github 各域名的 proxy 配置。

## 17. 备份与产物目录
- **结论**：原始前端基线备份在 D:\DG\var\20261130_pre_redesign\app_src，var/ 整体 gitignore。
- **依据**：回滚时可直接比对原始基线。
- **未验证**：备份是否覆盖全部 17 页原始资源。
- **下一步**：临时脚本/截图继续放 var/，不进仓库。

---

# 2026-12-05 架构 v2（W0–W6）

## 18. 构建与产物（推翻 §13）
- **结论**：构建在仓库内完成（`web/package.json` + lock + tsc/vite 配置）；`web/scripts/build_web.ps1` 仍是一站式入口（tsc → vite → budget → page-size → dist/fake 校验）。
- **依据**：干净 `npm ci` 后 `npm run build` 通过；外部 app 目录已不是源。
- **未验证**：Linux runner 上的构建（本地仅 Windows）。
- **下一步**：dist 已退库，全新 clone 先跑 `npm ci && npm run build`。

## 19. 门禁一条命令
- **结论**：`pwsh -File D:\DG\web\scripts\ci_gates.ps1` 跑 8 步；本机全绿（36 vitest、11 Playwright）。
- **依据**：2026-12-05 全量跑通过；`npm run budget` 已 enforce。
- **未验证**：GitHub Actions 未接（token 缺 workflow scope）。
- **下一步**：要 CI 就换带 workflow scope 的 token 或 UI 手工建。

## 20. 契约生成
- **结论**：`contracts/*.schema.json` 是唯一真源，`npm run gen:contracts` 生成 `entities/*/types.gen.ts` 与 `schema.gen.ts`；`verify:contracts` 比对。
- **依据**：CI 步骤 no drift；Zod 在查询边界 parse。
- **未验证**：schema 与后端真实 DTO 是否一致（后端无 OpenAPI，fixture 人工审定）。
- **下一步**：后端导出 OpenAPI 后切换自动生成并删人工副本。

## 21. 口径门控只完成一半（风险最高）
- **结论**：`presentVerdict` 已统一结论色/文案并修 #18；`Claim Registry + ClaimGate` 有实现和单测，但**没有接进任何页面**。
- **依据**：`src/claims/ClaimGate.tsx` 无页面引用；报告页仅用 `presentVerdict` 的 caveat。
- **未验证**：真实文案违规是否还会漏（当前靠人）。
- **下一步**：先把报告/技术/定价页的强断言套 `ClaimGate`，再补 `real-dataset` 用例。

## 22. Playwright 与 Windows 网络坑
- **结论**：chromium 用 npmmirror 装；Vite dev 只绑 `localhost`(::1)，Playwright baseURL 用 localhost；E2E 后端用 `page.route` stub。
- **依据**：官方 CDN 0% 卡死；`127.0.0.1:4173` 连接失败而 localhost 成功。
- **未验证**：真实网关 E2E、Linux 字体差异。
- **下一步**：起后端后跑一遍真数据流。

## 23. 对比度调过的 token（视觉会变）
- **结论**：`--dg-ink-3 #5f6670`、`--dg-forged #a02f24`、`--dg-suspect #8a5d10`；深底占位文案用 `--dg-desk-text-2`。
- **依据**：axe color-contrast 从 home 31 / login 6 / report 17 个 serious 降到 0。
- **未验证**：设计方是否接受更深的灰/琥珀。
- **下一步**：回滚点只在 `web/src/design/tokens.css` 三行。

## 24. 并行拆页的经验
- **结论**：子代理按页面分工可行（16 页 4 批），但必须“只改自己页面 + 唯一 widget 目录 + 禁止 git/build”，并且不要在子代理写文件时跑 dev server（tmp 文件会让 Vite watcher EBUSY）。
- **依据**：free/judicial/api_doc 出现过 2–3 次子代理超时；judicial 最终用“展示组件 + helpers + 自定义 hook”三步才到 114 行。
- **未验证**：子代理拆页的运行时像素等价（只做了字面量/元素树比对）。
- **下一步**：大页优先给精确结构方案（行号区间 + 抽取清单），不要让它自由设计。
