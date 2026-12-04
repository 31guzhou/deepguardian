"""启动前置检查（v2.1 P7-1）：迁移是否全部应用 + 关键表是否齐全。

用法：
    python scripts/check_schema.py          # 退出 0=就绪 / 2=需迁移或连不上
    python scripts/check_schema.py --json
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from inference.store.repo import TABLES  # noqa: E402

__all__ = ["check_state", "main"]


def check_state(applied_versions, discovered_versions, existing_tables):
    """纯函数：返回缺失版本与缺失表（测试直接调）。"""
    applied = {str(v) for v in applied_versions or ()}
    issues = ["pending_migration:%s" % v for v in discovered_versions or () if str(v) not in applied]
    existing = {str(t) for t in existing_tables or ()}
    issues += ["missing_table:%s" % t for t in sorted(TABLES) if t not in existing]
    return issues


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG schema 启动前置检查")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    from inference.dgcommon.config import load_config
    import migrate_db

    cfg = load_config()
    files = migrate_db.discover()
    versions = [item["version"] for item in files]
    conn = migrate_db._connect(cfg)  # noqa: SLF001 - 复用 runner 的连接参数
    if conn is None:
        print("ERROR: MySQL 不可用（缺 pymysql 或连接失败）；schema 无法确认，拒绝启动")
        return 2
    try:
        applied_map = migrate_db.fetch_applied(conn)
        migrate_db.plan_migrations(files, applied_map)  # checksum 不一致会抛，防手改历史 SQL
        applied = sorted(applied_map)
        with conn.cursor() as cur:
            cur.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema=DATABASE()"
            )
            existing = [str(row[0]) for row in (cur.fetchall() or [])]
    except Exception as exc:  # noqa: BLE001 - 缺表/checksum 等统一按未就绪处理
        print("ERROR: schema 检查失败：%s" % exc)
        return 2
    finally:
        conn.close()

    issues = check_state(applied, versions, existing)
    if args.json:
        print({"ok": not issues, "issues": issues, "versions": versions})
    elif issues:
        for issue in issues:
            print("FAIL: %s" % issue)
        print("结果：未就绪；先执行 python scripts/migrate_db.py --apply")
    else:
        print("结果：OK（迁移 %d 个，表 %d 张）" % (len(versions), len(TABLES)))
    return 0 if not issues else 2


if __name__ == "__main__":
    raise SystemExit(main())