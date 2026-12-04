"""async_default flag 的端点级验收：默认同步 + 弃用头；灰度命中切 202。"""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image

from inference import flags
from inference.dgcommon.config import load_config


def _png(w=96, h=64) -> bytes:
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[:, :, 0] = 90
    rgb[20:44, 30:66] = (20, 180, 90)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _cfg():
    tmp = tempfile.mkdtemp(prefix="dg-flag-")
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
    return cfg


class AsyncFlagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app
        from inference.store.repo import get_repo

        cls.cfg = _cfg()
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        # 独立租户/key：不污染默认 key 的限流桶（test_api_compat 的 429 用例依赖它）
        repo = get_repo(cls.cfg)
        tenant = repo.create_tenant("flag-test")
        _, cls.key = repo.create_key(tenant["tenant_id"], "admin", 1000000)

    def setUp(self):
        flags.reset_cache()

    def tearDown(self):
        os.environ.pop("DG_FLAGS", None)
        flags.reset_cache()

    def _post(self):
        return self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png")},
            headers={"X-Api-Key": self.key},
            content_type="multipart/form-data",
        )

    def test_default_sync_has_deprecation_headers(self):
        r = self._post()
        self.assertEqual(200, r.status_code, r.data[:300])
        self.assertEqual("true", r.headers.get("Deprecation"))
        self.assertIn("successor-version", r.headers.get("Link", ""))
        self.assertTrue(r.headers.get("Sunset"))

    def test_flag_on_returns_202_with_location(self):
        with mock.patch.dict(os.environ, {"DG_FLAGS": '{"async_default": {"on": true}}'}):
            r = self._post()
        self.assertEqual(202, r.status_code, r.data[:300])
        body = json.loads(r.data)
        task_id = body["data"]["task_id"]
        self.assertEqual("/v1/task/%s" % task_id, r.headers.get("Location"))
        self.assertEqual("1", r.headers.get("Retry-After"))

    def test_percent_zero_stays_sync(self):
        with mock.patch.dict(os.environ, {"DG_FLAGS": '{"async_default": {"on": true, "percent": 0}}'}):
            r = self._post()
        self.assertEqual(200, r.status_code, r.data[:300])


if __name__ == "__main__":
    unittest.main()