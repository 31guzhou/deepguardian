"""租户隔离（Phase C / 43 §6.5）：404 存在性优先、403 归属、admin 跨租户、孤儿报告不放行。"""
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


class TenantIsolationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg(**{"app.public_evidence": 0})
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.repo = cls.app.config["DG_REPO"]
        cls.admin_key = str(cls.cfg.get("api.default_key"))
        cls.internal = str(cls.cfg.get("app.internal_token"))

        cls.tenant_a = str(cls.repo.create_tenant("租户A")["tenant_id"])
        cls.tenant_b = str(cls.repo.create_tenant("租户B")["tenant_id"])
        cls.key_a = cls.repo.create_key(cls.tenant_a, "editor", 10000)[1]
        cls.key_b = cls.repo.create_key(cls.tenant_b, "editor", 10000)[1]

        r = cls.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png"), "scene": "free"},
            headers={"X-Api-Key": cls.key_a},
            content_type="multipart/form-data",
        )
        assert r.status_code == 200, r.data[:300]
        cls.data_a = json.loads(r.data)["data"]
        cls.task_a = cls.data_a["task_id"]
        cls.report_a = cls.data_a["report_id"]

    def _get(self, path, key):
        return self.client.get(path, headers={"X-Api-Key": key})

    def test_cross_tenant_task_403(self):
        r = self._get("/v1/task/%s" % self.task_a, self.key_b)
        self.assertEqual(r.status_code, 403, r.data[:300])

    def test_cross_tenant_report_403(self):
        r = self._get("/v1/report/%s" % self.report_a, self.key_b)
        self.assertEqual(r.status_code, 403, r.data[:300])

    def test_cross_tenant_objection_403(self):
        r = self.client.post(
            "/v1/objection",
            json={"report_id": self.report_a, "contact_method": "email",
                  "contact_info": "b@example.com", "reason": "跨租户异议测试"},
            headers={"X-Api-Key": self.key_b},
        )
        self.assertEqual(r.status_code, 403, r.data[:300])

    def test_orphan_report_404(self):
        self.repo._insert(
            "report",
            {
                "report_id": "orphan-report-1",
                "task_id": "00000000-0000-0000-0000-0000000000ee",
                "verdict": "real",
                "confidence": 0.9,
                "is_tampered": 0,
                "tampered_ratio": 0.0,
                "report_json": {},
                "report_sha256": "0" * 64,
                "chain_json": [],
                "created_at": "2026-11-29T00:00:00.000+08:00",
            },
        )
        r = self._get("/v1/report/orphan-report-1", self.admin_key)
        self.assertEqual(r.status_code, 404, r.data[:300])

    def test_missing_task_and_report_404(self):
        self.assertEqual(self._get("/v1/task/no-such-task", self.key_a).status_code, 404)
        self.assertEqual(self._get("/v1/report/no-such-report", self.key_a).status_code, 404)

    def test_admin_sees_other_tenant(self):
        self.assertEqual(self._get("/v1/task/%s" % self.task_a, self.admin_key).status_code, 200)
        self.assertEqual(self._get("/v1/report/%s" % self.report_a, self.admin_key).status_code, 200)

    def test_list_tasks_scoped_to_tenant(self):
        mine = json.loads(self._get("/v1/tasks", self.key_a).data)["data"]
        other = json.loads(self._get("/v1/tasks", self.key_b).data)["data"]
        self.assertGreaterEqual(mine["total"], 1)
        self.assertEqual(other["total"], 0)

    def test_internal_report_checks_tenant(self):
        hdr_b = {"X-Internal-Token": self.internal, "X-Api-Key": self.key_b}
        r = self.client.get("/internal/report/%s" % self.report_a, headers=hdr_b)
        self.assertEqual(r.status_code, 403, r.data[:300])
        hdr_admin = {"X-Internal-Token": self.internal, "X-Api-Key": self.admin_key}
        r = self.client.get("/internal/report/%s" % self.report_a, headers=hdr_admin)
        self.assertEqual(r.status_code, 200, r.data[:300])

    def test_internal_task_checks_tenant(self):
        hdr_b = {"X-Internal-Token": self.internal, "X-Api-Key": self.key_b}
        r = self.client.get("/internal/task/%s" % self.task_a, headers=hdr_b)
        self.assertEqual(r.status_code, 403, r.data[:300])

    def test_evidence_key_tenant_checked(self):
        url = self.data_a["evidence"]["images"]["deep_mask"]["url"]
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(url, headers={"X-Api-Key": self.key_b}).status_code, 403)
        self.assertEqual(self.client.get(url, headers={"X-Api-Key": self.key_a}).status_code, 200)

    def test_forged_tenant_header_401(self):
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "spoof.png")},
            headers={"X-Tenant-Id": self.tenant_b},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 401, r.data[:300])


if __name__ == "__main__":
    unittest.main()
