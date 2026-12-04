"""独立证据族测试：权重缺失的诚实降级 + 模型加载后的推理形状（注入假模型，不依赖权重文件）。

真实权重不在 CI：用假 net/fe 注入各自 _MODEL_CACHE，只锁"接口形状、判定方向、独立族归属"。
真实权重冒烟在 scripts/smoke_independent.py（本机手动跑）。
"""
from __future__ import annotations

import io
import os
import tempfile
import unittest
import wave

import numpy as np
import torch

from inference.arbiter import crossmodal
from inference.channels import independent
from inference.channels.independent import audio_model, face, video_temporal
from inference.dgcommon.config import load_config
from inference.dgcommon.errors import DGError


def _cfg(**overrides):
    cfg = load_config()
    cfg.with_override("independent.device", "cpu")
    cfg.with_override("independent.enabled", True)
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


def _fake_dir() -> str:
    return tempfile.mkdtemp(prefix="dg-indep-")


class _Logits:
    def __init__(self, values) -> None:
        self.logits = torch.tensor([values], dtype=torch.float32)


class FakeViT:
    def __call__(self, pixel_values=None):
        return _Logits([0.0, 2.0])  # fake 占优


class FakeW2V:
    def __call__(self, input_values=None):
        return _Logits([0.0, 2.0])  # spoof 占优


class FakeFE:
    def __call__(self, x, sampling_rate=16000, return_tensors="pt", padding=True):
        return type("Inputs", (), {"input_values": torch.from_numpy(np.asarray(x, dtype=np.float32)).unsqueeze(0)})


class FakeRAFT:
    def __call__(self, a, b, num_flow_updates=12):
        return [torch.zeros(a.shape[0], 2, a.shape[2], a.shape[3], dtype=torch.float32)]


def _skin_image(with_face: bool = True, size=(128, 128)) -> np.ndarray:
    h, w = size
    rgb = np.full((h, w, 3), 40, np.uint8)
    if with_face:
        yy, xx = np.mgrid[0:h, 0:w]
        cy, cx = h // 2, w // 2
        mask = ((yy - cy) / 35.0) ** 2 + ((xx - cx) / 28.0) ** 2 <= 1.0
        rgb[mask] = (205, 160, 130)
        rng = np.random.default_rng(12)
        rgb = np.clip(rgb.astype(np.int16) + rng.integers(-8, 8, size=rgb.shape), 0, 255).astype(np.uint8)
    import cv2

    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


class TestStatusAndFallback(unittest.TestCase):
    def test_missing_weights_is_honest(self):
        cfg = _cfg()
        cfg.with_override("independent.face.weights", os.path.join(_fake_dir(), "nope"))
        cfg.with_override("independent.audio.weights", os.path.join(_fake_dir(), "nope"))
        cfg.with_override("independent.video_temporal.weights", os.path.join(_fake_dir(), "nope"))
        st = independent.status(cfg)
        for kind in independent.KINDS:
            self.assertFalse(st["sources"][kind]["available"], kind)

    def test_analyze_raises_when_unavailable(self):
        import cv2

        cfg = _cfg()
        cfg.with_override("independent.face.weights", os.path.join(_fake_dir(), "nope"))
        buf = cv2.imencode(".png", _skin_image(True))[1]
        with self.assertRaises(DGError) as ctx:
            independent.analyze("face", {"bytes": buf.tobytes()}, cfg)
        self.assertEqual(ctx.exception.code, "detector_unavailable")

    def test_disabled_switch(self):
        cfg = _cfg()
        cfg.with_override("independent.enabled", False)
        with self.assertRaises(DGError):
            independent.analyze("face", {"bytes": b"x"}, cfg)

    def test_unknown_kind(self):
        with self.assertRaises(DGError) as ctx:
            independent.analyze("bogus", {}, _cfg())
        self.assertEqual(ctx.exception.code, "not_implemented")


class TestFaceModel(unittest.TestCase):
    def test_predict_with_injected_net(self):
        cfg = _cfg()
        path = _fake_dir()
        cfg.with_override("independent.face.weights", path)
        face.unload()
        face._MODEL_CACHE[(path, "cpu")] = (FakeViT(), "cpu")
        out = face.predict(_skin_image(True), cfg)
        self.assertEqual(out["status"], "ok")
        self.assertGreater(out["score"], 0.8)     # FakeViT 给 class 1 高分
        self.assertIn("p_fake", out["metrics"])
        self.assertFalse(out["metrics"].get("calibrated", False))

    def test_no_face_is_undetermined_without_model(self):
        cfg = _cfg()
        path = _fake_dir()
        cfg.with_override("independent.face.weights", path)
        face.unload()
        face._MODEL_CACHE[(path, "cpu")] = (FakeViT(), "cpu")
        out = face.predict(_skin_image(False), cfg)
        self.assertEqual(out["status"], "undetermined")
        self.assertIsNone(out["score"])
        self.assertFalse(out["metrics"]["face"])

    def test_bad_bytes(self):
        cfg = _cfg()
        cfg.with_override("independent.face.weights", _fake_dir())
        with self.assertRaises(DGError) as ctx:
            face.detect({"bytes": b"not-an-image"}, cfg)
        self.assertEqual(ctx.exception.code, "invalid_image")

    def test_predict_frames_max(self):
        cfg = _cfg()
        path = _fake_dir()
        cfg.with_override("independent.face.weights", path)
        face.unload()
        face._MODEL_CACHE[(path, "cpu")] = (FakeViT(), "cpu")
        out = face.predict_frames([_skin_image(True), _skin_image(True)], cfg)
        self.assertEqual(out["status"], "ok")
        self.assertGreaterEqual(out["metrics"]["frames"], 1)


class TestAudioModel(unittest.TestCase):
    def _wav(self, seconds=2.0, seed=1) -> bytes:
        x = np.random.default_rng(seed).normal(0, 0.2, int(16000 * seconds)).astype(np.float32)
        x = np.clip(x, -1, 1)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as fh:
            fh.setnchannels(1)
            fh.setsampwidth(2)
            fh.setframerate(16000)
            fh.writeframes((x * 32767).astype(np.int16).tobytes())
        return buf.getvalue()

    def test_too_short_is_undetermined(self):
        out = audio_model.predict(self._wav(0.4), _cfg())
        self.assertEqual(out["status"], "undetermined")
        self.assertIsNone(out["score"])

    def test_predict_with_injected_pipeline(self):
        cfg = _cfg()
        path = _fake_dir()
        cfg.with_override("independent.audio.weights", path)
        audio_model.unload()
        audio_model._MODEL_CACHE[(path, "cpu")] = (FakeW2V(), FakeFE(), "cpu")
        out = audio_model.predict(self._wav(2.0), cfg)
        self.assertEqual(out["status"], "ok")
        self.assertGreater(out["score"], 0.8)
        self.assertIn("p_spoof", out["metrics"])

    def test_non_wav_rejected(self):
        with self.assertRaises(DGError) as ctx:
            audio_model.predict(b"not-a-wav", _cfg())
        self.assertEqual(ctx.exception.code, "unsupported_media")


class TestTemporalModel(unittest.TestCase):
    def test_short_clip_undetermined(self):
        out = video_temporal.analyze_frames([np.zeros((64, 64, 3), np.uint8)], _cfg())
        self.assertEqual(out["status"], "undetermined")

    def test_metrics_and_score_shape(self):
        cfg = _cfg()
        path = _fake_dir()
        cfg.with_override("independent.video_temporal.weights", path)
        video_temporal.unload()
        video_temporal._MODEL_CACHE[(path, "cpu")] = (FakeRAFT(), "cpu")
        frames = [np.random.default_rng(i).integers(0, 255, (64, 64, 3), dtype=np.uint8) for i in range(4)]
        out = video_temporal.analyze_frames(frames, cfg)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["metrics"]["pairs"], 3)
        self.assertIn("residual_mean", out["metrics"])
        self.assertGreaterEqual(out["score"], 0.0)
        self.assertLessEqual(out["score"], 1.0)

    def test_score_anchor_monotone(self):
        cfg_low = _cfg()
        cfg_low.with_override("independent.video_temporal.residual_tau", 10.0)
        cfg_high = _cfg()
        cfg_high.with_override("independent.video_temporal.residual_tau", 0.001)
        cfg_high.with_override("independent.video_temporal.consistency_tau", 0.001)
        s_low = video_temporal._score_from_metrics(0.05, 0.1, cfg_low)
        s_high = video_temporal._score_from_metrics(0.05, 0.1, cfg_high)
        self.assertGreater(s_high, s_low)


class TestFamilyWiring(unittest.TestCase):
    def test_families_are_separate(self):
        names = ["image_channel", "face_vit", "audio_ssl", "video_temporal"]
        fams = {n: crossmodal.FAMILY_OF[n] for n in names}
        self.assertEqual(fams["image_channel"], "image")
        self.assertEqual(fams["face_vit"], "face")
        self.assertEqual(fams["audio_ssl"], "audio")
        self.assertEqual(fams["video_temporal"], "temporal")
        self.assertEqual(len(set(fams.values())), 4)

    def test_sources_build(self):
        cfg = _cfg()
        s1 = crossmodal.face_model_source({"status": "ok", "score": 0.9, "metrics": {"face": True}}, cfg)
        s2 = crossmodal.audio_model_source({"status": "ok", "score": 0.4, "metrics": {}}, cfg)
        s3 = crossmodal.temporal_source({"status": "undetermined", "notes": ["缺权重"]}, cfg)
        self.assertEqual(s1.name, "face_vit")
        self.assertEqual(s1.family, "face")
        self.assertEqual(s2.name, "audio_ssl")
        self.assertIsNone(s3.score)
        self.assertIn("缺权重", s3.note)


if __name__ == "__main__":
    unittest.main()
