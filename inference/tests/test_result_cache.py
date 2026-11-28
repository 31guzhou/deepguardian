"""结果缓存 dg:res（A3c）：同租户同图同模型复用报告；默认关闭。"""
from __future__ import annotations

import io
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

from inference.dgcommon.config import load_config
from inference.orchestrator import pipeline
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo


def _png(seed=0) -> bytes:
    rng = np.random.default_rng(seed)
    rgb = rng.integers(0, 255, size=(48, 64, 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-rc-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("app.upload_dir", os.path.join(tmp, "uploads"))
    cfg.with_override("app.evidence_dir", os.path.join(tmp, "evidence"))
    cfg.with_override("store.driver", "memory")
    cfg.with_override("store.redis.enabled", False)
    cfg.with_override("deep.backend", "stub")
    cfg.with_override("deep.allow_stub", True)
    cfg.with_override("traditional.backend", "stub")
    cfg.with_override("traditional.allow_stub", True)
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


class TestResultCache(unittest.TestCase):
    def _run(self, cfg, repo, cache, blob=None, scene="free"):
        return pipeline.run_single(
            blob if blob is not None else _png(), "a.png", "tenant-1", None, scene, repo, cache, cfg
        )

    def test_same_image_reuses_first_report(self):
        cfg = _cfg(**{"app.result_cache_enabled": True})
        repo, cache = MemoryRepo(), MemoryCache()
        first = self._run(cfg, repo, cache)
        second = self._run(cfg, repo, cache)
        self.assertEqual(second["report_id"], first["report_id"])
        self.assertTrue(second.get("cached"))
        self.assertEqual(len(repo.list_tasks("tenant-1")), 1, "命中缓存不得新建任务")

    def test_different_scene_not_reused(self):
        cfg = _cfg(**{"app.result_cache_enabled": True})
        repo, cache = MemoryRepo(), MemoryCache()
        first = self._run(cfg, repo, cache, scene="free")
        second = self._run(cfg, repo, cache, scene="judicial")
        self.assertNotEqual(second["report_id"], first["report_id"])
        self.assertEqual(len(repo.list_tasks("tenant-1")), 2)

    def test_switch_off_disables_cache(self):
        cfg = _cfg()  # 默认 app.result_cache_enabled=false
        repo, cache = MemoryRepo(), MemoryCache()
        first = self._run(cfg, repo, cache)
        second = self._run(cfg, repo, cache)
        self.assertNotEqual(second["report_id"], first["report_id"])
        self.assertFalse(second.get("cached", False))
        self.assertEqual(len(repo.list_tasks("tenant-1")), 2)


if __name__ == "__main__":
    unittest.main()
