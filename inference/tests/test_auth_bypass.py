"""P0-0 鉴权旁路回归：客户端身份头不得被信任（网关剥离 + Flask 就地认证）。"""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

from inference.dgcommon.config import load_config


def _png(w=96, h=64) -> bytes:
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[:, :, 0] = 90
    rgb[20:44, 30:66] = (20, 180, 90)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-test-")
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


class AuthBypassTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg()
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.key = str(cls.cfg.get("api.default_key"))
        cls.internal = str(cls.cfg.get("app.internal_token"))
        cls.tenant = str(cls.cfg.get("api.default_tenant"))
        cls.other_tenant = "00000000-0000-0000-0000-0000000000ff"

    def _post(self, path, headers, extra=None):
        data = {"file": (io.BytesIO(_png()), "a.png")}
        if extra:
            data.update(extra)
        return self.client.post(path, data=data, headers=headers, content_type="multipart/form-data")

    def test_internal_tenant_header_without_key_401(self):
        """P0-0 原始复现：合法内部令牌 + 伪造 X-Tenant-Id、无 key -> 401，不得 200。"""
        r = self._post(
            "/internal/detect/image",
            {"X-Internal-Token": self.internal, "X-Tenant-Id": self.other_tenant},
        )
        self.assertEqual(r.status_code, 401, r.data[:300])
        self.assertEqual(json.loads(r.data)["message"], "unauthorized")

    def test_internal_fake_tenant_with_valid_key_403(self):
        """纵深防御：认证通过但 X-Tenant-Id 与认证租户不一致 -> 403。"""
        r = self._post(
            "/internal/detect/image",
            {
                "X-Internal-Token": self.internal,
                "X-Api-Key": self.key,
                "X-Tenant-Id": self.other_tenant,
            },
        )
        self.assertEqual(r.status_code, 403, r.data[:300])
        self.assertEqual(json.loads(r.data)["message"], "forbidden")

    def test_internal_valid_key_without_identity_header_200(self):
        r = self._post(
            "/internal/detect/image",
            {"X-Internal-Token": self.internal, "X-Api-Key": self.key},
        )
        self.assertEqual(r.status_code, 200, r.data[:400])
        data = json.loads(r.data)["data"]
        self.assertEqual(data["task_id"], data["task_id"])
        task = self.app.config["DG_REPO"].get_task(data["task_id"])
        self.assertEqual(str(task["tenant_id"]), self.tenant)

    def test_internal_matching_tenant_header_200(self):
        r = self._post(
            "/internal/detect/image",
            {
                "X-Internal-Token": self.internal,
                "X-Api-Key": self.key,
                "X-Tenant-Id": self.tenant,
            },
        )
        self.assertEqual(r.status_code, 200, r.data[:300])

    def test_public_route_tenant_header_without_key_401(self):
        r = self._post("/v1/detect/image", {"X-Tenant-Id": self.other_tenant})
        self.assertEqual(r.status_code, 401, r.data[:300])

    def test_quota_skip_header_requires_internal_token(self):
        """X-DG-Quota-Consumed 只在带合法内部令牌时被承认，公开直连伪造不能跳过配额。"""
        repo = self.app.config["DG_REPO"]
        cache = self.app.config["DG_CACHE"]
        key_row = repo.find_key(self.key[:8])
        tenant = str(key_row["tenant_id"])
        before = int(cache.quota_get(tenant) or 0)
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "spoof.png")},
            headers={"X-Api-Key": self.key, "X-DG-Quota-Consumed": "1"},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:300])
        after = int(cache.quota_get(tenant) or 0)
        self.assertEqual(after - before, 1, "伪造配额捷径头不应跳过计数")


if __name__ == "__main__":
    unittest.main()
