"""异议处理闭环 + 内容溯源接口测试（列表/详情/处理/回复/租户隔离/跨提交比对）。"""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

from inference.dgcommon.config import load_config
from inference.evidence import provenance


def _png(seed: int = 0) -> bytes:
    rng = np.random.default_rng(seed)
    rgb = rng.integers(0, 255, (48, 64, 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-obj-test-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("app.upload_dir", os.path.join(tmp, "uploads"))
    cfg.with_override("app.evidence_dir", os.path.join(tmp, "evidence"))
    cfg.with_override("store.driver", "memory")
    cfg.with_override("store.redis.enabled", False)
    cfg.with_override("store.minio.enabled", False)
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


class ObjectionFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg()
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.key = str(cls.cfg.get("api.default_key"))
        cls.tenant = str(cls.cfg.get("api.default_tenant"))
        cls.repo = cls.app.config["DG_REPO"]
        cls.repo.create_task({"task_id": "t-1", "tenant_id": cls.tenant, "created_at": _iso(),
                              "status": "done"})
        cls.repo.create_report({"report_id": "r-1", "task_id": "t-1", "verdict": "fake",
                                "confidence": 87.4, "is_tampered": 1, "tampered_ratio": 0.03,
                                "report_json": {"verdict": "fake"}, "report_sha256": "abc",
                                "chain_json": [{"step": "ingest", "sha256": "s"}], "created_at": _iso()})

    def _hdr(self, key=None):
        return {"X-Api-Key": key or self.key}

    def _create(self):
        r = self.client.post("/v1/objection", headers=self._hdr(), json={
            "report_id": "r-1", "contact_method": "email",
            "contact_info": "a@b.c", "reason": "样本疑似误判"})
        self.assertEqual(r.status_code, 201)
        return json.loads(r.data)["data"]

    def test_create_list_detail(self):
        row = self._create()
        self.assertEqual(row["status"], "pending")
        r = self.client.get("/v1/objections?report_id=r-1", headers=self._hdr())
        self.assertEqual(r.status_code, 200)
        items = json.loads(r.data)["data"]["items"]
        self.assertEqual(len(items), 1)
        r = self.client.get("/v1/objection/" + row["objection_id"], headers=self._hdr())
        self.assertEqual(json.loads(r.data)["data"]["status"], "pending")

    def test_handle_requires_admin_and_reply(self):
        row = self._create()
        viewer = self.repo.create_key(self.tenant, role="viewer")[1]
        r = self.client.post("/v1/objection/" + row["objection_id"], headers=self._hdr(viewer),
                             json={"status": "completed", "reply": "维持"})
        self.assertEqual(r.status_code, 403)
        r = self.client.post("/v1/objection/" + row["objection_id"], headers=self._hdr(),
                             json={"status": "completed"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/v1/objection/" + row["objection_id"], headers=self._hdr(),
                             json={"status": "completed", "reply": "维持原判"})
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.data)["data"]
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["reply"], "维持原判")
        self.assertIsNotNone(data["handled_at"])
        r = self.client.post("/v1/objection/" + row["objection_id"], headers=self._hdr(),
                             json={"status": "processing"})
        self.assertEqual(r.status_code, 409)

    def test_tenant_isolation(self):
        row = self._create()
        other = self.repo.create_key("other-tenant", role="editor")[1]
        r = self.client.get("/v1/objections", headers=self._hdr(other))
        self.assertEqual(json.loads(r.data)["data"]["items"], [])
        r = self.client.get("/v1/objection/" + row["objection_id"], headers=self._hdr(other))
        self.assertEqual(r.status_code, 403)

    def test_trace_same_and_near(self):
        blob = _png(7)
        prov = provenance.extract(blob, "a.png")
        self.repo.create_task({"task_id": "t-2", "tenant_id": self.tenant, "created_at": _iso(),
                               "status": "done", "sha256": prov["file"]["sha256"],
                               "metrics_json": {"provenance": {"sha256": prov["file"]["sha256"],
                                                               "phash64": prov["fingerprint"]["phash64"]}}})
        r = self.client.post("/v1/trace", headers=self._hdr(),
                             data={"file": (io.BytesIO(blob), "a.png")},
                             content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.data)["data"]
        self.assertEqual(data["provenance"]["file"]["sha256"], prov["file"]["sha256"])
        self.assertTrue(data["same_sha256"])
        self.assertTrue(data["near_duplicate"])
        self.assertIn("不等于传播链", data["note"])


def _iso():
    from inference.store.repo import now_iso

    return now_iso()


if __name__ == "__main__":
    unittest.main()