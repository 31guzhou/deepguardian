# DeepGuardian（DG）

**B 线「明鉴秋毫」+ A 线 DeepGuardian 的推理服务、网关、前端与评测实现。**

本仓库把两条技术线落成一套可运行代码：单图双通道（MVSS-Net + ResFCN / 传统取证）证据级仲裁、
CRAF 统一取证引擎（稀疏 K1–K4 / 稠密 K5 / 块级 K6+条件项 Q / 生成判据 G1–G5）、多模态基线智能体、
REST 与内网接口、Express 网关（含零依赖等价实现）、MySQL/Redis/S3 兼容对象存储（本机已实跑）、报告哈希存证链、内容溯源证据（来源线索+感知哈希）、异议处置闭环，
以及接真后的前端页面。可本机验证的链路均已跑通；未标定项与未验证项见第 7、9 节。

> **2026-12-05 复核**：单测计数已按实跑更新（493 + 25）；复核发现的**代码缺陷与文档漂移**逐条登记在第 11 节，
> 本轮**只改文档、未改代码**，登记项在修复前不得对外宣称为正常。

> **仓库定位（重要）**
>
> - 这是一个**实现层仓库**，不是模型权重/数据集仓库：1.57 GB 预训练权重、原模型代码、4 组 GT 样例、
>   前端原仓库均在外部只读目录，通过 `DG_LEGACY_ROOT` 桥接，不复制进本仓库。
> - 没有外部资产时，图像深度通道会如实降级（传统通道可用则出 trad-only 结果，两路都不可用则 503）；
>   接口联调可用 `DG_DEEP_BACKEND=stub` / `DG_TRAD_BACKEND=stub`，响应会标注 `backend=stub`。
> - 多模态（video/audio/text/deepfake）与生成判据族是可复现的**基线规则**，阈值未标定（`calibrated=false`），
>   **不代表准确率**。
> - 本仓库为私有仓库，未附带开源许可证；未经授权不得外传或商用。

## 1. 能力一览

| 能力 | 状态 | 说明 |
|---|---|---|
| 单图检测 `POST /v1/detect/image` | 已实现 | 双通道并行 + A1–A5 证据级仲裁 + 六件套证据 + 报告落库/存证链（4 步） |
| 批量检测 `POST /v1/detect/batch` | 已实现 | ≤50 文件、202 + batch_id/task_ids、worker 消费、回调 1s/10s/60s 重试 |
| 深度伪造 `POST /v1/detect/deepfake` | 基线 | 肤色人脸候选 + 高通残差/8×8 块效应/色度高取证；无 deepfake 模型 |
| 视频 `POST /v1/detect/video` | 基线 | 1fps 最多 6 帧，逐帧复用图像双通道 + 仲裁；“任一帧 fake 即 fake” |
| 音频 `POST /v1/detect/audio` | 基线 | 仅 WAV PCM；STFT 相似矩阵找重复段 + 能量突变找拼接；只分析前 8 秒 |
| 文本 `POST /v1/detect/text` | 基线 | 字符 n-gram 远端重复段（复制粘贴型） |
| AIGC 判据族 `POST /v1/detect/aigc` | 实验（只产证据） | G1–G5 五判据，按材料类型（natural/document）筛选；全部 `fuse_weight=null`，**只上报、不进融合、不给结论** |
| 任务/报告/异议/统计/密钥 | 已实现 | `/v1/task(s)`、`/v1/report`（json/html）、`/v1/objection`（受理/列表/详情/处置）、`/v1/trace`、`/v1/stats`、`/v1/keys`、`/v1/logs` |
| 网关 | 已实现 | 40 条路由 + 零依赖 `server.js` 等价运行器；限流/体积/路径穿越/身份头白名单；未装 express 时自动回落 |
| 存储 | 双实现 | MySQL 7 表 / Redis 6 键 + Memory 兜底；本机已用 MySQL 8.0.43 + Redis 8.12 实跑（Windows 原生二进制）；对象桶经 S3 兼容网关（SeaweedFS）双写，MinIO 客户端按 S3 协议工作 |
| 前端 | 仓库内构建（v2 架构） | 17 条路由 / 页面全部 ≤250 行 / widgets+entities+claims 分层；`web/` 自带 package.json+vite+ESLint+Vitest+Playwright，**dist 不入库**（先 `npm ci && npm run build`）；营销与表单页仍有本地伪造流程，见第 11 节 |

## 2. 架构与数据流

```text
浏览器 (同一端口 :8080，前端 dist 由网关托管)
        │  X-Api-Key 或 Bearer；页面与 /v1 同源，无 CORS
        ▼
Express / 零依赖网关 (:8080)  ── 体积/路径/限流/身份头白名单 ──►  Flask 推理服务 (:8081)
        │                                          │
        │                                          ├─ orchestrator/pipeline
        │                                          │    ├─ CRAF 装配：K6(Q) → 路由 R0-R8 → 稀疏 K1-K4
        │                                          │    │              → 稠密 K5（按计划）→ 生成判据 G1-G5
        │                                          │    ├─ deep 通道 (MVSS-Net+ResFCN, 512×512, GPU 锁)
        │                                          │    ├─ traditional 通道 (SIFT→G2NN→tendency→
        │                                          │    │    spectral→RANSAC→ZNCC→evidence)
        │                                          │    ├─ arbiter (B03 A1-A5 / N 源 fuse_n / v2 旁路)
        │                                          │    ├─ evidence 六件套 PNG + boxes（图像；多模态无证据图）
        │                                          │    ├─ 多模态 agents (video/audio/text/deepfake)
        │                                          │    └─ report/chain/evidence_file 落库
        │                                          └─ store: MySQL 7 表 / Redis 6 键（本机实跑；对象桶 S3 兼容）
        ▼
报告 / 证据图 / 回调 (HMAC 签名)
```

接口契约、15 个错误符号名与字段约定见 [docs/CONTRACT.md](docs/CONTRACT.md)、[docs/API.md](docs/API.md)；
CRAF 的模块划分、参数来源表与实现偏差见 [docs/CRAF_DESIGN.md](docs/CRAF_DESIGN.md)。

## 2.5 生态五仓（2026-12-06 起）

分仓已落地：本仓是 **service**（平台/网关/存储/鉴权），算法内核与前端/交付/评测各有独立仓与独立版本轴。
治理真源在 `31guzhou/deepguardian-docs`（`ECOSYSTEM.md` 宪法 + `adr/`），本仓不再重复裁决。

| 仓 | 职责 | 发布物 | 本仓怎么用它 |
|---|---|---|---|
| `31guzhou/deepguardian`（本仓） | API/队列/事务/迁移/网关/契约源 | 镜像 `dg-*-1.0.0`、契约 `@dg/contracts` | — |
| `31guzhou/deepguardian-core` | 仲裁/路由/指标/渲染/复验（零 I/O） | `dg-core`、`dg-verify` wheel | 镜像 `pip install`，不再 COPY 算法源 |
| `31guzhou/deepguardian-web` | 前端控制台 | `web-1.0.x` bundle + sha256 | 交付由 deploy 打包 |
| `31guzhou/deepguardian-deploy` | compose/BOM/离线包/升级回滚 | `dg-release-<ver>` + `release-manifest.json` | 交付形态与版本真源 |
| `31guzhou/deepguardian-bench` | 评测/标定（可选仓） | `bench-0.1.0` | 装 `dg-core` wheel 复现 |

落地过程、验证证据与未做项：**[docs/SPLIT_WORKLOG.md](docs/SPLIT_WORKLOG.md)**；方案档案：[docs/REPO_SPLIT.md](docs/REPO_SPLIT.md)。

## 3. 目录结构

```text
config/        config.yaml（文档值/自定值/待标定值分开标注）、scenes.yaml（4 场景）
docs/          CONTRACT / API / DEPLOY / HANDOVER / WORKLOG / BACKEND_WORKLOG / MULTIMODAL / PARAMS_E01 /
               ACCEPTANCE / VERIFICATION / CAPABILITIES / CRAF_DESIGN / CRAF_PROGRESS / TECH_V2_UNIFIED /
               FUSION_V2 / AIGC_PREDICATES / BACKEND_V2 / ARCHITECTURE_DELTA / MIGRATION_POLICY / FLAGS /
               TRUST / FRONTEND / FRONTEND_V2 / FRONTEND_BUILD / FRONTEND_SUMMARY / FRONTEND_COMPONENTS / CI
deploy/        docker-compose.yml（MySQL 8 / Redis 7 / MinIO + 建桶；本机无 Docker，改用原生二进制）
inference/     Flask 推理服务、仲裁、证据、存储、鉴权、指标、单测
inference/channels/      深度/传统(K1-K4)/稠密(K5)/块级(K6+Q)/生成判据(G1-G5) 五个通道
inference/orchestrator/  pipeline + CRAF 装配(craf.py) + 路由(routing.py) + 多模态路由 + 回调
gateway/       40 条路由的网关（index.js 自动选择真 Express 或零依赖实现）
bench/         通道评测 / 内核评测 / 消融 / 合成集 / 决策表 / 结果（append-only CSV）
web/           前端（package.json + vite/tsconfig + ESLint 边界 + Vitest + 体积预算；dist 为构建产物，不再入库）
scripts/       smoke / http_e2e / env_check / init_db / migrate_db / measure_trad_baseline / verify_all / start_all /
               check_migrations / check_schema / rebuild_projection / replay_events / replay_outbox / replay_run /
               check_ledger / check_worm / rotate_key / webhook_sink / publish_pubkey / db_roles.sql / dg_verify /
               demo_proof / fetch_independent_models
var/           运行时数据（upload/evidence/objects），已 gitignore
```

## 4. 快速开始

### 4.1 环境

- Python 3.10+（本机 3.12.14，Flask 3）
- Node.js 18+（本机 24.21；网关零依赖可跑）
- 可选：MySQL 8、Redis 7、S3 兼容对象存储（本机已接；无服务时自动回退 Memory/本地对象存储）
- 可选：NVIDIA GPU + torch（真实深度前向）；`opencv-python-headless` 用于传统/块级通道

### 4.2 安装

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r inference/requirements.txt
```

仅做接口联调（无 torch/CUDA/cv2）：

```powershell
$env:DG_DEEP_BACKEND="stub"; $env:DG_TRAD_BACKEND="stub"
$env:DG_ALLOW_STUB="true";  $env:DG_TRAD_ALLOW_STUB="true"
$env:DG_REDIS_ENABLED="false"; $env:DG_STORE_DRIVER="memory"
```

### 4.3 外部资产（可选，图像深度通道需要）

把 `DG_LEGACY_ROOT` 指向现有 ImageTampering 仓库（只读，不复制）：

```powershell
$env:DG_LEGACY_ROOT="D:/all/2-DG/ImageTampering/ImageTampering"
```

`python scripts/env_check.py` 会检查权重 4 件、代码路径与 sha256；`python -m inference.app --check-assets` 缺资产时 exit 2。

### 4.4 启动（两个进程即可；前端同源）

```powershell
# 0) 建 venv 并装依赖（含真实 torch cu128 wheel + cv2）；前端先构建（dist 不再入库）
python -m venv .venv; .venv\Scripts\pip install -r inference/requirements.txt
cd web; npm ci; npm run build; cd ..

# 1) 推理服务 :8081（DG/.env 里 DG_DEEP_BACKEND=torch、DG_DEVICE=cuda）
.venv\Scripts\python -m inference.app

# 2) 网关 :8080：同一端口既出 web/dist 页面，又反代 /v1（无 express 依赖时自动回落零依赖实现）
node gateway/src/index.js
```

打开 <http://127.0.0.1:8080> 即可：页面与 /v1 同源，不需要 5173、不需要 CORS。
一键启动会读取 `DG/.env`（venv python 优先）：`powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1`。

批量任务另起 worker：`python -m inference.worker`（需要 Redis 共享队列；内存驱动下任务会停在 pending）。依赖服务可用 Docker：
`docker compose -f deploy/docker-compose.yml --env-file deploy/.env up -d`，再 `python scripts/init_db.py --create-db`。

### 4.5 验证

```bash
python -m compileall -q inference scripts bench
python -m unittest discover -s inference/tests -t .   # 580 tests, OK (skipped=10)
python -m unittest discover -s bench/tests -t .       # 25 tests, OK (skipped=3)
python scripts/smoke.py                               # 40/40（Flask test client，stub 后端）
python scripts/http_e2e.py                            # 35/35（需先起 8081/8080；含 CRAF 字段/evidence_graph/legacy 契约）
node --test gateway/test/                             # 47/47（含同源托管 8 项）
node web/scripts/verify_no_fake.mjs                   # 9/9（前端假数据/过时口径清零；只覆盖 9 个模式，见第 11 节）
powershell -ExecutionPolicy Bypass -File scripts/verify_all.ps1   # 全量回归 + 重生成 VERIFICATION.md
```

## 5. 接口速览

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/upload` | 现行兼容路由，**只回 `{"url": ...}`** |
| POST | `/upload_pro` | 单请求双通道 + 六件套 + 仲裁，不落库（演示用） |
| POST | `/v1/detect/image` | 单图同步检测（≤10 MB），返回 report_id/证据/指标 |
| POST | `/v1/detect/batch` | 批量 202 + task_ids，回调可选 |
| POST | `/v1/detect/{video,audio,text,deepfake}` | 四模态基线检测（已落库，报告链 3 步） |
| POST | `/v1/detect/aigc` | AIGC 判据证据端点：只回判据证据、不给结论、不建任务不存证；`generated.enabled=false` 时返回空证据而不报错 |
| GET | `/v1/task/{id}`、`/v1/tasks` | 任务状态/列表（列表按 limit 截断，无服务端分页） |
| GET | `/v1/report/{id}?format=json`（或 `format=html`） | 报告与存证链（PDF 501，X-16） |
| POST | `/v1/objection`（受理）、`/v1/objection/:id`（处置，admin）、`/v1/trace`、`/v1/auth/login`、`/v1/auth/refresh` | 异议全流程、内容溯源、JWT 登录/续期（HS256） |
| GET | `/v1/keys`、`/v1/keys/{id}`、`/v1/stats`、`/v1/logs` | 密钥/统计/审计（**admin**；响应不含 key_hash） |
| GET | `/v1/agent/capabilities` | 五模态状态 + maturity=baseline_uncalibrated + 生成判据状态 |
| GET | `/healthz`、`/readyz`、`/metrics` | 存活恒 200（降级看 body）/ 就绪失败 503 / Prometheus 文本（内网 8081） |
| — | `/internal/*` | 网关专用，X-Internal-Token 保护；就地认证，租户头必须与认证一致 |

鉴权：`X-Api-Key`（`dgk_...`，服务端只存 sha256）或 `Authorization: Bearer <JWT>`；
角色 viewer < editor < admin；配额/限流 429。详见 [docs/API.md](docs/API.md)。

前端两种用法：
1. **同源托管（推荐，已跑通）**：`web/dist` 由网关 :8080 直接出页面，构建时 `VITE_API_BASE_URL=same-origin`，请求走相对路径 `/v1`；
2. **开发态**：把 `web/src` 覆盖回原 app 仓库，`VITE_API_BASE_URL=http://127.0.0.1:8080`，跑 `:5173` 跨域开发。
逐文件清单、构建命令与未验证项见 [web/README.md](web/README.md)（**`D:\DG\web` 自身不含 package.json/vite 配置，不能独立构建**）。

## 6. 参数口径

- **文档给定值（不得擅改）**：深度融合 0.7/0.3；s1 系数 0.6/0.4；s2 系数 0.65/0.35；
  权重区间 0.15–0.80 对应 5–30 对；分歧阈值 0.20/0.45；冲突先验 ≥10 对；τ=0.5；L=13；α=5；
  图片/音频/视频上限 10/50/200 MB；批量 50；文本 10000 字符；请求上限 500 MB；月度配额 10000。
- **E01 参数族（已进配置）**：τ=500、w=12、D_dis=200、Ts=5、**Φ=0.05**（0.5 为早期版本值，已按 JVCI2026 终版校正）、
  σ=0.2、ZNCC 5×5/0.55、ξ=20、s=3000/max(M,N)；来源与“500 维不是 12 维”的纠偏见 [docs/PARAMS_E01.md](docs/PARAMS_E01.md)。
- **CRAF 新增参数**：K2–K6 与路由阈值集中在 `config.yaml` 的 `kernels.* / routing.* / dense.* / blocks.* / quality.*`，
  每项在注释里标“论文原值 / 自定 / 待标定”；内核运行时把实参快照写回 `params_used`（含 `*_source`）。
- **融合层 v2（S1–S5）默认关闭**：`fusion_v2.enabled=false`，开启后只在 `extras.fusion_v2` 上报，不改裁决；
  D-S 冲突量 K 与手调 |s1−s2| 三段分级的穷举一致率 0.4943（35 280 格），见 [docs/FUSION_V2.md](docs/FUSION_V2.md)。
- **调度中枢（A 线编排，非检测能力）**：`orchestrator.planning.*` 控制材料分解、预算、重试/降级/截断/升级；
  响应带 `data.orchestration`（计划指纹 + 逐步轨迹）。超时是**协作式**（步边界检查，不能抢占推理），
  升级只对视频（2fps/12 帧加密抽样），图像上采样仍由 CRAF R0 内部做。见 [docs/MULTIMODAL.md](docs/MULTIMODAL.md) §7。
- **跨模态仲裁（报告态）**：`arbiter/crossmodal.py` 做证据族记账（同族只算一次）、Platt 标定归一
  （`arbiter/calib_cross.py`：每类 ≥50、必须带标定集指纹，标定集 AUC≤0.6 的源拒绝建表）与冲突策略
  （分歧 → human_review）。已入库 3 张表（`calib/crossmodal/`）：`face_vit`（公开人脸集 n=200，AUC .998，
  可能与模型训练集重叠）、`av_sync` / `video_temporal`（**合成协议** n=160）→ 带音轨视频可算出
  `fused_p`、`status ∈ agree/conflict`；但 `mode=report_only`，**裁决不覆盖单路结论**（applied=false）。
  `image_channel` 无篡改标注集、`audio_ssl` 在 ASVspoof 域外 AUC .50 → 两者都未标定；不得宣称“跨模态交叉验证已实现”。
  见 [docs/MULTIMODAL.md](docs/MULTIMODAL.md) §8/§10/§11。
- **独立证据族（模型层）**：`channels/independent/` 三路只吃原始像素/波形、不消费图像通道输出——
  人脸 ViT（virtus, MIT）、音频 wav2vec2（Apache-2.0）、视频时序 RAFT（BSD-3 系）；权重在仓库外
  （`scripts/fetch_independent_models.py` 可下载/检查），缺失即 `unavailable` 且不静默降级为启发式。
- **仍待标定**：深度掩膜/峰值阈值、对比度/边缘/SIFT、RANSAC、多模态各阈值、路由与块级阈值等；`config/config.yaml`
  中标 `待标定` 的项都不得当作文档值，也不得据此宣称准确率。

## 7. 验证状态（本机真实输出）

| 项 | 结果 |
|---|---|
| unittest | 580 tests, OK (skipped=10) |
| bench unittest | 25 tests, OK (skipped=3) |
| smoke | 40/40（stub 后端；六件套/仲裁/报告链/四模态落库） |
| HTTP e2e（经网关） | 35/35（含 readyz/metrics、P0-0 旁路回归、音频落库链、50 文件批量、20 次 /upload、CRAF 三源/evidence_graph 与 legacy 契约） |
| gateway `node --test` | 47/47（40 条路由）；含同源托管静态层 8 项 |
| 前端 no-fake | 9/9 计数为 0；仅覆盖 9 个固定模式（见第 11 节盲区） |
| 真实 cv2 传统通道 | 4 图跑通（E01 参数族），trad_only macro F1=0.0981，**未标定、无统计效力** |
| 真实 GPU 双模型前向 | 预热 1597 ms、单图深度前向 48 ms、warm 端到端 386 ms；8 并发 P50 2383 / P95 2748 ms（单卡串行） |
| 融合层 v2 A/B（合成金融单据） | 2 源 AUC：noisy-OR 0.5896 / D-S 0.6174（+0.028，**统计不显著**）；n=120（30 clean + 90 fake） |
| `verify_all.ps1` | 14 段 EXIT 0，原始输出见 [docs/VERIFICATION.md](docs/VERIFICATION.md)；（第 12 段在 8081 未监听时会跳过，第 10 段在 DB 未备份好时返回 2） |
| 迁移门禁 | `check_migrations.py` exit 0；`test_migration_policy` 4 tests（forward-only / `-- dg:contract`） |

> 2026-12-05 合入主线前端 v2（37 提交）后网关 40 条路由（新增 `/v1/client-error`），前端改仓库内构建、dist 不入库；
> 2026-12-05 v2.3 新增 33 项单测（证据链写者门/快照审计 5、多公钥 2、真库 2、治理面 7、密钥轮换 4、检测重放 6、WORM 7），
> 并全量重跑 inference（580）与 bench（25）；网关 39 条路由（新增治理面 3 条）。
>
> 2026-12-05 本轮（v2.2）新增 11 项单测（跨主机对象回退 4 / 投影 ledger_seq 2 / 消费者灰度与在飞队列 2 / MySQL 真库 3），
> 并全量重跑 inference（547）与 bench（25）；MySQL 8.0.43 / Redis 8.12 / SeaweedFS S3 三件套实跑记录见第 9 节。
>
> 2026-12-05 上一轮新增 13 项单测（内容溯源 9 / 异议闭环 4），并全量重跑 inference（468）与 bench（25）。

## 8. 设计取舍

- `/upload` 保持现行契约（只回 `{url}`），4 个结果字段由 `/upload_pro` 与 `/v1/detect/image` 承接。
- 回调投递在 Python worker（HMAC-SHA256 + 1s/10s/60s + SSRF 拦截），网关不重复投递。
- 图像报告存证链 4 步（ingest→detect→arbiter→report）；四模态 3 步（无 arbiter），非图像无六件套证据图。
- 抢不到跨进程 GPU 锁时按“深度通道降级”处理，两路都不可用才 503；锁后端异常时 fail-closed。
- 结果缓存 `dg:res` 默认关闭；命中时返回首次报告并标 `cached=true`。
- CRAF 只在**传统后端为 cv2** 时接管主流程；stub 模式走 legacy 两通路，既有契约不被真实 SIFT 破坏。
- 块级通道 K6 同时是条件项 Q 的唯一来源；Q 不可信（status≠ok 或 confidence 不足）时路由 R2–R8 全部不生效，
  退回固定阈值并在 `plan.degraded_reason=q_low_conf` 标注。
- 稠密通道 K5 与生成判据族默认关闭；K5 命中路由（R6/R7）时仍会被 `dense.enabled=false` 的 K5-OFF 规则覆盖，
  属预期行为（`plan.reasons` 会写明原因）。
- 未标定判据（含全部 G1–G5）一律 `report_only`：只上报 score/理由，不参与仲裁求和。

## 9. 已知限制与未验证项

1. **真实前向已在本机跑通（2026-11-29）**：venv 装 torch 2.11.0+cu128（RTX 5060 / sm_120），数字见第 7 节；
   420 组网格扫描仍未跑，`bench/results/` 下也无 `scan.json`。
2. **无外部数据集**：MICC-F600/FAU/GRIP 标定未做；多模态无标注集；生成判据只在 GenImage 子集上做过
   每类 80 / 150 / holdout 60 的观察（7 生成器，SD14 缺），`calibrated=false`，不得宣称准确率。
3. **本机存储已实跑（2026-12-05）**：MySQL 8.0.43 / Redis 8.12 / SeaweedFS S3 网关三件套以原生二进制跑通，
   检测结果在进程重启后仍可读；MinIO 服务端本身未验证（官方 Windows 二进制已不可得），对象桶按 S3 协议接线。
4. **真 Express 4 依赖未装**（零依赖实现已跑）；前端已完成 `tsc` 与 `vite build`（关键组件带 `// @ts-nocheck`，
   tsc 通过不等于类型安全），产物由网关 :8080 同源托管，**浏览器点击走查仍未做**。
5. **PDF 导出**（X-16）与**自定义算法上传**（X-09）明确 501（历史文档曾承诺 `/v1/algorithm/custom`，
   该承诺已于 2026-12-05 删除；网关与 Flask 均无此路由，调用得到 404）。
6. video 帧抽样参数未定（X-14），现取 1fps/最多 6 帧以适配 120s 超时；不是视频级模型。
7. 配置内 `dg-*-dev-change-me` 类默认口令/密钥仅供开发联调，部署前必须通过环境变量/配置覆盖；
   生产由门禁强制拒绝启动（`DG_ENV=prod` / `python -m inference.app --check-prod`，规则 A-01–A-14 见 docs/DEPLOY.md §5.1）。
8. **判据标定表与配置路径不一致**：`config.yaml` 的 `generated.calib_dir` 指向 `./var/calib/generated`（当前不存在），
   实际标定表在 `D:\data\calib\{genimage,fin_docs}\*.json`，且 `generated.calib_dir` **没有对应的 `DG_*` 环境变量**，
   只能改配置文件；默认部署下所有判据恒为 `report_only`。
9. **L4 跨模态一致性（`agents/av_sync.py`）未挂路由**：函数与单测齐全，但没有任何 API/pipeline 调用点；
   `model` 后端只在自建合成 A/V 上训练过，未用真实视频训练。
10. **多实例语义未实跑**：`app.instances>1` 时要求 MySQL+Redis（启动断言），本机单副本已验证；
    双副本下的配额放大与队列竞争未实跑，配额在无共享存储时 fail-open、限流后端故障时退化为进程内分钟桶。

## 10. 文档索引

- [docs/CONTRACT.md](docs/CONTRACT.md) —— 接口契约（字段/错误/边界）
- [docs/API.md](docs/API.md) —— 对外接口、错误码、多模态与 CRAF 附加字段
- [docs/DEPLOY.md](docs/DEPLOY.md) —— 部署与启动、服务依赖、生产检查表、迁移顺序、就绪/指标
- [docs/CAPABILITIES.md](docs/CAPABILITIES.md) —— 能力三态矩阵（mounted/experimental/unsupported）
- [docs/CRAF_DESIGN.md](docs/CRAF_DESIGN.md) —— 统一取证引擎工程规格（模块/签名/参数来源/§11 实现偏差）
- [docs/CRAF_PROGRESS.md](docs/CRAF_PROGRESS.md) —— 实施进度台账与已知缺陷编号（B1–B9）
- [docs/HANDOVER.md](docs/HANDOVER.md) —— 后端交接：现状、未做 P0–P2、回滚、下一步
- [docs/BACKEND_WORKLOG.md](docs/BACKEND_WORKLOG.md) —— 后端工作日志（append-only）
- [docs/SPLIT_WORKLOG.md](docs/SPLIT_WORKLOG.md) —— 分仓落地日志（W0–W5、验证证据、未做项、下一步命令）
- [docs/REPO_SPLIT.md](docs/REPO_SPLIT.md) —— 分仓方案档案（判据/测量/开源对照/迁移命令）
- [docs/BACKEND_V2.md](docs/BACKEND_V2.md) —— 后端 v2/v2.1 设计与实施状态
- [docs/ARCHITECTURE_DELTA.md](docs/ARCHITECTURE_DELTA.md) —— 目标架构 vs 现状对照
- [docs/MIGRATION_POLICY.md](docs/MIGRATION_POLICY.md) —— forward-only / 三版本删列 / 弃用双坐标
- [docs/FLAGS.md](docs/FLAGS.md) —— feature flag 登记与灰度规则
- [docs/TRUST.md](docs/TRUST.md) —— 检查点公钥信任锚与轮换
- [docs/TECH_V2_UNIFIED.md](docs/TECH_V2_UNIFIED.md) —— 技术描述与“可以说/不能说”口径
- [docs/AIGC_PREDICATES.md](docs/AIGC_PREDICATES.md) —— 生成判据 G1–G5 的方法、实测与边界
- [docs/FUSION_V2.md](docs/FUSION_V2.md) —— 融合层升级（p 值合成 / copula / D-S / 决策表 / 定理），默认关闭
- [inference/store/migrations/README.md](inference/store/migrations/README.md) —— schema 迁移顺序与回滚
- [docs/MULTIMODAL.md](docs/MULTIMODAL.md) —— 四模态方法与边界
- [docs/FRONTEND.md](docs/FRONTEND.md) —— 前端目标态架构设计（分层/状态/契约/测试/迁移，**设计稿未实施**）
- [docs/FRONTEND_V2.md](docs/FRONTEND_V2.md) —— 前端架构 v2 重构方案（不变量/契约生成/口径门控/六波迁移，**W0–W5 已实施、W6 部分**）
- [docs/FRONTEND_BUILD.md](docs/FRONTEND_BUILD.md) —— 前端实施设计文档（W0 基线/实测数字/偏差/门禁，**随代码同步**）
- [docs/FRONTEND_SUMMARY.md](docs/FRONTEND_SUMMARY.md) —— 前端 v2 一页摘要（做了什么/数字/缺口）
- [docs/WORKLOG.md](docs/WORKLOG.md) —— 2026-12-05 工作日志（时间线/决策/踩坑/验证）
- [docs/CI.md](docs/CI.md) —— 前端 CI 等价方案（workflow YAML + 本地脚本；未接 GitHub Actions 的原因）
- [docs/PARAMS_E01.md](docs/PARAMS_E01.md) —— E01 参数取证与落地状态
- [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) —— P0–P8 判据逐条结论
- [docs/VERIFICATION.md](docs/VERIFICATION.md) —— 验收原始输出（脚本自动生成）
- [docs/REVIEW_2026-12-05.md](docs/REVIEW_2026-12-05.md) —— 全项目复核（能力/缺陷/控制面 vs 接线/密钥漂移实测）
- [docs/REPO_SPLIT.md](docs/REPO_SPLIT.md) —— **分仓完整方案**：判据与测绘、5 仓设计、独立迭代与 BOM、契约治理、迁移 W0–W5、L0 宪法草案、叙述层与术语表
- [bench/RESULTS.md](bench/RESULTS.md) —— 评测记录（只追加）
- 生态治理真源（独立仓）[31guzhou/deepguardian-docs](https://github.com/31guzhou/deepguardian-docs) —— L0 宪法 / ADR-0001 分仓裁决 / 架构叙述 / 术语表
- 契约真源 [contracts/README.md](contracts/README.md) —— 8 份 JSON Schema；`npm pack` 发 `@dg/contracts` 资产（`contracts/package.json`）
- [gateway/README.md](gateway/README.md)、[web/README.md](web/README.md)

外部方案文档（不在本仓库）：41 号《B 线与 A 线代码补齐技术方案》、42 号《对齐复核缺口补齐实施方案》，
位于内网技术文档目录，仅作背景参考，仓库内表述以代码和上述文档为准。

## 11. 复核登记（2026-12-01 登记；2026-12-05 复核修复状态）

> 下列条目均已定位到源码行，**修复前不得对外宣称对应能力正常**。
> 2026-12-05 复核：5 / 7 / 10 已修复（另有 13 / 18 / 27 在早期批次修复）；其余行未变。
> 同日深读另发现**运行态信任锚漂移**（`check_ledger` 12/12 验签失败）与 15 例“声明的控制面未接线”，
> 以及并发/故障语义缺口；因不属 2026-12-01 登记范围，集中记录在
> [docs/REVIEW_2026-12-05.md](docs/REVIEW_2026-12-05.md) §15/§20/§21，本节不重复登记。
> 严重度：**P0**＝对外可见/可被当场戳破；**P1**＝功能性或口径错误；**P2**＝文档漂移。

### 11.1 P0（对外可见）

| # | 问题 | 位置 |
|---|---|---|
| 1 | 企业咨询表单**不发任何请求**，2 秒后显示“提交成功 / 已收到您的咨询需求”；同页 Honesty 却写“未落库” | `web/src/pages/p-enterprise_consult/index.tsx:196-204, 256-258, 553-555` |
| 2 | 该表单验证码只判非空、提交时**从不比对**，无防刷 | 同上 `:128-130, 161-165, 482` |
| 3 | 首页首屏“鉴定报告”卡片硬编码 report_id/置信度 1.00/sha256/时间戳，却标注“**真实接口返回（示例样本）**”；链接里的 report_id 未必在库 | `web/src/pages/p-home/index.tsx:63, 68, 80, 102-118, 125, 331` |
| 4 | 定价页含“**满足金融、政府等行业的合规要求**”等无凭证的合规/服务承诺 | `web/src/pages/p-pricing/index.tsx:90-99` |
| 5 | ~~LLM 密钥经 `VITE_LLM_API_KEY` 打进浏览器 bundle，浏览器直连供应商并打印 key 前缀~~ **已修复（2026-12-05，N1）**：改为同源 `POST /v1/consult`，前端不再持有密钥；后端未接入时页面明确提示并禁用发送 | `web/src/services/llm.ts`；提交 `d6fd511`；见 `docs/FRONTEND_BUILD.md` §N1 |
| 6 | 令牌生命周期无人管理：`clearToken/clearApiKey` **全站零调用**，退出登录只跳转；401 既不失效也不跳登录 | `web/src/services/api.ts:320, 340`；`p-api_manage/index.tsx:195-199`；`p-user_center/index.tsx:79-99` |
| 7 | ~~`ErrorBoundary` 的 `render()` 恒返回 children（无兜底 UI），叠加 `@ts-nocheck` 与 `window.onerror` → 出错白屏且无日志~~ **已修复（2026-12-05）**：出错时出兜底 UI（重试/回首页）；`unhandledrejection` 改打印 `event.reason`；`web/src` 已无 `@ts-nocheck` | `web/src/components/ErrorBoundary.tsx:27-47`；`web/src/main.tsx:16-18` |
| 8 | 司法检测页的文本检测**不可达**（`DETECTION_TYPES` 无 text，却要求勾选 text；上传区与文案宣称支持 TXT/MD） | `web/src/pages/p-judicial_detect/index.tsx:49-54, 311, 472, 504, 594` |
| 9 | 报告页证据图直接 `<img src={activeImg.url}>`，**绕过 `apiUrl()`** → 非 same-origin 部署时六件套全裂图 | `web/src/pages/p-report_detail/index.tsx:201`；对照 `api.ts:372-377` |
| 10 | ~~API 文档承诺 `/v1/algorithm/custom` 返回 501，网关与 Flask 均无该路由 → 实际 404~~ **已修复（2026-12-05）**：该路由承诺已从 API 文档与页面删除（网关/Flask 均无此路由，调用得 404） | `docs/API.md`、`web/src/pages/p-api_doc/index.tsx`；本节保留历史记录 |
| 11 | 普通用户进入用户中心即请求 **admin 专属** `/v1/keys`、`/v1/stats`，必见“读取失败”（登录页还把该能力当卖点） | `p-user_center/index.tsx:86-95`；`inference/api/manage.py:80, 197`；`p-login/index.tsx:37` |
| 12 | 网关真 Express 版的 `/evidence` 用 http-proxy-middleware 透传**全部客户端头**，绕过身份头白名单（该实现从未实跑） | `gateway/src/express_app.js:301-313` |

### 11.2 P1（功能与口径）

| # | 问题 | 位置 |
|---|---|---|
| 13 | ~~异议页伪造 `result='待平台处理'`~~ **已修复（2026-12-05）**：异议列表/详情/处置接真接口，`pending→processing→completed` 可流转，完成必须有回复；处置需 admin | `inference/api/v1.py:337-420`；`p-objection_handle/index.tsx`（已接 `GET /v1/objections`、`POST /v1/objection/:id`） |
| 14 | 同一 `/v1/stats` 两页两种成功率：用户中心自算 `success/total`，API 管理页用后端 `success_rate` | `p-user_center/index.tsx:135`；`p-api_manage/index.tsx:201`；`inference/store/repo.py:125-127` |
| 15 | `/v1/tasks` 无服务端分页，“共 N 条”取首 50 行 → >50 条静默截断 | `inference/api/v1.py:250, 268`；`p-user_center/index.tsx:75, 366` |
| 16 | 前端无 `not_applicable` 的 stage 中文映射（四模态页面显示英文）；`CapabilityEntry` 缺 `maturity` | `web/src/components/MetricPanel.tsx:10-16`；`api.ts:259-266` |
| 17 | `uploadXHR` 无 `timeout`、无 abort；进度回调只在司法页 batch 分支传入 | `api.ts:460-489`；`p-judicial_detect/index.tsx:278` |
| 18 | ~~判定色语义：`isReal = result !== 'fake'` → `suspicious/undetermined` 也套绿色对勾~~ **已修复（W3）**：自由检测页改走 `presentVerdict`，suspicious 琥珀、undetermined 灰 | `p-free_detect/index.tsx`；`entities/report/model.ts` |
| 19 | 注册/忘记密码**本地假成功**（不请求接口），忘记密码页还宣称“重新签发会话令牌”；两页均在页内自述未接入 | `p-register/index.tsx:267-273, 526`；`p-forgot_password/index.tsx:39, 224, 449` |
| 20 | 登录/注册/忘记密码三套口令规则互不一致，且各页 RULES 又各写一版 | `p-login:100-102`；`p-register:128-133, 42-43`；`p-forgot:92, 119-121` |
| 21 | 任务状态命名错位：后端 `pending/running/done/failed`，司法页自定义 `processing/completed` 并本地映射 | `p-judicial_detect/index.tsx:23, 92-97` |
| 22 | `recon_error` 标定表的 `applicable_to="any"` 与判据 `generated_image` 不一致 → `to_p` 恒 None，**永远标定不上** | `inference/channels/generated/calib.py:70-75`；`recon_error.py:27`；`D:\data\calib\genimage\recon_error.json` |
| 23 | `noise` 判据方向未固定（`_map` 对 rho 单调递增，但文档未写哪一侧为正类），与“高分=可疑”可能相反，需标定集确认 | `inference/channels/generated/noise.py:41-42, 69-71` |
| 24 | `spectral` 是**单向判据**：真图 q95≈0，任何阈值都会把真图判阳；只能作排序证据 | `inference/channels/generated/spectral.py:11-16, 69-70` |
| 25 | `recon_error` 在文档域方向反了（池化 AUC 0.300）；仅在自然图域可用 | `AIGC_PREDICATES.md §8`；`recon_error.py:1-14` |
| 26 | deepfake 每个脸 `_forensics()` 跑两遍（选 best 一次、出 boxes 一次） | `inference/agents/deepfake.py:159-164, 173-175` |
| 27 | ~~`D:\DG\web` 无 package.json/vite 配置，构建靠外部工作区脚本 `robocopy /MIR` 单向覆盖，换机即不可用~~ **已修复（W0）**：`web/package.json` + lock，构建在仓库内 `tsc -b && vite build` | `web/scripts/build_web.ps1` |
| 28 | 网关指标实现两套口径：零依赖版只统计转发/静态命中，Express 版统计除 `/metrics` 外全部响应 | `gateway/src/server.js:198`；`express_app.js:245-249` |
| 29 | 内容溯源只做元数据线索与感知哈希：C2PA 仅探测存在、**未验签**；EXIF/XMP 可被剥离或伪造，不得据此判真伪 | `inference/evidence/provenance.py:1-16` |
| 30 | 异议列表按租户逐行 join（先取异议再查 report/task），上限 500；量大时需 SQL JOIN + 索引 | `inference/store/repo.py:252-268` |
| 31 | 对象桶本机以 SeaweedFS（S3 兼容）验证；MinIO 服务端未跑，`store.minio.enabled=true` 时客户端按 S3 协议直连 | `inference/store/objects.py:90-175` |

### 11.3 P2（文档漂移，引用数字前先看这里）

| # | 漂移 | 位置 |
|---|---|---|
| 29 | `RESULTS.md` 头部仍是“暂无实测数据（待核查）”，且注记“本机无 torch/无 cv2”，与正文 GPU 实跑矛盾（首行是 CONTRACT §4.14 强制要求，属契约与现实冲突） | `bench/RESULTS.md:1, 9-10, 15`；`docs/CONTRACT.md:198` |
| 30 | `realA` 消融 CSV 只有 3 个条件（360 行），当前执行器是 4 条件；未标注版本差异 | `bench/results/ablation_realA.csv`；`bench/ablation.py:38` |
| 31 | `enumerate_dak.py` 注释称 τ 处断层“可达 0.81”，实测 `jump_at_tau_max=1.0` | `bench/enumerate_dak.py:9-10`；`bench/results/dak_summary.json:5` |
| 32 | `enumerate_dak.py` 把 `tau_kendall=0.315` 硬编码，与 `config.yaml` 的 0.0、实测 −0.0205 三处不同 | `enumerate_dak.py:46-49`；`config.yaml:162` |
| 33 | `eval_fusion_v2.py` 注释的 polarity 与落盘结果相反（实际只有 compress_history 为 −1） | `eval_fusion_v2.py:155-156`；`fusion_v2_summary.json:13-37` |
| 34 | `eval_fusion_v2.py` 的 `max(0.0, tau)` 把负 τ 截成 0 → gumbel/clayton 退化为 noisy-OR，这是三行 AUC 逐位相同的真实机制 | `eval_fusion_v2.py:198-199` |
| 35 | `ACCEPTANCE.md` 有两个 `## 12`；“23 项 HTTP 验收”与全文 35 不符；D1 行仍写 Φ=0.5（配置已 0.05）；§14 说未 tsc/vite 而 §12 Phase F 说已跑通 | `docs/ACCEPTANCE.md:135, 142, 162, 193, 209` |
| 36 | `AIGC_PREDICATES.md` 开头仍写“判据 0 个”，与同文 §7–§13 矛盾；部分表格行首字符损坏 | `docs/AIGC_PREDICATES.md:3, 77-85` |
| 37 | `PARAMS_E01.md` 有两个 `## 4` | `docs/PARAMS_E01.md:40, 51` |
| 38 | `CAPABILITIES.md` 的“GenImage 7 生成器 × 200/类”有标定表产物支撑（`D:\data\calib\genimage\*.json` n=200），但 `AIGC_PREDICATES.md` 只记录 80/150/60 三档 → 缺一次运行记录 | `docs/CAPABILITIES.md:33`；`docs/AIGC_PREDICATES.md:114-179` |
| 39 | `CRAF_PROGRESS.md` 的 B6“前端证据图谱视图未做”已过时：报告页已消费 `craf.evidence_graph` | `docs/CRAF_PROGRESS.md:61`；`p-report_detail/index.tsx:111-113, 347` |
| 40 | `DEPLOY.md` §1 仍写前端跑 `:5173` + 跨域 API，与 §5.4 的同源托管口径并存 | `docs/DEPLOY.md:13` vs `:134-140` |
| 41 | `web/DESIGN.md` 的 8 个色值与 `tokens.css` 实际值**无一相同**，却自称唯一源 | `web/DESIGN.md:23-30`；`web/src/design/tokens.css:5-29` |
| 42 | `results/` 缺 `scan_arbiter` 的产物，但 `RESULTS.md` 仍把它列为三条复跑命令之一 | `bench/RESULTS.md:23` |
| 43 | `eval_craf_kernels.py` 硬编码 `D:/DG` 与 `D:/all/...` 路径，输出文件名与 `RESULTS.md` 引用不一致 → 那张表无法一键复现 | `bench/eval_craf_kernels.py:13, 17`；`RESULTS.md:65` |

> 修复顺序建议（按交付风险）：11.1 的 1→2→3→5→6→7→8→9→10→11；其余在被外部引用前至少先按上表加“未修”标注。

## 12. 许可与使用

私有仓库，仅供内部使用；未附开源许可证。第三方资产（模型代码/权重/样例数据）版权归原项目所有，
本仓库仅以只读方式引用，不随仓库分发。