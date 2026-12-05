# DG 后端交接（2026-12-05 17:45 +08:00，v2.3）

> 阅读顺序：本文件 → [BACKEND_WORKLOG.md](BACKEND_WORKLOG.md) → [CRAF_PROGRESS.md](CRAF_PROGRESS.md) T28 →
> [ARCHITECTURE_DELTA.md](ARCHITECTURE_DELTA.md) → [MIGRATION_POLICY.md](MIGRATION_POLICY.md)。
> 本文只写**可核对的事实**；带"待"字的都是未完成。

## 0. 摘要（30 秒）

后端 v2 / v2.1 / v2.2 / v2.3 已完成并验收：模块化单体（非微服务），四平面五进程；事务 + outbox + 幂等；
Redis 租约队列 + 心跳 + 看门狗 + 死信；Merkle 日志 + Ed25519 检查点 + 自包含 bundle + 离线复验；
异步 202 检测（flag 灰度，默认同步）；独立 sequencer；outbox relay；报告投影 + 重建 + `ledger_seq` 回填；
事件信封 + webhook 消费者（幂等表 + 死信重放 + 在飞队列崩溃恢复 + 租户灰度）；worker 优雅停机；
迁移 forward-only + 三版本纪律；公钥信任锚；跨主机异步对象回退；事件积压指标；启动/验收脚本与 compose 同步。
v2.3 补：证明平面跨进程写者门 + 检查点幂等 + 分层快照审计；密钥轮换/多公钥并存；治理面
（operator 角色 + 跨租户审计/总览）；检测重放（同输入重跑比对）；WORM 写一次语义 + MinIO 保留期。
V1–V7 已应用到共享 `dg` 库（迁移前备份 `var/db_backup_pre_v3/restore.sql`）。

**验收（本机实跑）**：inference **580 OK (skipped=10)**、bench 25 OK (skipped=3)、gateway **47/47**、
compile/audit/check_migrations/check_docs/check_schema 全 0、`demo_proof.py` 0、relay/sequencer `--once` 0、
`dg_verify --trusted-key keys/…` VERIFIED（指纹 `4c29a1c1…`）、`DG_TEST_MYSQL=1` 真库 **5 项** OK、
`check_ledger.py` PASS（1 检查点 / 32 叶）、`replay_run.py` 对 2026-12-05 16:10 的真实 run **reproduced**、
`check_worm.py` 在 `store.worm=false` 下 SKIP（开启后四步探针在测试里 PASS）。

**没做**（详见 §3）：前端轮询与 `async_default` 放量（前端主仓）、webhook 生产 sink 配置与长观察、
公钥指纹对外发布动作、事件保留默认策略、重试分层、死信 CLI 重放、LICENSE 选择。

> **2026-12-05 合并记录**：本分支已把主线前端 v2（`main` 37 提交）合入；冲突处理与双树并行约定见 [AGENTS.md §4](../AGENTS.md)，过程见 [BACKEND_WORKLOG.md](BACKEND_WORKLOG.md) 17:47 条。主线保持 `main`，合并动作：main 未前进时 `git -C D:\DG merge --ff-only feat/lead-fix-p0`。

## 1. 仓库与基线

| 项 | 值 |
|---|---|
| worktree | `D:\work\dg-fix-p0`（**只改这里**；`D:\DG` 主工作树归其他会话） |
| 分支 | `feat/lead-fix-p0` |
| HEAD | `fb2a321` `feat(worm)`；前序 `ae8dac5`（replay）、`c14d213`（governance）、`93e8e21`（ledger），再往前 `1c14910`、`d4336f2` |
| 基线 | `0b99ffd` 之后 **34 个提交**（docs 提交另计） |
| 合并 | `git -C D:\DG merge --no-ff feat/lead-fix-p0`（只快进/合并，不 rebase 已推历史） |
| Python | `D:\DG\.venv\Scripts\python.exe`（3.12 / torch 2.11 cu128 / cv2 5.1）；worktree 内 `.venv` 是指向它的目录 junction（gitignored），否则 `verify_all.ps1` 会退回缺 `cryptography` 的内置 runtime |
| Node | `D:\tools\node\node.exe`（`check_docs` 需 `DG_NODE`） |
| 共享库 | MySQL `dg` 已应用 V1–V7；备份 `var/db_backup_pre_v3/restore.sql`（71 KB，CREATE+INSERT） |
| 本机依赖 | MySQL 8.0.43（`D:\data\mysql\mysql-8.0.43-winx64`，datadir `D:\data\mysql-data`）、Redis 8.12（`D:\data\redis\Redis-8.12.0-Windows-x64-msys2`）、SeaweedFS 4.56 S3（:8333） |

## 2. 已完成（按能力）

| 能力 | 落点 | 验收 |
|---|---|---|
| 事务边界 + outbox + 幂等键 | `repo.transaction()`、`outbox`、`idempotency_keys` | `test_p0_core` |
| 租约队列/心跳/看门狗/死信 | `redis_store` wip/dead、`worker.py` | 同上 |
| Merkle + Ed25519 + 检查点 | `ledger/{merkle,signing,ledger}.py`、`sequencer.py` | `test_ledger*`、`sequencer --once` 0 |
| **证明平面写者门 + 幂等** | `repo.writer_lock()`（MySQL `GET_LOCK`，连接断开自动释放）+ `ledger.checkpoint` 同 size 幂等 | `test_ledger`（写者门 2 项）、`test_mysql_live`（跨连接抢锁） |
| **分层快照审计** | `log_subtree` 写入 + `ledger.snapshot()/snapshots()` + `scripts/check_ledger.py`（重算根/验签/比对快照） | 共享库 PASS（1/32）；篡改叶/快照测试 3 项 |
| **多公钥并存/轮换** | `keys/index.json`（active+retired）+ bundle `pubkeys` + `scripts/rotate_key.py` | `test_ledger_bundle`（2 项）、`test_rotate_key`（4 项） |
| 证据包 + 离线复验 | `evidence/{bundle,verify}.py`、`scripts/dg_verify.py` | `demo_proof.py` 0；`--trusted-key` VERIFIED |
| **检测重放** | `inference/replay.py`（本机/对象桶取输入、临时目录重跑、语义字段比对）+ `scripts/replay_run.py` + `POST /v1/admin/replay/{task_id}` + `dg_run_replay_match_total` | `test_replay`（6 项）；真库真实 run reproduced |
| 报告投影 + 列表读 + 回填 | `report_projection`、`GET /v1/reports`、`rebuild_projection.py` | `test_p0_core`、`test_projection_rebuild`（5 项） |
| 异步 202 + 弃用头 | `POST /v1/detect/image/async`、同步路径 `Deprecation/Sunset/Link` | `test_api_async_flag` |
| 灰度 flag | `inference/flags.py`、`docs/FLAGS.md` | `test_flags`（6 项）、`test_api_async_flag`（3 项） |
| 跨主机异步 | `pipeline._object_get`：本机缺失回退 `dg-upload/<task_id>/<basename>` | `test_object_fallback`（4 项） |
| 事件信封 + 消费者 + 死信 | `events.py`、`consumer.py`、V7、`replay_events.py` | `test_consumer`（12 项） |
| 消费者在飞队列 + 出站灰度 | `BRPOPLPUSH` → `dg:events:wip` + 启动 `reclaim_events`；`dg:events:consumer:<id>` 心跳；relay 侧 `event_consumer` flag | 同上、`test_p0_core` |
| 总线丢失恢复 | `scripts/replay_outbox.py --since ... [--dry-run]` | `test_replay_outbox`（3 项） |
| 事件可观测 | `dg_events_depth` / `dg_events_dead_depth` / `dg_events_retry_depth` / `dg_outbox_pending` / `dg_event_cursor_age_seconds` | `/metrics` |
| 优雅停机 | `worker.run_forever(stop_event)` + SIGTERM/SIGINT | `test_worker_shutdown` |
| 迁移纪律 + 门禁 | `MIGRATION_POLICY.md`、`check_migrations.py`、`baseline --through` | 迁移门禁 4 项 + runner 3 项 |
| schema 前置 + 信任锚 | `check_schema.py`、`publish_pubkey.py`、`TRUST.md` | `check_schema` 0；`test_schema_guard`、`test_ledger_bundle` |
| 真库回归 | `inference/tests/test_mysql_live.py`（`DG_TEST_MYSQL=1`，事务内强制回滚） | **5 项** OK（迁移账本/回滚/投影/写者门/幂等） |
| 启动/验收/部署 | `start_all.ps1`、`verify_all.ps1`、compose 补 sequencer/consumer | 全门禁 0 |
| 事件延迟重试 + 位点 + 保留开关 | `dg:events:retry`（5/10/20s，上限 300s，3 轮后死信）、`dg:events:cursor`、`store.redis.events_max`（默认 0=无界） | `test_consumer`（12 项） |
| webhook 端到端演练 | `scripts/webhook_sink.py`（stdlib + HMAC 校验）；真投递：首次成功、断流后 5s 重试成功 | `test_webhook_sink`（3 项）、BACKEND_WORKLOG |
| 信任锚可独立获取 | `keys/dg_ed25519.pub.pem` + `keys/SHA256SUMS`（指纹 `4c29a1c1…`） | `dg_verify --trusted-key keys/dg_ed25519.pub.pem` → VERIFIED |
| **治理面** | `api/admin.py`（`GET /v1/admin/audit`、`GET /v1/admin/overview`）+ `ROLE_ORDER` 加 operator + 网关 3 条路由 | `test_admin_api`（7 项） |
| DB 角色分权（已执行） | `dg_app`/`dg_ro`/`dg_ops` 已在共享 `dg` 库创建 | 探针全过；口令在 `var/db_roles_created.txt`（gitignored） |
| **WORM 写一次** | `objects.py`：`store.worm=true` 同内容幂等/异内容拒绝覆盖/拒绝删除；`store.minio.object_lock_days` 追加 COMPLIANCE Retention；`scripts/check_worm.py` 四步演练 | `test_objects_worm`（7 项）；`check_worm` 在默认关时 SKIP |
| 前端复验页 | `web/src/pages/p-verify` + `/verify` + `api.ts`；已重建 `web/dist` | `verify_dist` PASS、`no-fake` 9/9、`GET :8080/verify` 200；浏览器点击未自动化 |

## 3. 还没做的（按优先级）

### P0 · 上线/比赛前必须（多为外部依赖）

| # | 事项 | 现状/为什么 | 落点 | 阻塞 |
|---|---|---|---|---|
| 1 | 前端轮询 + `async_default` 放量 | 后端 202 已就绪、flag 默认关；前端仍按同步响应解析 | 前端主仓（本仓 `web/` 只是副本） | 前端排期 |
| 2 | 生产 webhook sink 演练 | 本地 sink 已跑通（首投 + 断流后 5s 重试 + 签名校验 + 位点）；生产还需真实域名/TLS/鉴权与长观察 | `DG_WEBHOOK_URL/SECRET`、`inference.consumer --loop` | 需生产 sink |
| 3 | 公钥信任锚对外发布 | `keys/` + `SHA256SUMS` 已入库、可独立获取；**"发到官网/赛方材料"仍需人做** | [TRUST.md](TRUST.md)、`keys/` | 发布渠道 |

### P1 · 剩余架构缺口（需先定语义）

| # | 事项 | 现状 / 决策点 |
|---|---|---|
| 4 | **事件总线默认保留策略** | 已有位点 `dg:events:cursor`、可选上限 `store.redis.events_max`（默认 0=无界）、丢失后 `replay_outbox.py --since` 人工补发。**仍未定**：默认是否设上限（设了就丢最旧，等于放弃 at-least-once）；更彻底做法是"消费者 ack 后才清 outbox 待发标记" |
| 5 | **重试分层** | 已有：进程内 3 次 → 延迟 zset 3 轮（5/10/20s，上限 300s）→ 死信。剩余：按下游状态码区分（4xx 直接死信，5xx 重试）；retry zset 依赖 Redis AOF |
| 6 | **死信重放 CLI** | `dg:q:dead` 仍靠手工/`replay_events.py`（事件侧）；任务死信没有专用 `replay_dead.py` |
| 7 | **KMS/私钥托管** | 私钥仍在 `var/keys/`（本机文件）；`keys/index.json` 只解决公钥并存与轮换，不解决私钥保护 |

### P2 · 产品/比赛

| # | 事项 | 说明 |
|---|---|---|
| 8 | 前端复验页浏览器验收 | 页面已构建、`/verify` 经网关 200；剩余：浏览器点击 + 与真实 task_id 走一遍（接口已通） |
| 9 | 开源包装 | LICENSE（**需负责人选许可证**，不代选）、对外 README、样例数据 |

## 4. 硬约束 / 不能宣称

**硬约束**

- 不改 `D:\DG` 主工作树；不 rebase 已推历史；`web/dist` 只在单侧重建。
- 不新增第三方库（消费者/演练脚本用 stdlib）；算法侧数字只能来自 `bench/`，小样本必须标"无统计效力"。
- `fusion_v2.enabled=false` 默认；`calibrated=false` 的参数不得写成论文值。
- 迁移 forward-only：已应用文件不可改；破坏性 DDL 必须 `-- dg:contract` + 三版本。
- 共享 `dg` 库已迁移；回滚只能 `restore.sql` 或新增前向修复，不能改历史迁移。
- `dg:events:wip` 是崩溃恢复用的在飞集合：**不要手工清空**；消费者重启会自动回队（最坏重复一次，业务按 `event_id` 幂等）。
- WORM 默认 `store.worm=false`；开启前确认重跑/重建流程是否需要覆盖，且对象桶需先开 object-lock 才能用保留期。

**不能宣称**

- ❌ "所有检测已异步"——默认仍是同步，flag 未放量。
- ❌ "webhook 已投产"——本地演练通过，但没有真实 URL/TLS/长观察。
- ❌ "复验页已浏览器验收"——构建与 HTTP 200 有据，真人点击未做。
- ❌ "检测逐位可复现"——`replay` 比对的是语义字段（verdict/confidence/证据图哈希），不复算含时间戳的 `report_sha256`；输入缺失/无报告返回 INCONCLUSIVE。
- ❌ "WORM 已投产"——默认关闭；SeaweedFS S3 未验证 object-lock，需真 MinIO/S3 桶开启后演练。
- ❌ "生产级密钥管理"——私钥仍在 `var/keys/`，无 KMS/HSM；`--trusted-key` 只认显式那一把。
- ❌ "事件总线不丢事件"——Redis 清空/重置会丢已发布未消费的事件（见 P1-4）。
- ❌ "微服务/Kafka/跨区域"——明确不做。

## 5. 运行与验收（复制即用）

```powershell
$py = 'D:\DG\.venv\Scripts\python.exe'
$env:DG_NODE = 'D:\tools\node\node.exe'

& $py -m compileall -q inference scripts bench                      # 0
& $py -m unittest discover -s inference/tests -t .                  # 580 OK (skipped=10)
& $py -m unittest discover -s bench/tests -t .                      # 25 OK (skipped=3)
& $py scripts/audit_capabilities.py                                 # 0
& $py scripts/check_migrations.py                                   # 0
& $py scripts/check_schema.py                                       # 0（7 迁移 / 14 表）
& $py scripts/check_docs.py                                         # 0（需 DG_NODE）
& 'D:\tools\node\node.exe' --test gateway/test/                     # 47/47（40 条路由）
& powershell -ExecutionPolicy Bypass -File scripts/verify_all.ps1   # 全段 0（重写 VERIFICATION.md）
& $py scripts/demo_proof.py                                         # 0（VERIFIED + 篡改 FAILED）
& $py -m inference.relay --once                                     # 0
& $py -m inference.sequencer --once                                 # 0
& $py scripts/check_ledger.py                                       # 0（重算根/验签/快照）
& $py scripts/replay_run.py --task-id <done-task-id>                # 0=reproduced / 2=diverged
& $py scripts/dg_verify.py var/demo/bundle.json --trusted-key keys/dg_ed25519.pub.pem  # 0
$env:DG_TEST_MYSQL = '1'
& $py -m unittest inference.tests.test_mysql_live                    # 5 OK（无 MySQL 时整类 skip，记得 Remove-Item Env:DG_TEST_MYSQL）
```

WORM 演练（会写探针对象；未启用只 SKIP）：`python scripts/check_worm.py`。
密钥轮换（先演练）：`python scripts/rotate_key.py --dry-run`；正式执行后把新指纹发到外部渠道。

## 6. 回滚与应急

| 场景 | 动作 |
|---|---|
| 异步灰度出问题 | 删 `DG_FLAGS` 或设 `async_default.on=false`，重启 API；同步路径仍在 |
| 事件投递打爆下游 | 停 `inference.consumer`；relay 继续入 `dg:events`（有积压但不出站）；恢复后消费者从 wip 回队 |
| 消费者崩溃 | 重启即 `reclaim_events` 回队；重复投递由 `event_delivery` + 业务 `event_id` 幂等挡住 |
| 事件消费失败 | `python scripts/replay_events.py --list/--replay N`；幂等表防重复效果 |
| Redis 被清空/重置（总线丢事件） | `python scripts/replay_outbox.py --since <清空前 ISO> --limit N`（先 `--dry-run` 看条数）；重复投递由 `event_delivery` 挡住 |
| sequencer 抢不到写者门 | 只跳过本轮（日志可见），下一轮自动重试；不要删 `log_head/log_leaf` |
| 检查点疑似被改写 | `python scripts/check_ledger.py --tree-size N`；FAIL 时保留现场，别重算覆盖 |
| 密钥轮换后旧包验不过 | 检查 `keys/index.json` 是否含 retired 公钥；旧 bundle 自带 `pubkeys`，`--trusted-key` 需给对应那把 |
| WORM 误开导致重跑失败 | 临时设 `store.worm=false` 重启进程（配置项，不改代码）；已写入对象不自动删除 |
| 迁移失败/需回退 | 停写入 → `restore.sql` 恢复 → `check_schema`；或新增 `V8__fix_*.sql` 前向修复 |
| 检查点签名异常 | 停 sequencer；保留 `log_leaf`；换钥后发布新指纹，旧 bundle 用旧公钥复验 |
| 队列卡死 | `dg:wip` 过期由看门狗回收（60s）；死信 `dg:q:dead` 人工重放（暂无专用 CLI） |

## 7. 关键文件索引

- 设计：[BACKEND_V2.md](BACKEND_V2.md)、[ARCHITECTURE_DELTA.md](ARCHITECTURE_DELTA.md)、[MIGRATION_POLICY.md](MIGRATION_POLICY.md)、[FLAGS.md](FLAGS.md)、[TRUST.md](TRUST.md)、[DEPLOY.md](DEPLOY.md)
- 代码：`inference/{worker,sequencer,relay,consumer,events,flags,replay}.py`、`inference/orchestrator/pipeline.py`、`inference/store/{repo,redis_store,objects}.py`、`inference/evidence/verify.py`、`inference/api/admin.py`、`inference/observe/metrics.py`
- 迁移：`inference/store/migrations/V1..V7`、`schema.sql`
- 脚本：`scripts/{check_migrations,check_schema,rebuild_projection,replay_events,replay_outbox,replay_run,check_ledger,check_worm,rotate_key,publish_pubkey,dg_verify,migrate_db,start_all,verify_all}`
- 测试：`inference/tests/test_{replay,objects_worm,rotate_key,admin_api,ledger,mysql_live,consumer,projection_rebuild,flags,api_async_flag,worker_shutdown,schema_guard,migrate_runner,migration_policy}.py`
- 部署：`deploy/{docker-compose.yml,docker-compose.app.yml,.env.example}`
- 信任锚：`keys/dg_ed25519.pub.pem`、`keys/SHA256SUMS`、`keys/index.json`（首次轮换后生成）、[TRUST.md](TRUST.md)
- 演练：`scripts/webhook_sink.py`（本地 sink）、`scripts/replay_outbox.py`（总线丢失补发）、`scripts/check_worm.py`、`scripts/replay_run.py`
- 前端复验页：`web/src/pages/p-verify/`、`web/src/services/api.ts`（getBundle/verifyBundle）、`web/src/router/index.tsx`
- 断点：`var/ckpt/lead.md`；源码拆解：`var/research/source-analysis/04-*.md`；v2.1 方案：`var/research/backend-iteration-v2.1.md`

## 8. 下一步第一步（建议顺序）

1. **运维动作**：接生产 webhook sink（本地演练已通）；把 `keys/SHA256SUMS` 的指纹发到官网/赛方材料。
2. **前端主仓**：浏览器点击验收 `/verify`，再补轮询 → `async_default` 10% → 50% → 100%，观察 `dg_projection_age_seconds` 与 202→done 成功率，最后按 `remove_with=v2.3` 删同步路径。
3. **P1-4 事件保留默认**：定"内存有界 vs at-least-once"，再决定 `store.redis.events_max` 默认值。
4. **P1-5 重试分层**：按下游状态码区分重试（4xx 直接死信）。
5. **P1-6 死信 CLI**：补 `replay_dead.py`（任务死信；事件死信已有 `replay_events.py`）。
6. **WORM 投产前**：在真 MinIO/S3 上给证据桶开 object-lock，再跑 `check_worm.py`（当前默认关）。

## 9. 交接检查清单

- [ ] 在 `D:\work\dg-fix-p0` 上跑完 §5 全部门禁（580/25/47/audit/check_migrations/check_schema/check_docs）。
- [ ] `git status` 干净；HEAD 是 `fb2a321` 或其后的 v2.3 提交。
- [ ] 备份文件 `var/db_backup_pre_v3/restore.sql` 可读（别删）。
- [ ] 确认共享 `dg` 库 `schema_migrations` 含 V1–V7（`check_schema` 0）。
- [ ] 跑一次 `check_ledger.py` 与 `replay_run.py`（各 0）；WORM 未启用时 `check_worm.py` 打印 SKIP。
- [ ] 读 §3 的 P0/P1，认领第一项；不要直接改 `D:\DG`。
- [ ] 若要动前端：先确认 `web/` 是副本还是主仓，避免双侧构建。