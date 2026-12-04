"""数据库迁移 runner（Phase C）：schema_migrations 记账 + 顺序/校验和/基线标记。

用法（DG 根目录）：
    python scripts/migrate_db.py --dry-run    # 无需 MySQL，打印待执行 SQL
    python scripts/migrate_db.py --state      # 打印已应用/待应用版本
    python scripts/migrate_db.py --baseline   # 已有库（表已存在）把现有版本记为已应用
    python scripts/migrate_db.py --apply      # 执行未应用版本（失败即停，无 down）

约定：
- 文件名 V<版本>__<说明>.sql，按版本号排序；
- 记录 sha256；已记录且 checksum 不同 -> 拒绝（防手改历史 SQL，改 SQL 必须新增版本文件）；
- 新库请先 init_db.py --create-db（schema.sql 已含全部版本），再 --baseline；
- MySQL DDL 隐式提交，失败不回滚，以备份恢复为准。
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

MIGRATIONS_DIR = DG_ROOT / "inference" / "store" / "migrations"
TZ = timezone(timedelta(hours=8))

SCHEMA_MIGRATIONS_DDL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
  version    VARCHAR(64) PRIMARY KEY,
  applied_at DATETIME(3) NOT NULL,
  checksum   CHAR(64) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""

__all__ = [
    "MIGRATIONS_DIR",
    "MigrationError",
    "split_sql",
    "checksum",
    "discover",
    "select_through",
    "plan_migrations",
    "ensure_table",
    "fetch_applied",
    "baseline",
    "apply_pending",
    "main",
]


class MigrationError(RuntimeError):
    """迁移前置条件/checksum 不一致等可预期错误。"""


def split_sql(text: str) -> List[str]:
    """按行尾分号切分 SQL；整行 -- 注释丢弃（与 init_db.py 同口径）。"""
    statements, buf = [], []
    for line in text.splitlines():
        if line.strip().startswith("--"):
            continue
        buf.append(line)
        if line.rstrip().endswith(";"):
            stmt = "\n".join(buf).strip()
            if stmt:
                statements.append(stmt.rstrip(";"))
            buf = []
    tail = "\n".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _version_key(version: str) -> Tuple[int, str]:
    """V2 < V10（按数字排序，纯字符串排序会把 V10 排到 V2 前面）。"""
    digits = "".join(ch for ch in version if ch.isdigit())
    return (int(digits) if digits else 0, version)


def discover(directory: Optional[Path] = None) -> List[Dict[str, Any]]:
    base = Path(directory or MIGRATIONS_DIR)
    files = []
    for path in sorted(base.glob("V*__*.sql")):
        version = path.name.split("__", 1)[0]
        text = path.read_text(encoding="utf-8")
        files.append({"version": version, "name": path.name, "path": path,
                      "sql": text, "checksum": checksum(text)})
    files.sort(key=lambda item: _version_key(item["version"]))
    return files


def plan_migrations(files: List[Dict[str, Any]], applied: Dict[str, str]) -> Dict[str, Any]:
    """比对文件与已应用记录：checksum 不一致直接拒绝；返回 pending/skipped。"""
    mismatched = [f["version"] for f in files
                  if f["version"] in applied and str(applied[f["version"]]) != f["checksum"]]
    if mismatched:
        raise MigrationError(
            "迁移文件被修改（checksum 不一致）：%s；请恢复原文件或新增版本文件" % ", ".join(mismatched)
        )
    pending = [f for f in files if f["version"] not in applied]
    skipped = [f["version"] for f in files if f["version"] in applied]
    return {"pending": pending, "skipped": skipped, "mismatched": mismatched}


def ensure_table(conn: Any) -> None:
    with conn.cursor() as cur:
        cur.execute(SCHEMA_MIGRATIONS_DDL)
    conn.commit()


def fetch_applied(conn: Any) -> Dict[str, str]:
    ensure_table(conn)
    with conn.cursor() as cur:
        cur.execute("SELECT version, checksum FROM schema_migrations")
        rows = cur.fetchall() or []
    return {str(row[0]): str(row[1]) for row in rows}


def baseline(conn: Any, files: List[Dict[str, Any]]) -> int:
    ensure_table(conn)
    stamp = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    with conn.cursor() as cur:
        for item in files:
            cur.execute(
                "INSERT INTO schema_migrations (version, applied_at, checksum) VALUES (%s, %s, %s)",
                (item["version"], stamp, item["checksum"]),
            )
    conn.commit()
    return len(files)


def apply_pending(conn: Any, pending: List[Dict[str, Any]]) -> int:
    stamp = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    count = 0
    for item in pending:
        statements = split_sql(item["sql"])
        with conn.cursor() as cur:
            for stmt in statements:
                cur.execute(stmt)
            cur.execute(
                "INSERT INTO schema_migrations (version, applied_at, checksum) VALUES (%s, %s, %s)",
                (item["version"], stamp, item["checksum"]),
            )
        conn.commit()
        count += 1
        print("applied %s (%d statements)" % (item["version"], len(statements)))
    return count


def _table_exists(conn: Any, table: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name=%s",
            (table,),
        )
        row = cur.fetchone()
    return bool(row and int(row[0]) > 0)


def select_through(files: List[Dict[str, Any]], through: Optional[str] = None) -> List[Dict[str, Any]]:
    """baseline 只记录到 through（含）：老库从 V2 起没有新列，不能把 V3+ 也标成已应用。"""
    if not through:
        return list(files)
    limit = _version_key(str(through))
    return [f for f in files if _version_key(f["version"]) <= limit]


def _connect(cfg: Any) -> Any:
    """连接 MySQL；pymysql 缺失或连接失败返回 None（调用方打印 [待核查]）。"""
    try:
        import pymysql
    except Exception:  # noqa: BLE001
        return None
    mysql = cfg.get("store.mysql", {})
    try:
        return pymysql.connect(
            host=mysql.get("host", "127.0.0.1"),
            port=int(mysql.get("port", 3306)),
            user=mysql.get("user", "dg"),
            password=mysql.get("password", "dg"),
            database=mysql.get("database", "dg"),
            charset="utf8mb4",
            autocommit=False,
        )
    except Exception:  # noqa: BLE001
        return None


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="DG schema 迁移 runner")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--state", action="store_true")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--through", default=None,
                        help="baseline 只记录到该版本（含），老库用 V2；新库省略")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--dir", default=str(MIGRATIONS_DIR))
    args = parser.parse_args(argv)
    if not any((args.dry_run, args.state, args.baseline, args.apply)):
        parser.print_help()
        return 2

    files = discover(Path(args.dir))
    print("迁移目录：%s（%d 个文件）" % (args.dir, len(files)))
    for item in files:
        print("  %-28s %s" % (item["version"], item["checksum"][:16]))

    if args.dry_run:
        print("\n-- dry-run：展示全部待执行语句（不连接 MySQL）--")
        for item in files:
            print("\n-- %s --" % item["name"])
            for stmt in split_sql(item["sql"]):
                print(stmt + ";")
        if not any(split_sql(item["sql"]) for item in files):
            print("(无 DDL 语句：本组迁移仅做版本记账)")
        return 0

    from inference.dgcommon.config import load_config

    cfg = load_config()
    conn = _connect(cfg)
    if conn is None:
        print("[待核查] 未安装 pymysql 或连接 MySQL 失败：SQL 已生成，本机无法执行。")
        return 0

    try:
        applied = fetch_applied(conn)
        try:
            plan = plan_migrations(files, applied)
        except MigrationError as exc:
            print("ERROR: %s" % exc)
            return 2
        if args.state:
            print("已应用：%s" % (", ".join(sorted(applied)) or "(空)"))
            print("待应用：%s" % (", ".join(f["version"] for f in plan["pending"]) or "(无)"))
            return 0
        if args.baseline:
            if not _table_exists(conn, "task"):
                print("ERROR: 未发现已建表（task 不存在）：新库请先 init_db.py --create-db")
                return 2
            if applied:
                print("已有迁移记录（%s），无需 baseline" % ", ".join(sorted(applied)))
                return 0
            count = baseline(conn, select_through(files, args.through))
            print("baseline OK：标记 %d 个版本为已应用（through=%s）"
                  % (count, args.through or "all"))
            return 0
        if not applied and _table_exists(conn, "task"):
            print("ERROR: 检测到已有表但无迁移记录：先运行 --baseline（禁止把已有库当空库重放 DDL）")
            return 2
        if not plan["pending"]:
            print("无待应用迁移（已是最新）")
            return 0
        count = apply_pending(conn, plan["pending"])
        print("apply OK：执行 %d 个版本" % count)
        return 0
    finally:
        import contextlib

        with contextlib.suppress(Exception):
            conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
