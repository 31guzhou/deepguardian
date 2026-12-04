"""P1 证据包与离线复验测试：bundle 自包含、篡改必被发现。"""
from __future__ import annotations

import unittest

from inference.evidence import bundle as bundle_mod
from inference.evidence.verify import verify_bundle
from inference.ledger import ledger
from inference.store.repo import MemoryRepo

_REPORT = "c" * 64
_EVID = "0" * 64


class BundleTest(unittest.TestCase):
    def _repo(self):
        repo = MemoryRepo()
        task = repo.create_task({"tenant_id": "t1", "sha256": "e" * 64})
        tid = task["task_id"]
        repo.create_report({"task_id": tid, "report_sha256": _REPORT})
        ledger.append(repo, {"task_id": tid, "tenant_id": "t1",
                             "report_sha256": _REPORT, "evidence_sha256": _EVID})
        return repo, tid

    def test_build_and_verify(self):
        repo, tid = self._repo()
        bundle = bundle_mod.build(repo, tid)
        self.assertIsNotNone(bundle)
        status, reasons = verify_bundle(bundle)
        self.assertEqual(status, "VERIFIED", reasons)

    def test_tamper_manifest_fails(self):
        repo, tid = self._repo()
        bundle = bundle_mod.build(repo, tid)
        bundle["manifest"]["report_sha256"] = "d" * 64
        status, reasons = verify_bundle(bundle)
        self.assertEqual(status, "FAILED")
        self.assertIn("manifest_report_mismatch", reasons)

    def _repo_two(self):
        repo = MemoryRepo()
        first = repo.create_task({"tenant_id": "t1", "sha256": "e" * 64})
        ledger.append(repo, {"task_id": first["task_id"], "tenant_id": "t1",
                             "report_sha256": _REPORT, "evidence_sha256": _EVID})
        task = repo.create_task({"tenant_id": "t1", "sha256": "f" * 64})
        tid = task["task_id"]
        repo.create_report({"task_id": tid, "report_sha256": _REPORT})
        ledger.append(repo, {"task_id": tid, "tenant_id": "t1",
                             "report_sha256": _REPORT, "evidence_sha256": _EVID})
        return repo, tid

    def test_tamper_proof_fails(self):
        repo, tid = self._repo_two()
        bundle = bundle_mod.build(repo, tid)
        bundle["proof"][0]["hash"] = "f" * 64
        status, reasons = verify_bundle(bundle)
        self.assertEqual(status, "FAILED")
        self.assertIn("merkle_root_mismatch", reasons)

    def test_tamper_leaf_fails(self):
        repo, tid = self._repo()
        bundle = bundle_mod.build(repo, tid)
        bundle["leaf"]["payload"]["report_sha256"] = "d" * 64
        status, reasons = verify_bundle(bundle)
        self.assertEqual(status, "FAILED")
        self.assertIn("leaf_hash_mismatch", reasons)

    def test_missing_bundle_for_unknown_task(self):
        repo = MemoryRepo()
        self.assertIsNone(bundle_mod.build(repo, "no-such-task"))

    def test_trusted_key_verifies(self):
        repo, tid = self._repo()
        bundle = bundle_mod.build(repo, tid)
        status, reasons = verify_bundle(bundle, str(bundle["pubkey"]).encode("utf-8"))
        self.assertEqual("VERIFIED", status, reasons)

    def test_wrong_trusted_key_fails_even_if_pubkey_swapped(self):
        repo, tid = self._repo()
        bundle = bundle_mod.build(repo, tid)
        status, reasons = verify_bundle(bundle, b"-----BEGIN PUBLIC KEY-----\nAAAA\n-----END PUBLIC KEY-----\n")
        self.assertEqual("FAILED", status)
        self.assertIn("checkpoint_signature_invalid", reasons)
        self.assertIn("bundle_pubkey_mismatch", reasons)


if __name__ == "__main__":
    unittest.main()