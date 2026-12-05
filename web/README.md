# D:/DG/web —— A-V1/V2 证据可视化组件 + 15 处假数据接真（F2）

> 交付物只在本目录：**未修改** `D:\all\2-DG\app\app\app_571097930754` 原仓库，未改 `DG` 其他目录。
> 目标是把本目录 `src/` 覆盖回原仓库同名路径（见映射表），由原仓库自己的 Vite 构建。

> **2026-11-29 多模态融合更新**：后端五个模态（image/deepfake/audio/video/text）全部实现并落库；
> 本目录前端同步接线：free 页新增“深度伪造”标签并接 audio/video/text，judicial 页按文件类型调用五个接口，
> report 页支持四模态报告并真实下载 HTML，api_doc 去掉“规划中（501）”并补 deepfake 接口。
> 2026-11-29（Phase F）已补跑 `tsc`（exit 0）与 `vite build`（13.90s），产物 `web/dist` 由网关 :8080 同源托管；**浏览器点击仍未做**。构建命令见第 8 节。

## 0. 结论速览

- 新增 4 个可视化组件（`src/components/`）+ 1 个 API 客户端（`src/services/api.ts`）+ 1 个零依赖校验脚本。
- 9 个页面文件均交付**整页副本**（从原仓库复制后改），导出名仍为 `default`，Tailwind 样式类保持不变；
  `styles.module.css` 等 CSS 仍由原仓库提供，本目录**不复制** CSS（避免覆盖主题）。
- 15 处假数据已逐点替换（下表 3），页面不再自造真假/置信度/耗时/统计/哈希/专利号；
  另有 2 类新增清零：四模态“501/规划中”文案、free 页静态假历史（verify_no_fake 共 9 项）。
- 已真实运行：`node D:/DG/web/scripts/verify_no_fake.mjs` → 全部计数为 0、退出码 0（见第 6 节真实输出）。
- 额外真实运行：esbuild 语法解析 14 个 .ts/.tsx 0 失败；**2026-11-29 已补跑 tsc 类型检查（exit 0）与 vite build（见第 8 节）**，仍未在浏览器跑过。

## 1. 文件清单与覆盖映射

| # | 本目录文件（D:/DG/web/src/...） | 覆盖到 app 仓库目标 | 行数 | 形态 | 职责 |
|---|---|---|---|---|---|
| 1 | `services/api.ts` | `src/services/api.ts`（新增） | 563 | 新增 | 统一 request/uploadXHR、X-Api-Key/Bearer/X-Request-Id、ApiError、六个检测接口与类型 |
| 2 | `components/ImageLayer.tsx` | `src/components/ImageLayer.tsx`（新增） | 55 | 新增 | position:relative 叠层容器：底层原图 + 叠层图（opacity/mix-blend-mode）+ SVG 框 |
| 3 | `components/EvidenceGrid.tsx` | `src/components/EvidenceGrid.tsx`（新增） | 95 | 新增 | 六件套网格、单图 1x/2x/4x 放大、缺图“该通道不可用” |
| 4 | `components/BoxOverlay.tsx` | `src/components/BoxOverlay.tsx`（新增） | 73 | 新增 | 归一化 boxes 的 SVG 层：stroke 2px、text 显示 score、点击 onSelect |
| 5 | `components/MetricPanel.tsx` | `src/components/MetricPanel.tsx`（新增） | 84 | 新增 | s1/s2/w/divergence/stage 徽标、未校准提示、rationale 列表 |
| 6 | `pages/p-free_detect/index.tsx` | `src/pages/p-free_detect/index.tsx` | 1133 | **整页** | 五个标签（image/deepfake/audio/video/text）各接对应接口；证据/指标统一渲染；历史表接 listTasks；自定义算法 501 |
| 7 | `pages/p-judicial_detect/index.tsx` | `src/pages/p-judicial_detect/index.tsx` | 1006 | **整页** | 纯图像走 detectBatch；其余按文件类型逐文件调 detectImage/Deepfake/Video/Audio/Text；任务轮询；报告真实下载 |
| 8 | `pages/p-report_detail/index.tsx` | `src/pages/p-report_detail/index.tsx` | 536 | **整页** | 按 report_id 调 getReport；chain_json 渲染；HTML 真实下载；PDF=501 明确提示；四模态内容类型中文标签 |
| 9 | `pages/p-report_detail/types.ts` | `src/pages/p-report_detail/types.ts` | 16 | 整页（原样） | ReportData 字段保留（confidence 仍为 string，转换在页面内做） |
| 10 | `pages/p-login/index.tsx` | `src/pages/p-login/index.tsx` | 389 | **整页** | login() 真实调用；401 表单错误、429 稍后；token 存 sessionStorage(dg_token) |
| 11 | `pages/p-api_manage/index.tsx` | `src/pages/p-api_manage/index.tsx` | 1037 | **整页** | 图表/成功率/延迟接 getStats(30)；无数据显示空图 + “暂无调用” |
| 12 | `pages/p-api_doc/index.tsx` | `src/pages/p-api_doc/index.tsx` | 706 | **整页** | API_BASE 统一；五模态接口（含 deepfake）已实装说明；字段名改为 file；自定义算法/PDF 仍 501 |
| 13 | `pages/p-about_us/index.tsx` | `src/pages/p-about_us/index.tsx` | 554 | **整页** | 删除“准确率 99.2%”，改“多智能体协同检测能力上线” |
| 14 | `pages/p-tech_adv/index.tsx` | `src/pages/p-tech_adv/index.tsx` | 797 | **整页** | 4 个占位专利号 → 2 个真实号；98.5% 标“文档值，未在 DG 环境实测” |
| 15 | `scripts/verify_no_fake.mjs` | **不复制**（仅本目录自测） | 147 | 新增 | 零依赖假数据/过时口径检查（9 项），退出码 0/1 |
| 16 | `README.md` | **不复制** | — | 新增 | 本文件 |
| 17 | `pages/p-verify/index.tsx` + `styles.module.css` | `src/pages/p-verify/`（新增） | 新增 | 整页 | 证据包复验页 `/verify`：按 task_id 取 bundle、在线复验、浏览器 WebCrypto 算公钥指纹并与 `keys/SHA256SUMS` 公布值比对 |
| 18 | `services/api.ts` + `router/index.tsx`（增量） | 同名路径 | — | 增量 | 新增 `getBundle` / `verifyBundle` 与 `/verify` 路由 |

未交付片段文件：9 个页面全部是整页，无需 `*.patch.tsx`。
> 2026-12-05（v2.2）：新增 `p-verify` 复验页与 `/verify` 路由；已在 app 仓库跑 `tsc -b`（exit 0）+ `vite build`（13.1s），产物回写本目录 `web/dist`，`verify_dist` PASS、`verify_no_fake` 9/9 PASS；`GET :8080/verify` 返回 200（SPA 回退）。浏览器点击未自动化。

## 2. 后端接口对照（均以 D:/DG/inference/api/*.py 现行实现为准）

| 前端方法 | 后端路由 | 请求 | 返回关键字段 |
|---|---|---|---|
| `detectImage(file, scene, onProgress)` | `POST /v1/detect/image` | form: file, scene, content_type=image | task_id/result/verdict/is_tampered/confidence/tampered_ratio/max_score/metrics/evidence{images,boxes,timings}/rationale/agents/traditional/report_id/created_at |
| `detectBatch(files, scene, callbackUrl, onProgress)` | `POST /v1/detect/batch`（202） | form: files（多值）, scene, callback_url | batch_id/task_ids/count/status/created_at/callback_registered/items |
| `getTask(id)` | `GET /v1/task/{id}` | — | task_id/status/content_type/error_code/created_at/started_at/finished_at/duration_ms/metrics/evidence/report_id |
| `listTasks(limit)` | `GET /v1/tasks?limit=50` | — | items[{task_id,report_id,status,content_type,scene,submitTime,completeTime,error_code}], total |
| `getReport(id, format)` | `GET /v1/report/{id}?format=json|html|pdf` | — | report_id/task_id/verdict/confidence/is_tampered/tampered_ratio/report_sha256/chain_json/report/created_at；html 返回文本；pdf 为 501 |
| `getStats(range)` | `GET /v1/stats?range=30d`（admin） | — | range_days/total/success/failed/success_rate(0-1 或 null)/avg_latency_ms(ms 或 null)/series[{date,total,success,failed}] |
| `login(u,p)` | `POST /v1/auth/login` | JSON {username,password} | token/token_type/expires_in/tenant（HS256，8h） |
| `createKey(role, quota?)` | `POST /v1/keys`（201，admin） | JSON {role, quota_month?} | api_key_id/api_key(仅本次)/key_prefix/role/quota_month/notice |
| `listKeys()` | `GET /v1/keys`（admin） | — | items[{api_key_id,key_prefix,role,quota_month,status,created_at}], total |
| `getCapabilities()` | `GET /v1/agent/capabilities` | — | content_types{status: implemented|planned|not_implemented}/channels/limits/scenes/version |
| `detectVideo(file, scene, onProgress)` | `POST /v1/detect/video` | form: file, scene | 同 DetectionData；persisted=true/report_id/chain 3 步 |
| `detectAudio(file, onProgress)` | `POST /v1/detect/audio` | form: file（仅 .wav） | 同上 |
| `detectDeepfake(file, onProgress)` | `POST /v1/detect/deepfake` | form: file（图片） | 同上；evidence.boxes 为人脸候选框 |
| `detectText(text, scene)` | `POST /v1/detect/text` | JSON {text, scene} | 同上；>10000 字符先 400 |

鉴权头：`X-Api-Key` 取自 `sessionStorage.dg_api_key`，`Authorization: Bearer` 取自 `sessionStorage.dg_token`，每次请求带 `X-Request-Id`。
失败包裹 `{code:<HTTP 状态>, message:<15 个符号名之一>, request_id, data:null, details}` → 抛 `ApiError{code,message,details,requestId,status}`。
`API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8080'`（在 `services/api.ts` 内声明 `ImportMetaEnv.VITE_API_BASE_URL`，无需改原仓库 `vite-env.d.ts`）。

## 3. 15 处假数据替换表（对齐方案 5.4）

| # | 原页:原行 | 原假数据 | 现在实现（D:/DG/web 文件:行 / 字段） | 失败态 |
|---|---|---|---|---|
| 1 | p-free_detect:174-187 | `Math.random()>0.3` 判真假 | `p-free_detect/index.tsx:185` `detectImage()`；`:230` `isReal = result!=="fake"` | 网络/接口错 → 错误卡片，不显示真假（`:757` 起） |
| 2 | 同上 | confidence 95/87 | `:232 confidenceText ← data.confidence`（页面内 `%` 格式化） | 缺失显示 `—`，`calibrated=false` 标“未校准”（`:811,821`） |
| 3 | 同上 | time `2.3s` | `:235 timeText ← (evidence.timings.total_ms/1000).toFixed(1)+"s"` | 缺失显示 `—` |
| 4 | 同上 | agents 4 | `:236 agentsText ← data.agents.length（无则 1）` | 缺失显示 `—` |
| 5 | 同上 | analysis 固定文案 | `:237 analysisText ← rationale.map(text).join("；")`（无则“无”） | 无依据 → “无” |
| 6 | p-judicial_detect:259-279 | setInterval + Math.random*15 + alert | `:301 detectBatch(... onProgress)`、`:305` XHR percent → uploadProgress | 任务行 failed + `:706 错误码{error_code}` |
| 7 | p-judicial_detect:47-110 | 5 静态 tasks / 4 静态 reports | `:84 listTasks(50)` 映射 `task_id→id, submitTime, status, report_id→reportId`；reports 由 report_id 派生 | 空列表 → “暂无任务/暂无报告” |
| 8 | p-report_detail:32-68 | 两张硬编码报告 + 默认 RG-20240115-001 | `:79 getReport(reportId,'json')`；无 query → 提示缺参；报告不存在 → “报告不存在” | 404 → 错误卡片，禁止兜底 |
| 9 | p-report_detail:506-559 | 假哈希 + 4 个固定时间戳 | `:86 setChain(chain_json)`、`:431` 逐条渲染 step/at/sha256(或 report_sha256) | 空链 → 整卡隐藏 |
| 10 | p-login:169-195 | setTimeout 无条件成功 | `:172 login()`、`:173 setToken()`（sessionStorage dg_token） | 401 → 表单错误；429 → 稍后再试；其他 → 错误码 |
| 11 | p-api_manage:135 | `data:[98.5,1.2,0.3]` | `:73 getStats(30)`；`:108 series→趋势图；`:142 success/failed→环形图` | 无数据 → 空图表 + “暂无调用”（`:487,496`） |
| 12 | p-api_manage:488,496 | 写死 98.5% / 25.6s | `:516,530 success_rate×100 / avg_latency_ms÷1000` | null → `—` |
| 13 | p-about_us:62 | “准确率提升至 99.2%” | `:62,216,356` 改为“多智能体协同检测能力上线”（三处同源文案全部清除） | — |
| 14 | p-tech_adv:724-745 | 4 个占位专利号 | `:725 ZL202310787890.4`、`:732 ZL201811198057.1`，另 2 条删除 | — |
| 15 | p-free_detect 算法集成 alert | 假成功 + 跳 API 管理 | `:216` 501 说明：仅支持平台内置算法，不接收 .py | 501 → 明确“暂不支持” |

## 4. 组件 props ↔ 后端字段对照

| 组件 | props | 后端来源字段 |
|---|---|---|
| `ImageLayer` | `original`, `overlay?`, `opacity?(=0.65)`, `blendMode?(默认 screen)`, `boxes?`, `showBoxes?`, `onSelectBox?` | `evidence.images.original.url`；叠层 `deep_heatmap.url`（screen）/ `deep_mask.url`（0.45）/ `trad_mask.url`；`evidence.boxes` |
| `EvidenceGrid` | `images`（`Record<string,{url,w,h}>`）, `keys?` | `evidence.images`：original/deep_mask/deep_heatmap/deep_overlay/trad_mask/trad_lines；标签见 `EVIDENCE_LABELS` |
| `BoxOverlay` | `boxes`（`{x,y,w,h,score,area?}` 归一化 0-1）, `onSelect?(index,box)` | `evidence.boxes`（`boxes_from_mask` 输出） |
| `MetricPanel` | `metrics?`, `rationale?` | `metrics.{s1,s2,w,divergence,stage,branch,calibrated}`（stage 中文映射见 `STAGE_ZH`）、`rationale[{code,text}]` |

组件约定：不直连 fetch、不读 sessionStorage；URL 统一经 `apiUrl()` 补 `API_BASE`（`/evidence/...` 为网关站内相对路径）。

## 5. 覆盖回原仓库的步骤

1. 备份：`copy src src.bak`（或 `git stash`）。
2. 复制（在 app 仓库根 `D:\all\2-DG\app\app\app_571097930754` 下，逐文件覆盖，勿整目录 XCOPY 以免带上 README）：
   ```powershell
   $src = "D:\DG\web\src"
   $dst = "D:\all\2-DG\app\app\app_571097930754\src"
   New-Item -ItemType Directory -Force "$dst\components" | Out-Null
   Copy-Item "$src\services\api.ts"       "$dst\services\api.ts" -Force
   Copy-Item "$src\components\*.tsx"      "$dst\components\" -Force
   Copy-Item "$src\pages\p-free_detect\index.tsx"     "$dst\pages\p-free_detect\index.tsx" -Force
   Copy-Item "$src\pages\p-judicial_detect\index.tsx" "$dst\pages\p-judicial_detect\index.tsx" -Force
   Copy-Item "$src\pages\p-report_detail\index.tsx"   "$dst\pages\p-report_detail\index.tsx" -Force
   Copy-Item "$src\pages\p-report_detail\types.ts"    "$dst\pages\p-report_detail\types.ts" -Force
   Copy-Item "$src\pages\p-login\index.tsx"           "$dst\pages\p-login\index.tsx" -Force
   Copy-Item "$src\pages\p-api_manage\index.tsx"      "$dst\pages\p-api_manage\index.tsx" -Force
   Copy-Item "$src\pages\p-api_doc\index.tsx"         "$dst\pages\p-api_doc\index.tsx" -Force
   Copy-Item "$src\pages\p-about_us\index.tsx"        "$dst\pages\p-about_us\index.tsx" -Force
   Copy-Item "$src\pages\p-tech_adv\index.tsx"        "$dst\pages\p-tech_adv\index.tsx" -Force
   ```
   注意：`styles.module.css`、`types/llm.ts`、`router/index.tsx` 等**不在本次交付内**，保持原仓库版本。
3. 配置环境变量（app 仓库根新增 `.env.local`）：`VITE_API_BASE_URL=http://127.0.0.1:8080`（网关；直连 Flask 用 `http://127.0.0.1:8081`）。
4. **重启 dev server**（`npm run dev` 或原启动方式；Vite 只在新进程读取 `VITE_*`），然后硬刷新页面。
5. 首页/报告链接已改用 `?report_id=<真实报告ID>`（旧的 `report_id=latest` 已删除）。
6. 校验（在 `D:\all\2-DG` 下）：`node D:/DG/web/scripts/verify_no_fake.mjs`。

## 6. 自测与真实输出

### 6.1 假数据残留检查（真实运行，退出码 0）

命令（仓库根 `D:\all\2-DG`）：

```
node D:/DG/web/scripts/verify_no_fake.mjs
```

真实输出：

```text
verify_no_fake: 扫描 D:\DG\web\src
扫描文件数: 14（.ts/.tsx/.js/.jsx）

计数明细：
  [PASS] Math.random            = 0  —— 检测/证据/进度路径必须为 0（真假、置信度、进度均由接口返回）
  [PASS] [98.5, 1.2, 0.3]       = 0  —— 假状态统计数组（改为 GET /v1/stats 的 success/failed）
  [PASS] api.deepguardian.com   = 0  —— 不存在的域名（改为 VITE_API_BASE_URL）
  [PASS] a1b2c3d4e5f6           = 0  —— 假文件哈希（改为 report.chain_json 的 sha256）
  [PASS] RG-20240115            = 0  —— 假报告编号（改为 URL report_id + GET /v1/report/{id}）
  [PASS] setInterval(          （仅指定页） = 0  —— 仅统计 p-judicial_detect 页（假进度已改 XHR onprogress + setTimeout 轮询）
  [PASS] 99.2%                  = 0  —— 准确率宣称（about_us 已删除）
  [PASS] 四模态 501 文案             = 0  —— 音频/视频/文本/深度伪造已实装（基线，未校准）；页面不得再写“规划中/暂不支持”（自定义算法/PDF 除外）
  [PASS] 自由检测页假历史              （仅指定页） = 0  —— 历史表改为 GET /v1/tasks（方案 5.4 之外新清零项）

必须为 0 的检查清单：
  PASS  Math.random = 0
  PASS  [98.5, 1.2, 0.3] = 0
  PASS  api.deepguardian.com = 0
  PASS  a1b2c3d4e5f6 = 0
  PASS  RG-20240115 = 0
  PASS  setInterval(（仅指定页） = 0
  PASS  99.2% = 0
  PASS  四模态 501 文案 = 0
  PASS  自由检测页假历史（仅指定页） = 0

结果: PASS（全部检查为 0）
```

### 6.2 TSX 语法解析（额外自测，非 tsc）

本机无 npm registry，但 app 仓库自带 `node_modules`（junction 复用，未改原仓库），2026-11-29 已跑通 `tsc`/`vite build`（第 8 节）。当时（无 node_modules 前）用 DSH 自带的 esbuild（`C:\Users\admin\.dsh\profiles\desktop\node_modules\@esbuild\win32-x64\esbuild.exe`）
对 `D:/DG/web/src` 全部 14 个 .ts/.tsx 做 `--jsx=automatic` 语法解析：

```text
SYNTAX_FAILURES=0  FILES=14
```

这只证明“能被 TS/JSX 解析器解析”，**不等于类型正确**（未做 `tsc -b`）。

## 7. 未验证项 / 待核查清单（必读）

1. **未做 TypeScript 类型检查**：无 `node_modules`、无 `typescript` 包，`tsc -b` 未运行。覆盖回原仓库后请先跑 `npm run build`（= `tsc -b && vite build`），重点看：`ImportMetaEnv.VITE_API_BASE_URL` 合并、React 19 类型、`window.Chart` 的 `any` 用法。
2. **未在浏览器跑过**：上传→检测→证据图/框/指标、批量进度、报告页 404、登录 401/429、统计空态均未做端到端点击验证。
3. **后端联调未做**：依赖 lead 的 `python D:/DG/scripts/smoke.py` 与网关（:8080）；CORS/凭据未确认（前端从 `http://localhost:5173` 访问 `:8080` 需要网关放行）。
   另外 `/v1/detect/*` 后端默认 `require_key=True`：**未登录且 sessionStorage 无 `dg_api_key` 时检测会返回 401**，页面按“错误卡片、不显示真假”处理。演示前需先登录（`dg_token`）或在控制台 `sessionStorage.setItem('dg_api_key','dgk_...')`。
4. **仍保留的静态展示数据（不在方案 5.4 的 15 点内，未替换）**：`p-api_manage` 的密钥表格 3 行（API_KEY_001..003）、调用日志表格 3 行、预警阈值默认值、密钥生成/删除仍走原 `alert`；`p-api_doc` 的 Python/JS 示例除基地址外为示意；`p-about_us` 的“50万+ 检测次数 / 100+ 合作伙伴”与新闻内容、`p-tech_adv` 的其余性能指标（2-5 秒、开源 star 数）、`p-report_detail` 的“下载 PDF/HTML”提示仍为占位。**这些是文档/营销文案，不是检测结论**；如需一并清零需另开任务（`listKeys/getStats/logs` 已具备接口，页面表格尚未接）。
5. **音频/视频/文本/深度伪造**：2026-11-29 起后端均为基线实现（非 501），前端已在 free/judicial 两页接线并展示 metrics/rationale（非图像无证据图）；custom 仍 501。
6. **司法页删除/复核**：后端无 `DELETE /v1/task`、复核走 `/objection` 但页面仍是“提示 + 跳转”，未真正提交；删除只从本地列表移除并在页面明示。
7. **报告 HTML/PDF 下载**：HTML 按钮已接 `getReport(id,'html')` 并 Blob 另存；PDF 后端 501（X-16），按钮明确提示“未启用（请下载 HTML 或打印为 PDF）”。
8. **api_key 写入点**：`sessionStorage.dg_api_key` 由 `api.setApiKey()` 提供，但本次未接“密钥管理页生成后写入”的交互（`createKey` 已封装）；当前检测请求只带 Bearer（登录后），与后端“X-Api-Key 或 Bearer”契约一致。
9. `p-report_detail` 的旧“详细分析/专家复核”假卡片已整段删除（改为 report 段驱动的证据图 + 指标 + 真实 chain_json）；四模态报告无图，显示“报告未包含原图证据”属预期。
10. **多模态前端未构建验证**：本次只做 esbuild 语法解析（14 文件 0 失败）+ no-fake（9/9）；
    `tsc -b`/`vite build`/浏览器点击均未做，原因同第 1/2 条（无 node_modules）。

## 8. 契约偏差与说明

- 15 个错误符号名、响应包裹、字段名均按 `D:/DG/docs/CONTRACT.md` 4.12 / 6 与 `D:/DG/inference/api/*.py` 现行实现，不引用不存在的 `api.deepguardian.com`。
- `getReport` 单方法返回 `ReportPayload | string`（format=json 解析包裹；html 直出文本），未拆成两个方法。
- `detectText` 是任务方法清单外的第 12 个方法（文本标签页必须打到 `/v1/detect/text`）；四模态均返回 `persisted=true`/`report_id`，前端据此显示“查看报告”。
- `getStats(range)` 接受 `30` 或 `"30d"`，统一发 `?range=30d`（后端 `rstrip("d")`）。
- `api.ts` 内用 `declare global { interface ImportMetaEnv }` 扩展环境变量类型，避免改原仓库 `src/vite-env.d.ts`。

## 8. 构建与同源托管（2026-11-29 实测）

本机已用 app 仓库现成的 `node_modules`（junction 复用，未改原仓库）完成构建，产物随仓库提供在 `web/dist`：

```powershell
# 1) 复制 app 仓库到临时构建目录（排除 node_modules），junction 复用依赖
robocopy D:\all\2-DG\app\app\app_571097930754 D:\DG\var\web_build /E /XD node_modules .git
New-Item -ItemType Junction -Path D:\DG\var\web_build\node_modules -Target D:\all\2-DG\app\app\app_571097930754\node_modules

# 2) 用本目录的 src 覆盖（组件/页面/services）
Copy-Item D:\DG\web\src\* D:\DG\var\web_build\src\ -Recurse -Force

# 3) 类型检查 + 构建（same-origin：请求走相对 /v1）
$env:VITE_API_BASE_URL="same-origin"
node node_modules/typescript/bin/tsc -p tsconfig.app.json --noEmit --noUnusedLocals false --noUnusedParameters false
node node_modules/vite/bin/vite.js build

# 4) 产物放到 DG/web/dist，由网关 :8080 同源托管
Copy-Item D:\DG\var\web_build\dist D:\DG\web\dist -Recurse
node D:\DG\web\scripts\verify_dist.mjs
```

结果（真实输出）：tsc exit 0；vite build 13.90s，247 modules，入口 `index-BN8P3Z6M.js` 767.61 kB（gzip 191.99 kB）、CSS 126.64 kB；`verify_dist.mjs` PASS。
构建目录里的上游类型问题（`p-enterprise_consult` 的 FormErrors 索引签名、未使用变量）已在**构建副本**内修正，未改原 app 仓库。
仍未验证：浏览器点击走查（无浏览器自动化）、生产 HTTPS 域名下的接口基址（`VITE_API_BASE_URL=same-origin` 已免域名）。

## 9. 构建（2026-11-30 起：DG/web/src 为单一源）

改版后不再逐文件覆盖：**改 DG/web/src，跑一条命令构建**；不要改 app 仓库里的源码（它只是构建工作区，会被 /MIR 同步覆盖）。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File D:\DG\web\scripts\build_web.ps1
```

脚本做的事：DG/web/src →(MIR)→ app/src → tsc -b → vite build（VITE_API_BASE_URL=same-origin）→ 产物 MIR 到 DG/web/dist → verify_dist.mjs + verify_no_fake.mjs 双门禁。

要点：

- 2026-11-30 已把 app 仓库全部页面/CSS Modules/router/services 纳入 DG/web/src（此前只有 9 页覆盖层），并清零 tsc 基线错误（未使用变量、FormErrors 索引签名、Math.random 验证码改 crypto.getRandomValues）。
- 设计规范见 web/DESIGN.md；已重设计页：p-home、p-tech_adv。
- 前端源码若在 app 仓库单独改动，会被下一次构建覆盖——这是有意为之。
