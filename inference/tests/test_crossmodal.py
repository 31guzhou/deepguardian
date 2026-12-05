"""跨模态仲裁测试：标定门槛、同族不重复计数、报告态不裁决、冲突转人工、adjudicate 才覆盖。

标定表由 `calib_cross.fit` 用合成分数建（测试内样本量足够），只锁定"机制"，
不断言真实数据上的分位含义（那是标定集的责任，测试不替它背）。
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest

import numpy as np

from inference.arbiter import calib_cross, crossmodal
from inference.dgcommon.config import load_config
from inference.dgcommon.paths import repo_root


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-xm-")
    cfg = load_config()
    cfg.with_override("crossmodal.calib_dir", os.path.join(tmp, "calib"))
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


def _install_tables(cfg, video_p=None, av_p=None, n: int = 80):
    """造两张标定表：分数分布决定 p 的两端（不是真实数据，测试专用）。"""
    for name, spec, applicable in (("video_frames", video_p, "video"), ("av_sync", av_p, "video")):
        if spec is None:
            continue
        low, high = spec
        scores = np.linspace(low, high, n).tolist()
        table = calib_cross.fit(name, scores, applicable_to=applicable,
                                dataset_sha256="test-sha-%s" % name, source="unit-test synthetic",
                                cfg=cfg, synthetic=True)
        calib_cross.save(table, cfg)


class TestCalibGuards(unittest.TestCase):
    def test_fit_rejects_small_sample(self):
        cfg = _cfg()
        with self.assertRaises(ValueError):
            calib_cross.fit("av_sync", [0.1] * 10, applicable_to="video",
                            dataset_sha256="sha", source="x", cfg=cfg)

    def test_fit_rejects_missing_fingerprint(self):
        cfg = _cfg()
        with self.assertRaises(ValueError):
            calib_cross.fit("av_sync", np.linspace(0, 1, 80).tolist(), applicable_to="video",
                            dataset_sha256="", source="x", cfg=cfg)

    def test_unknown_name(self):
        with self.assertRaises(ValueError):
            calib_cross.fit("bogus", [0.1] * 80, applicable_to="any",
                            dataset_sha256="sha", source="x", cfg=_cfg())

    def test_table_without_provenance_is_uncalibrated(self):
        cfg = _cfg()
        from inference.channels.generated.calib import CalibTable, save as gen_save

        bare = CalibTable("av_sync", np.linspace(0, 1, 60).tolist(), applicable_to="video", meta={})
        gen_save(bare, cfg.get("crossmodal.calib_dir"))
        self.assertIsNone(calib_cross.load("av_sync", cfg))
        self.assertIsNone(crossmodal.calib_cross.to_p("av_sync", 0.5, cfg, "video"))


class TestArbitrate(unittest.TestCase):
    def test_single_source(self):
        cfg = _cfg()
        out = crossmodal.arbitrate([crossmodal.Source("text_dup", 0.9, applicable_to="text")], cfg)
        self.assertEqual(out["status"], "single_source")
        self.assertIsNone(out["fused_p"])
        self.assertFalse(out["human_review"])
        self.assertFalse(out["applied"])

    def test_uncalibrated_is_report_only(self):
        cfg = _cfg()
        out = crossmodal.arbitrate([
            crossmodal.Source("video_frames", 0.8, applicable_to="video"),   # image 族
            crossmodal.Source("av_sync", 0.7, applicable_to="video"),        # av 族
        ], cfg)
        self.assertEqual(out["status"], "report_only")
        self.assertIsNone(out["fused_p"])
        self.assertTrue(any("标定" in n for n in out["notes"]))

    def test_same_family_not_double_counted(self):
        cfg = _cfg()
        _install_tables(cfg, video_p=(0.0, 1.0))
        out = crossmodal.arbitrate([
            crossmodal.Source("image_channel", 0.55, applicable_to="video"),
            crossmodal.Source("video_frames", 0.55, applicable_to="video"),
        ], cfg)
        self.assertEqual(out["families"], ["image"])
        self.assertEqual(out["status"], "single_source")  # 同族合并后只剩 1 族，不是 2 票
        self.assertIsNone(out["fused_p"])

    def test_agree_when_both_calibrated(self):
        cfg = _cfg()
        _install_tables(cfg, video_p=(0.0, 1.0), av_p=(0.0, 1.0))
        out = crossmodal.arbitrate([
            crossmodal.Source("video_frames", 0.95, applicable_to="video"),
            crossmodal.Source("av_sync", 0.95, applicable_to="video"),
        ], cfg)
        self.assertEqual(out["status"], "agree")
        self.assertTrue(out["calibrated"])
        self.assertGreater(out["fused_p"], 0.9)
        self.assertEqual(out["verdict_hint"], "fake")
        self.assertFalse(out["applied"])  # report_only 模式不覆盖结论

    def test_conflict_goes_human_review(self):
        cfg = _cfg()
        _install_tables(cfg, video_p=(0.0, 1.0), av_p=(0.0, 1.0))
        out = crossmodal.arbitrate([
            crossmodal.Source("video_frames", 0.05, applicable_to="video"),   # 画面干净
            crossmodal.Source("av_sync", 0.95, applicable_to="video"),        # 唇音不同步
        ], cfg)
        self.assertEqual(out["status"], "conflict")
        self.assertTrue(out["conflict"])
        self.assertTrue(out["human_review"])
        self.assertIsNotNone(out["fused_p"])

    def test_adjudicate_mode_applies(self):
        cfg = _cfg()
        cfg.with_override("crossmodal.mode", "adjudicate")
        _install_tables(cfg, video_p=(0.0, 1.0), av_p=(0.0, 1.0))
        out = crossmodal.arbitrate([
            crossmodal.Source("video_frames", 0.95, applicable_to="video"),
            crossmodal.Source("av_sync", 0.95, applicable_to="video"),
        ], cfg)
        self.assertTrue(out["applied"])
        self.assertEqual(out["verdict_hint"], "fake")

    def test_undetermined_without_scores(self):
        cfg = _cfg()
        out = crossmodal.arbitrate([
            crossmodal.Source("video_frames", None, applicable_to="video"),
            crossmodal.Source("av_sync", None, applicable_to="video"),
        ], cfg)
        self.assertEqual(out["status"], "undetermined")
        self.assertIsNone(out["fused_p"])

    def test_deterministic(self):
        cfg = _cfg()
        _install_tables(cfg, video_p=(0.0, 1.0), av_p=(0.2, 0.8))
        src = [crossmodal.Source("video_frames", 0.7, applicable_to="video"),
               crossmodal.Source("av_sync", 0.4, applicable_to="video")]
        a = crossmodal.arbitrate(src, cfg)
        b = crossmodal.arbitrate(src, cfg)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_status_shape(self):
        cfg = _cfg()
        st = calib_cross.status(cfg)
        self.assertIn("sources", st)
        self.assertEqual(st["min_n"], 50)
        for name in calib_cross.NAMES:
            self.assertIn("calibrated", st["sources"][name])


class TestCalibrateScript(unittest.TestCase):
    def test_fit_from_csv_and_status(self):
        """脚本入口跑通：CSV → 表 → status 显示已标定（用临时配置目录，不碰仓库 var/）。"""
        import csv as _csv
        import sys as _sys
        from pathlib import Path as _Path

        root = str(repo_root())
        if root not in _sys.path:
            _sys.path.insert(0, root)
        from scripts import calibrate_crossmodal as cli

        tmp = tempfile.mkdtemp(prefix="dg-cli-")
        csv_path = os.path.join(tmp, "scores.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as fh:
            writer = _csv.writer(fh)
            writer.writerow(["source", "score_raw"])
            for i in range(60):
                writer.writerow(["av_sync", round(i / 59.0, 6)])

        cfg = _cfg()
        original = cli.load_config
        cli.load_config = lambda: cfg  # 脚本只读配置，这里注入临时标定目录
        try:
            code = cli.main(["fit", "--csv", csv_path, "--name", "av_sync",
                             "--applicable-to", "video", "--source", "unit-test", "--synthetic"])
            self.assertEqual(code, 0)
            self.assertIsNotNone(calib_cross.load("av_sync", cfg))
            self.assertEqual(cli.main(["status"]), 0)
        finally:
            cli.load_config = original


if __name__ == "__main__":
    unittest.main()
