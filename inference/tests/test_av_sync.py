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


def make_audio(env: np.ndarray, sr=16000, frame=1024, hop=256):
    """按包络调幅的单音。"""
    per = int(len(env) * 1.0)
    out = []
    for v in env:
        n = hop * per
        t = np.arange(n) / sr
        out.append((0.2 + 0.3 * float(v)) * np.sin(2 * np.pi * 220 * t))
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


class TestStatusAndDecode(unittest.TestCase):
    def test_status_reports_ffmpeg_and_model(self):
        st = av_sync.status(cfg_with())
        self.assertEqual(st["lite"]["status"], "implemented")
        self.assertIn("ffmpeg", st)

    def test_extract_wav_without_ffmpeg_degrades(self):
        cfg = cfg_with()
        cfg.with_override("av.ffmpeg", r"D:\work\bin\does-not-exist.exe")
        wav, why = av_sync.extract_wav("dummy.mp4", cfg)
        if wav is None:
            self.assertTrue(why)
        else:  # 机器上恰好有 PATH ffmpeg 时也不该崩
            self.assertEqual(wav.ndim, 1)


if __name__ == "__main__":
    unittest.main()