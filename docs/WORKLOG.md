# DG 后端工作日志（append-only）

> 规则：只在末尾追加；不改旧条目。时间来自会话采样，未采样的用阶段名。
> 每条写：动作 / 结果 / 证据 / 下一步。源码事实与设计见 [HANDOVER.md](HANDOVER.md)。

## 2026-12-05 · 会话压缩前（P0–P2 与架构补齐）

- **动作**：在 `D:\work\dg-fix-p0` 切出 `feat/lead-fix-p0`，按 RQ/Trillian/immudb/OpenCTI 源码核验实现
  P0（事务/outbox/幂等、租约队列、看门狗）、P1（Merkle+Ed25519、bundle、离线复验）、
  P2（批量检查点/`log_subtree`、报告投影、DB 角色脚本、指标）。
- **结果**：19 个提交（`a7fd324..9971a99`）；架构补齐三步：异步单图 202、独立 sequencer、worker 内 outbox relay。
- **证据**：`inference 493 OK(skipped=5)`、bench 25、gateway 46/46、demo 0；V3–V6 迁移**未 apply**（共享库）。
- **遗留**：默认异步未切；`dg:events` 无消费者；公钥无独立信任锚；迁移窗口未开。

## 2026-12-05 03:47 · 接手后重新核对基线

- **动作**：读 `var/ckpt/lead.md`、`git status/log`、`docs/ARCHITECTURE_DELTA.md`。
- **结果**：确认 worktree 干净、19 提交、V3–V6 未应用；确定本轮只补"时间维度"（演进纪律/读写分离/worker 语义）。
- **证据**：`git status --short` 空；`git log --oneline -8` 与断点卡一致。
- **下一步**：做 GitLab/Sentry/Zulip/RQ 源码拆解。

## 2026-12-05 03:50 · 四项目源码拆解

- **动作**：raw 读 GitLab `avoiding_downtime_in_migrations.md`、`migration_helpers.rb`、feature flags 文档；
  Sentry `src/sentry/ingest/consumer/factory.py`；Zulip `zerver/lib/queue.py`、`process_queue.py`；
  本地读 RQ `rq/registry.py` 240–359 行。
- **结果**：确认三版本删列 + `remove_with/remove_after`、GitLab 19 个迁移 helper、分批回填 5%/1000 行；
  Sentry 末端 `CommitOffsets` + 背压步骤；Zulip `MAX_REQUEST_RETRIES=3`、`on_commit` 非 crash-safe、
  SIGTERM/SIGINT→exit 0、SIGUSR1→exit 3；RQ cleanup 只处理 STARTED、`release_slot` 在 commit 后。
- **证据**：`var/research/source-analysis/04-evolution-and-worker-semantics.md`（含引文与链接）。
- **下一步**：把机制映射成 DG v2.1 方案。

## 2026-12-05 03:57 · v2.1 迭代方案

- **动作**：写 P4（演进纪律/flag）→ P5（读写分离/投影重建）→ P6（事件闭环/优雅停机）→ P7（运维/信任锚）；
  定义不变式 I1–I6、验收矩阵、回滚方式。
- **结果**：`var/research/backend-iteration-v2.1.md`；明确 P5 默认异步依赖前端、P7 迁移是硬前提。
- **证据**：方案文件；`docs/MIGRATION_POLICY.md` 初版同日落地。
- **下一步**：按阶段实现并每阶段跑门禁。

## 2026-12-05 04:06 · v2.1 实现收口（`3e10dee`）

- **动作**：
  - P4-2：`inference/flags.py`、`docs/FLAGS.md`、`async_default` 接同步端点；
  - P5：202 `Location/Retry-After`、同步 `Deprecation/Sunset/Link`、`dg_projection_age_seconds`、`rebuild_projection.py`；
  - P6：`events.py` 信封 v1、V7 `event_delivery`、`consumer.py`（HMAC/重试/死信）、`replay_events.py`、worker SIGTERM；
  - P7：`check_schema.py`、`publish_pubkey.py`、`dg_verify --trusted-key`、`baseline --through` 修复。
- **结果**：`inference 523 OK(skipped=5)`、bench 25、gateway 46/46、compile/audit/check_migrations/check_docs 全 0。
- **证据**：提交 `3e10dee`（前序 `c2d7a24` 迁移门禁）；`var/test_full3.log`、`var/check_docs2.log`。
- **下一步**：开迁移窗口，把 V3–V7 真正应用到共享库。

## 2026-12-05 13:35 · 迁移应用、复核与交接

- **动作**：
  1. 备份共享 `dg` 库 → `var/db_backup_pre_v3/restore.sql`（SHOW CREATE + INSERT，71 KB）；
  2. `migrate_db --baseline --through V2`（只记 V1/V2）→ `--state`（pending V3–V7）→ `--apply`；
  3. `check_schema.py` 复核；跑 relay/sequencer/demo/信任锚；
  4. 写 HANDOVER / WORKLOG，更新 DEPLOY/API/.env.example/BACKEND_V2 提交记录。
- **结果**：V3–V7 全部 applied；`check_schema` 0（7 迁移 / 14 表）；`relay --once` 0（原 exit 2）；
  `sequencer --once` 0；`demo_proof.py` 0；`dg_verify --trusted-key` **VERIFIED**
  （fingerprint `4c29a1c1…`）。
- **证据**：`git log -1` = `3e10dee`；`var/db_backup_pre_v3/restore.sql`；本轮门禁日志。
- **下一步**：见 HANDOVER §3：
  P1-5 跨主机异步回退 → P1-6 事件积压指标 → 前端轮询后 `async_default` 10% 放量。