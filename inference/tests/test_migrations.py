"""schema 迁移单测（Phase C / 43 §10.3）：切分/校验和/排序/跳过/基线保护；不连 MySQL。"""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from scripts import migrate_db as m


class FakeCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.log.append((sql, params))

    def fetchall(self):
        return []

    def fetchone(self):
        return None

    def close(self):
        pass


class FakeConnection:
    def __init__(self):
        self.log = []
        self.commits = 0

    def cursor(self):
        return FakeCursor(self.log)

    def commit(self):
        self.commits += 1

    def close(self):
        pass


def _write(dir_path, name, text):
    path = Path(dir_path) / name
    path.write_text(text, encoding="utf-8")
    return path


class TestSqlSplit(unittest.TestCase):
    def test_split_skips_comments_and_keeps_semicolons(self):
        text = "-- comment\nCREATE TABLE a (id INT);\n\n-- c2\nALTER TABLE a ADD x INT;\n"
        self.assertEqual(m.split_sql(text), ["CREATE TABLE a (id INT)", "ALTER TABLE a ADD x INT"])

    def test_split_tail_without_semicolon(self):
        self.assertEqual(m.split_sql("SELECT 1"), ["SELECT 1"])

    def test_checksum_stable_and_sensitive(self):
        a = m.checksum("ALTER TABLE t ADD c INT;")
        self.assertEqual(a, m.checksum("ALTER TABLE t ADD c INT;"))
        self.assertNotEqual(a, m.checksum("ALTER TABLE t ADD c BIGINT;"))
        self.assertEqual(len(a), 64)


class TestDiscoverPlan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dg-mig-")
        _write(self.tmp, "V10__ten.sql", "SELECT 10;")
        _write(self.tmp, "V2__two.sql", "SELECT 2;")
        _write(self.tmp, "V1__baseline.sql", "-- only comment\n")
        self.files = m.discover(Path(self.tmp))

    def test_discover_numeric_order(self):
        self.assertEqual([f["version"] for f in self.files], ["V1", "V2", "V10"])
        self.assertTrue(all(len(f["checksum"]) == 64 for f in self.files))

    def test_plan_pending_and_skipped(self):
        applied = {"V1": self.files[0]["checksum"]}
        plan = m.plan_migrations(self.files, applied)
        self.assertEqual([f["version"] for f in plan["pending"]], ["V2", "V10"])
        self.assertEqual(plan["skipped"], ["V1"])

    def test_plan_rejects_modified_file(self):
        applied = {"V2": "0" * 64}
        with self.assertRaises(m.MigrationError):
            m.plan_migrations(self.files, applied)

    def test_baseline_marks_everything(self):
        conn = FakeConnection()
        count = m.baseline(conn, self.files)
        self.assertEqual(count, 3)
        inserts = [entry for entry in conn.log if "INSERT INTO schema_migrations" in entry[0]]
        self.assertEqual(len(inserts), 3)
        # 1 次建 schema_migrations 表 + 1 次写记录
        self.assertEqual(conn.commits, 2)

    def test_apply_pending_runs_sql_then_records(self):
        conn = FakeConnection()
        plan = m.plan_migrations(self.files, {})
        count = m.apply_pending(conn, plan["pending"])
        self.assertEqual(count, 3)
        executed = [entry[0] for entry in conn.log]
        self.assertIn("SELECT 2", executed)
        self.assertIn("SELECT 10", executed)
        self.assertEqual(conn.commits, 3)


class TestCliAndSchema(unittest.TestCase):
    def test_dry_run_without_mysql(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = m.main(["--dry-run"])
        self.assertEqual(code, 0)
        out = buffer.getvalue()
        self.assertIn("V2", out)
        self.assertIn("ALTER TABLE task MODIFY COLUMN content_type", out)

    def test_schema_sql_final_form(self):
        text = (m.MIGRATIONS_DIR.parent / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("ENUM('image','video','audio','text','deepfake')", text)
        self.assertIn("kind    VARCHAR(32) NOT NULL", text)
        for fk in ("fk_api_key_tenant", "fk_task_tenant", "fk_report_task",
                   "fk_evidence_task", "fk_objection_report"):
            self.assertIn(fk, text)
        self.assertEqual(text.count("CONSTRAINT fk_"), 5)

    def test_v2_migration_contains_alter_and_fk(self):
        files = {f["version"]: f for f in m.discover()}
        sql = files["V2"]["sql"]
        self.assertIn("MODIFY COLUMN content_type", sql)
        self.assertIn("MODIFY COLUMN kind VARCHAR(32)", sql)
        self.assertEqual(sql.count("ADD CONSTRAINT fk_"), 5)


if __name__ == "__main__":
    unittest.main()
