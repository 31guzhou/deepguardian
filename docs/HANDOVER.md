# DG 后端交接（2026-12-05 13:35 +08:00）

> 阅读顺序：本文件 → [WORKLOG.md](WORKLOG.md) → [CRAF_PROGRESS.md](CRAF_PROGRESS.md) T25 →
> [ARCHITECTURE_DELTA.md](ARCHITECTURE_DELTA.md) → [MIGRATION_POLICY.md](MIGRATION_POLICY.md)。
> 本文只写**可核对的事实**；带"待"字的都是未完成。

## 0. 摘要（30 秒）

后端 v2 / v2.1 已完成并验收：模块化单体（非微服务），四平面五进程；事务 + outbox + 幂等；
Redis 租约队列 + 心跳 + 看门狗 + 死信；Merkle 日志 + Ed25519 检查点 + 自包含 bundle + 离线复验；
异步 202 检测（flag 灰度，默认同步）；独立 sequencer；outbox relay；报告投影 + 重建；
事件信封 + webhook 消费者 + 幂等表 + 死信重放；worker 优雅停机；迁移 forward-only + 三版本纪律；
公钥信任锚。V1–V7 已应用到共享 `dg` 库（迁移前备份在 `var/db_backup_pre_v3/restore.sql`）。

**验收**：inference **523 OK (skipped=5)**、bench 25 OK (skipped=3)、gateway 46/46、compile/audit/
check_migrations/check_docs/check_schema 全 0、`demo_proof.py` 0、`dg_verify --trusted-key` VERIFIED。

**没做**（详见 §3）：前端轮询与复验页、webhook 真实配置与端到端演练、公钥对外发布、跨主机异步读取、
事件总线可观测/保留、消费端并发与延迟重试、DB 角色分权、P3 开源包装。

## 1. 仓库与基线

| 项 | 值 |
|---|---|
| worktree | `D:\work\dg-fix-p0`（**只改这里**；`D:\DG` 主工作树归其他会话） |
| 分支 | `feat/lead-fix-p0` |
| HEAD | `3e10dee feat(v2.1): 演进纪律 + 读写分离 + 事件闭环 + 运维信任锚` |
| 基线 | `0b99ffd` 之后 **22 个提交**（含本会话） |
| 合并 | `git -C D:\DG merge --no-ff feat/lead-fix-p0`（只快进/合并，不 rebase 已推历史） |
| Python | `D:\DG\.venv\Scripts\python.exe`（3.12 / torch 2.11 cu128 / cv2 5.1） |
| Node | `D:\tools\node\node.exe`（`check_docs` 需 `DG_NODE`） |
| 共享库 | MySQL `dg` 已应用 V1–V7；备份 `var/db_backup_pre_v3/restore.sql`（71 KB，CREATE+INSERT） |

## 2. 已完成（按能力）

| 能力 | 落点 | 验收 |
|---|---|---|
| 事务边界 + outbox + 幂等键 | `repo.transaction()`、`outbox`、`idempotency_keys` | `test_p0_core` |
| 租约队列/心跳/看门狗/死信 | `redis_store` wip/dead、`worker.py` | 同上 |
| Merkle + Ed25519 + 检查点 | `ledger/{merkle,signing,ledger}.py`、`sequencer.py` | `test_ledger*`、`sequencer --once` 0 |
| 证据包 + 离线复验 | `evidence/{bundle,verify}.py`、`scripts/dg_verify.py` | `demo_proof.py` 0；`--trusted-key` VERIFIED |
| 报告投影 + 列表读 | `report_projection`、`GET /v1/reports` | `test_p0_core`、`test_projection_rebuild` |
| 异步 202 + 弃用头 | `POST /v1/detect/image/async`、同步路径 `Deprecation/Sunset/Link` | `test_api_async_flag` |
| 灰度 flag | `inference/flags.py`、`docs/FLAGS.md` | `test_flags`（6 项） |
| 投影新鲜度 + 重建 | `app._refresh_gauges`、`scripts/rebuild_projection.py` | 指标 + 3 项测试 |
| 事件信封 + 消费者 + 死信 | `events.py`、`consumer.py`、V7、`replay_events.py` | `test_consumer`（5 项） |
| 优雅停机 | `worker.run_forever(stop_event)` + SIGTERM/SIGINT | `test_worker_shutdown` |
| 迁移纪律 + 门禁 | `MIGRATION_POLICY.md`、`check_migrations.py`、`baseline --through` | 迁移门禁 4 项 + runner 3 项 |
| schema 前置 + 信任锚 | `check_schema.py`、`publish_pubkey.py`、`TRUST.md` | `check_schema` 0；`test_schema_guard`、`test_ledger_bundle` |

## 3. 还没做的（按优先级）

### P0 · 上线/比赛前必须

| # | 事项 | 现状/为什么 | 落点 | 阻塞 |
|---|---|---|---|---|
| 1 | 前端轮询 + `async_default` 放量 | 后端 202 已就绪，flag 默认关；前端仍按同步响应解析 | 前端仓库（本仓 `web/` 只是副本） | 前端排期 |
| 2 | webhook 真实配置与端到端演练 | 消费者只过了 fake deliver 单测；未对真实 sink 跑过 | `DG_WEBHOOK_URL/SECRET`、`inference.consumer --loop` | 需 sink |
| 3 | 公钥信任锚对外发布 | 流程与 CLI 已交付；**没有实际发布指纹**，复验方仍只能信 bundle 内公钥 | `publish_pubkey.py`、`docs/TRUST.md` | 发布渠道 |
| 4 | DB 角色分权执行 | `scripts/db_roles.sql`（app/ro/ops）已交付但未执行；当前应用仍用 `dg` 全能账号 | 需 DBA 权限 | `dg` 用户无 CREATE USER/GRANT |

### P1 · 架构缺口（代码没写完）

| # | 事项 | 细节 |
|---|---|---|
| 5 | **跨主机异步** | `execute_task` 只读本地 `task.file_path`；API 与 worker 不同机时 `file_missing`。对象桶已写入（`_object_put`），但 worker 没有 `_object_get` 回退。修法：本地缺失时回退 `dg-upload/<task_id>/<basename>`，补一个 monkeypatch 单测 |
| 6 | 事件总线可观测/保留 | 无 `dg_events_depth` / `dg_events_dead_depth` 指标；`dg:events` 是 Redis list，无消费位点/保留策略；Redis 清空后已标 published 的事件不会重发（outbox 只保证投递到总线） |
| 7 | 消费者并发与延迟重试 | 当前单进程、进程内 3 次退避；多副本会重复投递（幂等表能挡住效果，但浪费）；无租约/延迟队列 |
| 8 | 投影 `ledger_seq` 回填 | 重建脚本写 `ledger_seq=None`；report→leaf 需要按 `report_sha256` 反查 `log_leaf.payload`，当前未做 |
| 9 | `event_consumer` flag 接线 | 已登记但消费者不看 flag；灰度能力没生效 |
| 10 | 启动/验收脚本未同步 | `start_all.ps1` 未跑 `check_schema`、未起 sequencer/consumer；`verify_all.ps1` 仍是 10 段，未含 `check_migrations/check_schema` |
| 11 | MySQL 真库回归 | 迁移/事务/投影在真库只做过一次人工验证；单测默认 memory，CI 无 MySQL 服务 |
| 12 | `docs/BACKEND_V2.md` §12 历史 | 已补 `c2d7a24` / `3e10dee`；`a23cbff` 未列（文档对照表提交） |

### P2 · 产品/比赛

| # | 事项 | 说明 |
|---|---|---|
| 13 | 前端复验页 | 上传 bundle → 展示 VERIFIED/FAILED + reasons + 可信公钥指纹 |
| 14 | 开源包装 | LICENSE、对外 README、docker-compose（14 表/新增进程）、样例数据 |
| 15 | 部署资产 | `deploy/docker-compose.yml` 仍是旧结构说明；`DEPLOY.md` 已更新，compose 未核 |

## 4. 硬约束 / 不能宣称

**硬约束**

- 不改 `D:\DG` 主工作树；不 rebase 已推历史；`web/dist` 只在单侧重建。
- 不新增第三方库（消费者用 stdlib `urllib`）；算法侧数字只能来自 `bench/`，小样本必须标"无统计效力"。
- `fusion_v2.enabled=false` 默认；`calibrated=false` 的参数不得写成论文值。
- 迁移 forward-only：已应用文件不可改；破坏性 DDL 必须 `-- dg:contract` + 三版本。
- 共享 `dg` 库已迁移；回滚只能 `restore.sql` 或新增前向修复，不能改历史迁移。

**不能宣称**

- ❌ "所有检测已异步"——默认仍是同步，flag 未放量。
- ❌ "webhook 已投产"——代码就绪，但没有真实 URL/演练。
- ❌ "前端可自助复验"——复验页未做。
- ❌ "生产级密钥管理"——私钥仍在 `var/keys/`，无 KMS/HSM。
- ❌ "微服务/Kafka/跨区域"——明确不做。

## 5. 运行与验收（复制即用）

```powershell
$py = 'D:\DG\.venv\Scripts\python.exe'
$env:DG_NODE = 'D:\tools\node\node.exe'

& $py -m compileall -q inference scripts bench                      # 0
& $py -m unittest discover -s inference/tests -t .                  # 523 OK (skipped=5)
& $py -m unittest discover -s bench/tests -t .                      # 25 OK (skipped=3)
& $py scripts/audit_capabilities.py                                 # 0
& $py scripts/check_migrations.py                                   # 0
& $py scripts/check_schema.py                                       # 0（7 迁移 / 14 表）
& $py scripts/check_docs.py                                         # 0（需 DG_NODE）
& 'D:\tools\node\node.exe' --test gateway/test/                     # 46/46
& $py scripts/demo_proof.py                                         # 0（VERIFIED + 篡改 FAILED）
& $py -m inference.relay --once                                     # 0
& $py -m inference.sequencer --once                                 # 0
& $py scripts/dg_verify.py var/demo/bundle.json --trusted-key var/keys/dg_ed25519.pub.pem  # 0
```

## 6. 回滚与应急

| 场景 | 动作 |
|---|---|
| 异步灰度出问题 | 删 `DG_FLAGS` 或设 `async_default.on=false`，重启 API；同步路径仍在 |
| 事件投递打爆下游 | 停 `inference.consumer`；relay 继续入 `dg:events`（有积压但不出站） |
| 事件消费失败 | `python scripts/replay_events.py --list/--replay N`；幂等表防重复效果 |
| 迁移失败/需回退 | 停写入 → `restore.sql` 恢复 → `check_schema`；或新增 `V8__fix_*.sql` 前向修复 |
| 检查点签名异常 | 停 sequencer；保留 `log_leaf`；换钥后发布新指纹，旧 bundle 用旧公钥复验 |
| 队列卡死 | `dg:wip` 过期由看门狗回收（60s）；死信 `dg:q:dead` 人工重放（暂无 CLI） |

## 7. 关键文件索引

- 设计：[BACKEND_V2.md](BACKEND_V2.md)、[ARCHITECTURE_DELTA.md](ARCHITECTURE_DELTA.md)、[MIGRATION_POLICY.md](MIGRATION_POLICY.md)、[FLAGS.md](FLAGS.md)、[TRUST.md](TRUST.md)
- 代码：`inference/{worker,sequencer,relay,consumer,events,flags}.py`、`inference/orchestrator/pipeline.py`、`inference/store/{repo,redis_store}.py`、`inference/evidence/verify.py`
- 迁移：`inference/store/migrations/V1..V7`、`schema.sql`
- 脚本：`scripts/{check_migrations,check_schema,rebuild_projection,replay_events,publish_pubkey,dg_verify,migrate_db}.py`
- 断点：`var/ckpt/lead.md`；源码拆解：`var/research/source-analysis/04-*.md`；v2.1 方案：`var/research/backend-iteration-v2.1.md`

## 8. 下一步第一步（建议顺序）

1. **跨主机异步回退**（P1-5）：`execute_task` 本地文件缺失时从 `dg-upload` 取；这是后端唯一会直接导致 202 任务失败的硬缺口，改动小且有单测可加。
2. **事件可观测**（P1-6）：加 `dg_events_depth` / `dg_events_dead_depth` gauge，`/metrics` 可看积压，再谈并发。
3. **前端轮询上线后**再动 `async_default`：先 10% 租户，观察 202→done 成功率与 `dg_projection_age_seconds`，再 50%→100%，最后按 `remove_with=v2.3` 删同步路径。
4. webhook 真实 sink 演练 + 公钥发布，属于运维动作，可与 1/2 并行。

## 9. 交接检查清单

- [ ] 在 `D:\work\dg-fix-p0` 上跑完 §5 六道门禁（523/25/46/audit/check_docs/check_schema）。
- [ ] `git status` 干净；HEAD 是 `3e10dee` 或其后继。
- [ ] 备份文件 `var/db_backup_pre_v3/restore.sql` 可读（别删）。
- [ ] 确认共享 `dg` 库 `schema_migrations` 含 V1–V7。
- [ ] 读 §3 的 P0/P1，认领第一项；不要直接改 `D:\DG`。
- [ ] 若要动前端：先确认 `web/` 是副本还是主仓，避免双侧构建。