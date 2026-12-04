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
| 事件 | outbox + relay 至少一次投递 | ✅ worker 内 relay → `dg:events` → `inference/consumer.py`（幂等表/死信/重放） | webhook 需配置 URL |

## 2. 一致性/数据

| 能力 | 蓝图 | 现状 |
|---|---|---|
| 事务边界 | 报告+证据+任务+事件同事务 | ✅ `repo.transaction()` |
| 幂等 | `Idempotency-Key` | ✅ 同步/异步单图均支持 |
| 版本/只追加 | 证据链只追加 | ✅ leaf-only；head 由 sequencer 出 |
| 读模型 | 列表读投影 | ✅ `report_projection` + `/v1/reports` |
| 演进纪律 | 前向迁移、三版本删列、弃用双坐标 | ✅ `docs/MIGRATION_POLICY.md` + `check_migrations.py` + `docs/FLAGS.md` |
| 数据库角色 | app/ro/ops 分权 | ⚠️ 脚本已交付，未在库上执行 |

## 3. 还没做的（明确）

1. **默认异步**：`async_default` flag 已接入同步端点，但默认关；等前端轮询上线后按百分比放量。
2. **webhook 消费**：`inference/consumer.py` + V7 已交付；部署需配 `DG_WEBHOOK_URL` / `DG_WEBHOOK_SECRET`。
3. **公钥信任**：`--trusted-key` 与发布流程已交付（`docs/TRUST.md`），生产需实际发布指纹。
4. **前端复验页**：未做。
5. **迁移**：V3–V7 已在共享 `dg` 库应用（应用前备份 `var/db_backup_pre_v3/restore.sql`）；新环境按 `docs/MIGRATION_POLICY.md` 执行。

## 4. 口径建议

- 可以说："后端完成四平面/五进程架构；检测异步路径、独立 sequencer、事件消费者与离线信任锚均已落地；
  迁移 V1–V7 已应用。"
- 不能说："所有检测都已异步"（默认仍同步，flag 未放量）、"webhook 已投产"（需配置 URL）、
  "前端可自助复验"（复验页未做）。
- 验证命令：`inference 523`（以实跑为准）、`gateway 46/46`、`check_schema 0`、`audit`、`check_docs`、`demo_proof.py`。