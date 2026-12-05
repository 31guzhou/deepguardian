# DG 后端交接（2026-12-05 15:20 +08:00，v2.2）

> 阅读顺序：本文件 → [WORKLOG.md](WORKLOG.md) → [CRAF_PROGRESS.md](CRAF_PROGRESS.md) T26 →
> [ARCHITECTURE_DELTA.md](ARCHITECTURE_DELTA.md) → [MIGRATION_POLICY.md](MIGRATION_POLICY.md)。
> 本文只写**可核对的事实**；带"待"字的都是未完成。

## 0. 摘要（30 秒）

后端 v2 / v2.1 / v2.2 已完成并验收：模块化单体（非微服务），四平面五进程；事务 + outbox + 幂等；
Redis 租约队列 + 心跳 + 看门狗 + 死信；Merkle 日志 + Ed25519 检查点 + 自包含 bundle + 离线复验；
异步 202 检测（flag 灰度，默认同步）；独立 sequencer；outbox relay；报告投影 + 重建 + `ledger_seq` 回填；
事件信封 + webhook 消费者（幂等表 + 死信重放 + 在飞队列崩溃恢复 + 租户灰度）；worker 优雅停机；
迁移 forward-only + 三版本纪律；公钥信任锚；跨主机异步对象回退；事件积压指标；启动/验收脚本与 compose 同步。
V1–V7 已应用到共享 `dg` 库（迁移前备份 `var/db_backup_pre_v3/restore.sql`）。

**验收（本机实跑）**：inference **547 OK (skipped=8)**、bench 25 OK (skipped=3)、gateway 46/46、
compile/audit/check_migrations/check_docs/check_schema 全 0、`demo_proof.py` 0、relay/sequencer `--once` 0、
`dg_verify --trusted-key` VERIFIED（fingerprint `4c29a1c1…`）、`DG_TEST_MYSQL=1` 真库 3 项 OK。

**没做**（详见 §3）：前端轮询与复验页（前端主仓）、webhook 真实配置与端到端演练、公钥对外发布、
DB 角色分权执行、事件总线保留/消费位点、消费者多副本租约与延迟重试、LICENSE 选择。

## 1. 仓库与基线

| 项 | 值 |
|---|---|
| worktree | `D:\work\dg-fix-p0`（**只改这里**；`D:\DG` 主工作树归其他会话） |
| 分支 | `feat/lead-fix-p0` |
| HEAD | `cce74ce` `feat(v2.2): 事件延迟重试/位点/保留开关 + webhook 演练 + DB 分权 + 信任锚 + 前端复验页`（前序 `eb24133`、`ea2199e`） |
| 基线 | `0b99ffd` 之后 **24 个提交**（含本轮） |
| 合并 | `git -C D:\DG merge --no-ff feat/lead-fix-p0`（只快进/合并，不 rebase 已推历史） |
| Python | `D:\DG\.venv\Scripts\python.exe`（3.12 / torch 2.11 cu128 / cv2 5.1）；worktree 内 `.venv` 是指向它的目录 junction（gitignored），否则 `verify_all.ps1` 会退回缺 `cryptography` 的内置 runtime |
| Node | `D:\tools\node\node.exe`（`check_docs` 需 `DG_NODE`） |
| 共享库 | MySQL `dg` 已应用 V1–V7；备份 `var/db_backup_pre_v3/restore.sql`（71 KB，CREATE+INSERT） |
| 本机依赖 | MySQL 8.0.43（`D:\data\mysql\mysql-8.0.43-winx64`，datadir `D:\data\mysql-data`）、Redis 8.12（`D:\data\redis\Redis-8.12.0-Windows-x64-msys2`）、SeaweedFS 4.56 S3（:8333，三进程见 DEPLOY §1.1） |

## 2. 已完成（按能力）

| 能力 | 落点 | 验收 |
|---|---|---|
| 事务边界 + outbox + 幂等键 | `repo.transaction()`、`outbox`、`idempotency_keys` | `test_p0_core` |
| 租约队列/心跳/看门狗/死信 | `redis_store` wip/dead、`worker.py` | 同上 |
| Merkle + Ed25519 + 检查点 | `ledger/{merkle,signing,ledger}.py`、`sequencer.py` | `test_ledger*`、`sequencer --once` 0 |
| 证据包 + 离线复验 | `evidence/{bundle,verify}.py`、`scripts/dg_verify.py` | `demo_proof.py` 0；`--trusted-key` VERIFIED |
| 报告投影 + 列表读 + 回填 | `report_projection`、`GET /v1/reports`、`rebuild_projection.py`（按 `report_sha256` 回填 `ledger_seq`） | `test_p0_core`、`test_projection_rebuild`（5 项） |
| 异步 202 + 弃用头 | `POST /v1/detect/image/async`、同步路径 `Deprecation/Sunset/Link` | `test_api_async_flag` |
| 灰度 flag | `inference/flags.py`、`docs/FLAGS.md` | `test_flags`（6 项）、`test_api_async_flag`（3 项） |
| **跨主机异步** | `pipeline._object_get`：本机缺失回退 `dg-upload/<task_id>/<basename>`；`run_batch` 也双写桶 | `test_object_fallback`（4 项） |
| 事件信封 + 消费者 + 死信 | `events.py`、`consumer.py`、V7、`replay_events.py` | `test_consumer`（8 项） |
| 消费者在飞队列 + 出站灰度 | `BRPOPLPUSH` → `dg:events:wip` + 启动 `reclaim_events`（崩溃最多重投一次）；`dg:events:consumer:<id>` 心跳让多副本不互抢 wip；relay 侧 `event_consumer` flag：未命中留在 outbox（不丢） | 同上、`test_p0_core` |
| 总线丢失恢复 | `scripts/replay_outbox.py --since ... [--dry-run]`：已发布事件按时间窗补推回总线（重复由幂等表挡） | `test_replay_outbox`（3 项） |
| 事件可观测 | `dg_events_depth` / `dg_events_dead_depth` / `dg_outbox_pending` / `dg_event_total{status}` | `/metrics` |
| 优雅停机 | `worker.run_forever(stop_event)` + SIGTERM/SIGINT | `test_worker_shutdown` |
| 迁移纪律 + 门禁 | `MIGRATION_POLICY.md`、`check_migrations.py`、`baseline --through` | 迁移门禁 4 项 + runner 3 项 |
| schema 前置 + 信任锚 | `check_schema.py`、`publish_pubkey.py`、`TRUST.md` | `check_schema` 0；`test_schema_guard`、`test_ledger_bundle` |
| 真库回归 | `inference/tests/test_mysql_live.py`（`DG_TEST_MYSQL=1`，事务内强制回滚） | 3 项 OK |
| 启动/验收/部署 | `start_all.ps1`（schema→sequencer→consumer 条件启动）、`verify_all.ps1` 12 段、compose 补 sequencer/consumer | 全门禁 0 |
| 事件延迟重试 + 位点 + 保留开关 | `dg:events:retry` zset（5s→10s→20s…上限 300s，3 轮后死信）、`dg:events:cursor`、`store.redis.events_max`（默认 0=无界） | `test_consumer`（12 项） |
| webhook 端到端演练 | `scripts/webhook_sink.py`（stdlib + HMAC 校验）；真投递：首次成功、断流后 5s 重试成功 | `test_webhook_sink`（3 项）、WORKLOG |
| 信任锚可独立获取 | `keys/dg_ed25519.pub.pem` + `keys/SHA256SUMS`（指纹 `4c29a1c1…`） | `dg_verify --trusted-key keys/dg_ed25519.pub.pem` → VERIFIED |
| DB 角色分权（已执行） | `dg_app`（DML）/ `dg_ro`（只读）/ `dg_ops`（DDL）已在共享 `dg` 库创建 | 探针：app DML ok、DDL 拒；ro SELECT ok、DDL 拒；ops CREATE/DROP ok；口令在 `var/db_roles_created.txt`（gitignored） |
| 前端复验页 | `web/src/pages/p-verify` + `/verify` 路由 + `api.ts` 的 `getBundle/verifyBundle`；已用 app 仓库 `tsc -b` + `vite build` 重建 `web/dist` | `verify_dist` PASS、`verify_no_fake` 9/9、`GET :8080/verify` → 200（SPA 回退）；浏览器点击未自动化 |

## 3. 还没做的（按优先级）

### P0 · 上线/比赛前必须（多为外部依赖）

| # | 事项 | 现状/为什么 | 落点 | 阻塞 |
|---|---|---|---|---|
| 1 | 前端轮询 + `async_default` 放量 | 后端 202 已就绪、flag 默认关；前端仍按同步响应解析。复验页代码已交（见 P2-7） | 前端主仓（本仓 `web/` 只是副本） | 前端排期 |
| 2 | 生产 webhook sink 演练 | 已用本地 `scripts/webhook_sink.py` 跑通端到端（首投 + 断流后 5s 延迟重试 + 签名校验 + 位点）；生产还需真实域名/TLS/鉴权与长时间观察 | `DG_WEBHOOK_URL/SECRET`、`inference.consumer --loop` | 需生产 sink |
| 3 | 公钥信任锚对外发布 | `keys/dg_ed25519.pub.pem` + `keys/SHA256SUMS`（指纹 `4c29a1c1…`）已入库，可被独立获取；**"发到官网/赛方材料"这个动作仍需人做** | [TRUST.md](TRUST.md)、`keys/` | 发布渠道 |

### P1 · 剩余架构缺口（需先定语义）

| # | 事项 | 现状 / 决策点 |
|---|---|---|
| 4 | **事件总线默认保留策略** | 已补：消费位点 `dg:events:cursor`（`dg_event_cursor_age_seconds`）、可选上限 `store.redis.events_max`（默认 0=无界）、丢失后 `replay_outbox.py --since` 人工补发。**仍未定**：默认是否设上限（设了就丢最旧，等于放弃 at-least-once）；更彻底做法是"消费者 ack 后才清 outbox 待发标记"，属改投递语义 |
| 5 | **重试策略调参**（低优先） | 已有：进程内 3 次（0.1/0.2s）→ 延迟 zset 3 轮（5/10/20s，上限 300s）→ 死信。剩余：轮次/退避是否按下游错误码区分（4xx 不重试、5xx 重试）；retry zset 依赖 Redis 持久化（AOF 已开） |

### P2 · 产品/比赛

| # | 事项 | 说明 |
|---|---|---|
| 6 | 前端复验页浏览器验收 | 页面已构建（`web/dist` 已重建，`/verify` 经网关 200），`tsc`/`vite`/`verify_dist`/`no-fake` 全过；剩余：浏览器点击验证 + 与后端真实 task_id 走一遍（后端接口已通） |
| 7 | 开源包装 | LICENSE（**需负责人选许可证**，本轮不代选）、对外 README、样例数据 |

## 4. 硬约束 / 不能宣称

**硬约束**

- 不改 `D:\DG` 主工作树；不 rebase 已推历史；`web/dist` 只在单侧重建。
- 不新增第三方库（消费者用 stdlib `urllib`）；算法侧数字只能来自 `bench/`，小样本必须标"无统计效力"。
- `fusion_v2.enabled=false` 默认；`calibrated=false` 的参数不得写成论文值。
- 迁移 forward-only：已应用文件不可改；破坏性 DDL 必须 `-- dg:contract` + 三版本。
- 共享 `dg` 库已迁移；回滚只能 `restore.sql` 或新增前向修复，不能改历史迁移。
- `dg:events:wip` 是崩溃恢复用的在飞集合：**不要手工清空**；消费者重启会自动回队（最坏重复一次，业务按 `event_id` 幂等）。

**不能宣称**

- ❌ "所有检测已异步"——默认仍是同步，flag 未放量。
- ❌ "webhook 已投产"——代码就绪，但没有真实 URL/演练。
- ❌ "前端可自助复验"——复验页未做。
- ❌ "生产级密钥管理"——私钥仍在 `var/keys/`，无 KMS/HSM。
- ❌ "事件总线不丢事件"——Redis 清空/重置会丢已发布未消费的事件（见 P1-5）。
- ❌ "微服务/Kafka/跨区域"——明确不做。

## 5. 运行与验收（复制即用）

```powershell
$py = 'D:\DG\.venv\Scripts\python.exe'
$env:DG_NODE = 'D:\tools\node\node.exe'

& $py -m compileall -q inference scripts bench                      # 0
& $py -m unittest discover -s inference/tests -t .                  # 547 OK (skipped=8)
& $py -m unittest discover -s bench/tests -t .                      # 25 OK (skipped=3)
& $py scripts/audit_capabilities.py                                 # 0
& $py scripts/check_migrations.py                                   # 0
& $py scripts/check_schema.py                                       # 0（7 迁移 / 14 表）
& $py scripts/check_docs.py                                         # 0（需 DG_NODE）
& 'D:\tools\node\node.exe' --test gateway/test/                     # 46/46
& powershell -ExecutionPolicy Bypass -File scripts/verify_all.ps1   # 12 段 0（第 12 段需 8081/8080 在线；重写 VERIFICATION.md）
& $py scripts/demo_proof.py                                         # 0（VERIFIED + 篡改 FAILED）
& $py -m inference.relay --once                                     # 0
& $py -m inference.sequencer --once                                 # 0
& $py scripts/dg_verify.py var/demo/bundle.json --trusted-key var/keys/dg_ed25519.pub.pem  # 0
$env:DG_TEST_MYSQL = '1'
& $py -m unittest inference.tests.test_mysql_live                    # 3 OK（无 MySQL 时整类 skip，记得 Remove-Item Env:DG_TEST_MYSQL）
```

## 6. 回滚与应急

| 场景 | 动作 |
|---|---|
| 异步灰度出问题 | 删 `DG_FLAGS` 或设 `async_default.on=false`，重启 API；同步路径仍在 |
| 事件投递打爆下游 | 停 `inference.consumer`；relay 继续入 `dg:events`（有积压但不出站）；恢复后消费者从 wip 回队 |
| 消费者崩溃 | 重启即 `reclaim_events` 回队；重复投递由 `event_delivery` + 业务 `event_id` 幂等挡住 |
| 事件消费失败 | `python scripts/replay_events.py --list/--replay N`；幂等表防重复效果 |
| Redis 被清空/重置（总线丢事件） | `python scripts/replay_outbox.py --since <清空前 ISO> --limit N`（先 `--dry-run` 看条数）；重复投递由 `event_delivery` 挡住 |
| 迁移失败/需回退 | 停写入 → `restore.sql` 恢复 → `check_schema`；或新增 `V8__fix_*.sql` 前向修复 |
| 检查点签名异常 | 停 sequencer；保留 `log_leaf`；换钥后发布新指纹，旧 bundle 用旧公钥复验 |
| 队列卡死 | `dg:wip` 过期由看门狗回收（60s）；死信 `dg:q:dead` 人工重放（暂无 CLI） |

## 7. 关键文件索引

- 设计：[BACKEND_V2.md](BACKEND_V2.md)、[ARCHITECTURE_DELTA.md](ARCHITECTURE_DELTA.md)、[MIGRATION_POLICY.md](MIGRATION_POLICY.md)、[FLAGS.md](FLAGS.md)、[TRUST.md](TRUST.md)、[DEPLOY.md](DEPLOY.md)
- 代码：`inference/{worker,sequencer,relay,consumer,events,flags}.py`、`inference/orchestrator/pipeline.py`、`inference/store/{repo,redis_store,objects}.py`、`inference/evidence/verify.py`、`inference/observe/metrics.py`
- 迁移：`inference/store/migrations/V1..V7`、`schema.sql`
- 脚本：`scripts/{check_migrations,check_schema,rebuild_projection,replay_events,replay_outbox,publish_pubkey,dg_verify,migrate_db,start_all,verify_all}`
- 测试：`inference/tests/test_{object_fallback,mysql_live,consumer,projection_rebuild,flags,api_async_flag,worker_shutdown,schema_guard,migrate_runner,migration_policy}.py`
- 部署：`deploy/{docker-compose.yml,docker-compose.app.yml,.env.example}`
- 信任锚：`keys/dg_ed25519.pub.pem`、`keys/SHA256SUMS`、[TRUST.md](TRUST.md)
- 演练：`scripts/webhook_sink.py`（本地 sink）、`scripts/replay_outbox.py`（总线丢失补发）
- 前端复验页：`web/src/pages/p-verify/`、`web/src/services/api.ts`（getBundle/verifyBundle）、`web/src/router/index.tsx`
- 断点：`var/ckpt/lead.md`；源码拆解：`var/research/source-analysis/04-*.md`；v2.1 方案：`var/research/backend-iteration-v2.1.md`

## 8. 下一步第一步（建议顺序）

1. **P0-2/P0-3 运维动作**：接生产 webhook sink（本地演练已通）；把 `keys/SHA256SUMS` 的指纹发到官网/赛方材料。
2. **前端主仓**：先做浏览器点击验收 `/verify`（dist 已重建），再补轮询 → `async_default` 10% → 50% → 100%，观察 `dg_projection_age_seconds` 与 202→done 成功率，最后按 `remove_with=v2.3` 删同步路径。
3. **P1-5 现状**：总线丢失已有 `replay_outbox.py` 人工补发；剩余是"内存有界 vs at-least-once"的默认策略选择（做之前别设 list 上限）。
4. **P1-4 事件保留默认**：定"内存有界 vs at-least-once"，再决定 `store.redis.events_max` 默认值或 ack 后再清 outbox。
5. **P1-5 重试分层**：按下游状态码区分重试（4xx 直接死信），减少无意义重试。

## 9. 交接检查清单

- [ ] 在 `D:\work\dg-fix-p0` 上跑完 §5 全部门禁（547/25/46/audit/check_migrations/check_schema/check_docs）。
- [ ] `git status` 干净；HEAD 是 `a546f0e` 或其后的 v2.2 提交。
- [ ] 备份文件 `var/db_backup_pre_v3/restore.sql` 可读（别删）。
- [ ] 确认共享 `dg` 库 `schema_migrations` 含 V1–V7（`check_schema` 0）。
- [ ] 读 §3 的 P0/P1，认领第一项；不要直接改 `D:\DG`。
- [ ] 若要动前端：先确认 `web/` 是副本还是主仓，避免双侧构建。