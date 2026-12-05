"""P0 内核测试（无 MySQL）：事务回滚 / outbox 投递 / 幂等键。"""
from __future__ import annotations

import os
import unittest

from inference import flags
from inference.relay import relay_once
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo
from inference.worker import _reclaim, _retry_or_dead

_D = "a" * 64


def _task(tenant="t1", sha=None):
    return {"tenant_id": tenant, "sha256": sha or _D, "file_path": "/x.png", "file_bytes": 1}


class TransactionTest(unittest.TestCase):
    def test_rollback_leaves_no_half_product(self):
        repo = MemoryRepo()
        with self.assertRaises(RuntimeError):
            with repo.transaction():
                repo.create_task(_task())
                repo.add_evidence_files("any", [])  # 同事务内第二个写
                raise RuntimeError("boom")
        self.assertEqual(repo.list_tasks("t1"), [])
        self.assertEqual(repo.outbox_due(), [])

    def test_commit_persists(self):
        repo = MemoryRepo()
        with repo.transaction():
            repo.create_task(_task())
            repo.outbox_add("task.queued", {"task_id": "x"}, tenant_id="t1")
        self.assertEqual(len(repo.list_tasks("t1")), 1)
        self.assertEqual(len(repo.outbox_due()), 1)


class OutboxTest(unittest.TestCase):
    def test_due_then_published(self):
        repo = MemoryRepo()
        repo.outbox_add("a", {"n": 1}, "t1")
        repo.outbox_add("b", {"n": 2}, "t1")
        due = repo.outbox_due()
        self.assertEqual([r["topic"] for r in due], ["a", "b"])
        repo.outbox_mark_published(due[0]["id"])
        self.assertEqual([r["topic"] for r in repo.outbox_due()], ["b"])


class IdempotencyTest(unittest.TestCase):
    def test_put_and_get(self):
        repo = MemoryRepo()
        repo.idem_put("t1", "k1", {"ok": True})
        self.assertEqual(repo.idem_get("t1", "k1")["response_json"], {"ok": True})

    def test_duplicate_put_returns_first(self):
        repo = MemoryRepo()
        repo.idem_put("t1", "k1", {"n": 1})
        got = repo.idem_put("t1", "k1", {"n": 2})
        self.assertEqual(got["response_json"], {"n": 1})


class QueueLeaseTest(unittest.TestCase):
    def test_dequeue_sets_lease_then_reclaim(self):
        import time

        cache = MemoryCache()
        cache.enqueue_task("t1")
        self.assertEqual(cache.dequeue_task(timeout=1, lease=1), "t1")
        self.assertEqual(cache.reclaim_due(time.time() + 5), ["t1"])

    def test_ack_prevents_reclaim(self):
        cache = MemoryCache()
        cache.enqueue_task("t1")
        cache.dequeue_task(timeout=1, lease=60)
        cache.ack_task("t1")
        self.assertEqual(cache.reclaim_due(now_ts=10**12), [])

    def test_dead_letter_records_reason(self):
        cache = MemoryCache()
        cache.dead_letter("t1", "boom", {"attempts": 3})
        self.assertEqual(cache._dead[-1]["task_id"], "t1")
        self.assertEqual(cache._dead[-1]["reason"], "boom")
        self.assertEqual(cache.dead_len(), 1)


class WorkerRetryTest(unittest.TestCase):
    def test_failure_retries_then_dead(self):
        repo, cache = MemoryRepo(), MemoryCache()
        row = repo.create_task({"tenant_id": "t1", "max_attempts": 1, "sha256": _D,
                                "file_path": "/x.png", "file_bytes": 1})
        task_id = row["task_id"]
        cache.enqueue_task(task_id)
        cache.dequeue_task(lease=60)
        _retry_or_dead(repo, cache, row, task_id, "invalid_image")
        self.assertEqual(repo.get_task(task_id)["status"], "dead")
        self.assertEqual(len(cache._dead), 1)
        self.assertEqual(cache._dead[-1]["reason"], "invalid_image")

    def test_reclaim_expired_lease(self):
        import time

        repo, cache = MemoryRepo(), MemoryCache()
        row = repo.create_task(_task())
        task_id = row["task_id"]
        cache.enqueue_task(task_id)
        cache.dequeue_task(lease=60)
        cache._wip[task_id] = time.time() - 1  # 人为过期
        _reclaim({}, repo, cache)
        self.assertEqual(repo.get_task(task_id)["status"], "pending")
        self.assertEqual(repo.get_task(task_id)["attempts"], 1)


class ProjectionTest(unittest.TestCase):
    def test_add_and_list_by_tenant_and_verdict(self):
        repo = MemoryRepo()
        repo.add_report_projection({"report_id": "r1", "tenant_id": "t1", "task_id": "x",
                                    "verdict": "fake", "confidence": 0.9, "is_tampered": 1,
                                    "ledger_seq": 3})
        repo.add_report_projection({"report_id": "r2", "tenant_id": "t2", "task_id": "y",
                                    "verdict": "real", "confidence": 0.1})
        self.assertEqual([r["report_id"] for r in repo.list_report_projection("t1")], ["r1"])
        self.assertEqual(repo.list_report_projection("t1", verdict="real"), [])


class RelayTest(unittest.TestCase):
    def test_publishes_and_marks(self):
        repo, cache = MemoryRepo(), MemoryCache()
        repo.outbox_add("run.finished", {"task_id": "t1"}, "t1")
        summary = relay_once(repo, cache)
        self.assertEqual(summary["published"], 1)
        self.assertEqual(cache.events_len(), 1)
        self.assertEqual(repo.outbox_due(), [])

    def test_failure_marks_attempt_and_keeps_due(self):
        class BadCache(MemoryCache):
            def publish_event(self, topic, payload):
                raise RuntimeError("bus down")

        repo, cache = MemoryRepo(), BadCache()
        repo.outbox_add("run.finished", {"task_id": "t1"}, "t1")
        summary = relay_once(repo, cache)
        self.assertEqual(summary["failed"], 1)
        row = repo.outbox_due()[0]
        self.assertEqual(row["attempts"], 1)
        self.assertIn("bus down", row["last_error"])

    def test_flag_off_tenant_stays_in_outbox_and_does_not_block_others(self):
        """event_consumer 未命中：留在 outbox（不丢），attempts+1 轮转到队尾。"""
        os.environ["DG_FLAGS"] = '{"event_consumer": {"on": false}}'
        flags.reset_cache()
        try:
            repo, cache = MemoryRepo(), MemoryCache()
            repo.outbox_add("run.finished", {"task_id": "t1"}, "t1")
            summary = relay_once(repo, cache)
            self.assertEqual(1, summary["skipped"])
            self.assertEqual(0, summary["published"])
            self.assertEqual(0, cache.events_len())
            self.assertEqual(1, repo.outbox_pending())
            self.assertEqual(1, repo.outbox_due()[0]["attempts"])
        finally:
            os.environ.pop("DG_FLAGS", None)
            flags.reset_cache()
        summary = relay_once(repo, cache)
        self.assertEqual(1, summary["published"])  # 关掉 flag 后补发
        self.assertEqual(0, repo.outbox_pending())


if __name__ == "__main__":
    unittest.main()