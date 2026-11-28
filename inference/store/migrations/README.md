# DG schema 迁移

命名：`V<版本>__<说明>.sql`，按版本号排序执行；每个文件记录 sha256。

| 文件 | 内容 | 适用 |
|---|---|---|
| V1__baseline.sql | 基线标记（空操作） | 已有库首次接入迁移机制 |
| V2__deepfake_enum_and_fk.sql | task.content_type 补 deepfake、evidence_file.kind 放宽为 VARCHAR(32)、5 条外键 | 已有库升级 |

## 顺序

1. 新库：`python scripts/init_db.py --create-db`（schema.sql 已是最终形态，含 V2）→
   `python scripts/migrate_db.py --baseline`（把现有版本记为已应用）。
2. 已有库：先备份 → `python scripts/migrate_db.py --dry-run` 看 SQL →
   维护窗口执行 `--baseline`（首次接入，表已存在）→ `--apply`。
3. 线上禁止手改历史 SQL 文件：checksum 不一致会拒绝执行；改 SQL 必须新增版本文件。
4. 失败即停：MySQL DDL 隐式提交，runner 不做 down 回滚，请用备份恢复。

## 约定

- `schema_migrations(version VARCHAR(64) PK, applied_at DATETIME(3), checksum CHAR(64))`；
- `--apply` 检测到“表已存在但无迁移记录”会拒绝，要求先 `--baseline`，防止误判空库；
- `--dry-run` 不需要 pymysql/MySQL，可在任何机器生成待执行 SQL。
