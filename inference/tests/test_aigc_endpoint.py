"""M3 `/v1/detect/aigc` 端点契约：只回证据、不给结论；关闭时返回空证据不报错。"""
from __future__ import annotations

import unittest

from inference.tests.test_api_compat import ApiTestBase, _cfg, _png


class AigcDisabledTest(ApiTestBase):
    """默认配置（generated.enabled=false）：端点可用，但证据为空。"""

    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg(**{"api.default_key": "aigc-dis-1", "api.default_tenant": "t-aigc-test"})
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.key = str(cls.cfg.get("api.default_key"))

    def test_disabled_returns_empty_evidence(self):
        r = self.client.post("/v1/detect/aigc", headers=self._hdr(),
                             data={"file": (_io(), "a.png")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200, r.data[:300])
        body = r.get_json()["data"]
        self.assertFalse(body["enabled"])
        self.assertTrue(body["report_only"])
        self.assertEqual(body["images"][0]["evidence"], [])


class AigcEnabledTest(ApiTestBase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg(**{"generated.enabled": True, "api.default_key": "aigc-ena-1", "api.default_tenant": "t-aigc-test"})
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.key = str(cls.cfg.get("api.default_key"))

    def _post(self, **form):
        return self.client.post("/v1/detect/aigc", headers=self._hdr(),
                                data={"file": (_io(), "a.png"), **form},
                                content_type="multipart/form-data")

    def test_requires_key(self):
        r = self.client.post("/v1/detect/aigc", data={"file": (_io(), "a.png")},
                             content_type="multipart/form-data")
        self.assertEqual(r.status_code, 401)

    def test_returns_evidence_without_verdict(self):
        r = self._post()
        self.assertEqual(r.status_code, 200, r.data[:300])
        body = r.get_json()["data"]
        self.assertTrue(body["enabled"])
        self.assertTrue(body["report_only"])
        self.assertEqual(body["material"], "natural")
        # 不给结论：不得出现 verdict / is_generated 之类字段
        self.assertNotIn("verdict", body)
        self.assertNotIn("is_generated", body)
        ev = {e["name"]: e for e in body["images"][0]["evidence"]}
        self.assertIn("compress_history", ev)
        self.assertIn("noise", ev)
        self.assertTrue(all(e["status"] in ("ok", "skipped", "failed") for e in ev.values()))
        self.assertTrue(all(p["report_only"] for p in body["capabilities"]["predicates"].values()))

    def test_spectral_is_one_sided(self):
        r = self._post()
        ev = {e["name"]: e for e in r.get_json()["data"]["images"][0]["evidence"]}
        if ev.get("spectral", {}).get("status") == "ok":
            self.assertTrue(ev["spectral"]["meta"]["one_sided"])
            self.assertEqual(ev["spectral"]["meta"]["family"], "gan_upsampling")

    def test_material_gating(self):
        doc = {e["name"]: e for e in self._post(file=(_io_big(), "doc.png"), material="document")
               .get_json()["data"]["images"][0]["evidence"]}
        nat = {e["name"]: e for e in self._post(file=(_io_big(), "doc.png"), material="natural")
               .get_json()["data"]["images"][0]["evidence"]}
        self.assertNotEqual(doc["layout"]["status"], "skipped", "文档材料应跑版式判据")
        self.assertEqual(nat["layout"]["status"], "skipped", "自然图像不得跑版式判据")
        self.assertEqual(doc["spectral"]["status"], "skipped", "文档材料不跑频谱判据")

    def test_scene_maps_to_material(self):
        body = self._post(scene="financial").get_json()["data"]
        self.assertEqual(body["material"], "document")

    def test_bad_material_rejected(self):
        self.assertEqual(self._post(material="video").status_code, 400)


def _io():
    import io

    return io.BytesIO(_png())


def _io_big(w: int = 384, h: int = 256) -> object:
    """带横向墨迹线的较大图：layout 判据需要 ≥3×3 有效瓦片，96×64 会按"太小"跳过。"""
    import io

    import numpy as np
    from PIL import Image

    rgb = np.full((h, w, 3), 250, np.uint8)
    for y in range(16, h - 16, 12):
        rgb[y:y + 3, 16:w - 16] = 25
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    buf.seek(0)
    return buf


if __name__ == "__main__":
    unittest.main()