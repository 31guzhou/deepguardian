# DG 数据库迁移策略（forward-only / expand-contract）

> 状态：v2.1 起生效。适用 `inference/store/migrations/` 与 `schema.sql` 之外的一切线上 DDL。
> 参照：GitLab《Avoiding downtime in migrations》的三版本删列 + `remove_with/remove_after`；
> 不照搬其 19 个 helper，只保留 DG 需要的四条：前向、不可变、三版本、可回填。

## 1. 四条硬规则

1. **Forward-only**：迁移没有 `down`。`scripts/migrate_db.py` 失败即停，不回滚。
   回滚只有两种合法方式：恢复备份，或新增 `V<n+1>__fix_*.sql` 前向修复。
2. **Checksum 不可变**：已入库的迁移文件改一个字节，`migrate_db.py --apply` 会拒绝。
   要改 SQL，必须新增版本文件，不能编辑历史。
3. **破坏性变更横跨三个版本**（见 §3）。同一版本里"加新列 + 删旧列"视为违规。
4. **回填必须是独立、分批、可重入的进程**：不得放进请求事务，也不得放进迁移事务。
   每批 500–1000 行，记录断点（主键/时间），可重复执行。

## 2. 发布窗口流程

```text
备份 → python scripts/migrate_db.py --dry-run   # 看 SQL，不连库
     → python scripts/migrate_db.py --state     # 已应用/待应用
     → 维护窗口 python scripts/migrate_db.py --baseline --through V2   # 老库只记 V1/V2
     → python scripts/migrate_db.py --apply
     → python scripts/check_schema.py           # 迁移齐全 + 表齐全才返回 0
     → 校验：表数/列数/索引数 + 关键查询
```

- 新库：`init_db.py --create-db`（`schema.sql` 已是最终形态）→ `migrate_db.py --baseline`（可省略 `--through`）。
- 旧库首次接入：`--baseline --through V2`（表还是 V2 形态），再 `--apply` 补 V3+。
  把 V3+ 也标成已应用会让 `--apply` 空转，列永远补不上。
- MySQL DDL 隐式提交：失败不会自动回退，**备份是唯一回滚手段**。

## 3. Expand / Contract：三个版本

以"删掉 `task.legacy_score`"为例：

| 版本 | 动作 | 代码侧 | 可回滚？ |
|---|---|---|---|
| M（expand） | 新列/新表上线；旧列保留且可空 | 双写或读新列失败回退旧列 | 是（旧列还在） |
| M+1（switch） | 读切到新列；旧列停止写入 | 观察一个发布周期 | 是（切回旧列） |
| M+2（contract） | 删旧列/旧索引 | 代码已无引用 | 否（靠备份） |

约束：

- **M 与 M+2 不能合并**。GitLab 的原文理由对 DG 同样成立：运行中的 Flask 进程缓存 schema，
  同版本删列会让滚动重启窗口内的旧进程直接 `Unknown column`。
- M+2 的迁移文件必须写 `-- dg:contract <release>` 头注释，否则 `check_migrations` 拒绝。
- `down` 若必须存在（MySQL 非事务 DDL），必须幂等：`ADD COLUMN ... IF NOT EXISTS` 之类。

## 4. 弃用登记（旧路径保留一版）

每个旧路径都要有**两个坐标**，否则"下版本删"会无限延期：

| 旧路径 | 新路径 | remove_with | remove_after | 状态 |
|---|---|---|---|---|
| `POST /v1/detect/image`（同步检测） | `POST /v1/detect/image/async`（202 + 轮询） | 待定（依赖前端轮询上线） | 待定 | 保留 |
| `app.tx_enabled=false`（顺序写回退） | `repo.transaction()` 单事务 | 待定（至少保留一个发布周期） | 待定 | 保留 |
| `GET /v1/report/<id>` 返回 `report_json` | 投影表只读列表 | 不弃用（详情必须给全量） | — | 长期 |

规则：`remove_with` 是版本号，`remove_after` 是日期；两者都到才允许删。
新增旧路径时必须在同一次提交里登记，否则不合并。

## 5. 当前迁移清单与阶段

| 文件 | 内容 | 阶段 | 破坏性 |
|---|---|---|---|
| `V1__baseline.sql` | 空基线 | baseline | 否 |
| `V2__deepfake_enum_and_fk.sql` | `content_type` 扩枚举、`kind` 放宽为 VARCHAR、5 条外键 | expand | 否（只扩/只加） |
| `V3__p0_queue_outbox_idem.sql` | `task` 加租约/重试/幂等列 + `outbox` + `idempotency_keys` | expand | 否（`status` 扩枚举） |
| `V4__p1_ledger.sql` | `log_leaf` / `log_head` | expand | 否（新表） |
| `V5__p2_log_subtree.sql` | `log_subtree` | expand | 否（新表） |
| `V6__p2_report_projection.sql` | `report_projection` | expand | 否（新表） |
| `V7__event_delivery.sql` | `event_delivery`（消费幂等） | expand | 否（新表） |

到 v2.1 为止**没有任何 contract 阶段迁移**；`-- dg:contract` 尚未被使用。

## 6. 门禁

```bash
python scripts/check_migrations.py          # 退出码 0/1，规则本文件 §1/§3
python -m unittest inference.tests.test_migration_policy   # 4 tests
```

`test_migration_policy.py` 会对**真实迁移目录**跑一遍 lint，因此破坏性迁移漏标会直接让
unittest 门禁变红，不依赖 CI 额外配置。

lint 的局限（有意）：逐行正则，不是 SQL 解析器；注释里的词忽略，字符串字面量可能误报。
误报时用 `-- dg:contract` 显式声明，不要关检查。

## 7. 与 GitLab 的差异

- GitLab 有 19 个迁移 helper（并发索引、异步约束、锁重试、触发器双写…）；DG 只保留
  "分批回填 + 锁等待上限 + 失败可重入"，其余等真实规模再补。
- GitLab 用 Rails schema cache + `ignore_column` 解决旧进程读列；DG 用"旧列保留一版 + 代码兼容"
  达成同样效果，不引入 ORM 级 ignore 机制。
- 共同点：**删除是最后一步，不是第一步**。