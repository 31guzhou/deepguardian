"""五模态能力守卫（E1 更新版）：能力三态必须如实，四模态返回真实 data，不伪造 501/结果。

2026-11-29 起 video/audio/text/deepfake 均为基线实现（maturity=baseline_uncalibrated）；
本测试锁定：能力表状态、四路由 200 + 统一 data 段、calibrated=false、无伪造字段。
"""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import wave

import numpy as np
from PIL import Image

from inference.dgcommon.config import load_config


def _png() -> bytes:
    rgb = np.zeros((32, 48, 3), np.uint8)
    rgb[6:16, 8:20] = (10, 200, 10)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _wav(seconds: float = 2.0) -> bytes:
    rng = np.random.default_rng(31)
    x = rng.normal(0, 0.2, size=int(16000 * seconds))
    x = x / max(1e-9, float(np.max(np.abs(x)))) * 0.9
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes((x * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def _cfg():
    tmp = tempfile.mkdtemp(prefix="dg-cap-")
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
    return cfg


class TestCapabilitiesGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg()
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.hdr = {"X-Api-Key": str(cls.cfg.get("api.default_key"))}

    def test_capability_states_are_truthful(self):
        r = self.client.get("/v1/agent/capabilities", headers=self.hdr)
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.data)["data"]
        caps = data["content_types"]
        for name in ("image", "video", "audio", "text", "deepfake"):
            self.assertEqual(caps[name]["status"], "implemented", name)
            self.assertEqual(caps[name].get("maturity"), "baseline_uncalibrated", name)
        self.assertIn("未给定", data["orchestrator"]["fusion_weights"], "跨模态融合权重未给定，不得编造")

    def test_modality_routes_return_data_not_501(self):
        cases = [
            ("/v1/detect/text", {"json": {"text": "这是一段用于检测的普通文本，不包含重复内容。" * 2}}),
            ("/v1/detect/audio", {"data": {"file": (io.BytesIO(_wav()), "a.wav")}, "ctype": "multipart/form-data"}),
            ("/v1/detect/video", {"data": {"file": (io.BytesIO(b"not-a-video"), "a.avi")}, "ctype": "multipart/form-data"}),
            ("/v1/detect/deepfake", {"data": {"file": (io.BytesIO(_png()), "a.png")}, "ctype": "multipart/form-data"}),
        ]
        for path, kwargs in cases:
            payload = dict(kwargs)
            ctype = payload.pop("ctype", None)
            if ctype:
                payload["content_type"] = ctype
            r = self.client.post(path, headers=self.hdr, **payload)
            self.assertNotEqual(r.status_code, 501, "%s 不得再返回 501" % path)
            if path.endswith("/video"):
                # 假 AVI 解码失败应为 415/422，而不是伪造结果
                self.assertIn(r.status_code, (415, 422), r.data[:200])
                continue
            self.assertEqual(r.status_code, 200, "%s: %s" % (path, r.data[:300]))
            data = json.loads(r.data)["data"]
            self.assertIn(data["verdict"], ("real", "fake", "suspicious", "undetermined"))
            self.assertFalse(data["metrics"]["calibrated"], "%s 必须标 calibrated=false" % path)
            self.assertTrue(data["metrics"].get("method"), "%s 必须带方法名" % path)

    def test_image_route_still_real(self):
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png")},
            headers=self.hdr,
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:300])
        data = json.loads(r.data)["data"]
        self.assertIn("verdict", data)
        self.assertIn("evidence", data)


if __name__ == "__main__":
    unittest.main()
