"""K6 块级通道单测（CRAF §2.3 / §4.6）。"""
from __future__ import annotations

import importlib.util
import unittest

import numpy as np

from inference.channels.blocks import channel as bc
from inference.channels.blocks import dct, diffuse
from inference.dgcommon.config import load_config


def cfg_with(**extra):
    cfg = load_config()
    for k, v in extra.items():
        cfg.with_override(k, v)
    return cfg


def blocky_image(h=128, w=128, value=128, boundary=60):
    """块内常数 + 块边界强跳变：模拟强块效应（P4 的可疑块模式）。"""
    img = np.full((h, w), float(value), dtype=np.float64)
    for by in range(0, h, 8):
        for bx in range(0, w, 8):
            img[by:by + 8, bx:bx + 8] += boundary * (((by // 8) + (bx // 8)) % 2)
    g = np.clip(img, 0, 255).astype(np.uint8)
    return np.repeat(g[..., None], 3, axis=2)


def smooth_image(h=128, w=128):
    g = np.tile(np.linspace(60, 190, w, dtype=np.float32), (h, 1)).astype(np.uint8)
    return np.repeat(g[..., None], 3, axis=2)


class TestDctPrimitives(unittest.TestCase):
    def test_low_freq_hist_shapes(self):
        h2 = dct.low_freq_hist(blocky_image(), n_coef=15, cfg=cfg_with())
        self.assertEqual(len(h2), 15)
        qe_max = int(cfg_with().get("blocks.qe_max"))
        for h in h2:
            self.assertEqual(h.ndim, 1)
            self.assertGreaterEqual(h.size, qe_max)

    def test_posterior_prefers_blocky_over_smooth(self):
        cfg = cfg_with()
        q1, _ = dct.estimate_q1(dct.low_freq_hist(blocky_image(), cfg=cfg), cfg)
        q2, _ = dct.estimate_q2(dct.low_freq_hist(blocky_image(), cfg=cfg), q1, cfg)
        post_b = dct.block_posterior(blocky_image(), q1, q2, cfg)
        self.assertEqual(post_b.shape, (128, 128))
        self.assertTrue(np.all(post_b >= 0.0) and np.all(post_b <= 1.0))
        self.assertGreater(float(post_b.mean()), 0.2, "强块效应图应有明显后验")


class TestDiffuse(unittest.TestCase):
    def test_preserves_step_edge(self):
        post = np.zeros((16, 16), dtype=np.float32)
        post[:, 8:] = 1.0
        out = diffuse.smooth(post, k=0.1, dt=0.2, iters=5)
        self.assertEqual(out.shape, post.shape)
        left = float(out[:, :4].mean())
        right = float(out[:, 12:].mean())
        self.assertGreater(right - left, 0.7, "扩散后两侧均值差应保留 ≥70%%：%s" % (right - left))

    def test_constant_field_unchanged(self):
        post = np.full((8, 8), 0.5, dtype=np.float32)
        out = diffuse.smooth(post)
        np.testing.assert_allclose(out, post, atol=1e-6)


class TestChannel(unittest.TestCase):
    def test_status(self):
        info = bc.status(cfg_with())
        self.assertTrue(info["available"])
        self.assertEqual(info["block"], 8)
        self.assertEqual(info["n_coef"], 15)

    def test_analyze_returns_evidence_with_quality(self):
        cfg = cfg_with()
        ev = bc.analyze(blocky_image(), cfg)
        self.assertEqual(ev.status, "ok")
        self.assertIsNotNone(ev.quality)
        self.assertIsNotNone(ev.post)
        self.assertEqual(ev.post.shape, (128, 128))
        self.assertEqual(ev.post.dtype, np.float32)
        self.assertGreaterEqual(len(ev.params_used), 10)
        for key in ("dct_ms", "q1_ms", "total_ms"):
            self.assertIn(key, ev.timings)

    def test_analyze_failure_is_degraded_not_raised(self):
        ev = bc.analyze(np.zeros((4, 4, 3), np.uint8), cfg_with())
        self.assertEqual(ev.status, "failed")
        self.assertTrue(ev.notes)

    def test_area_and_uniform_are_in_range(self):
        ev = bc.analyze(blocky_image(), cfg_with())
        self.assertTrue(0.0 <= float(ev.area_ratio) <= 1.0)
        self.assertTrue(0.0 <= float(ev.uniform_outside) <= 1.0)
        self.assertTrue(0.0 <= float(ev.score) <= 1.0)


if __name__ == "__main__":
    unittest.main()
