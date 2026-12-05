"""迁移 runner 的 baseline 选择（老库不能把 V3+ 标成已应用）。"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
from inference.dgcommon.paths import repo_root

ROOT = repo_root()
SPEC = importlib.util.spec_from_file_location("dg_migrate_db", ROOT / "scripts" / "migrate_db.py")
assert SPEC and SPEC.loader
migrate_db = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(migrate_db)

_FILES = [{"version": v} for v in ("V1", "V2", "V3", "V10")]


class BaselineThroughTest(unittest.TestCase):
    def test_through_limits_versions(self):
        picked = [f["version"] for f in migrate_db.select_through(_FILES, "V2")]
        self.assertEqual(["V1", "V2"], picked)

    def test_numeric_order_not_string_order(self):
        picked = [f["version"] for f in migrate_db.select_through(_FILES, "V10")]
        self.assertEqual(["V1", "V2", "V3", "V10"], picked)

    def test_no_through_means_all(self):
        self.assertEqual(4, len(migrate_db.select_through(_FILES, None)))


if __name__ == "__main__":
    unittest.main()
