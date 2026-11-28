"""多实例语义与 Redis 降级（Phase B / 43 §7.6）。

覆盖：启动断言、预算按副本折算、配额 fail-open、GPU 锁 fail-closed、/readyz、批队列守卫。
无 MySQL/Redis/Docker：全部用 MemoryRepo/MemoryCache 与假缓存验证语义。
"""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

from inference.auth.guard import AuthContext
from inference.auth.quota import check_and_incr
from inference.dgcommon.config import load_config, shared_store_error
from inference.dgcommon.errors import DGError
from inference.orchestrator import pipeline
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo


def _png(w=64, h=48) -> bytes:
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[10:20, 10:24] = (20, 180, 90)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-multi-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("app.upload_dir", os.path.join(tmp, "uploads"))
    cfg.with_override("app.evidence_dir", os.path.join(tmp, "evidence"))
    cfg.with_override("store.driver", "memory")
    cfg.with_override("store.redis.enabled", False)
    cfg.with_override("store.minio.enabled", False)
    cfg.with_override("deep.backend", "stub")
    cfg.with_override("deep.allow_stub", True)
    cfg.with_override("traditional.backend", "stub")
    cfg.with_override("traditional.allow_stub", True)
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


class RaisingLockCache(MemoryCache):
    def gpu_lock(self, timeout_s=30):
        raise RuntimeError("redis connection refused")


class BrokenQuotaCache(MemoryCache):
    def quota_incr(self, tenant_id, n=1):
        raise RuntimeError("redis connection refused")


class TestStartupAssertion(unittest.TestCase):
    def setUp(self):
        from inference.store.redis_store import reset_cache

        reset_cache()

    def test_multi_instance_memory_rejected_when_shared_required(self):
        from inference.app import create_app

        cfg = _cfg(**{"app.instances": 2, "app.require_shared_store": True})
        with self.assertRaises(RuntimeError) as caught:
            create_app(cfg)
        self.assertIn("共享存储", str(caught.exception))
        self.assertIn("cache.driver=memory", str(caught.exception))

    def test_multi_instance_memory_allowed_when_not_required(self):
        from inference.app import create_app

        cfg = _cfg(**{"app.instances": 2, "app.require_shared_store": False})
        app = create_app(cfg)
        self.assertEqual(app.config["DG_CACHE"].instances, 2)

    def test_single_instance_unchanged(self):
        from inference.app import create_app

        app = create_app(_cfg())
        self.assertEqual(app.config["DG_CACHE"].instances, 1)


class TestBudgetDivision(unittest.TestCase):
    def test_memory_rate_limit_divided_by_instances(self):
        cfg = _cfg(**{"app.instances": 2})
        cache = MemoryCache(cfg)
        allowed = [cache.rate_hit("k1", 10) for _ in range(6)]
        self.assertEqual(allowed[:5], [True] * 5)
        self.assertFalse(allowed[5], "instances=2 时 ceil(10/2)=5，第 6 次应拒绝")

    def test_single_instance_limit_unchanged(self):
        cache = MemoryCache(_cfg())
        allowed = [cache.rate_hit("k2", 10) for _ in range(11)]
        self.assertEqual(allowed[:10], [True] * 10)
        self.assertFalse(allowed[10])


class TestQuotaDegraded(unittest.TestCase):
    def test_multi_instance_without_shared_store_fails_open(self):
        cfg = _cfg(**{"app.instances": 2, "app.env": "prod"})  # auto -> prod 要求共享
        cache = MemoryCache(cfg)
        ctx = AuthContext(tenant_id="tenant-1", api_key_id="key-1", role="editor")
        result = check_and_incr(cache, MemoryRepo(), ctx, cfg)
        self.assertEqual(result["degraded"], "quota_unavailable")
        self.assertIsNone(result["used"])
        self.assertEqual(result["reason"], "shared_store_unavailable")

    def test_quota_incr_exception_fails_open(self):
        cfg = _cfg()
        ctx = AuthContext(tenant_id="tenant-2", api_key_id="key-2", role="editor")
        result = check_and_incr(BrokenQuotaCache(cfg), MemoryRepo(), ctx, cfg)
        self.assertEqual(result["degraded"], "quota_unavailable")
        self.assertEqual(result["reason"], "quota_incr_unavailable")

    def test_single_instance_quota_still_counts(self):
        cfg = _cfg()
        cache = MemoryCache(cfg)
        ctx = AuthContext(tenant_id="tenant-3", api_key_id="key-3", role="editor")
        result = check_and_incr(cache, MemoryRepo(), ctx, cfg)
        self.assertIsNone(result["degraded"])
        self.assertEqual(result["used"], 1)


class TestGpuLockFailClosed(unittest.TestCase):
    def test_lock_exception_degrades_deep_by_default(self):
        cfg = _cfg(**{"deep.cross_process_lock": True})
        data = pipeline.analyze_image(_png(), "a.png", cfg, cache=RaisingLockCache(cfg))
        self.assertEqual(data["metrics"]["deep_status"], "gpu_lock_unavailable")
        self.assertTrue(data["degraded"])
        self.assertEqual(data["metrics"]["traditional_status"], "ok")

    def test_lock_exception_fail_open_when_explicitly_disabled(self):
        cfg = _cfg(**{"deep.cross_process_lock": True, "deep.lock_fail_closed": False})
        data = pipeline.analyze_image(_png(), "a.png", cfg, cache=RaisingLockCache(cfg))
        self.assertEqual(data["metrics"]["deep_status"], "ok")


class TestReadyz(unittest.TestCase):
    def setUp(self):
        from inference.store.redis_store import reset_cache

        reset_cache()

    def _app(self):
        from inference.app import create_app

        app = create_app(_cfg())
        app.config["TESTING"] = True
        return app

    def test_readyz_ready_with_stub(self):
        body = self._app().test_client().get("/readyz")
        self.assertEqual(body.status_code, 200, body.data[:300])
        data = body.get_json()
        self.assertEqual(data["status"], "ready")
        self.assertEqual(data["checks"], [])

    def test_readyz_503_when_cache_down(self):
        app = self._app()

        class BadCache:
            driver = "redis"

            def health(self):
                return {"driver": "redis", "ok": False, "detail": "redis down"}

        app.config["DG_CACHE"] = BadCache()
        r = app.test_client().get("/readyz")
        self.assertEqual(r.status_code, 503)
        self.assertIn("cache", r.get_json()["checks"])


class TestBatchQueueGuard(unittest.TestCase):
    def test_batch_rejected_without_shared_queue(self):
        cfg = _cfg(**{"app.instances": 2, "app.require_shared_store": True})
        with self.assertRaises(DGError) as caught:
            pipeline.run_batch([_png()], ["a.png"], "t", None, "free", None,
                               MemoryRepo(), MemoryCache(cfg), cfg)
        self.assertEqual(caught.exception.code, "detector_unavailable")

    def test_shared_store_error_message(self):
        cfg = _cfg(**{"app.instances": 2, "app.require_shared_store": True})
        error = shared_store_error(cfg, MemoryCache(cfg), MemoryRepo())
        self.assertIn("cache.driver=memory", error)
        self.assertIn("repo.driver=memory", error)
        self.assertIsNone(shared_store_error(_cfg(), MemoryCache(_cfg()), MemoryRepo()))


if __name__ == "__main__":
    unittest.main()
