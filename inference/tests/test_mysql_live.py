"""MySQL 真库回归（可选，`DG_TEST_MYSQL=1`）：迁移账本、14 张表、事务回滚、投影读模型。

默认 skip（CI/本机无 MySQL 时不影响套件）。所有写入都在 `transaction()` 内并以异常强制回滚，
不落数据、不建表、不改 schema；只读校验 `schema_migrations` 与 `information_schema`。
"""
from __future__ import annotations

import os
import unittest

from inference.dgcommon.config import load_config
from inference.store.repo import MySQLRepo, TABLES


class _Rollback(Exception):
    """事务内主动回滚（不打印堆栈）。"""


@unittest.skipUnless(os.environ.get("DG_TEST_MYSQL") == "1", "set DG_TEST_MYSQL=1 to run against real MySQL")
class MySQLLiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = MySQLRepo(load_config())
        probe = cls.repo.health()
        if not probe.get("ok"):
            raise unittest.SkipTest(str(probe.get("detail") or "mysql unavailable"))

    def test_migration_ledger_and_all_tables(self):
        versions = {str(row["version"]) for row in self.repo._q("SELECT version FROM schema_migrations")}
        self.assertIn("V2", versions)
        self.assertIn("V7", versions)
        rows = self.repo._q(
            "SELECT table_name AS name FROM information_schema.tables WHERE table_schema = DATABASE()")
        existing = {str(row["name"]) for row in rows}
        self.assertEqual([], [t for t in TABLES if t not in existing])

    def test_transaction_rolls_back_business_rows(self):
        with self.assertRaises(_Rollback):
            with self.repo.transaction():
                tenant = self.repo.create_tenant("dg-live-test")
                self.assertIsNotNone(self.repo.get_task(self.repo.create_task(
                    {"tenant_id": tenant["tenant_id"]})["task_id"]))
                doomed = self.repo.create_task({"tenant_id": tenant["tenant_id"]})
                raise _Rollback()
        self.assertIsNone(self.repo.get_task(doomed["task_id"]))
        self.assertIsNone(self.repo.get_tenant(tenant["tenant_id"]))

    def test_projection_write_then_read_inside_tx(self):
        with self.assertRaises(_Rollback):
            with self.repo.transaction():
                tenant = self.repo.create_tenant("dg-live-projection")
                task = self.repo.create_task({"tenant_id": tenant["tenant_id"]})
                report = self.repo.create_report({"task_id": task["task_id"], "verdict": "fake"})
                self.repo.add_report_projection({"report_id": report["report_id"],
                                                 "tenant_id": tenant["tenant_id"],
                                                 "task_id": task["task_id"], "verdict": "fake",
                                                 "confidence": 91.5, "ledger_seq": 7})
                rows = self.repo.list_report_projection(tenant["tenant_id"])
                self.assertEqual(1, len(rows))
                self.assertEqual("fake", rows[0]["verdict"])
                self.assertEqual(7, int(rows[0]["ledger_seq"]))
                raise _Rollback()
        self.assertIsNone(self.repo.get_task(task["task_id"]))
        self.assertIsNone(self.repo.get_report(report["report_id"]))


if __name__ == "__main__":
    unittest.main()