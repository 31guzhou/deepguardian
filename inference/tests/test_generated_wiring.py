"""生成判据族接入 CRAF 的接线单测（不跑完整 pipeline，只测转换与降级规则）。"""
from __future__ import annotations

import tempfile
import unittest

import numpy as np

from inference.channels.generated import calib
from inference.channels.generated.base import PredicateOut
from inference.dgcommon.config import load_config
from inference.orchestrator import craf


def cfg_with(**extra):
    cfg = load_config()
    for k, v in extra.items():
        cfg.with_override(k, v)
    return cfg


def pred(name="spectral", score=0.8, soft=None, applicable_to="generated_image", status="ok"):
    return PredicateOut(name=name, score_raw=score, soft=soft, density=0.3,
                        applicable_to=applicable_to, status=status)


class TestGeneratedSources(unittest.TestCase):
    def test_uncalibrated_is_report_only(self):
        srcs = craf._generated_sources([pred()], cfg_with(), (32, 32), spatial_exists=True)
        self.assertEqual(len(srcs), 1)
        self.assertEqual(srcs[0].kind, "gen:spectral")
        self.assertIsNone(srcs[0].meta["fuse_weight"])
        self.assertTrue(srcs[0].meta["report_only"])
        self.assertFalse(srcs[0].meta["calibrated"])
        self.assertIsNone(srcs[0].soft)

    def test_calibrated_but_no_config_weight_is_report_only(self):
        with tempfile.TemporaryDirectory() as td:
            calib.save(calib.CalibTable("spectral", list(np.linspace(0, 1, 51)), "generated_image",
                                        {"n_raw": 51}), td)
            cfg = cfg_with(**{"generated.calib_dir": td})
            srcs = craf._generated_sources([pred()], cfg, (32, 32), spatial_exists=True)
            self.assertTrue(srcs[0].meta["calibrated"])
            self.assertIsNotNone(srcs[0].meta["score_p"])
            self.assertIsNone(srcs[0].meta["fuse_weight"], "配置没给权重就不得擅自融合")

    def test_calibrated_with_weight_fuses(self):
        with tempfile.TemporaryDirectory() as td:
            calib.save(calib.CalibTable("spectral", list(np.linspace(0, 1, 51)), "generated_image",
                                        {"n_raw": 51}), td)
            cfg = cfg_with(**{"generated.calib_dir": td,
                              "generated.predicates.spectral.fuse_weight": 0.6})
            srcs = craf._generated_sources([pred()], cfg, (32, 32), spatial_exists=True)
            self.assertEqual(srcs[0].meta["fuse_weight"], 0.6)
            self.assertFalse(srcs[0].meta["report_only"])
            # 空间判据自带 soft；本用例给的是全局判据且已有空间源 → 不铺整幅图
            self.assertIsNone(srcs[0].soft)

    def test_spatial_predicate_keeps_soft(self):
        soft = np.full((16, 16), 0.5, dtype=np.float32)
        srcs = craf._generated_sources([pred(name="noise", soft=soft, applicable_to="any")],
                                       cfg_with(), (16, 16), spatial_exists=True)
        self.assertEqual(srcs[0].soft.shape, (16, 16))

    def test_global_promoted_only_in_full_image_mode(self):
        with tempfile.TemporaryDirectory() as td:
            calib.save(calib.CalibTable("spectral", list(np.linspace(0, 1, 51)), "generated_image",
                                        {"n_raw": 51}), td)
            cfg = cfg_with(**{"generated.calib_dir": td,
                              "generated.global_as_full_image": True,
                              "generated.predicates.spectral.fuse_weight": 0.6})
            full = craf._generated_sources([pred()], cfg, (20, 20), spatial_exists=False)
            self.assertEqual(full[0].soft.shape, (20, 20))
            self.assertAlmostEqual(float(full[0].soft.mean()), float(full[0].meta["score_p"]), places=5)
            notfull = craf._generated_sources([pred()], cfg, (20, 20), spatial_exists=True)
            self.assertIsNone(notfull[0].soft)

    def test_failed_predicate_dropped(self):
        srcs = craf._generated_sources([pred(status="failed"), pred(status="skipped")],
                                       cfg_with(), (8, 8), spatial_exists=True)
        self.assertEqual(srcs, [])

    def test_run_generated_off_by_default(self):
        cfg = cfg_with()
        self.assertEqual(craf._run_generated(np.zeros((16, 16, 3), dtype=np.uint8), cfg, {}), [])


class TestCapabilitiesExposure(unittest.TestCase):
    def test_capabilities_report_generated(self):
        from inference.orchestrator import router

        caps = router.capabilities(cfg_with())
        gen = caps.get("generated")
        self.assertIsNotNone(gen)
        self.assertFalse(gen["enabled"])
        self.assertEqual(set(gen["predicates"]),
                         {"compress_history", "spectral", "noise", "layout", "recon_error"})
        self.assertTrue(all(v["report_only"] for v in gen["predicates"].values()))

    def test_capabilities_do_not_leak_thresholds(self):
        from inference.orchestrator import router

        caps = router.capabilities(cfg_with())
        text = repr(caps["generated"])
        for leaked in ("peak_k", "psnr_lo", "jpeg_q", "grid_ref", "z_k"):
            self.assertNotIn(leaked, text)


if __name__ == "__main__":
    unittest.main()