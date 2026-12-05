"""投影重建（P5-5）：幂等补漏、dry-run 不写、since 过滤。"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from inference.store.repo import MemoryRepo
from inference.dgcommon.paths import repo_root

ROOT = repo_root()
SPEC = importlib.util.spec_from_file_location(
    "dg_rebuild_projection", ROOT / "scripts" / "rebuild_projection.py"
)
assert SPEC and SPEC.loader
rebuild_mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rebuild_mod)


def _seed(repo, tenant="t1", created="2026-12-05T10:00:00.000+08:00"):
    task = repo.create_task({"tenant_id": tenant})
    report = repo.create_report({"task_id": task["task_id"], "verdict": "fake",
                                 "confidence": 0.9, "is_tampered": 1, "created_at": created})
    return task, report


class ProjectionRebuildTest(unittest.TestCase):
    def test_rebuild_is_idempotent(self):
        repo = MemoryRepo()
        task, _ = _seed(repo)
        first = rebuild_mod.rebuild(repo)
        self.assertEqual(1, first["created"])
        rows = repo.list_report_projection("t1")
        self.assertEqual(1, len(rows))
        self.assertEqual(task["task_id"], rows[0]["task_id"])
        second = rebuild_mod.rebuild(repo)
        self.assertEqual(0, second["created"])
        self.assertEqual(1, len(repo.list_report_projection("t1")))

    def test_dry_run_does_not_write(self):
        repo = MemoryRepo()
        _seed(repo)
        summary = rebuild_mod.rebuild(repo, dry_run=True)
        self.assertEqual(1, summary["created"])
        self.assertEqual([], repo.list_report_projection("t1"))

    def test_since_filter_skips_old_reports(self):
        repo = MemoryRepo()
        _seed(repo, created="2020-01-01T00:00:00.000+08:00")
        summary = rebuild_mod.rebuild(repo, since="2026-01-01T00:00:00.000+08:00")
        self.assertEqual(0, summary["created"])
        self.assertEqual([], repo.list_report_projection("t1"))

    def test_backfills_ledger_seq_from_leaf(self):
        from inference.ledger import ledger

        repo = MemoryRepo()
        task = repo.create_task({"tenant_id": "t1"})
        sha = "a" * 64
        repo.create_report({"task_id": task["task_id"], "report_sha256": sha, "verdict": "fake"})
        meta = ledger.append(repo, {"task_id": task["task_id"], "report_sha256": sha})
        rebuild_mod.rebuild(repo)
        rows = repo.list_report_projection("t1")
        self.assertEqual(meta["seq"], rows[0]["ledger_seq"])

    def test_missing_ledger_keeps_null(self):
        repo = MemoryRepo()
        _seed(repo)
        rebuild_mod.rebuild(repo)
        self.assertIsNone(repo.list_report_projection("t1")[0]["ledger_seq"])


if __name__ == "__main__":
    unittest.main()
