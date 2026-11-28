"""兼容层与对外 API 的契约测试（7.4 节 api/compat 用例）。

只依赖 flask + numpy + Pillow；无 torch/cv2 时用 stub 后端。
"""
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


class ApiTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg()
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.key = str(cls.cfg.get("api.default_key"))

    def _hdr(self):
        return {"X-Api-Key": self.key}


class TestLegacyRoutes(ApiTestBase):
    def test_test_route(self):
        r = self.client.get("/test")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(json.loads(r.data), {"message": "后端运行正常"})

    def test_detect_page(self):
        r = self.client.get("/detect")
        self.assertIn(r.status_code, (200, 404))

    def test_upload_contract(self):
        r = self.client.post(
            "/upload",
            data={"file": (io.BytesIO(_png()), "a.png"), "type": "image"},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:300])
        body = json.loads(r.data)
        self.assertEqual(list(body.keys()), ["url"])
        self.assertTrue(body["url"].startswith("/uploads/seg_"))
        self.assertIn("X-DG-Backend", r.headers)
        seg = self.client.get(body["url"])
        self.assertEqual(seg.status_code, 200)
        self.assertEqual(seg.data[:4], b"\x89PNG")

    def test_upload_rejects_bad_type(self):
        r = self.client.post(
            "/upload",
            data={"file": (io.BytesIO(b"x"), "a.mp4"), "type": "video"},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 400)

    def test_upload_traversal(self):
        r = self.client.post(
            "/upload",
            data={"file": (io.BytesIO(_png()), "../../evil.png"), "type": "image"},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 400)

    def test_upload_pro_full_fields(self):
        r = self.client.post(
            "/upload_pro",
            data={"file": (io.BytesIO(_png()), "a.png"), "scene": "free"},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:400])
        body = json.loads(r.data)
        self.assertEqual(body["code"], 0)
        data = body["data"]
        for key in ("task_id", "result", "verdict", "is_tampered", "confidence",
                    "tampered_ratio", "max_score", "metrics", "evidence", "rationale", "agents"):
            self.assertIn(key, data)
        for name in ("original", "deep_mask", "deep_heatmap", "deep_overlay", "trad_mask", "trad_lines"):
            self.assertIn(name, data["evidence"]["images"])
        for key in ("pre_ms", "deep_ms", "trad_ms", "arb_ms", "evi_ms", "total_ms"):
            self.assertIn(key, data["evidence"]["timings"])
        self.assertGreaterEqual(len(data["rationale"]), 3)


class TestV1Routes(ApiTestBase):
    def test_no_key_401(self):
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 401)

    def test_wrong_key_401(self):
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png")},
            headers={"X-Api-Key": "dgk_doesnotexist"},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 401)

    def test_bad_ext_415(self):
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(b"x"), "a.mp4")},
            headers=self._hdr(),
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 415)

    def test_corrupt_image_422(self):
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(b"not-image"), "a.jpg")},
            headers=self._hdr(),
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 422)

    def test_audio_requires_file(self):
        # 2026-11-29 起 audio 已实现；缺文件是 400，不再是 501
        r = self.client.post("/v1/detect/audio", headers=self._hdr(), data={})
        self.assertEqual(r.status_code, 400)

    def test_batch_51_rejected(self):
        files = [(io.BytesIO(_png()), "f%d.png" % i) for i in range(51)]
        r = self.client.post(
            "/v1/detect/batch",
            data={"files": files},
            headers=self._hdr(),
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 422)

    def test_full_chain_report(self):
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png"), "scene": "judicial"},
            headers=self._hdr(),
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:400])
        data = json.loads(r.data)["data"]
        report_id = data["report_id"]
        self.assertTrue(report_id)

        r = self.client.get("/v1/report/%s" % report_id, headers=self._hdr())
        self.assertEqual(r.status_code, 200)
        rep = json.loads(r.data)["data"]
        steps = [c["step"] for c in rep["chain_json"]]
        self.assertEqual(steps, ["ingest", "detect", "arbiter", "report"])
        self.assertEqual(len(rep["report_sha256"]), 64)

        r = self.client.get("/v1/report/%s?format=html" % report_id, headers=self._hdr())
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/v1/report/%s?format=pdf" % report_id, headers=self._hdr())
        self.assertEqual(r.status_code, 501)

        r = self.client.get("/v1/report/nope", headers=self._hdr())
        self.assertEqual(r.status_code, 404)

    def test_task_and_list(self):
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png")},
            headers=self._hdr(),
            content_type="multipart/form-data",
        )
        task_id = json.loads(r.data)["data"]["task_id"]
        r = self.client.get("/v1/task/%s" % task_id, headers=self._hdr())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(json.loads(r.data)["data"]["status"], "done")
        r = self.client.get("/v1/tasks", headers=self._hdr())
        self.assertEqual(r.status_code, 200)
        self.assertGreaterEqual(json.loads(r.data)["data"]["total"], 1)

    def test_capabilities(self):
        r = self.client.get("/v1/agent/capabilities", headers=self._hdr())
        self.assertEqual(r.status_code, 200)
        caps = json.loads(r.data)["data"]
        self.assertEqual(caps["content_types"]["image"]["status"], "implemented")
        self.assertEqual(caps["content_types"]["audio"]["status"], "implemented")
        self.assertEqual(caps["content_types"]["audio"].get("maturity"), "baseline_uncalibrated")
        self.assertEqual(caps["orchestrator"]["fusion_weights"], "未给定（不编造数值）")

    def test_healthz(self):
        r = self.client.get("/healthz")
        self.assertEqual(r.status_code, 200)
        body = json.loads(r.data)
        self.assertIn("checks", body)
        self.assertIn("legacy_assets", body["checks"])



class TestKeysRoutes(ApiTestBase):
    def _create_key(self, role="viewer"):
        r = self.client.post("/v1/keys", json={"role": role}, headers=self._hdr())
        self.assertEqual(r.status_code, 201, r.data[:300])
        data = json.loads(r.data)["data"]
        return data["api_key_id"], data["api_key"]

    def test_keys_get_update_delete(self):
        kid, plain = self._create_key()
        r = self.client.get("/v1/keys/%s" % kid, headers=self._hdr())
        self.assertEqual(r.status_code, 200, r.data[:300])
        row = json.loads(r.data)["data"]
        self.assertEqual(row["api_key_id"], kid)
        self.assertEqual(row["role"], "viewer")
        self.assertNotIn("key_hash", row, "密钥接口不得返回 key_hash")

        r = self.client.post("/v1/keys/%s" % kid, json={"status": "disabled"}, headers=self._hdr())
        self.assertEqual(r.status_code, 200, r.data[:300])
        self.assertEqual(json.loads(r.data)["data"]["status"], "disabled")
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png")},
            headers={"X-Api-Key": plain},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 401, "禁用后的密钥必须 401")

        r = self.client.post("/v1/keys/%s" % kid, json={"status": "active", "quota_month": 7}, headers=self._hdr())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(json.loads(r.data)["data"]["quota_month"], 7)
        r = self.client.get("/v1/keys/%s" % kid, headers={"X-Api-Key": plain})
        self.assertEqual(r.status_code, 403, "viewer 不得读密钥详情")

    def test_keys_update_validation_and_404(self):
        kid, _ = self._create_key("editor")
        r = self.client.post("/v1/keys/%s" % kid, json={"role": "root"}, headers=self._hdr())
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/v1/keys/%s" % kid, json={"quota_month": 0}, headers=self._hdr())
        self.assertEqual(r.status_code, 400)
        r = self.client.get("/v1/keys/%s" % "00000000-0000-0000-0000-000000000000", headers=self._hdr())
        self.assertEqual(r.status_code, 404)

    def test_stats_requires_admin(self):
        _, plain = self._create_key("editor")
        r = self.client.get("/v1/stats", headers={"X-Api-Key": plain})
        self.assertEqual(r.status_code, 403, "editor 不得读 /v1/stats")
        r = self.client.get("/v1/stats", headers=self._hdr())
        self.assertEqual(r.status_code, 200)


class TestHealthStrict(unittest.TestCase):
    def _broken_assets_cfg(self, **overrides):
        # legacy_root 指向不存在目录 -> legacy_assets 检查失败 -> degraded=true
        return _cfg(**dict({"app.legacy_root": os.path.join(tempfile.mkdtemp(prefix="dg-h-"), "missing")},
                           **overrides))

    def test_healthz_always_200_even_when_degraded(self):
        from inference.app import create_app

        app = create_app(self._broken_assets_cfg(**{"app.health_strict": True}))
        app.config["TESTING"] = True
        r = app.test_client().get("/healthz")
        # Phase B：health_strict 不再改 HTTP 码（存活探针恒 200），严格判定交给 /readyz
        self.assertEqual(r.status_code, 200)
        body = json.loads(r.data)
        self.assertTrue(body["degraded"])
        self.assertTrue(body["strict"])

    def test_readyz_503_when_deep_assets_missing(self):
        from inference.app import create_app

        cfg = self._broken_assets_cfg(**{"deep.backend": "auto", "deep.allow_stub": False})
        app = create_app(cfg)
        app.config["TESTING"] = True
        client = app.test_client()
        r = client.get("/readyz")
        self.assertEqual(r.status_code, 503, r.data[:300])
        self.assertIn("legacy_assets", json.loads(r.data)["checks"])
        self.assertEqual(client.get("/healthz").status_code, 200)

    def test_readyz_200_with_stub_backend(self):
        from inference.app import create_app

        app = create_app(self._broken_assets_cfg())
        app.config["TESTING"] = True
        r = app.test_client().get("/readyz")
        self.assertEqual(r.status_code, 200, r.data[:300])


class TestErrorCodes(ApiTestBase):
    def test_503_both_channels_unavailable(self):
        cfg = _cfg(**{"deep.enabled": False, "traditional.enabled": False})
        from inference.app import create_app

        app = create_app(cfg)
        app.config["TESTING"] = True
        client = app.test_client()
        r = client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png")},
            headers={"X-Api-Key": str(cfg.get("api.default_key"))},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 503)

    def test_429_rate_limited(self):
        cfg = _cfg(**{"api.rate_per_min": 1})
        from inference.app import create_app

        app = create_app(cfg)
        app.config["TESTING"] = True
        client = app.test_client()
        key = str(cfg.get("api.default_key"))
        hdr = {"X-Api-Key": key}
        first = client.post("/v1/detect/image", data={"file": (io.BytesIO(_png()), "a.png")}, headers=hdr, content_type="multipart/form-data")
        second = client.post("/v1/detect/image", data={"file": (io.BytesIO(_png()), "b.png")}, headers=hdr, content_type="multipart/form-data")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_429_quota_exceeded(self):
        cfg = _cfg()
        from inference.app import create_app

        app = create_app(cfg)
        app.config["TESTING"] = True
        client = app.test_client()
        admin = {"X-Api-Key": str(cfg.get("api.default_key"))}
        r = client.post("/v1/keys", json={"role": "editor", "quota_month": 1}, headers=admin)
        key = (json.loads(r.data)["data"] or {}).get("api_key")
        self.assertTrue(key)
        hdr = {"X-Api-Key": key}
        first = client.post("/v1/detect/image", data={"file": (io.BytesIO(_png()), "a.png")}, headers=hdr, content_type="multipart/form-data")
        second = client.post("/v1/detect/image", data={"file": (io.BytesIO(_png()), "b.png")}, headers=hdr, content_type="multipart/form-data")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

class TestPayloadLimit(unittest.TestCase):
    def test_413_when_over_limit(self):
        cfg = _cfg(**{"server.max_content_length": 1024})
        from inference.app import create_app

        app = create_app(cfg)
        app.config["TESTING"] = True
        client = app.test_client()
        r = client.post(
            "/upload",
            data={"file": (io.BytesIO(b"x" * 4096), "a.png"), "type": "image"},
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 413)


if __name__ == "__main__":
    unittest.main()