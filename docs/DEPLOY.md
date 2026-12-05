# DG 部署与启动顺序

## 1. 端口与进程

| 进程 | 端口 | 启动命令（DG 根目录） | 说明 |
|---|---|---|---|
| MySQL 8.0 | 3306 | D:/DG/deploy/docker-compose.yml 或本机安装 | 14 张表（V1–V7） |
| Redis 7 | 6379 | 同上 | 队列/租约/outbox 事件/配额/缓存/GPU 锁 |
| MinIO | 9000 / 9001 | 同上 | 两桶 dg-upload / dg-evidence |
| Flask 推理 | 8081 | python -m inference.app | 仅内网；同步 + 异步 202 入口 |
| worker | — | python -m inference.worker | 任务消费 + outbox relay + 回收，concurrency=1 |
| sequencer | — | python -m inference.sequencer | 独立出检查点（建议常驻/定时） |
| consumer | — | python -m inference.consumer --loop | `dg:events` → webhook（需先配 URL/secret） |
| Express 网关 | 8080 | cd D:/DG/gateway && node src/index.js | 对外唯一入口 |
| 前端 | 5173 | 在现有 app 仓库 npm run dev | VITE_API_BASE_URL=http://127.0.0.1:8080 |

启动顺序：MySQL/Redis/MinIO → `python scripts/check_schema.py`（exit 0 才继续）→ Flask(8081) →
worker → sequencer → consumer（可选）→ 网关(8080) → 前端(5173)。
网关在 Flask 未就绪时会返回 502/503，属正常。

### 1.1 本机实跑记录（Windows，无 Docker，2026-12-05）

| 组件 | 位置 | 启动要点 |
|---|---|---|
| MySQL 8.0.43 | `D:\data\mysql\mysql-8.0.43-winx64` | `mysqld --no-defaults --basedir=... --datadir=D:\data\mysql-data --port=3306 --bind-address=127.0.0.1` |
| Redis 8.12（Windows 移植） | `D:\data\redis\Redis-8.12.0-Windows-x64-msys2` | `redis-server --port 6379 --bind 127.0.0.1 --dir D:\data\redis-data --appendonly yes` |
| S3 兼容对象存储 | `D:\data\weed\weed.exe`（SeaweedFS 4.56） | 分进程启动，见下 |
| 建库 | `inference/store/schema.sql` | `mysql -u root dg < inference/store/schema.sql`（7 张表） |

SeaweedFS 需分进程（Windows 下 `-ip=...` 会被截断为 `-ip 127`，必须写成空格分隔）：

    weed master  -port=9333 -ip 127.0.0.1 -mdir=D:\data\weeddata\master
    weed volume  -port=9340 -ip 127.0.0.1 -dir=D:\data\weeddata\volume -mserver 127.0.0.1:9333
    weed filer   -port=8888 -ip 127.0.0.1 -master 127.0.0.1:9333 -defaultStoreDir=D:\data\weeddata\filer -s3 -s3.port 8333 -s3.ip.bind 127.0.0.1

说明：4.56 的 `-s3.port` 未生效，S3 API 实跑在默认 8333；`.env` 用 `DG_MINIO_ENDPOINT=127.0.0.1:8333`。
`ensure_buckets` 会创建 dg-upload / dg-evidence 两桶；实测上传件与 6 张证据图可逐字节从桶取回，进程重启后报告仍可读。
未验证项：MinIO 服务端本身（官方 Windows 二进制已不可得），S3 客户端为 minio-py；跨机副本未测。

## 2. Python 环境

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r D:/DG/inference/requirements.txt

只跑接口联调（无 GPU/无 torch/无 cv2）时，可不装 torch/opencv，用 stub：

    set DG_DEEP_BACKEND=stub
    set DG_TRAD_BACKEND=stub
    set DG_ALLOW_STUB=true
    set DG_TRAD_ALLOW_STUB=true

此时结果会明确标注 backend=stub 与"待核查"，不得当作真实推理指标。

## 3. 数据库初始化与迁移

新库（一次建成最终结构，schema.sql 已含 V1–V7）：

    python D:/DG/scripts/init_db.py --create-db
    python D:/DG/scripts/migrate_db.py --baseline     # 把当前版本记为已应用
    python D:/DG/scripts/check_schema.py             # exit 0 = 迁移与 14 张表齐全

已有库升级（缺 V3 租约/outbox、V4–V6 证据链与投影、V7 事件幂等）：

    # 1) 先备份；2) 看将要执行的 SQL（不需要 MySQL）
    python D:/DG/scripts/migrate_db.py --dry-run
    # 3) 维护窗口执行（MySQL 8 ALTER 会锁表；失败不回滚，用备份恢复）
    python D:/DG/scripts/migrate_db.py --baseline --through V2   # 老库只记有 V1/V2
    python D:/DG/scripts/migrate_db.py --apply
    python D:/DG/scripts/migrate_db.py --state        # 确认已应用版本
    python D:/DG/scripts/check_schema.py              # 就绪校验

规则：`schema_migrations(version, applied_at, checksum)` 记账；checksum 不一致拒绝执行，改 SQL 必须新增版本文件；
检测到“已有表但无迁移记录”时 --apply 会拒绝，要求先 --baseline。详见 inference/store/migrations/README.md。
脚本在未安装 pymysql 或 MySQL 未启动时输出"[待核查]"并非失败退出（代码与 SQL 已交付）。
容器方式：docker compose -f D:/DG/deploy/docker-compose.yml up -d 会自动挂载 schema.sql。

## 4. 现行资产（不复制、不修改）

DG 通过只读桥接使用 D:\all\2-DG\ImageTampering\ImageTampering：

- app.py / infer.py：/upload 的语义来源（本仓库不 import Flask app，仅复用 infer.inference）
- models/mvssnet.py、models/resfcn.py、common/tools.py、common/transforms.py、common/utils.py
- pre_model/ 四个权重共 1.57 GB（casia 两份 786 MB）
- data_example/ 4 组 jpg + gt.png

路径由 D:/DG/config/config.yaml 的 app.legacy_root 指定，可用 DG_LEGACY_ROOT 覆盖。
离线/内网部署必须预置 TORCH_HOME（MVSS 的 constrain 分支与 ResFCN 的 pretrained 分支都会触发
ResNet50 ImageNet 权重下载）。

## 5. 环境变量

见 D:/DG/.env.example。优先级：环境变量 > config.yaml。
关键项：DG_LEGACY_ROOT、DG_INTERNAL_TOKEN、DG_DEVICE、DG_STORE_DRIVER、DG_MYSQL_*、DG_REDIS_*、DG_MINIO_*；
v2.1 新增：`DG_FLAGS`（灰度 JSON）、`DG_WEBHOOK_URL`/`DG_WEBHOOK_SECRET`（事件消费者）、
`DG_SIGNING_KEY_PATH`（检查点私钥，默认 `var/keys/dg_ed25519.pem`）。

### 5.1 生产上线检查表（DG_ENV=prod 时强制，违规拒绝启动）

先跑一次“如果上生产”的评估（只打印规则 id/配置路径，不打印 secret 值）：

    set DG_ENV=prod
    python -m inference.app --check-prod     # 通过 exit 0；违规 exit 2
    # 网关侧
    set DG_INTERNAL_TOKEN=<强随机>
    set DG_INFERENCE_URL=http://inference:8081
    node -e "console.log(require('./gateway/src/config').validateConfig())"

| 规则 | 检查 | 生产期望 |
|---|---|---|
| A-01 | app.env | dev 或 prod |
| A-02 | api.default_key | 空或非 dgk_dev_* |
| A-03 | app.internal_token | 非空且非 dg-internal-dev-token |
| A-04 | JWT/webhook/admin 口令 | 非空且不含 dev-change-me/dev-secret |
| A-05 | app.public_evidence | 0 |
| A-06 | deep/traditional allow_stub 与 backend | 均 false / 非 stub |
| A-07 | store.driver | mysql |
| A-08 | store.redis.enabled | true |
| A-09 | store.local_fallback | false |
| A-10 | store.minio.enabled | false（本轮两桶未接线） |
| A-11 | deep.cross_process_lock | true |
| A-12 | app.fail_fast_assets、app.health_strict | true |
| A-13 | server.debug | false |
| A-14 | 网关 DG_INTERNAL_TOKEN、DG_INFERENCE_URL | 显式设置且非开发默认 |

可用 `DG_INSTANCES` 声明副本数（Phase B 用于预算折算）；本轮生产必须配 MySQL+Redis。
`app.production_checks=false` 可临时绕过（不推荐），排障后必须恢复。

### 5.2 多实例与就绪语义（Phase B）

- `app.instances` / `DG_INSTANCES` 声明副本数（默认 1）；多副本时：
  - 网关每副本限流 = ceil(perMin / instances)（单测 `effectiveRatePerMin`）；
  - Flask 本地限流（Redis 故障兜底）同样按副本折算；
  - 配额在"多实例 + 无共享存储/计数异常"时 fail-open，响应头带 `X-DG-Degraded: quota_unavailable`（非安全边界）；
  - 队列/回调/GPU 锁必须走 Redis：worker 启动时检测到非 Redis 队列直接拒绝启动（exit 2），批任务入队同样拒绝。
- `app.require_shared_store`：auto（prod 必须共享）/ true / false；多实例 + 内存驱动启动即失败（dev 可显式 false 豁免）。
- GPU 锁后端异常时 `deep.lock_fail_closed=true`（默认）让深度通道降级，不并发进 GPU。
- 探针：`/healthz` 存活恒 200（降级看 body）；`/readyz` 就绪（store/cache/channels/资产/生产门禁），
  未就绪 503。容器 healthcheck 与负载均衡都指向 `/readyz`；prometheus/网关聚合仍用 `/healthz`。

应用服务编排（本机无 Docker，未构建/未运行 —— 待核查）：inference / worker / sequencer / gateway；
consumer 走 profile=events（需先在 `.env` 配 `DG_WEBHOOK_URL`/`DG_WEBHOOK_SECRET`）：

    docker compose -f DG/deploy/docker-compose.yml -f DG/deploy/docker-compose.app.yml --env-file DG/.env up -d
    docker compose -f DG/deploy/docker-compose.yml -f DG/deploy/docker-compose.app.yml --profile events up -d

镜像：`deploy/Dockerfile.inference`（Flask+worker）、`deploy/Dockerfile.gateway`（零依赖网关）；
tag 需按内网仓库固定版本替换，禁 latest。

### 5.3 指标（Phase D）

- `GET /metrics`（Flask 8081，内网）：`dg_http_requests_total`、`dg_http_request_duration_seconds`、
  `dg_detect_total`、`dg_detect_degraded_total`、`dg_task_total`、`dg_callback_total`、
  `dg_queue_length`、`dg_gpu_lock_unavailable_total`、`dg_cache_up`/`dg_store_up`、`dg_build_info`。
- v2.2 新增：`dg_events_depth` / `dg_events_dead_depth` / `dg_events_retry_depth`（延迟重试队列）、`dg_event_cursor_age_seconds`（最近成功投递位点）、`dg_outbox_pending`（flag 未命中/未发布积压）、
  `dg_event_total{status}`（delivered/failed）、`dg_projection_age_seconds` / `dg_report_projection_rows`（列表读模型新鲜度）、
  `dg_log_leaves` / `dg_checkpoint_age_seconds`。
- v2.3 新增：`dg_run_replay_match_total{result}`（治理面按需重放）。
- 治理面（v2.3）：`GET /v1/admin/overview`、`GET /v1/admin/audit`、`POST /v1/admin/replay/{task_id}`
  （operator 角色，跨租户只读 + 按需重放；改密钥仍需 admin）。
- WORM（v2.3，默认关）：`store.worm=true` 时对象写一次（同内容幂等/异内容拒绝覆盖/拒绝删除）；
  `store.minio.object_lock_days>0` 追加 COMPLIANCE 保留期，需桶先开 object-lock；
  演练 `python scripts/check_worm.py`（未启用只 SKIP）。
- 网关 `DG_METRICS_ENABLED=1` 时暴露 `/metrics`（dg_gateway_* 三类），直接短路、不进路由表。
- 抓取方式：Prometheus 直接抓 `inference:8081/metrics`（集群内），**不要经公网网关**；
  多副本时各实例单独被抓取，由 Prometheus 聚合。
- 标签禁止 tenant_id/api_key/task_id；路径一律用 Flask 路由模板（`/v1/task/<task_id>`）。
- 报告存证链（ingest/detect/arbiter/report 或多模态 3 步）与 report_json 顶层均带 `request_id`，
  与网关 `X-Request-Id` 对齐，便于一次请求全链排查。

### 5.4 前端同源托管（Phase F）

- 前端产物 `web/dist` 由网关 `:8080` 直接托管，`/v1` 同端口反代：浏览器只访问 `http://<host>:8080`，不需要 `:5173`、不需要 CORS。
- 构建（本机已跑通，产物随仓库提供）：把 `web/src` 覆盖到 app 仓库副本 → `VITE_API_BASE_URL=same-origin` → `tsc` + `vite build` → 产物放 `DG/web/dist`；细节见 [web/README.md](../web/README.md)。
- 网关配置：`DG_WEB_DIST`（默认 `../../web/dist`）；目录缺 `index.html` 时静态层自动关闭，行为与接入前一致（API-only）。
- 容器：`Dockerfile.gateway` 会 `COPY web/dist`，compose 里 `DG_WEB_DIST=/app/web/dist`；构建镜像前必须先在宿主产出 dist。
- 校验：`node web/scripts/verify_dist.mjs`（verify_all 第 9 段）；网关静态层单测在 `gateway/test/static.test.js`。
- 复验页：`http://<host>:8080/verify`（输入 task_id → 取 bundle → 在线复验 → 浏览器算公钥指纹）；本次 `web/dist` 已重建（`tsc -b` + `vite build`，`VITE_API_BASE_URL=same-origin`）。

## 6. 启动后自检

    curl http://127.0.0.1:8081/test                     # {"message": "后端运行正常"}
    curl http://127.0.0.1:8081/healthz                  # 通道/存储/资产状态 + prod_checks
    python -m inference.app --check-prod                # 生产配置门禁预估（dev 违规 exit 2 属预期）
    curl http://127.0.0.1:8080/healthz                  # 网关聚合（存活）
    curl -f http://127.0.0.1:8080/readyz                # 就绪（未就绪 503）
    curl -X POST http://127.0.0.1:8081/upload_pro -F "file=@a.jpg" -F "scene=free"
    curl -X POST http://127.0.0.1:8080/v1/detect/image -H "X-Api-Key: <key>" -F "file=@a.jpg"

默认开发密钥见 config.yaml api.default_key（仅开发；生产必须重建）。

## 7. 已知限制（待核查）

- 真实 GPU 已跑通（2026-11-29）：`.venv` 内 torch 2.11.0+cu128 + RTX 5060（sm_120，8 GB）；MVSS+ResFCN 预热 1597 ms、单图深度前向 ~48 ms、warm 单次端到端 386 ms、8 并发 P50 2383 / P95 2748 ms（单卡串行，非吞吐结论）。
- 本机已装 cv2 5.1.0：SIFT/G2NN/谱聚类/RANSAC/ZNCC 在 4 组 GT 上真实跑通（参数未标定，仅基线）。
- 并发/压测仅 8 并发一次，未做 420 组网格扫描与长时间稳定性测试。
- 本机无 MySQL/Redis/MinIO 的旧结论已作废：2026-12-05 已在 `D:\data` 实起 MySQL 8.0.43 / Redis 8.12 / SeaweedFS 4.56 S3，
  V1–V7 应用到共享 `dg` 库；真库回归 `DG_TEST_MYSQL=1 python -m unittest inference.tests.test_mysql_live`（5 项 OK，事务内回滚）。
  仍未验证：官方 MinIO Windows 二进制、跨主机副本一致性、Docker 镜像构建。
  证据链/治理运维：`scripts/check_ledger.py`（快照审计）、`replay_run.py`（重放比对）、
  `rotate_key.py`（密钥轮换，先 `--dry-run`）；`DG_TEST_MYSQL=1` 覆盖已扩到 5 项（含写者门/幂等）。
- PDF 导出未启用（X-16），返回 501。
- 事件总线：`dg:events` 默认无上限（可用 `store.redis.events_max` 设界）、有消费位点 `dg:events:cursor`；
  Redis 清空后已 `published` 的 outbox 不会自动重发，
  用 `python scripts/replay_outbox.py --since <ISO> --dry-run/--limit N` 人工补发（重复由幂等表挡）；
  默认保留策略（内存有界 vs at-least-once）仍是待定项（HANDOVER §3 P1-4）。
- 视频/音频/文本/深度伪造为基线实现（阈值未标定）；接口调用已落库（task/report/存证链 3 步），见 docs/MULTIMODAL.md。
- 音频仅支持 WAV PCM（无 ffmpeg）；mp3/aac 需先转码。
- 证据图签名访问默认开发态公开（app.public_evidence=1）；生产置 0。
