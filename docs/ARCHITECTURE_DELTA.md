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
4. **前端复验页**：未做（前端主仓）。
5. **总线保留/消费位点**：`dg:events` 无上限且 Redis 清空后已 `published` 的 outbox 不重发；要不要"内存有界"须先定语义（见 `HANDOVER §3` P1-5）。
6. **消费者长退避**：多副本已安全（list pop 原子 + `dg:events:consumer:<id>` 心跳防抢 wip）；失败重试仍是进程内 3 次 0.1/0.2s，没有延迟队列，长故障靠死信 + replay。
7. **迁移**：V3–V7 已在共享 `dg` 库应用（应用前备份 `var/db_backup_pre_v3/restore.sql`）；新环境按 `docs/MIGRATION_POLICY.md` 执行。

## 4. 口径建议

- 可以说："后端完成四平面/五进程架构；检测异步路径、独立 sequencer、事件消费者（灰度/幂等/死信/崩溃恢复）与离线信任锚均已落地；
  跨主机异步对象回退、事件积压指标、投影 `ledger_seq` 回填已补；迁移 V1–V7 已应用；真库回归 3 项通过。"
- 不能说："所有检测都已异步"（默认仍同步，flag 未放量）、"webhook 已投产"（需配置 URL + 演练）、
  "前端可自助复验"（复验页未做）、"事件总线不丢"（Redis 清空会丢已发布未消费事件）。
- 验证命令：`inference 534`（以实跑为准）、`bench 25`、`gateway 46/46`、`check_schema 0`、`audit`、`check_docs`、
  `demo_proof.py`、`DG_TEST_MYSQL=1 test_mysql_live`。