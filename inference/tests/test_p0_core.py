"""P0 内核测试（无 MySQL）：事务回滚 / outbox 投递 / 幂等键。"""
from __future__ import annotations

import unittest

from inference.store.repo import MemoryRepo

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


if __name__ == "__main__":
    unittest.main()