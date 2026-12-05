"""outbox 重发（v2.2）：只重发已发布且落在时间窗内的事件；dry-run 不写总线。"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo
from inference.dgcommon.paths import repo_root

ROOT = repo_root()
SPEC = importlib.util.spec_from_file_location("dg_replay_outbox", ROOT / "scripts" / "replay_outbox.py")
assert SPEC and SPEC.loader
replay_mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(replay_mod)

SINCE = "2000-01-01T00:00:00.000+08:00"


class ReplayOutboxTest(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()
        self.cache = MemoryCache()
        row = self.repo.outbox_add("run.finished", {"task_id": "t1"}, "t1")
        self.repo.outbox_mark_published(row["id"])
        self.repo.outbox_add("run.finished", {"task_id": "t2"}, "t1")  # 未发布：不重发

    def test_dry_run_counts_without_publishing(self):
        summary = replay_mod.replay(self.repo, self.cache, SINCE, dry_run=True)
        self.assertEqual({"matched": 1, "republished": 0}, summary)
        self.assertEqual(0, self.cache.events_len())

    def test_republishes_published_rows_only(self):
        summary = replay_mod.replay(self.repo, self.cache, SINCE)
        self.assertEqual(1, summary["republished"])
        self.assertEqual(1, self.cache.events_len())

    def test_since_filter_skips_older_rows(self):
        summary = replay_mod.replay(self.repo, self.cache, "2999-01-01T00:00:00.000+08:00")
        self.assertEqual(0, summary["matched"])


if __name__ == "__main__":
    unittest.main()
