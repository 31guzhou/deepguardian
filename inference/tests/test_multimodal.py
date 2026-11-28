"""A 线多模态基线智能体测试（video/audio/text/deepfake）。

全部用合成数据：不依赖外部数据集、不跑真实模型；阈值未标定，测试只锁定
“能跑通 + 判定规则 + 契约字段 + 错误码”，不断言准确率。
"""
from __future__ import annotations

import io
import json
import os
import struct
import tempfile
import unittest
import wave

import numpy as np
from PIL import Image

from inference.agents import analyze
from inference.agents.audio import detect as audio_detect
from inference.agents.deepfake import detect as deepfake_detect
from inference.agents.text import detect as text_detect
from inference.dgcommon.config import load_config
from inference.dgcommon.errors import DGError


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-mm-")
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


def _wav(samples: np.ndarray, rate: int = 16000) -> bytes:
    pcm = np.clip(samples, -1.0, 1.0)
    ints = (pcm * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(ints.tobytes())
    return buf.getvalue()


def _noise_wav(seconds: float = 4.0, seed: int = 7) -> bytes:
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 0.2, size=int(16000 * seconds))
    x = x / max(1e-9, float(np.max(np.abs(x)))) * 0.9
    return _wav(x)


def _copied_wav(seconds: float = 4.0, seed: int = 8) -> bytes:
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 0.2, size=int(16000 * seconds))
    x = x / max(1e-9, float(np.max(np.abs(x)))) * 0.9
    a = int(0.5 * 16000)
    b = int(2.0 * 16000)
    span = int(0.5 * 16000)
    x[b:b + span] = x[a:a + span]
    return _wav(x)


def _text_dup() -> str:
    base = "明鉴秋毫系统对图像篡改区域进行像素级定位并输出可复核的证据链。"
    noise = "本段用于填充上下文的普通说明文字，不包含重复内容。"
    return base + noise + "这段是独立内容。" + base + noise


def _text_real() -> str:
    parts = [
        "第一部分介绍图像取证的基本流程与术语。",
        "第二部分说明证据链的哈希存证方式。",
        "第三部分讨论误报与人工复核的关系。",
        "第四部分列出部署环境与资源要求。",
    ]
    return "".join(parts)


def _video_bytes(frames: int = 8, size=(64, 48), fps=10.0) -> bytes:
    import cv2

    path = os.path.join(tempfile.mkdtemp(prefix="dg-vid-"), "synthetic.avi")
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    try:
        rng = np.random.default_rng(11)
        for i in range(frames):
            frame = rng.integers(0, 255, size=(size[1], size[0], 3), dtype=np.uint8)
            writer.write(frame)
    finally:
        writer.release()
    with open(path, "rb") as fh:
        blob = fh.read()
    os.remove(path)
    return blob


def _skin_image(with_face: bool = True, size=(200, 200)) -> bytes:
    h, w = size
    rgb = np.full((h, w, 3), 40, np.uint8)
    if with_face:
        yy, xx = np.mgrid[0:h, 0:w]
        cy, cx = h // 2, w // 2
        face = ((yy - cy) / 55.0) ** 2 + ((xx - cx) / 45.0) ** 2 <= 1.0
        rgb[face] = (205, 160, 130)
        rng = np.random.default_rng(12)
        rgb = np.clip(rgb.astype(np.int16) + rng.integers(-8, 8, size=rgb.shape), 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


class TestTextAgent(unittest.TestCase):
    def test_duplicate_passage_detected(self):
        data = text_detect(_text_dup(), _cfg())
        self.assertEqual(data["content_type"], "text")
        self.assertIn(data["verdict"], ("fake", "suspicious"))
        self.assertGreater(data["metrics"]["longest_span"], 0)
        self.assertFalse(data["metrics"]["calibrated"])
        self.assertTrue(data["metrics"]["notes"])
        self.assertIsNone(data["report_id"])
        self.assertFalse(data["persisted"])

    def test_unrelated_text_is_real(self):
        data = text_detect(_text_real(), _cfg())
        self.assertEqual(data["verdict"], "real")
        self.assertFalse(data["is_tampered"])
        self.assertLessEqual(data["metrics"]["dup_ratio"], 0.3)

    def test_too_short_rejected(self):
        with self.assertRaises(DGError):
            text_detect("短文本", _cfg())


class TestAudioAgent(unittest.TestCase):
    def test_copied_segment_detected(self):
        data = audio_detect({"bytes": _copied_wav()}, _cfg())
        self.assertEqual(data["content_type"], "audio")
        self.assertEqual(data["verdict"], "fake", data["metrics"])
        self.assertTrue(data["is_tampered"])
        self.assertGreaterEqual(data["metrics"]["dup_similarity"], 0.9)
        self.assertGreater(data["metrics"]["dup_lag_s"], 0.0)

    def test_independent_noise_is_real(self):
        data = audio_detect({"bytes": _noise_wav(seed=21)}, _cfg())
        self.assertEqual(data["verdict"], "real", data["metrics"])

    def test_non_wav_rejected(self):
        with self.assertRaises(DGError) as ctx:
            audio_detect({"bytes": b"not-a-wav"}, _cfg())
        self.assertEqual(ctx.exception.code, "unsupported_media")


class TestDeepfakeAgent(unittest.TestCase):
    def test_no_face_is_undetermined(self):
        data = deepfake_detect({"bytes": _skin_image(with_face=False)}, _cfg())
        self.assertEqual(data["verdict"], "undetermined")
        self.assertFalse(data["is_tampered"])
        self.assertEqual(data["metrics"]["faces"], 0)

    def test_face_candidate_returns_schema(self):
        data = deepfake_detect({"bytes": _skin_image(with_face=True)}, _cfg())
        self.assertGreaterEqual(data["metrics"]["faces"], 1)
        self.assertIn(data["verdict"], ("real", "suspicious", "fake", "undetermined"))
        self.assertIn("hf_ratio", data["metrics"])
        self.assertFalse(data["metrics"]["calibrated"])
        for box in data["evidence"]["boxes"]:
            self.assertTrue(0.0 <= box["x"] <= 1.0 and 0.0 <= box["y"] <= 1.0)


class TestVideoAgent(unittest.TestCase):
    def test_frame_sampling_returns_schema(self):
        cfg = _cfg()
        data = analyze("video", {"bytes": _video_bytes(), "filename": "synthetic.avi"}, cfg)
        self.assertEqual(data["content_type"], "video")
        self.assertIn(data["verdict"], ("real", "fake", "suspicious"))
        self.assertGreaterEqual(data["metrics"]["sampled_frames"], 1)
        self.assertEqual(data["metrics"]["video_frames_total"], 8)
        self.assertFalse(data["metrics"]["calibrated"])
        self.assertTrue(any("帧抽样" in n or "X-14" in n for n in data["metrics"]["notes"]))
        for key in ("pre_ms", "deep_ms", "trad_ms", "arb_ms", "evi_ms", "total_ms"):
            self.assertIn(key, data["evidence"]["timings"])

    def test_empty_video_rejected(self):
        with self.assertRaises(DGError):
            analyze("video", {"bytes": b"not-a-video", "filename": "x.avi"}, _cfg())


class TestMultimodalRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg()
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.hdr = {"X-Api-Key": str(cls.cfg.get("api.default_key"))}

    def test_capabilities_all_implemented(self):
        r = self.client.get("/v1/agent/capabilities", headers=self.hdr)
        caps = json.loads(r.data)["data"]["content_types"]
        for name in ("image", "video", "audio", "text", "deepfake"):
            self.assertEqual(caps[name]["status"], "implemented", name)
            self.assertEqual(caps[name].get("maturity", "baseline_uncalibrated"), "baseline_uncalibrated")

    def test_text_route(self):
        r = self.client.post("/v1/detect/text", json={"text": _text_dup()}, headers=self.hdr)
        self.assertEqual(r.status_code, 200, r.data[:300])
        body = json.loads(r.data)
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["content_type"], "text")
        self.assertIn(data["verdict"], ("fake", "suspicious"))
        # 接口调用必须落库：report_id/chain/persisted 与图像同形
        self.assertTrue(data["persisted"])
        self.assertTrue(data["report_id"])
        self.assertEqual(len(data["report_sha256"]), 64)
        self.assertEqual([c["step"] for c in data["chain_json"]], ["ingest", "detect", "report"])
        self.assertEqual(data["filename"], "text.txt")
        self.assertGreater(data["file_bytes"], 0)
        self.assertEqual(data["file_sha256"], data["chain_json"][0]["sha256"])

    def test_report_and_task_persisted(self):
        r = self.client.post("/v1/detect/text", json={"text": _text_dup()}, headers=self.hdr)
        data = json.loads(r.data)["data"]
        report_id, task_id = data["report_id"], data["task_id"]
        r = self.client.get("/v1/report/%s" % report_id, headers=self.hdr)
        self.assertEqual(r.status_code, 200, r.data[:300])
        rep = json.loads(r.data)["data"]
        self.assertEqual(rep["task_id"], task_id)
        self.assertEqual(rep["report"]["content_type"], "text")
        self.assertEqual(rep["report"]["metrics"]["stage"], "not_applicable")
        self.assertFalse(rep["report"]["metrics"]["calibrated"])
        r = self.client.get("/v1/task/%s" % task_id, headers=self.hdr)
        self.assertEqual(r.status_code, 200)
        task = json.loads(r.data)["data"]
        self.assertEqual(task["status"], "done")
        self.assertEqual(task["content_type"], "text")
        self.assertEqual(task["report_id"], report_id)
        self.assertIsNotNone(task["finished_at"])
        # 原始上传件登记为 evidence_file（kind=upload）
        from inference.store.repo import get_repo

        repo = get_repo(self.cfg)
        kinds = [row.get("kind") for row in repo.list_evidence(task_id)]
        self.assertEqual(kinds, ["upload"])

    def test_audio_route(self):
        r = self.client.post(
            "/v1/detect/audio",
            data={"file": (io.BytesIO(_copied_wav()), "a.wav")},
            headers=self.hdr,
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:300])

    def test_audio_non_wav_415(self):
        r = self.client.post(
            "/v1/detect/audio",
            data={"file": (io.BytesIO(b"ID3"), "a.mp3")},
            headers=self.hdr,
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 415)

    def test_deepfake_route(self):
        r = self.client.post(
            "/v1/detect/deepfake",
            data={"file": (io.BytesIO(_skin_image()), "face.png")},
            headers=self.hdr,
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:300])

    def test_video_route(self):
        r = self.client.post(
            "/v1/detect/video",
            data={"file": (io.BytesIO(_video_bytes()), "v.avi")},
            headers=self.hdr,
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:300])
        data = json.loads(r.data)["data"]
        self.assertEqual(data["content_type"], "video")
        self.assertGreaterEqual(data["metrics"]["sampled_frames"], 1)


if __name__ == "__main__":
    unittest.main()
