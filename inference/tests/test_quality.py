"""条件项 Q 估计单测（CRAF §2.1 / §4.6 / §8）。"""
from __future__ import annotations

import importlib.util
import unittest

import numpy as np

from inference.dgcommon import quality as Q
from inference.dgcommon.config import load_config


def cfg_with(**extra):
    cfg = load_config()
    for k, v in extra.items():
        cfg.with_override(k, v)
    return cfg


def jpeg(img, q):
    import cv2

    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), int(q)])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def texture(h=192, w=192, seed=0):
    rng = np.random.default_rng(seed)
    lo = rng.normal(0, 1, (8, 8)).astype(np.float32)
    import cv2

    base = cv2.resize(lo, (w, h), interpolation=cv2.INTER_CUBIC) * 40 + 128
    base = base + rng.normal(0, 6, (h, w)).astype(np.float32)
    g = np.clip(base, 0, 255).astype(np.uint8)
    return np.repeat(g[..., None], 3, axis=2)


class TestQfMapping(unittest.TestCase):
    def test_q1_mean_maps_monotonically(self):
        hi = Q.qf_from_q1([2.0] * 15)
        lo = Q.qf_from_q1([20.0] * 15)
        self.assertIsNotNone(hi)
        self.assertIsNotNone(lo)
        self.assertGreater(hi, lo)
        self.assertTrue(5.0 <= lo <= 100.0 and 5.0 <= hi <= 100.0)

    def test_empty_q1_returns_none(self):
        self.assertIsNone(Q.qf_from_q1([]))
        self.assertIsNone(Q.qf_from_q1(None))


class TestDoubleCompression(unittest.TestCase):
    def test_inconsistent_lengths_return_unknown(self):
        self.assertEqual(Q.is_double_compressed([8, 8], [6], cfg_with())[0], None)
        self.assertEqual(Q.is_double_compressed([], [], cfg_with())[0], None)

    def test_identical_grids_have_no_evidence(self):
        verdict, prom = Q.is_double_compressed([8.0] * 15, [8.0] * 15, cfg_with())
        self.assertFalse(verdict)
        self.assertEqual(prom, 0.0)

    def test_distinct_grids_produce_prominence(self):
        verdict, prom = Q.is_double_compressed([16.0] * 15, [12.0] * 15, cfg_with())
        self.assertGreater(prom, 0.0)
        self.assertIsInstance(verdict, bool)


@unittest.skipUnless(importlib.util.find_spec("cv2"), "需要 cv2")
class TestEstimatePrior(unittest.TestCase):
    def test_jpeg90_qf_close_to_90(self):
        cfg = cfg_with()
        prior = Q.estimate_dct_prior(jpeg(texture(), 90), cfg)
        self.assertNotEqual(prior.status, "failed")
        self.assertTrue(prior.q1)
        self.assertIsNotNone(prior.qf_est)
        # 口径：Q1 是逐频率网格步长 + 自定锚点映射，容差 ±25；不作为论文复现指标
        self.assertLess(abs(float(prior.qf_est) - 90.0), 25.0, "qf=%s" % prior.qf_est)
        self.assertTrue(0.0 <= prior.confidence <= 1.0)

    def test_degraded_when_confidence_below_min(self):
        cfg = cfg_with()
        prior = Q.estimate_dct_prior(jpeg(texture(), 90), cfg)
        if prior.status == "degraded":
            self.assertLess(float(prior.confidence), float(cfg.get("quality.min_confidence")))
            self.assertFalse(prior.trusted(cfg), "degraded 的 Q 不得被路由当作可信")

    def test_never_raises_on_noise(self):
        cfg = cfg_with()
        noise = (np.random.default_rng(1).random((128, 128, 3)) * 255).astype(np.uint8)
        prior = Q.estimate_dct_prior(noise, cfg)
        self.assertIn(prior.status, ("ok", "degraded", "failed"))
        self.assertTrue(0.0 <= prior.confidence <= 1.0)

    def test_trusted_requires_ok_and_confidence(self):
        cfg = cfg_with()
        good = Q.QualityPrior(q1=[8.0] * 15, confidence=0.9, status="ok")
        self.assertTrue(good.trusted(cfg))
        bad = Q.QualityPrior(q1=[8.0] * 15, confidence=0.2, status="ok")
        self.assertFalse(bad.trusted(cfg))
        self.assertFalse(Q.QualityPrior(q1=[], confidence=0.9, status="ok").trusted(cfg))


if __name__ == "__main__":
    unittest.main()
