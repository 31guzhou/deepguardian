# DeepGuardian（DG）

**B 线「明鉴秋毫」+ A 线 DeepGuardian 的推理服务、网关、前端与评测实现。**

本仓库把两条技术线落成一套可运行代码：单图双通道（MVSS-Net + ResFCN / 传统取证）证据级仲裁、
多模态基线智能体、REST 与内网接口、Express 网关、MySQL/Redis/MinIO 存储抽象、报告哈希存证链，
以及接真后的前端页面。当前所有可本机验证的链路均已跑通，真实模型前向、真实存储与前端构建见
[已知限制](#9-已知限制与未验证项)。

> **仓库定位（重要）**
>
> - 这是一个**实现层仓库**，不是模型权重/数据集仓库：1.57 GB 预训练权重、原模型代码、4 组 GT 样例、
>   前端原仓库均在外部只读目录，通过 `DG_LEGACY_ROOT` 桥接，不复制进本仓库。
> - 没有外部资产时，图像深度通道会如实降级（传统通道可用则出 trad-only 结果，两路都不可用则 503）；
>   接口联调可用 `DG_DEEP_BACKEND=stub` / `DG_TRAD_BACKEND=stub`，响应会标注 `backend=stub`。
> - 多模态（video/audio/text/deepfake）是可复现的**基线规则**，阈值未标定（`calibrated=false`），
>   **不代表准确率**。
> - 本仓库为私有仓库，未附带开源许可证；未经授权不得外传或商用。

## 1. 能力一览

| 能力 | 状态 | 说明 |
|---|---|---|
| 单图检测 `POST /v1/detect/image` | 已实现 | 双通道并行 + A1–A5 证据级仲裁 + 六件套证据 + 报告落库/存证链（4 步） |
| 批量检测 `POST /v1/detect/batch` | 已实现 | ≤50 文件、202 + batch_id/task_ids、worker 消费、回调 1s/10s/60s 重试 |
| 深度伪造 `POST /v1/detect/deepfake` | 基线 | 肤色人脸候选 + 高通残差/8×8 块效应/色度高取证；无 deepfake 模型 |
| 视频 `POST /v1/detect/video` | 基线 | 1fps 最多 6 帧，逐帧复用图像双通道 + 仲裁；“任一帧 fake 即 fake” |
| 音频 `POST /v1/detect/audio` | 基线 | 仅 WAV PCM；STFT 相似矩阵找重复段 + 能量突变找拼接 |
| 文本 `POST /v1/detect/text` | 基线 | 字符 n-gram 远端重复段（复制粘贴型） |
| 任务/报告/异议/统计/密钥 | 已实现 | `/v1/task(s)`、`/v1/report`（json/html）、`/v1/objection`、`/v1/stats`、`/v1/keys`、`/v1/logs` |
| 网关 | 已实现 | Express 4 路由表 + 零依赖 `server.js` 等价运行器；限流/体积/路径穿越边界防护 |
| 存储 | 双实现 | MySQL 7 表 / Redis 6 键 / MinIO 两桶抽象 + Memory 兜底（无服务时自动回退并标“待核查”） |
| 前端 | 源码级 | 4 个证据可视化组件 + 9 页接真（含五模态页面接线）；详见 [web/README.md](web/README.md) |

## 2. 架构与数据流

```text
浏览器 (同一端口 :8080，前端 dist 由网关托管)
        │  X-Api-Key 或 Bearer；页面与 /v1 同源，无 CORS
        ▼
Express 网关 (:8080)  ── 体积/路径/限流边界 ──►  Flask 推理服务 (:8081)
        │                                          │
        │                                          ├─ orchestrator/pipeline
        │                                          │    ├─ deep 通道 (MVSS-Net+ResFCN, 512×512, GPU 锁)
        │                                          │    ├─ traditional 通道 (SIFT→G2NN→tendency→
        │                                          │    │    spectral→RANSAC→ZNCC→evidence)
        │                                          │    ├─ arbiter (score→weight→stage→fusion→rationale)
        │                                          │    ├─ evidence 六件套 PNG + boxes
        │                                          │    ├─ 多模态 agents (video/audio/text/deepfake)
        │                                          │    └─ report/chain/evidence_file 落库
        │                                          └─ store: MySQL 7 表 / Redis 6 键 / MinIO 两桶
        ▼
报告 / 证据图 / 回调 (HMAC 签名)
```

接口契约、15 个错误符号名与字段约定见 [docs/CONTRACT.md](docs/CONTRACT.md)、[docs/API.md](docs/API.md)。

## 3. 目录结构

```text
config/        config.yaml（文档值/待标定值分开标注）、scenes.yaml（4 场景）
docs/          CONTRACT / API / DEPLOY / MULTIMODAL / PARAMS_E01 / ACCEPTANCE / VERIFICATION
deploy/        docker-compose.yml（MySQL 8 / Redis 7 / MinIO + 建桶）
inference/     Flask 推理服务、双通道、仲裁、证据、存储、鉴权、指标、单测
gateway/       Express 4 网关（index.js 自动选择真 Express 或零依赖实现）
bench/         通道评测 / 仲裁网格扫描 / 合成集 + results（真实 cv2 基线 CSV）
web/           前端目标文件副本（组件/页面/API 客户端/假数据校验脚本）
scripts/       smoke / http_e2e / env_check / init_db / measure_trad_baseline / start_all.ps1
var/           运行时数据（upload/evidence/objects），已 gitignore
```

## 4. 快速开始

### 4.1 环境

- Python 3.10+（本机 3.12.14，Flask 3）
- Node.js 18+（本机 24.21；网关零依赖可跑）
- 可选：MySQL 8、Redis 7、MinIO（无服务时自动回退 Memory/本地对象存储）
- 可选：NVIDIA GPU + torch（真实深度前向）；`opencv-python-headless` 用于传统通道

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
# 0) 建 venv 并装依赖（含真实 torch cu128 wheel + cv2），前端 dist 已随仓库提供
python -m venv .venv; .venv\Scripts\pip install -r inference/requirements.txt

# 1) 推理服务 :8081（DG/.env 里 DG_DEEP_BACKEND=torch、DG_DEVICE=cuda）
.venv\Scripts\python -m inference.app

# 2) 网关 :8080：同一端口既出 web/dist 页面，又反代 /v1（无 express 依赖时自动回落零依赖实现）
node gateway/src/index.js
```

打开 <http://127.0.0.1:8080> 即可：页面与 /v1 同源，不需要 5173、不需要 CORS。
一键启动会读取 `DG/.env`（venv python 优先）：`powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1`。

批量任务另起 worker：`python -m inference.worker`（需要 Redis 共享队列；内存驱动下任务会停在 pending）。依赖服务可用 Docker：
`docker compose -f deploy/docker-compose.yml --env-file deploy/.env up -d`，再 `python scripts/init_db.py --create-db`。
Windows 一键启动：`powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1`。

### 4.5 验证

```bash
python -m compileall -q inference scripts bench
python -m unittest discover -s inference/tests -t .   # 325 tests, OK (skipped=4, venv 内 torch/pymysql 可用时降级分支用例跳过)
python -m unittest discover -s bench/tests -t .       # 22 tests, OK (skipped=3)
python scripts/smoke.py                               # 40/40（Flask test client，stub 后端）
python scripts/http_e2e.py                            # 35/35（需先起 8081/8080；含 CRAF 字段/evidence_graph/legacy 契约）
node --test gateway/test/                             # 46/46（含同源托管 8 项）
node web/scripts/verify_no_fake.mjs                   # 9/9（前端假数据/过时口径清零）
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
| GET | `/v1/task/{id}`、`/v1/tasks` | 任务状态/列表 |
| GET | `/v1/report/{id}?format=json`（或 `format=html`） | 报告与存证链（PDF 501，X-16） |
| POST | `/v1/objection`、`/v1/auth/login` | 异议、JWT 登录 |
| GET | `/v1/agent/capabilities` | 五模态状态 + maturity=baseline_uncalibrated |
| — | `/internal/*` | 网关专用，X-Internal-Token 保护 |

鉴权：`X-Api-Key`（`dgk_...`，服务端只存 sha256）或 `Authorization: Bearer <JWT>`；
角色 viewer < editor < admin；配额/限流 429。详见 [docs/API.md](docs/API.md)。

前端两种用法：
1. **同源托管（推荐，已跑通）**：`web/dist` 由网关 :8080 直接出页面，构建时 `VITE_API_BASE_URL=same-origin`，请求走相对路径 `/v1`；
2. **开发态**：把 `web/src` 覆盖回原 app 仓库，`VITE_API_BASE_URL=http://127.0.0.1:8080`，跑 `:5173` 跨域开发。
逐文件清单、构建命令与未验证项见 [web/README.md](web/README.md)。

## 6. 参数口径

- **文档给定值（不得擅改）**：深度融合 0.7/0.3；s1 系数 0.6/0.4；s2 系数 0.65/0.35；
  权重区间 0.15–0.80 对应 5–30 对；分歧阈值 0.20/0.45；冲突先验 ≥10 对；τ=0.5；L=13；α=5；
  图片/音频/视频上限 10/50/200 MB；批量 50；文本 10000 字符；请求上限 500 MB；月度配额 10000。
- **E01 参数族（已进配置）**：τ=500、w=12、D_dis=200、Ts=5、ρ=0.5、σ=0.2、ZNCC 5×5/0.55、ξ=20、
  s=3000/max(M,N)；来源与“500 维不是 12 维”的纠偏见 [docs/PARAMS_E01.md](docs/PARAMS_E01.md)。
- **仍待标定**：深度掩膜/峰值阈值、对比度/边缘/SIFT、RANSAC、多模态各阈值等；`config/config.yaml`
  中标 `待标定` 的项都不得当作文档值，也不得据此宣称准确率。

## 7. 验证状态（本机真实输出）

| 项 | 结果 |
|---|---|
| unittest | 325 tests, OK (skipped=4) |
| bench unittest | 22 tests, OK (skipped=3) |
| smoke | 40/40（stub 后端；六件套/仲裁/报告链/四模态落库） |
| HTTP e2e（经网关） | 35/35（含 readyz/metrics、P0-0 旁路回归、音频落库链、50 文件批量、20 次 /upload、CRAF 三源/evidence_graph 与 legacy 契约） |
| gateway `node --test` | 46/46（28 条路由）；含同源托管静态层 8 项 |
| 前端 no-fake | 9/9 计数为 0；esbuild 语法解析 14 文件 0 失败 |
| 真实 cv2 传统通道 | 4 图跑通（E01 参数族），trad_only macro F1=0.0981，**未标定、无统计效力** |
| `verify_all.ps1` | 10 段 EXIT 0，原始输出见 [docs/VERIFICATION.md](docs/VERIFICATION.md) |

## 8. 设计取舍

- `/upload` 保持现行契约（只回 `{url}`），4 个结果字段由 `/upload_pro` 与 `/v1/detect/image` 承接。
- 回调投递在 Python worker（HMAC-SHA256 + 1s/10s/60s + SSRF 拦截），网关不重复投递。
- 图像报告存证链 4 步（ingest→detect→arbiter→report）；四模态 3 步（无 arbiter），非图像无六件套证据图。
- 抢不到跨进程 GPU 锁时按“深度通道降级”处理，两路都不可用才 503。
- 结果缓存 `dg:res` 默认关闭；命中时返回首次报告并标 `cached=true`。

## 9. 已知限制与未验证项

1. **真实前向已在本机跑通（2026-11-29）**：venv 装 torch 2.11.0+cu128（RTX 5060 / sm_120），MVSS+ResFCN 加载预热 1597ms、单图深度前向 48ms、warm 单次端到端 386ms、8 并发 P50 2383ms/P95 2748ms（单卡串行）；420 组网格扫描仍未跑。
2. **无外部数据集**：MICC-F600/FAU/GRIP 标定未做；多模态无标注集，`calibrated=false`，不得宣称准确率。
3. **无 MySQL/Redis/MinIO 服务**：MemoryRepo/MemoryCache 全链已验证；真实 SQL/跨进程队列/对象桶未验；
   `store/objects.py` 两桶尚未接入 pipeline。
4. **真 Express 4 依赖未装**（零依赖实现已跑）；前端已完成 `tsc`（关闭未使用变量告警）与 `vite build`，产物由网关 :8080 同源托管（`web/scripts/verify_dist.mjs` 校验），**浏览器点击走查仍未做**。
5. **PDF 导出**（X-16）与**自定义算法上传**（X-09）明确 501；API 管理页部分表格仍为静态演示数据。
6. video 帧抽样参数未定（X-14），现取 1fps/最多 6 帧以适配 120s 超时；不是视频级模型。
7. 配置内 `dg-*-dev-change-me` 类默认口令/密钥仅供开发联调，部署前必须通过环境变量/配置覆盖；
   生产由门禁强制拒绝启动（`DG_ENV=prod` / `python -m inference.app --check-prod`，规则 A-01–A-14 见 docs/DEPLOY.md §5.1）。

## 10. 文档索引

- [docs/CONTRACT.md](docs/CONTRACT.md) —— 接口契约（字段/错误/边界）
- [docs/API.md](docs/API.md) —— 对外接口、错误码、多模态响应差异
- [docs/DEPLOY.md](docs/DEPLOY.md) —— 部署与启动、服务依赖、生产检查表、迁移顺序、就绪/指标
- [docs/CAPABILITIES.md](docs/CAPABILITIES.md) —— 能力三态矩阵（mounted/experimental/unsupported）
- [inference/store/migrations/README.md](inference/store/migrations/README.md) —— schema 迁移顺序与回滚
- [docs/MULTIMODAL.md](docs/MULTIMODAL.md) —— 四模态方法与边界
- [docs/PARAMS_E01.md](docs/PARAMS_E01.md) —— E01 参数取证与落地状态
- [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) —— P0–P8 判据逐条结论
- [docs/FUSION_V2.md](docs/FUSION_V2.md) —— 融合层升级（p 值合成 / copula / D-S / 决策表），默认关闭
- [docs/VERIFICATION.md](docs/VERIFICATION.md) —— 验收原始输出（脚本自动生成）
- [bench/RESULTS.md](bench/RESULTS.md) —— 评测记录（只追加）
- [gateway/README.md](gateway/README.md)、[web/README.md](web/README.md)

外部方案文档（不在本仓库）：41 号《B 线与 A 线代码补齐技术方案》、42 号《对齐复核缺口补齐实施方案》，
位于内网技术文档目录，仅作背景参考，仓库内表述以代码和上述文档为准。

## 11. 许可与使用

私有仓库，仅供内部使用；未附开源许可证。第三方资产（模型代码/权重/样例数据）版权归原项目所有，
本仓库仅以只读方式引用，不随仓库分发。
