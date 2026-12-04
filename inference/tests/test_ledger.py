"""P1 证据链（Merkle 日志）单元测试：纯函数 + MemoryRepo 追加/检查点。"""
from __future__ import annotations

import unittest

from inference.ledger import merkle
from inference.store.repo import MemoryRepo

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


if __name__ == "__main__":
    unittest.main()