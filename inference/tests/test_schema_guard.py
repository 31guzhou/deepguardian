"""schema 启动前置检查（P7-1）：纯函数判定缺迁移/缺表。"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from inference.store.repo import TABLES
from inference.dgcommon.paths import repo_root

ROOT = repo_root()
SPEC = importlib.util.spec_from_file_location(
    "dg_check_schema", ROOT / "scripts" / "check_schema.py"
)
assert SPEC and SPEC.loader
check_schema = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_schema)


class SchemaGuardTest(unittest.TestCase):
    def test_complete_state_is_ready(self):
        versions = ["V1", "V2", "V7"]
        self.assertEqual([], check_schema.check_state(versions, versions, list(TABLES)))

    def test_pending_migration_detected(self):
        issues = check_schema.check_state(["V1"], ["V1", "V2"], list(TABLES))
        self.assertEqual(["pending_migration:V2"], issues)

    def test_missing_table_detected(self):
        tables = [t for t in TABLES if t != "event_delivery"]
        issues = check_schema.check_state(["V1"], ["V1"], tables)
        self.assertEqual(["missing_table:event_delivery"], issues)


if __name__ == "__main__":
    unittest.main()
