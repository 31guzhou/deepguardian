"""检测重放：同输入重跑应一致；报告被改写/输入丢失要能判出 DIVERGED/INCONCLUSIVE。"""
from __future__ import annotations

import io
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

from inference.dgcommon.config import load_config
from inference.orchestrator import pipeline
from inference.replay import run as replay_run, semantic
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo


def _png(w=96, h=64) -> bytes:
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[:, :, 0] = 90
    rgb[20:44, 30:66] = (20, 180, 90)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _cfg():
    tmp = tempfile.mkdtemp(prefix="dg-replay-test-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("app.upload_dir", os.path.join(tmp, "uploads"))
    cfg.with_override("app.evidence_dir", os.path.join(tmp, "evidence"))
    cfg.with_override("app.result_cache_enabled", False)
    cfg.with_override("store.driver", "memory")
    cfg.with_override("store.redis.enabled", False)
    cfg.with_override("store.minio.enabled", False)
    cfg.with_override("deep.backend", "stub")
    cfg.with_override("deep.allow_stub", True)
    cfg.with_override("traditional.backend", "stub")
    cfg.with_override("traditional.allow_stub", True)
    return cfg


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = _cfg()
        cls.repo = MemoryRepo()
        cls.cache = MemoryCache(cls.cfg)
        out = pipeline.run_single(_png(), "replay.png", "t1", "k1", "free",
                                  cls.repo, cls.cache, cls.cfg)
        cls.task_id = out["task_id"]

    def test_reproduced(self):
        out = replay_run(self.repo, self.cfg, self.task_id, cache=self.cache)
        self.assertEqual("reproduced", out["status"], out.get("diff"))
        self.assertEqual([], out["diff"])

    def test_diverged_when_stored_report_tampered(self):
        report = self.repo.get_report_by_task(self.task_id)
        tampered = dict(report["report_json"])
        tampered["verdict"] = "tampered_by_test"
        self.repo._update("report", {"report_id": report["report_id"]}, {"report_json": tampered})
        try:
            out = replay_run(self.repo, self.cfg, self.task_id, cache=self.cache)
        finally:
            self.repo._update("report", {"report_id": report["report_id"]},
                              {"report_json": report["report_json"]})
        self.assertEqual("diverged", out["status"])
        self.assertIn("verdict", [d["field"] for d in out["diff"]])

    def test_inconclusive_when_input_missing(self):
        task = self.repo.create_task({"tenant_id": "t1", "file_path": "/no/such/file.png",
                                      "sha256": "0" * 64})
        self.repo.create_report({"task_id": task["task_id"], "report_sha256": "0" * 64,
                                 "report_json": {"verdict": "fake"}})
        out = replay_run(self.repo, self.cfg, task["task_id"], cache=self.cache)
        self.assertEqual("inconclusive", out["status"])
        self.assertEqual("input_missing", out["reason"])

    def test_unknown_task_not_found(self):
        self.assertEqual("not_found", replay_run(self.repo, self.cfg, "no-such-task")["status"])

    def test_replay_writes_audit_row(self):
        replay_run(self.repo, self.cfg, self.task_id, cache=self.cache)
        rows = [r for r in self.repo.list_audit_all() if str(r.get("method")) == "REPLAY"]
        self.assertTrue(rows)
        self.assertTrue(any(str(r.get("path") or "").endswith(self.task_id) for r in rows))

    def test_semantic_ignores_volatile_fields(self):
        base = {"verdict": "fake", "is_tampered": False, "confidence": 0.5,
                "tampered_ratio": 0.1, "max_score": 0.9, "created_at": "a", "request_id": "b",
                "evidence": {"images": {"a.png": {"sha256": "1" * 64}}}}
        other = dict(base, created_at="c", request_id="d", timings={"total": 1})
        self.assertEqual(semantic(base), semantic(other))


if __name__ == "__main__":
    unittest.main()