"""回调重投队列（A3b）：dg:cb:retry 由 worker 按 1s/10s/60s 续投，最多 4 次。"""
from __future__ import annotations

import unittest
from unittest import mock

from inference.dgcommon.config import load_config
from inference.orchestrator import pipeline
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo


def _batch(cache, batch_id="b1", tasks=2):
    cache.set_json(
        "batch:%s" % batch_id,
        {"batch_id": batch_id, "task_ids": ["t%d" % i for i in range(tasks)],
         "callback_url": "https://example.com/hook", "tenant_id": "t", "created_at": "2026-01-01T00:00:00+08:00"},
        ttl=3600,
    )


def _repo(batch_id="b1", tasks=2):
    repo = MemoryRepo()
    for i in range(tasks):
        repo.create_task({"task_id": "t%d" % i, "batch_id": batch_id, "status": "done", "tenant_id": "t"})
    return repo


class TestPumpCallbacks(unittest.TestCase):
    def test_retry_1s_10s_60s_then_failed(self):
        cache = MemoryCache()
        repo = _repo()
        cfg = load_config()
        _batch(cache)
        cache.callback_schedule("b1", 1000.0)
        calls = []

        def fake_send(url, payload, secret, timeout=5.0):
            calls.append(float(url == "https://example.com/hook"))
            return {"ok": False, "attempts": 1, "status": None, "error": "boom"}

        with mock.patch.object(pipeline, "send_once", side_effect=fake_send):
            first = pipeline.pump_callbacks(cache, repo, cfg, now=1000.0)
            self.assertEqual(first["drained"], 1)
            self.assertEqual(len(calls), 1)
            pipeline.pump_callbacks(cache, repo, cfg, now=1000.9)  # 1s 未到，不重投
            self.assertEqual(len(calls), 1)
            pipeline.pump_callbacks(cache, repo, cfg, now=1001.0)  # 第 2 次尝试
            self.assertEqual(len(calls), 2)
            pipeline.pump_callbacks(cache, repo, cfg, now=1010.9)  # 10s 未到，不重投
            self.assertEqual(len(calls), 2)
            pipeline.pump_callbacks(cache, repo, cfg, now=1011.0)  # 第 3 次尝试
            self.assertEqual(len(calls), 3)
            pipeline.pump_callbacks(cache, repo, cfg, now=1070.9)  # 60s 未到，不重投
            self.assertEqual(len(calls), 3)
            last = pipeline.pump_callbacks(cache, repo, cfg, now=1071.0)  # 第 4 次尝试 -> failed
        self.assertEqual(last["failed"], 1)
        self.assertEqual(len(calls), 4, "首次 + 3 次重试")
        meta = cache.get_json("batch:b1")
        self.assertEqual(meta["callback_status"], "failed")
        self.assertEqual(meta["callback_attempts"], 4)
        self.assertEqual(cache.callback_due(9999.0), [], "失败后不再无限重投")

    def test_success_marks_delivered_once(self):
        cache = MemoryCache()
        repo = _repo()
        cfg = load_config()
        _batch(cache)
        cache.callback_schedule("b1", 1000.0)
        with mock.patch.object(pipeline, "send_once", return_value={"ok": True, "attempts": 1, "status": 200, "error": None}):
            summary = pipeline.pump_callbacks(cache, repo, cfg, now=1000.0)
        self.assertEqual(summary["delivered"], 1)
        meta = cache.get_json("batch:b1")
        self.assertEqual(meta["callback_status"], "delivered")
        self.assertEqual(meta["callback_attempts"], 1)
        self.assertEqual(cache.callback_due(9999.0), [])

    def test_pending_tasks_reschedule_without_counting_attempt(self):
        cache = MemoryCache()
        repo = MemoryRepo()
        repo.create_task({"task_id": "t0", "batch_id": "b1", "status": "running", "tenant_id": "t"})
        cfg = load_config()
        _batch(cache, tasks=1)
        cache.callback_schedule("b1", 1000.0)
        with mock.patch.object(pipeline, "send_once") as send:
            summary = pipeline.pump_callbacks(cache, repo, cfg, now=1000.0)
        send.assert_not_called()
        self.assertEqual(summary["pending"], 1)
        self.assertIsNone((cache.get_json("batch:b1") or {}).get("callback_attempts"))
        self.assertEqual(cache.callback_due(1001.0), ["b1"])


if __name__ == "__main__":
    unittest.main()
