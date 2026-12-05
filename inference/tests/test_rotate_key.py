"""密钥轮换（治理面）：旧公钥归档、索引可验、bundle 仍自包含。"""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

from inference.ledger import signing
from inference.store.repo import MemoryRepo
from inference.dgcommon.paths import repo_root

ROOT = repo_root()
SPEC = importlib.util.spec_from_file_location("dg_rotate_key", ROOT / "scripts" / "rotate_key.py")
assert SPEC and SPEC.loader
rotate_mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rotate_mod)


class RotateKeyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dg-rotate-")
        self.keys_dir = os.path.join(self.tmp, "keys")
        self.registry = os.path.join(self.keys_dir, "index.json")
        self.old_key_path = os.path.join(self.tmp, "old.pem")
        self.new_key_path = os.path.join(self.tmp, "new.pem")
        self._saved = (signing.DEFAULT_KEY_PATH, signing.KEY_REGISTRY_PATH)
        signing.DEFAULT_KEY_PATH = self.old_key_path  # 初始无索引：从默认私钥起
        signing.KEY_REGISTRY_PATH = self.registry

    def tearDown(self):
        signing.DEFAULT_KEY_PATH, signing.KEY_REGISTRY_PATH = self._saved

    def _old_fp(self):
        return signing.fingerprint(signing.public_pem(self.old_key_path))

    def test_rotate_archives_old_key_and_writes_index(self):
        old_fp = self._old_fp()
        summary = rotate_mod.rotate(self.registry, self.keys_dir, self.new_key_path)
        self.assertTrue(summary["changed"])
        self.assertIn(old_fp, summary["retired"])
        with open(self.registry, "r", encoding="utf-8") as fh:
            reg = json.load(fh)
        self.assertEqual(summary["active"], reg["active"]["key_id"])
        self.assertEqual(self.new_key_path, reg["active"]["private_path"])
        self.assertEqual([old_fp], [e["key_id"] for e in reg["retired"]])
        self.assertTrue(os.path.isfile(os.path.join(self.keys_dir, old_fp + ".pub.pem")))
        self.assertIn(summary["active"], (Path(self.keys_dir) / "SHA256SUMS").read_text(encoding="utf-8"))
        # 索引对复验方可见：两把公钥
        keys = signing.public_keys()
        self.assertEqual(["active", "retired"], [k["status"] for k in keys])

    def test_rotate_twice_reuses_active_key(self):
        rotate_mod.rotate(self.registry, self.keys_dir, self.new_key_path)
        again = rotate_mod.rotate(self.registry, self.keys_dir, self.new_key_path)
        self.assertFalse(again["changed"])
        self.assertEqual("already_active", again["reason"])

    def test_dry_run_writes_nothing(self):
        summary = rotate_mod.rotate(self.registry, self.keys_dir, self.new_key_path, dry_run=True)
        self.assertTrue(summary["changed"])
        self.assertTrue(summary["dry_run"])
        self.assertFalse(os.path.exists(self.registry))

    def test_bundle_after_rotation_still_verifies(self):
        """轮换前签的检查点：轮换后出包仍自带新旧公钥并通过离线复验。"""
        from inference.evidence import bundle as bundle_mod
        from inference.evidence.verify import verify_bundle
        from inference.ledger import ledger

        repo = MemoryRepo()
        task = repo.create_task({"tenant_id": "t1"})
        repo.create_report({"task_id": task["task_id"], "report_sha256": "a" * 64})
        ledger.append(repo, {"task_id": task["task_id"], "report_sha256": "a" * 64})
        old_bundle = bundle_mod.build(repo, task["task_id"])
        self.assertEqual(["VERIFIED"], [verify_bundle(old_bundle)[0]])

        summary = rotate_mod.rotate(self.registry, self.keys_dir, self.new_key_path)
        self.assertTrue(summary["changed"])
        # 轮换后旧 bundle 的签名者已被当成 retired 收录：复验仍通过
        keys = signing.public_keys()
        self.assertEqual(2, len(keys))
        self.assertEqual("VERIFIED", verify_bundle(old_bundle)[0])
        new_bundle = bundle_mod.build(repo, task["task_id"])
        self.assertEqual(2, len(new_bundle["pubkeys"]))
        self.assertEqual("VERIFIED", verify_bundle(new_bundle)[0])


if __name__ == "__main__":
    unittest.main()
