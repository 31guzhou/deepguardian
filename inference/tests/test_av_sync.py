"""L4 lite 版跨模态一致性单测（合成 A/V，不依赖真实视频与 ffmpeg）。"""
from __future__ import annotations

import unittest

import numpy as np

from inference.agents import av_sync
from inference.dgcommon.config import load_config

SKIN_BGR = (120, 150, 200)


def cfg_with(**extra):
    cfg = load_config()
    for k, v in extra.items():
        cfg.with_override(k, v)
    return cfg


def make_frames(env: np.ndarray, h=96, w=96):
    """肤色人脸 + 口部区域亮度跟随给定包络：模拟"开口度随音频变化"。"""
    frames = []
    for v in env:
        img = np.full((h, w, 3), 40, dtype=np.uint8)
        img[10:70, 20:76] = SKIN_BGR                 # 人脸块
        mouth = int(255 * (1.0 - 0.8 * float(v)))     # 开口越大越暗
        img[44:66, 32:64] = mouth                      # 口部 ROI（在框下 1/3 内）
        frames.append(img)
    return frames


def make_audio(env: np.ndarray, sr=16000, dur=4.0):
    """按包络调幅的单音；**时长与帧序列一致（4s）**，否则包络时间轴对不上。"""
    seg = int(sr * dur / len(env))
    out = []
    for v in env:
        t = np.arange(seg) / sr
        out.append((0.15 + 0.35 * float(v)) * np.sin(2 * np.pi * 200 * t))
    return np.concatenate(out).astype(np.float32)


class TestAnalyzeAV(unittest.TestCase):
    def setUp(self):
        self.cfg = cfg_with()
        self.t = np.linspace(0, 4, 48)
        self.synced = 0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * self.t)
        self.unrelated = 0.5 + 0.5 * np.sin(2 * np.pi * 11.0 * self.t + 1.0)

    def test_synced_scores_low(self):
        env = self.synced
        frames = make_frames(env)
        wav = make_audio(env)
        r = av_sync.analyze_av(frames, wav, 16000, 12.0, self.cfg)
        self.assertEqual(r["status"], "ok")
        self.assertGreater(r["corr"], 0.5, "同步样本的相关应明显为正")
        synced = r["score"]

        frames2 = make_frames(self.synced)
        wav2 = make_audio(self.unrelated)
        r2 = av_sync.analyze_av(frames2, wav2, 16000, 12.0, self.cfg)
        self.assertEqual(r2["status"], "ok")
        self.assertLess(r2["corr"], 0.3)
        self.assertGreater(r2["score"], synced, "不同步样本的可疑度必须高于同步样本")

    def test_no_face_degrades_but_still_evidence(self):
        frames = [np.full((96, 96, 3), 30, dtype=np.uint8) for _ in range(20)]
        env = np.linspace(0, 1, 20)
        r = av_sync.analyze_av(frames, make_audio(env), 16000, 12.0, self.cfg)
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["metrics"]["face_rate"], 0.0)

    def test_too_few_frames_undetermined(self):
        frames = make_frames(self.synced)[:2]
        r = av_sync.analyze_av(frames, make_audio(self.synced), 16000, 12.0, self.cfg)
        self.assertEqual(r["status"], "undetermined")
        self.assertTrue(r["notes"])

    def test_short_audio_undetermined(self):
        r = av_sync.analyze_av(make_frames(self.synced), np.zeros(100, dtype=np.float32),
                               16000, 12.0, self.cfg)
        self.assertEqual(r["status"], "undetermined")

    def test_deterministic(self):
        f = make_frames(self.synced)
        w = make_audio(self.synced)
        a = av_sync.analyze_av(f, w, 16000, 12.0, self.cfg)
        b = av_sync.analyze_av(f, w, 16000, 12.0, self.cfg)
        self.assertEqual(a, b)

    def test_correlate_lag_detection(self):
        base = np.linspace(0, 1, 64)
        shifted = np.roll(base, 3)
        corr, lag = av_sync.correlate(base, shifted, max_lag=6)
        self.assertGreater(corr, 0.85, "对齐后的相关应接近 1（边界重采样会略降）")
        self.assertEqual(abs(lag), 3)


class TestBackends(unittest.TestCase):
    def setUp(self):
        self.cfg = cfg_with()
        self.t = np.linspace(0, 4, 48)
        self.env = 0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * self.t)
        self.frames = make_frames(self.env)
        self.wav = make_audio(self.env)

    def test_features_shape_and_names(self):
        feat, meta = av_sync.features(self.frames, self.wav, 16000, self.cfg)
        self.assertEqual(feat.shape, (len(av_sync.FEATURE_NAMES),))
        self.assertEqual(len(av_sync.FEATURE_NAMES), 8)
        self.assertIn("corr", meta)

    def test_lite_backend(self):
        self.cfg.with_override("av.backend", "lite")
        r = av_sync.analyze_av(self.frames, self.wav, 16000, 12.0, self.cfg)
        self.assertEqual(r["backend"], "lite")
        self.assertIn(r["status"], ("ok", "undetermined"))

    def test_model_backend_with_trained_weights(self):
        import os

        w = self.cfg.get("av.model.weights")
        if not w or not os.path.exists(str(w)):
            self.skipTest("未训练权重：%s" % w)
        self.cfg.with_override("av.backend", "model")
        r = av_sync.analyze_av(self.frames, self.wav, 16000, 12.0, self.cfg)
        self.assertEqual(r["backend"], "model")
        self.assertEqual(r["status"], "ok")
        self.assertGreaterEqual(r["score"], 0.0)
        self.assertLessEqual(r["score"], 1.0)

    def test_model_backend_missing_weights_falls_back(self):
        self.cfg.with_override("av.backend", "model")
        self.cfg.with_override("av.model.weights", r"D:\work\bin\nope.pt")
        r = av_sync.analyze_av(self.frames, self.wav, 16000, 12.0, self.cfg)
        self.assertEqual(r["backend"], "lite")
        self.assertTrue(any("降级" in n for n in r["notes"]))


class TestStatusAndDecode(unittest.TestCase):
    def test_status_reports_ffmpeg_and_model(self):
        st = av_sync.status(cfg_with())
        self.assertEqual(st["lite"]["status"], "implemented")
        self.assertIn("ffmpeg", st)

    def test_extract_wav_without_ffmpeg_degrades(self):
        """无 ffmpeg 时降级为 (None, 原因)，不抛异常。

        本机已装 ffmpeg（`D:\\work\\bin\\ffmpeg\\bin\\ffmpeg.exe` 是代码里的兜底路径），
        所以直接 mock 探测函数，让这条用例不依赖机器状态。
        """
        from unittest import mock

        with mock.patch.object(av_sync, "_which_ffmpeg", return_value=None):
            wav, why = av_sync.extract_wav("dummy.mp4", cfg_with())
        self.assertIsNone(wav)
        self.assertIn("ffmpeg", why)


if __name__ == "__main__":
    unittest.main()