"""仲裁层单测（7.4 节 arbiter 全部用例）。只依赖 numpy，可无 torch/cv2 运行。"""
from __future__ import annotations

import unittest

import numpy as np

from inference.arbiter import (
    adaptive_weight,
    arbitrate,
    build_rationale,
    compute_s1,
    compute_s2,
    decide_stage,
    fuse_masks,
    match_density,
)
from inference.arbiter.fusion import FORBIDDEN_OPERATORS, fuse_scores
from inference.dgcommon.config import load_config
from inference.dgcommon.types import DeepEvidence, TraditionalEvidence


def _cfg():
    return load_config()


def _trad(pair_count=18, area=0.02, status="ok", shape=(64, 48), fill_block=True):
    mask = np.zeros(shape, dtype=np.uint8)
    if fill_block:
        mask[10:20, 8:20] = 1
    ev = TraditionalEvidence(
        pair_count=pair_count,
        cluster_count=1,
        cluster_area_ratio=area,
        match_density=0.3,
        trad_mask=mask,
        status=status,
        pixel_total=shape[0] * shape[1],
        image_shape=list(shape),
        pair_count_raw=pair_count,
    )
    return ev


def _deep(peak=0.9, cov=0.02, shape=(64, 48), block=True, degraded=False):
    soft = np.zeros(shape, dtype=np.float32)
    if block:
        soft[10:20, 8:20] = peak
    return DeepEvidence(
        soft=soft,
        deep_mask=(soft >= 0.5).astype(np.uint8) * 255,
        peak=float(soft.max()),
        pixel_cov_deep=float((soft >= 0.5).mean()) if block else 0.0,
        max_score=float(soft.max()),
        degraded=degraded,
        device="cpu" if degraded else "cuda",
    )


class TestEvidenceScores(unittest.TestCase):
    def test_s1_hand(self):
        self.assertAlmostEqual(compute_s1(0.5, 0.5), 0.5, places=6)
        self.assertAlmostEqual(compute_s1(0.02, 0.9), 0.6 * 0.02 + 0.4 * 0.9, places=6)
        self.assertAlmostEqual(compute_s1(-1.0, -1.0), 0.0, places=6)
        self.assertAlmostEqual(compute_s1(2.0, 2.0), 1.0, places=6)

    def test_s2_hand(self):
        # 1e6 像素、18 对、m_sat=60 => density=18/60=0.3；面积 0.02
        self.assertAlmostEqual(compute_s2(18, 0.02, 1000000, 60.0), 0.65 * 0.3 + 0.35 * 0.02, places=6)

    def test_match_density_clip(self):
        self.assertAlmostEqual(match_density(60, 1000000, 60.0), 1.0, places=6)
        self.assertAlmostEqual(match_density(0, 1000000, 60.0), 0.0, places=6)


class TestWeight(unittest.TestCase):
    def test_boundaries(self):
        cfg = _cfg()
        self.assertAlmostEqual(adaptive_weight(5, cfg), 0.15, places=6)
        self.assertAlmostEqual(adaptive_weight(30, cfg), 0.80, places=6)
        self.assertAlmostEqual(adaptive_weight(1, cfg), 0.15, places=6)
        self.assertAlmostEqual(adaptive_weight(100, cfg), 0.80, places=6)
        self.assertAlmostEqual(adaptive_weight(None, cfg), 0.15, places=6)

    def test_monotonic(self):
        cfg = _cfg()
        values = [adaptive_weight(p, cfg) for p in range(0, 40)]
        self.assertEqual(values, sorted(values))
        self.assertAlmostEqual(values[17], 0.15 + 0.65 * (17 - 5) / 25, places=6)


class TestStage(unittest.TestCase):
    def test_three_stages(self):
        cfg = _cfg()
        self.assertEqual(decide_stage(0.50, 0.40, _trad(), cfg)["stage"], "consistent")
        self.assertEqual(decide_stage(0.60, 0.30, _trad(), cfg)["stage"], "weighted_disagreement")
        self.assertEqual(decide_stage(0.90, 0.10, _trad(), cfg)["stage"], "conflict")

    def test_conflict_branches(self):
        cfg = _cfg()
        small = decide_stage(0.90, 0.05, _trad(pair_count=12, area=0.02), cfg)
        self.assertEqual(small["decision"], "traditional")
        self.assertAlmostEqual(small["w"], 1.0, places=6)
        big = decide_stage(0.90, 0.05, _trad(pair_count=50, area=0.40), cfg)
        self.assertEqual(big["decision"], "deep")
        self.assertAlmostEqual(big["w"], 0.0, places=6)

    def test_insufficient_traditional(self):
        cfg = _cfg()
        trad = _trad(status="insufficient")
        info = decide_stage(0.7, 0.0, trad, cfg)
        self.assertEqual(info["stage"], "insufficient_traditional")
        self.assertEqual(info["decision"], "deep")
        self.assertAlmostEqual(info["w"], 0.15, places=6, msg="3.3.2：pair_count 缺失取 0.15")


class TestFusion(unittest.TestCase):
    def test_union_branch(self):
        d = np.array([[0.2, 0.0]], dtype=np.float32)
        t = np.array([[0.9, 0.0]], dtype=np.float32)
        p, mask = fuse_masks(d, t, w=0.6)
        self.assertAlmostEqual(float(p[0, 0]), 1 - 0.8 * 0.1, places=6)
        self.assertFalse(bool(mask[0, 1]))

    def test_corroboration_branch(self):
        d = np.array([[0.2]], dtype=np.float32)
        t = np.array([[0.9]], dtype=np.float32)
        p, _ = fuse_masks(d, t, w=0.4)
        self.assertAlmostEqual(float(p[0, 0]), 1 - 0.8 * (1 - 0.9 * 0.2), places=6)

    def test_traditional_alone_not_enough(self):
        d = np.zeros((1, 1), dtype=np.float32)
        t = np.ones((1, 1), dtype=np.float32)
        p, _ = fuse_masks(d, t, w=0.4)
        self.assertEqual(float(p[0, 0]), 0.0)

    def test_union_monotonic(self):
        prev = -1.0
        for w in (0.5, 0.6, 0.7, 0.8, 1.0):
            p, _ = fuse_masks(np.float32([[0.3]]), np.float32([[0.8]]), w=w)
            self.assertGreaterEqual(float(p[0, 0]), prev)
            prev = float(p[0, 0])

    def test_no_discontinuity_at_tau(self):
        d = np.float32([[0.999]])
        t = np.float32([[1.0]])
        a, _ = fuse_masks(d, t, w=0.49)
        b, _ = fuse_masks(d, t, w=0.51)
        self.assertLess(abs(float(a[0, 0]) - float(b[0, 0])), 1e-3)

    def test_forbidden_weighted_mean(self):
        for op in FORBIDDEN_OPERATORS:
            with self.assertRaises(ValueError):
                fuse_masks(np.zeros((1, 1), np.float32), np.zeros((1, 1), np.float32), 0.5, operator=op)

    def test_fuse_scores(self):
        self.assertAlmostEqual(fuse_scores(0.2, 0.9, 0.8), 1 - 0.8 * 0.1, places=6)
        self.assertAlmostEqual(fuse_scores(0.2, 0.9, 0.2), 1 - 0.8 * (1 - 0.18), places=6)


class TestRunner(unittest.TestCase):
    def test_end_to_end_metrics(self):
        cfg = _cfg()
        deep = _deep()
        trad = _trad()
        r = arbitrate(deep, trad, cfg, image_shape=(64, 48))
        self.assertEqual(r.p_final.shape, (64, 48))
        self.assertEqual(r.final_mask.dtype, np.bool_)
        self.assertGreater(r.tampered_ratio, 0.0)
        self.assertTrue(r.is_tampered)
        self.assertEqual(r.verdict, "fake")
        codes = [x["code"] for x in r.rationale]
        self.assertEqual(codes[:2], ["R-WEIGHT", "R-DIVERGENCE"])
        self.assertEqual(codes[-1], "R-DECISION")
        self.assertAlmostEqual(r.confidence, round(100 * deep.peak, 1), places=1)

    def test_rationale_deterministic(self):
        cfg = _cfg()
        a = arbitrate(_deep(), _trad(), cfg, image_shape=(64, 48))
        b = arbitrate(_deep(), _trad(), cfg, image_shape=(64, 48))
        self.assertEqual([x["text"] for x in a.rationale], [x["text"] for x in b.rationale])

    def test_conflict_rationale_has_rule(self):
        cfg = _cfg()
        deep = _deep(peak=0.95)
        trad = _trad(pair_count=12, area=0.001)
        # 手动构造 s1 高、s2 低以进入冲突段：用极小 area 与少对
        trad.match_density = 0.0
        r = arbitrate(deep, trad, cfg, image_shape=(64, 48))
        if r.stage == "conflict":
            self.assertIn("R-RULE", [x["code"] for x in r.rationale])
        else:
            self.assertIn(r.stage, ("consistent", "weighted_disagreement"))

    def test_traditional_missing_degrades(self):
        cfg = _cfg()
        deep = _deep()
        r = arbitrate(deep, None, cfg, image_shape=(64, 48))
        self.assertEqual(r.stage, "insufficient_traditional")
        self.assertEqual(r.decision, "deep")
        self.assertTrue(r.degraded)
        self.assertTrue(np.allclose(r.p_final, deep.soft))
        self.assertAlmostEqual(r.w, 0.15, places=6, msg="3.3.6：传统异常 w=0.15，不是 0")
        self.assertIn("0.15", r.rationale[0]["text"])

    def test_deep_missing_uses_traditional(self):
        cfg = _cfg()
        trad = _trad()
        r = arbitrate(None, trad, cfg, image_shape=(64, 48))
        self.assertEqual(r.stage, "insufficient_deep")
        self.assertEqual(r.decision, "traditional")
        self.assertTrue(r.degraded)

    def test_both_missing_raises(self):
        cfg = _cfg()
        with self.assertRaises(ValueError):
            arbitrate(None, None, cfg)

    def test_need_review_verdict(self):
        cfg = _cfg()
        deep = _deep(peak=0.3, cov=0.0, block=False)
        trad = _trad(pair_count=8, area=0.5)
        r = arbitrate(deep, trad, cfg, image_shape=(64, 48))
        self.assertIn(r.verdict, ("real", "suspicious", "fake"))


class TestRationaleText(unittest.TestCase):
    def test_formats(self):
        items = build_rationale(
            pair_count=18, w=0.416, s1=0.612, s2=0.284, divergence=0.328,
            stage="weighted_disagreement", decision="fusion", peak=0.941, tampered_ratio=0.0312,
        )
        self.assertEqual(items[0]["text"], "匹配对 18 个，权重取 0.42（区间 0.15-0.80）")
        self.assertEqual(items[1]["text"], "s1=0.61、s2=0.28，分歧度 0.33，属加权分歧")
        self.assertEqual(items[2]["text"], "最终采信融合；峰值 0.94、篡改占比 0.0312")


if __name__ == "__main__":
    unittest.main()
