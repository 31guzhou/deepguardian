"""WORM：同内容幂等、异内容拒绝覆盖、拒绝删除；MinIO 保留期头按配置附加。"""
from __future__ import annotations

import datetime
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from inference.dgcommon.config import load_config
from inference.dgcommon.errors import DGError
from inference.store.objects import LocalObjectStore, MinioObjectStore
from inference.dgcommon.paths import repo_root

ROOT = repo_root()
SPEC = importlib.util.spec_from_file_location("dg_check_worm", ROOT / "scripts" / "check_worm.py")
assert SPEC and SPEC.loader
worm_script = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worm_script)


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-worm-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("store.minio.enabled", False)
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


class LocalWormTest(unittest.TestCase):
    def test_worm_off_allows_overwrite_and_delete(self):
        store = LocalObjectStore(_cfg())
        store.put_bytes("dg-evidence", "a/b.bin", b"one")
        store.put_bytes("dg-evidence", "a/b.bin", b"two")
        self.assertEqual(b"two", store.get_bytes("dg-evidence", "a/b.bin"))
        store.delete("dg-evidence", "a/b.bin")
        with self.assertRaises(DGError):
            store.get_bytes("dg-evidence", "a/b.bin")

    def test_worm_on_same_bytes_is_idempotent(self):
        store = LocalObjectStore(_cfg(**{"store.worm": True}))
        first = store.put_bytes("dg-evidence", "a/b.bin", b"one")
        again = store.put_bytes("dg-evidence", "a/b.bin", b"one")
        self.assertTrue(again["idempotent"])
        self.assertEqual(first["sha256"], again["sha256"])

    def test_worm_on_rejects_overwrite(self):
        store = LocalObjectStore(_cfg(**{"store.worm": True}))
        store.put_bytes("dg-evidence", "a/b.bin", b"one")
        with self.assertRaises(DGError) as ctx:
            store.put_bytes("dg-evidence", "a/b.bin", b"two")
        self.assertEqual("conflict", ctx.exception.code)
        self.assertEqual(b"one", store.get_bytes("dg-evidence", "a/b.bin"))

    def test_worm_on_rejects_delete(self):
        store = LocalObjectStore(_cfg(**{"store.worm": True}))
        store.put_bytes("dg-evidence", "a/b.bin", b"one")
        with self.assertRaises(DGError) as ctx:
            store.delete("dg-evidence", "a/b.bin")
        self.assertEqual("forbidden", ctx.exception.code)

    def test_drill_passes_when_enabled_and_skips_when_off(self):
        on = LocalObjectStore(_cfg(**{"store.worm": True}))
        out = worm_script.drill(on)
        self.assertTrue(out["ok"], out)
        self.assertEqual(["write", "rewrite_same", "reject_overwrite", "reject_delete"],
                         [s["step"] for s in out["steps"]])
        off = LocalObjectStore(_cfg())
        skipped = worm_script.drill(off)
        self.assertTrue(skipped["ok"])
        self.assertIn("skipped", skipped)


class _FakeMinio:
    def __init__(self):
        self.puts = []

    def stat_object(self, bucket, key):
        raise Exception("NoSuchKey")

    def put_object(self, bucket, key, data, length, content_type=None, retention=None, legal_hold=False):
        self.puts.append({"bucket": bucket, "key": key, "content_type": content_type,
                          "retention": retention, "body": data.read()})
        return type("R", (), {"object_name": key})()


class MinioRetentionTest(unittest.TestCase):
    def _store(self, days):
        cfg = _cfg(**{"store.minio.object_lock_days": days})
        store = MinioObjectStore(cfg)
        store._conn = _FakeMinio()
        return store

    def test_retention_sent_when_lock_days_positive(self):
        store = self._store(30)
        store.put_bytes("dg-evidence", "k.bin", b"payload")
        call = store._conn.puts[0]
        self.assertIsNotNone(call["retention"])
        self.assertEqual("COMPLIANCE", call["retention"].mode)
        delta = call["retention"].retain_until_date - datetime.datetime.now(datetime.timezone.utc)
        self.assertAlmostEqual(30, delta.days, delta=1)

    def test_no_retention_when_lock_days_zero(self):
        store = self._store(0)
        store.put_bytes("dg-evidence", "k.bin", b"payload")
        self.assertIsNone(store._conn.puts[0]["retention"])


if __name__ == "__main__":
    unittest.main()
