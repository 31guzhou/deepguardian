"""M1 判据与接线单测：三判据不变量 + 生成源在仲裁里的四条接线行为。"""
from __future__ import annotations

import unittest

import numpy as np

from inference.arbiter.nsource import SourceEvidence, arbitrate_sources
from inference.channels.generated import compress_history, noise, spectral
from inference.dgcommon.config import load_config
from inference.tests.test_generated_contract import cfg_with, digest, fixed_sources

SHAPES = [(64, 64), (96, 128), (200, 160)]


def photo_like(h=96, w=96, seed=3):
    """低频结构 + 白噪声（确定性）：模拟"有拍摄噪声"的图。"""
    rng = np.random.default_rng(seed)
    base = rng.random((h, w)).astype(np.float32)
    k = 8
    smooth = np.zeros_like(base)
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            smooth += np.roll(np.roll(base, dy, 0), dx, 1)
    smooth /= float((2 * k + 1) ** 2)
    g = np.clip(smooth * 180 + 40 + rng.normal(0, 4, (h, w)), 0, 255).astype(np.uint8)
    return np.repeat(g[..., None], 3, axis=2)


def checker_like(h=96, w=96):
    yy, xx = np.mgrid[0:h, 0:w]
    cb = (((yy // 2) + (xx // 2)) % 2).astype(np.float32)
    g = np.clip(90 + 25 * cb, 0, 255).astype(np.uint8)
    return np.repeat(g[..., None], 3, axis=2)


def gen_source(name="gen:noise", weight=None, soft=None, shape=(24, 24), score=0.8):
    m = {} if weight is None else {"fuse_weight": weight}
    return SourceEvidence(kind=name, score=score, density=1.0, soft=soft,
                          mask=None, meta=m)


class TestPredicateInvariants(unittest.TestCase):
    def _each(self, img):
        for mod, name in ((compress_history, "compress_history"), (spectral, "spectral"), (noise, "noise")):
            out = mod.analyze(img, cfg_with())
            self.assertEqual(out.name, name)
            self.assertIn(out.status, ("ok", "skipped", "failed"), out.notes)
            if out.status == "ok":
                self.assertGreaterEqual(float(out.score_raw), 0.0)
                self.assertLessEqual(float(out.score_raw), 1.0)
                if out.soft is not None:
                    self.assertEqual(out.soft.shape, img.shape[:2])
                    self.assertEqual(out.soft.dtype, np.float32)
                    self.assertGreaterEqual(float(out.soft.min()), 0.0)
                    self.assertLessEqual(float(out.soft.max()), 1.0)
            self.assertIsNone(out.score_p, "M1 阶段判据都不该已标定")
            yield out

    def test_ranges_and_no_exception(self):
        for h, w in SHAPES:
            for out in self._each(photo_like(h, w)):
                self.assertIn(out.status, ("ok", "skipped"))

    def test_deterministic(self):
        img = photo_like(96, 96)
        for mod in (compress_history, spectral, noise):
            a = mod.analyze(img, cfg_with())
            b = mod.analyze(img, cfg_with())
            self.assertEqual(round(a.score_raw, 9), round(b.score_raw, 9), mod.__name__)
            self.assertEqual(a.status, b.status)

    def test_tiny_image_skipped(self):
        img = np.zeros((32, 32, 3), dtype=np.uint8)
        for mod in (compress_history, spectral):
            out = mod.analyze(img, cfg_with())
            self.assertEqual(out.status, "skipped")

    def test_checker_vs_photo_spectral_order(self):
        cfg = cfg_with()
        a = spectral.analyze(checker_like(), cfg)
        b = spectral.analyze(photo_like(), cfg)
        # 判据分被 clip01 截断（两图都饱和到 1.0），排序要看未截断的 peak_rel
        self.assertGreater(a.meta["peak_rel"], b.meta["peak_rel"],
                           "棋盘上采样伪影的谱峰应强于自然噪声图")
        self.assertGreater(a.score_raw, 0.0)

    def test_noise_variant_switch(self):
        img = photo_like()
        v1 = noise.analyze(img, cfg_with(**{"generated.predicates.noise.variant": "v1"}))
        v2 = noise.analyze(img, cfg_with(**{"generated.predicates.noise.variant": "v2"}))
        self.assertEqual(v1.meta["variant"], "v1")
        self.assertEqual(v2.meta["variant"], "v2")
        for out in (v1, v2):
            self.assertEqual(out.status, "ok")
            self.assertGreaterEqual(float(out.score_raw), 0.0)
            self.assertLessEqual(float(out.score_raw), 1.0)
            self.assertEqual(out.soft.shape, img.shape[:2])

    def test_noise_v2_prefers_correlated_residual(self):
        """v2 假设：残差空间相关越高越像生成。白残差 rho≈0，相关残差 rho>0，前者分数应更低。"""
        import cv2

        cfg = cfg_with()
        rng = np.random.default_rng(5)
        base = (128 + 8 * np.sin(np.linspace(0, 30, 96))[None, :] * np.ones((96, 1))).astype(np.float32)
        white = base + rng.normal(0, 8, base.shape)
        corr = base + cv2.GaussianBlur(rng.normal(0, 8, base.shape), (0, 0), 2.5)

        def mk(a):
            return np.repeat(np.clip(a, 0, 255).astype(np.uint8)[..., None], 3, axis=2)

        s_white = noise.analyze(mk(white), cfg).score_raw
        s_corr = noise.analyze(mk(corr), cfg).score_raw
        self.assertGreater(s_corr, s_white, "相关残差应判得更可疑（rho 更高）")

    def test_compress_history_prefers_no_grid(self):
        cfg = cfg_with()
        import cv2

        img = photo_like()
        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        jpeg = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        self.assertGreater(compress_history.analyze(img, cfg).score_raw,
                           compress_history.analyze(jpeg, cfg).score_raw,
                           "PNG(无网格) 应比 JPEG(有网格) 更'像生成'")


class TestGeneratedWiring(unittest.TestCase):
    def test_uncalibrated_gen_source_does_not_change_result(self):
        """fuse_weight 缺失 → 只上报，仲裁结果必须与"没有 gen 源"逐字段相同。"""
        soft = np.full((24, 24), 0.9, dtype=np.float32)
        base = arbitrate_sources(fixed_sources(), cfg_with())
        withgen = arbitrate_sources(fixed_sources() + [gen_source(weight=None, soft=soft)], cfg_with())
        a = {"s1": base.s1, "s2": base.s2, "stage": base.stage, "branch": base.branch,
             "tampered_ratio": base.tampered_ratio, "is_tampered": base.is_tampered,
             "confidence": base.confidence}
        b = {"s1": withgen.s1, "s2": withgen.s2, "stage": withgen.stage, "branch": withgen.branch,
             "tampered_ratio": withgen.tampered_ratio, "is_tampered": withgen.is_tampered,
             "confidence": withgen.confidence}
        self.assertEqual(a, b)
        self.assertEqual(digest(base.p_final), digest(withgen.p_final))
        self.assertEqual(withgen.extras.get("gen_report_only"), ["gen:noise"])
        self.assertEqual(withgen.extras.get("gen_sources"), [])

    def test_weight_zero_also_excluded(self):
        soft = np.full((24, 24), 0.9, dtype=np.float32)
        base = arbitrate_sources(fixed_sources(), cfg_with())
        withgen = arbitrate_sources(fixed_sources() + [gen_source(weight=0.0, soft=soft)], cfg_with())
        self.assertEqual(digest(base.p_final), digest(withgen.p_final))
        self.assertEqual(withgen.extras.get("gen_report_only"), ["gen:noise"])

    def test_calibrated_gen_source_joins_fusion(self):
        base = arbitrate_sources(fixed_sources(), cfg_with())
        soft = np.full((24, 24), 0.9, dtype=np.float32)
        withgen = arbitrate_sources(fixed_sources() + [gen_source(weight=0.7, soft=soft)], cfg_with())
        self.assertIn("gen:noise", withgen.extras.get("gen_sources", []))
        self.assertEqual(withgen.extras.get("gen_sources"), ["gen:noise"])
        self.assertNotEqual(digest(base.p_final), digest(withgen.p_final),
                            "已标定判据必须真的改变融合结果")
        self.assertGreaterEqual(float(withgen.p_final.max()), float(base.p_final.max()))

    def test_gen_only_input_is_arbitrable(self):
        soft = np.full((24, 24), 0.85, dtype=np.float32)
        res = arbitrate_sources([gen_source(weight=0.7, soft=soft)], cfg_with())
        self.assertEqual(res.extras.get("sources"), ["gen:noise"])
        self.assertEqual(res.branch, "weighted_fusion")

    def test_gen_only_uncalibrated_raises(self):
        with self.assertRaises(ValueError):
            arbitrate_sources([gen_source(weight=None)], cfg_with())


class TestConfigKeys(unittest.TestCase):
    def test_generated_config_present(self):
        cfg = cfg_with()
        self.assertFalse(bool(cfg.get("generated.enabled")))
        self.assertEqual(int(cfg.get("generated.predicates.spectral.radial_bins")), 64)
        self.assertEqual(float(cfg.get("generated.predicates.spectral.peak_k")), 0.15)  # 实测标定，见 spectral.py 模块说明
        self.assertEqual(int(cfg.get("generated.predicates.noise.win")), 16)
        for name in ("compress_history", "spectral", "noise", "layout", "recon_error"):
            self.assertIsNone(cfg.get("generated.predicates.%s.fuse_weight" % name))


if __name__ == "__main__":
    unittest.main()