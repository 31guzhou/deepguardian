# DG schema 迁移

命名：`V<版本>__<说明>.sql`，按版本号排序执行；每个文件记录 sha256。

| 文件 | 内容 | 适用 |
|---|---|---|
| V1__baseline.sql | 基线标记（空操作） | 已有库首次接入迁移机制 |
| V2__deepfake_enum_and_fk.sql | task.content_type 补 deepfake、evidence_file.kind 放宽为 VARCHAR(32)、5 条外键 | 已有库升级 |
| V3__p0_queue_outbox_idem.sql | task 租约/重试/幂等列 + outbox + idempotency_keys | P0 可靠性内核 |
| V4__p1_ledger.sql | log_leaf / log_head | P1 证据链 |
| V5__p2_log_subtree.sql | log_subtree | P2 批量检查点 |
| V6__p2_report_projection.sql | report_projection | P2 列表读模型 |
| V7__event_delivery.sql | event_delivery（消费幂等） | P6 事件闭环 |

规则见 [docs/MIGRATION_POLICY.md](../../../docs/MIGRATION_POLICY.md)：forward-only、checksum 不可变、
破坏性 DDL 必须横跨三个版本并带 `-- dg:contract`。合并前跑：

```bash
python scripts/check_migrations.py
python -m unittest inference.tests.test_migration_policy
```

## 顺序

1. 新库：`python scripts/init_db.py --create-db`（schema.sql 已是最终形态，含 V2）→
   `python scripts/migrate_db.py --baseline`（把现有版本记为已应用）。
2. 已有库：先备份 → `python scripts/migrate_db.py --dry-run` 看 SQL →
   维护窗口执行 `--baseline --through V2`（老库只记录已存在的 V1/V2，**不能**把 V3+ 标成已应用）
   → `--apply`。全新库 `schema.sql` 已含 V1–V7，`--baseline` 可省略 `--through`。
3. 线上禁止手改历史 SQL 文件：checksum 不一致会拒绝执行；改 SQL 必须新增版本文件。
4. 失败即停：MySQL DDL 隐式提交，runner 不做 down 回滚，请用备份恢复。

## 约定

- `schema_migrations(version VARCHAR(64) PK, applied_at DATETIME(3), checksum CHAR(64))`；
- `--apply` 检测到“表已存在但无迁移记录”会拒绝，要求先 `--baseline`，防止误判空库；
- `--dry-run` 不需要 pymysql/MySQL，可在任何机器生成待执行 SQL。
