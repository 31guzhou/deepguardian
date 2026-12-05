"""P1 证据包与离线复验测试：bundle 自包含、篡改必被发现、轮换后旧包仍可验。"""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from inference.store import bundle as bundle_mod
from inference.evidence.verify import verify_bundle
from inference.store import ledger
from inference.ledger import signing
from inference.store.repo import MemoryRepo


def _other_public_pem():
    key = Ed25519PrivateKey.generate()
    return key.public_key().public_bytes(serialization.Encoding.PEM,
                                         serialization.PublicFormat.SubjectPublicKeyInfo)


class _RegistryPatched:
    """临时公钥索引（模拟 keys/index.json 已记录 active + retired）。"""

    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="dg-keyreg-")

    def __enter__(self):
        active = signing.public_pem()
        reg = {"version": 1,
               "active": {"key_id": signing.fingerprint(active),
                          "public_pem": active.decode("utf-8")},
               "retired": [{"key_id": "old-key", "public_pem": _other_public_pem().decode("utf-8")}]}
        path = os.path.join(self.tmp, "index.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(reg, fh)
        self._saved = signing.KEY_REGISTRY_PATH
        signing.KEY_REGISTRY_PATH = path
        return reg

    def __exit__(self, *exc):
        signing.KEY_REGISTRY_PATH = self._saved
        return False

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

    def test_bundle_carries_active_and_retired_keys(self):
        """多公钥并存：轮换后旧包自带 retired 公钥，复验方无需人工换钥。"""
        with _RegistryPatched() as reg:
            repo, tid = self._repo()
            bundle = bundle_mod.build(repo, tid)
            self.assertEqual(2, len(bundle["pubkeys"]))
            self.assertEqual(["active", "retired"], [k["status"] for k in bundle["pubkeys"]])
            self.assertEqual(reg["active"]["public_pem"], bundle["pubkey"])
            status, reasons = verify_bundle(bundle)
            self.assertEqual("VERIFIED", status, reasons)

    def test_retired_only_key_fails_signature(self):
        """包里只有错公钥时验签失败（多公钥是逐个试，不是无条件放行）。"""
        with _RegistryPatched():
            repo, tid = self._repo()
            bundle = bundle_mod.build(repo, tid)
            bundle["pubkeys"] = [k for k in bundle["pubkeys"] if k["status"] == "retired"]
            status, reasons = verify_bundle(bundle)
            self.assertEqual("FAILED", status)
            self.assertIn("checkpoint_signature_invalid", reasons)


if __name__ == "__main__":
    unittest.main()