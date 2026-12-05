"""迁移门禁自检：确保 forward-only 规则本身可执行，而不只是文档。

覆盖：现有迁移全部通过；无 contract 标记的 DROP 被拒；带标记放行；非法文件名被拒。
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from inference.dgcommon.paths import repo_root

ROOT = repo_root()
SPEC = importlib.util.spec_from_file_location(
    "dg_check_migrations", ROOT / "scripts" / "check_migrations.py"
)
assert SPEC and SPEC.loader
check_migrations = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_migrations)


class MigrationPolicyTest(unittest.TestCase):
    def test_repo_migrations_pass(self):
        self.assertEqual([], check_migrations.check_dir(check_migrations.MIGRATIONS_DIR))

    def test_destructive_without_contract_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "V1__init.sql").write_text("CREATE TABLE t (id INT);\n", encoding="utf-8")
            (root / "V2__drop.sql").write_text("DROP TABLE t;\n", encoding="utf-8")
            issues = check_migrations.check_dir(root)
            self.assertEqual(1, len(issues), issues)
            self.assertIn("dg:contract", issues[0])

    def test_contract_marker_allows_destructive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "V1__init.sql").write_text("CREATE TABLE t (id INT);\n", encoding="utf-8")
            (root / "V2__drop.sql").write_text(
                "-- dg:contract 2.2\nDROP TABLE t;\n", encoding="utf-8"
            )
            self.assertEqual([], check_migrations.check_dir(root))

    def test_bad_filename_and_duplicate_version_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "1_init.sql").write_text("SELECT 1;\n", encoding="utf-8")
            (root / "V2__a.sql").write_text("SELECT 1;\n", encoding="utf-8")
            (root / "V2__b.sql").write_text("SELECT 1;\n", encoding="utf-8")
            issues = check_migrations.check_dir(root)
            self.assertTrue(any("文件名" in issue for issue in issues), issues)
            self.assertTrue(any("重复" in issue for issue in issues), issues)


if __name__ == "__main__":
    unittest.main()
