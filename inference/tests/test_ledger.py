"""P1 证据链（Merkle 日志）单元测试：纯函数 + MemoryRepo 追加/检查点。"""
from __future__ import annotations

import unittest

from inference.ledger import merkle
from inference.store.repo import MemoryRepo
from inference.dgcommon.paths import repo_root

_D = "b" * 64


class MerkleTest(unittest.TestCase):
    def test_root_and_paths_1_to_33(self):
        for n in range(1, 34):
            hashes = [merkle.leaf_hash({"i": i}) for i in range(n)]
            root = merkle.merkle_root(hashes)
            self.assertIsNotNone(root)
            for index in range(n):
                path = merkle.inclusion_path(hashes, index)
                self.assertEqual(merkle.root_from_path(hashes[index], path), root)

    def test_tamper_leaf_or_path_changes_root(self):
        hashes = [merkle.leaf_hash({"i": i}) for i in range(5)]
        root = merkle.merkle_root(hashes)
        path = merkle.inclusion_path(hashes, 2)
        self.assertNotEqual(merkle.root_from_path(hashes[0], path), root)
        bad = [dict(step) for step in path]
        bad[0]["hash"] = "0" * 64
        self.assertNotEqual(merkle.root_from_path(hashes[2], bad), root)

    def test_canonical_is_deterministic(self):
        a = merkle.canonical({"b": 1, "a": [2, 3]})
        b = merkle.canonical({"a": [2, 3], "b": 1})
        self.assertEqual(a, b)


class LedgerAppendTest(unittest.TestCase):
    def test_append_then_checkpoint(self):
        from inference.ledger import ledger

        repo = MemoryRepo()
        first = ledger.append(repo, {"task_id": "t1", "report_sha256": _D})
        second = ledger.append(repo, {"task_id": "t2", "report_sha256": _D})
        self.assertEqual(first["seq"], 1)
        self.assertEqual(second["seq"], 2)
        self.assertIsNone(ledger.latest_head(repo))  # 默认批量 32，未到阈值不出检查点
        head = ledger.checkpoint(repo)
        self.assertEqual(head["tree_size"], 2)
        self.assertIsNotNone(ledger.get_head(repo, 2))
        leaves = ledger.leaf_hashes(repo, head["tree_size"])
        self.assertEqual(leaves, [first["leaf_hash"], second["leaf_hash"]])
        subtree = repo._one("log_subtree", {"tree_id": 1, "subtree_id": "2"})
        self.assertIsNotNone(subtree)
        self.assertEqual(len(subtree["nodes"]["levels"]), 2)

    def test_sequencer_checkpoints_at_threshold(self):
        from inference.ledger import ledger
        from inference.sequencer import run_once

        repo = MemoryRepo()
        ledger.append(repo, {"i": 1})
        ledger.append(repo, {"i": 2})
        self.assertIsNone(ledger.latest_head(repo))
        head = run_once(repo, batch_size=2)
        self.assertIsNotNone(head)
        self.assertEqual(head["tree_size"], 2)
        self.assertIsNone(run_once(repo, batch_size=2))  # 无新叶子，不重复出根

    def test_checkpoint_skips_when_writer_lock_held(self):
        """单写者门：另一写者占着锁时跳过本轮，不产生检查点；放锁后出根且幂等。"""
        from inference.ledger import ledger

        repo = MemoryRepo()
        ledger.append(repo, {"i": 1})
        with repo.writer_lock() as got:
            self.assertTrue(got)
            self.assertIsNone(ledger.checkpoint(repo))
        self.assertIsNone(ledger.latest_head(repo))
        head = ledger.checkpoint(repo)
        self.assertIsNotNone(head)
        self.assertEqual(1, head["tree_size"])
        again = ledger.checkpoint(repo)  # 同 size 幂等：不重复签名
        self.assertEqual(head["signature"], again["signature"])
        self.assertEqual(1, len(repo._all("log_head", {"tree_id": 1})))

    def test_writer_lock_has_single_holder(self):
        """memory 仓库：同进程第二个写者拿不到锁（MySQL 由 live 测试跨连接验证）。"""
        repo = MemoryRepo()
        with repo.writer_lock() as first:
            self.assertTrue(first)
            with repo.writer_lock(timeout_s=0) as second:
                self.assertFalse(second)


class CheckLedgerTest(unittest.TestCase):
    """分层快照读路径 + 审计校验器（叶子/节点被改写要能被发现）。"""

    def _seeded(self):
        import importlib.util
        from pathlib import Path

        from inference.ledger import ledger

        root = repo_root()
        spec = importlib.util.spec_from_file_location("dg_check_ledger", root / "scripts" / "check_ledger.py")
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        repo = MemoryRepo()
        for i in range(3):
            ledger.append(repo, {"i": i})
        head = ledger.checkpoint(repo)
        return repo, head, mod

    def test_check_passes_and_snapshot_readable(self):
        from inference.ledger import ledger

        repo, head, mod = self._seeded()
        snap = ledger.snapshot(repo, head["tree_size"])
        self.assertIsNotNone(snap)
        self.assertEqual(3, len(snap["nodes"]["levels"]))
        self.assertEqual([head["tree_size"]], [int(r["subtree_id"]) for r in ledger.snapshots(repo)])
        out = mod.check(repo)
        self.assertTrue(out["ok"], out)
        self.assertEqual([head["tree_size"]], out["checked"])

    def test_leaf_tamper_detected(self):
        from inference.ledger import ledger

        repo, head, mod = self._seeded()
        first = ledger.rows(repo)[0]
        repo._update("log_leaf", {"tree_id": 1, "seq": first["seq"]}, {"leaf_hash": "0" * 64})
        out = mod.check(repo)
        self.assertFalse(out["ok"])
        self.assertIn("root_mismatch", [p["code"] for p in out["problems"]])

    def test_snapshot_tamper_detected(self):
        repo, head, mod = self._seeded()
        snap = repo._one("log_subtree", {"tree_id": 1, "subtree_id": str(head["tree_size"])})
        repo._update("log_subtree", {"tree_id": 1, "subtree_id": str(head["tree_size"]),
                                     "revision": snap["revision"]},
                     {"nodes": {"levels": [["0" * 64]]}})
        out = mod.check(repo)
        self.assertFalse(out["ok"])
        self.assertIn("snapshot_mismatch", [p["code"] for p in out["problems"]])


if __name__ == "__main__":
    unittest.main()
