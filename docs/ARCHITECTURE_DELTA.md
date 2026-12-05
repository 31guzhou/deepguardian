# DG 架构对照：目标 vs 现状（2026-12-05）

> 用途：防止"说升级、其实只升了一半"。左列是蓝图（四平面 + 五进程），右列是可代码验证的现状。

## 1. 进程/平面

| 平面 | 蓝图目标 | 现状 | 差距 |
|---|---|---|---|
| 入口 | gateway 只做反代/限流 | ✅ 36 条路由，无业务逻辑 | 无 |
| 取证 | api 只校验/落库/入队，**不跑检测** | ⚠️ 同步接口仍跑检测；异步接口已不跑 | 默认路径未切（前端兼容） |
| 分析 | worker 消费队列执行检测 | ✅ 租约/心跳/看门狗/重试/死信 | 无 |
| 证明 | sequencer 独立进程批量出根 | ✅ `inference/sequencer.py` | bundle 仍保留按需兜底 |
| 复验 | 离线 CLI，不信任服务端 | ✅ `scripts/dg_verify.py` + `--trusted-key` | 公钥发布流程见 `docs/TRUST.md` |
| 事件 | outbox + relay 至少一次投递 | ✅ relay → `dg:events` → `consumer`（幂等表/死信/重放/在飞队列/租户灰度/积压指标） | 总线保留与消费位点、多副本租约（见 §3） |

## 2. 一致性/数据

| 能力 | 蓝图 | 现状 |
|---|---|---|
| 事务边界 | 报告+证据+任务+事件同事务 | ✅ `repo.transaction()` |
| 幂等 | `Idempotency-Key` | ✅ 同步/异步单图均支持 |
| 版本/只追加 | 证据链只追加 | ✅ leaf-only；head 由 sequencer 出 |
| 读模型 | 列表读投影 | ✅ `report_projection` + `/v1/reports` |
| 演进纪律 | 前向迁移、三版本删列、弃用双坐标 | ✅ `docs/MIGRATION_POLICY.md` + `check_migrations.py` + `docs/FLAGS.md` |
| 数据库角色 | app/ro/ops 分权 | ⚠️ 脚本已交付，未在库上执行 |
| 跨主机异步 | 上传件双写对象桶，worker 可回退取回 | ✅ `_object_get` 回退（本地缺失时）+ `run_batch` 双写 |
| 事件可观测 | 积压/死信可见 | ✅ `dg_events_depth` / `dg_events_dead_depth` / `dg_event_total{status}` |

## 3. 还没做的（明确）

1. **默认异步**：`async_default` flag 已接入同步端点，但默认关；等前端轮询上线后按百分比放量。
2. **webhook 生产演练**：consumer 代码/灰度/在飞队列已就绪；部署需配 `DG_WEBHOOK_URL` / `DG_WEBHOOK_SECRET` 并对真实 sink 跑一条 + 死信重放。
3. **公钥信任**：`--trusted-key` 与发布流程已交付（`docs/TRUST.md`），生产需实际发布指纹。
4. **前端复验页**：已构建 `web/dist`（`/verify` 经网关 200，bundle 复验走真接口）；浏览器点击验收未做。
5. **总线保留/消费位点**：已有位点 `dg:events:cursor`、延迟重试 `dg:events:retry`（5/10/20s，上限 300s，3 轮死信）、可选上限 `store.redis.events_max`（默认 0=无界）；Redis 清空后已 `published` 的 outbox 仍不自动重发，靠 `replay_outbox.py --since` 补；默认是否设上限仍待定（`HANDOVER §3` P1-4）。
6. **消费者重试**：多副本已安全（list pop 原子 + `dg:events:consumer:<id>` 心跳防抢 wip）；失败重试进程内 3 次 → 延迟 zset 3 轮（5/10/20s，上限 300s）→ 死信；按下游状态码分层（4xx 直接死信）仍待做。
7. **迁移**：V3–V7 已在共享 `dg` 库应用（应用前备份 `var/db_backup_pre_v3/restore.sql`）；新环境按 `docs/MIGRATION_POLICY.md` 执行。
8. **文档-代码一致性（v2.3）**：证明平面写者门/检查点幂等/`log_subtree` 审计读路径、多公钥 bundle 与 `rotate_key.py`、operator 治理面（`/v1/admin/{overview,audit}`）、检测重放（`replay_run.py` + `POST /v1/admin/replay/{task_id}`）、WORM（默认关）均已落地并有测试。
9. **仍未做**：生产 webhook sink 与长观察、指纹对外发布、事件保留默认、重试分层、任务死信 CLI、KMS/私钥托管、LICENSE。

## 4. 口径建议

- 可以说："后端完成四平面/五进程架构；检测异步路径、独立 sequencer（跨进程单写者+幂等检查点）、事件消费者（灰度/幂等/死信/崩溃恢复/延迟重试）、离线信任锚（多公钥/轮换索引）均已落地；跨主机异步对象回退、事件积压指标、投影 `ledger_seq` 回填已补；治理面（operator 跨租户审计/总览）与检测重放已落地；WORM 可配置（默认关）；迁移 V1–V7 已应用；真库回归 5 项通过。"
- 不能说："所有检测都已异步"（默认仍同步，flag 未放量）、"webhook 已投产"（仅本地演练）、
  "复验页已浏览器验收"（构建与 HTTP 200 有据，真人点击未做）、"检测逐位可复现"（replay 只比对语义字段）、
  "WORM 已投产"（默认关，SeaweedFS object-lock 未验证）、"事件总线不丢"（Redis 清空会丢已发布未消费事件）。
- 验证命令：`inference 580`（以实跑为准）、`bench 25`、`gateway 47/47`、`check_schema 0`、`audit`、`check_docs`、
  `demo_proof.py`、`check_ledger.py`、`replay_run.py --task-id`、`DG_TEST_MYSQL=1 test_mysql_live`（5 项）。