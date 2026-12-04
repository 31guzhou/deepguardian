"""异步单图（架构补齐）：202 建任务入队，检测由 worker 执行。"""
from __future__ import annotations

import base64
import unittest

from inference.dgcommon.config import load_config
from inference.dgcommon.errors import DGError
from inference.orchestrator import pipeline
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo

# 1x1 透明 PNG
_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class AsyncDetectTest(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.repo = MemoryRepo()
        self.cache = MemoryCache()

    def test_returns_pending_task_and_enqueues(self):
        out = pipeline.run_single_async(_PNG, "tiny.png", "t1", "k1", "free",
                                        self.repo, self.cache, self.cfg)
        row = self.repo.get_task(out["task_id"])
        self.assertIsNotNone(row)
        self.assertEqual(row["status"], "pending")
        self.assertEqual(row["sha256"], out["sha256"])
        self.assertEqual(self.cache.queue_len(), 1)

    def test_invalid_bytes_rejected_before_enqueue(self):
        with self.assertRaises(DGError):
            pipeline.run_single_async(b"not-an-image", "x.png", "t1", "k1", "free",
                                      self.repo, self.cache, self.cfg)
        self.assertEqual(self.cache.queue_len(), 0)


if __name__ == "__main__":
    unittest.main()