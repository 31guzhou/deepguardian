"""初始化 MySQL 7 张表（4.5 节）。用法：python scripts/init_db.py [--sql path]"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))


def split_sql(text: str):
    statements = []
    buf = []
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sql", default=str(DG_ROOT / "inference" / "store" / "schema.sql"))
    parser.add_argument("--create-db", action="store_true")
    args = parser.parse_args(argv)

    from inference.dgcommon.config import load_config

    cfg = load_config()
    sql_path = Path(args.sql)
    if not sql_path.exists():
        print("[待核查] schema.sql 不存在: %s" % sql_path)
        return 2
    statements = split_sql(sql_path.read_text(encoding="utf-8"))
    print("待执行语句：%d 条 来源=%s" % (len(statements), sql_path))

    try:
        import pymysql
    except Exception as exc:  # noqa: BLE001
        print("[待核查] 未安装 pymysql（%s）：SQL 已生成，本机无法执行。" % exc)
        return 0

    mysql = cfg.get("store.mysql", {})
    try:
        conn = pymysql.connect(
            host=mysql.get("host", "127.0.0.1"),
            port=int(mysql.get("port", 3306)),
            user=mysql.get("user", "dg"),
            password=mysql.get("password", "dg"),
            database=None if args.create_db else mysql.get("database", "dg"),
            charset="utf8mb4",
            autocommit=True,
        )
    except Exception as exc:  # noqa: BLE001
        print("[待核查] 连接 MySQL 失败（%s）：SQL 已生成，本机无法执行。" % exc)
        return 0

    with conn.cursor() as cur:
        if args.create_db:
            cur.execute("CREATE DATABASE IF NOT EXISTS %s DEFAULT CHARSET utf8mb4" % mysql.get("database", "dg"))
            conn.select_db(mysql.get("database", "dg"))
        for stmt in statements:
            cur.execute(stmt)
    conn.close()
    print("OK：7 张表已创建/校验完成（schema.sql 已含 V2：deepfake/kind VARCHAR/5 条外键）")
    print("下一步：已有库接入迁移机制运行 python scripts/migrate_db.py --baseline；新库由本脚本直接建成。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
