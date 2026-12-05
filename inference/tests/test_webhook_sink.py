"""本地 webhook sink 的签名校验（演练脚本自身的最小自检）。"""
from __future__ import annotations

import hashlib
import hmac
import importlib.util
import unittest
from pathlib import Path
from inference.dgcommon.paths import repo_root

ROOT = repo_root()
SPEC = importlib.util.spec_from_file_location("dg_webhook_sink", ROOT / "scripts" / "webhook_sink.py")
assert SPEC and SPEC.loader
sink = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sink)


class SinkSignatureTest(unittest.TestCase):
    def test_accepts_correct_signature(self):
        body = b'{"event_id":"e1"}'
        mac = hmac.new(b"sec", body, hashlib.sha256).hexdigest()
        self.assertTrue(sink.signature_ok("sec", body, "sha256=" + mac))

    def test_rejects_wrong_or_missing_signature(self):
        body = b'{"event_id":"e1"}'
        self.assertFalse(sink.signature_ok("sec", body, "sha256=deadbeef"))
        self.assertFalse(sink.signature_ok("sec", body, ""))

    def test_empty_secret_skips_verification(self):
        self.assertTrue(sink.signature_ok("", b"x", ""))


if __name__ == "__main__":
    unittest.main()
