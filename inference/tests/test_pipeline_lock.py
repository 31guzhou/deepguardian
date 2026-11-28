"""跨进程 GPU 锁接线（A3a）：开关打开才抢 dg:lock:gpu，拿不到锁降级深度通道。"""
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


def _png(w=64, h=48) -> bytes:
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[10:20, 10:24] = (20, 180, 90)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-lock-")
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


class RecordingCache(MemoryCache):
    def __init__(self, deny=False):
        MemoryCache.__init__(self)
        self.acquired = 0
        self.released = 0
        self.deny = bool(deny)

    def gpu_lock(self, timeout_s=30):
        if self.deny:
            return False
        self.acquired += 1
        return True

    def gpu_unlock(self):
        self.released += 1
        return True


class TestGpuLock(unittest.TestCase):
    def test_lock_acquire_release_pair(self):
        cache = RecordingCache()
        cfg = _cfg(**{"deep.cross_process_lock": True})
        data = pipeline.analyze_image(_png(), "a.png", cfg, cache=cache)
        self.assertEqual(cache.acquired, 1)
        self.assertEqual(cache.released, 1, "acquire/release 必须成对")
        self.assertEqual(data["metrics"]["deep_status"], "ok")

    def test_lock_busy_degrades_deep(self):
        cache = RecordingCache(deny=True)
        cfg = _cfg(**{"deep.cross_process_lock": True})
        data = pipeline.analyze_image(_png(), "a.png", cfg, cache=cache)
        self.assertEqual(cache.acquired, 0)
        self.assertEqual(data["metrics"]["deep_status"], "gpu_lock_timeout")
        self.assertTrue(data["degraded"])
        self.assertEqual(data["metrics"]["traditional_status"], "ok")

    def test_switch_off_does_not_touch_cache(self):
        cache = RecordingCache()
        cfg = _cfg()  # 默认 deep.cross_process_lock=false
        pipeline.analyze_image(_png(), "a.png", cfg, cache=cache)
        self.assertEqual(cache.acquired, 0)
        self.assertEqual(cache.released, 0)


if __name__ == "__main__":
    unittest.main()
