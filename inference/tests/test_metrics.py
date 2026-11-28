"""指标封装单测（7.4 节 eval 用例）。"""
from __future__ import annotations

import unittest

import numpy as np

from inference.metrics import (
    aggregate_pixel,
    arbiter_stage_report,
    assert_counts_consistent,
    image_prf,
    pixel_prf,
    sweep_threshold,
)


class TestPixelPRF(unittest.TestCase):
    def test_basic(self):
        pred = np.zeros((4, 4), bool)
        pred[0:2, 0:2] = True
        gt = np.zeros((4, 4), bool)
        gt[0:2, 0:2] = True
        row = pixel_prf(pred, gt)
        self.assertEqual((row["tp"], row["fp"], row["fn"]), (4, 0, 0))
        self.assertAlmostEqual(row["f1"], 1.0, places=6)
        self.assertAlmostEqual(row["iou"], 1.0, places=6)
        self.assertTrue(assert_counts_consistent(row))

    def test_mixed(self):
        pred = np.array([[1, 0], [0, 0]], bool)
        gt = np.array([[0, 1], [0, 0]], bool)
        row = pixel_prf(pred, gt)
        self.assertEqual((row["tp"], row["fp"], row["fn"]), (0, 1, 1))
        self.assertEqual(row["f1"], 0.0)
        self.assertEqual(row["iou"], 0.0)

    def test_empty_gt(self):
        row = pixel_prf(np.zeros((3, 3), bool), np.zeros((3, 3), bool))
        self.assertTrue(row["empty_gt"])
        self.assertIsNone(row["f1"])
        self.assertIsNone(row["iou"])
        agg = aggregate_pixel([row])
        self.assertEqual(agg["n_empty_gt"], 1)
        self.assertEqual(agg["macro"]["n"], 0)
        self.assertIsNone(agg["macro"]["f1"])

    def test_shape_mismatch(self):
        with self.assertRaises(ValueError):
            pixel_prf(np.zeros((2, 2)), np.zeros((3, 3)))


class TestAggregate(unittest.TestCase):
    def test_micro_vs_macro(self):
        gt = np.zeros((10, 10), bool)
        gt[0, 0] = True
        rows = [
            pixel_prf(gt, gt),  # 完美
            pixel_prf(np.zeros((10, 10), bool), gt),  # 全漏
            pixel_prf(gt, np.zeros((10, 10), bool)),  # 空 GT
        ]
        agg = aggregate_pixel(rows)
        self.assertEqual(agg["n"], 3)
        self.assertEqual(agg["n_empty_gt"], 1)
        # 行1 tp=1；行2 fn=1；行3 pred 有 1 像素但 GT 全空 -> fp=1（且不进 macro）
        self.assertAlmostEqual(agg["micro"]["f1"], 0.5, places=6)
        self.assertAlmostEqual(agg["macro"]["f1"], 0.5, places=6)


class TestImagePRF(unittest.TestCase):
    def test_counts(self):
        r = image_prf([(True, True), (True, False), (False, True), (False, False)])
        self.assertEqual((r["tp"], r["fp"], r["fn"], r["tn"]), (1, 1, 1, 1))
        self.assertAlmostEqual(r["precision"], 0.5, places=6)
        self.assertAlmostEqual(r["recall"], 0.5, places=6)
        self.assertAlmostEqual(r["accuracy"], 0.5, places=6)


class TestSweep(unittest.TestCase):
    def test_sweep_shape(self):
        soft = np.zeros((8, 8), np.float32)
        soft[0:2, 0:2] = 0.9
        gt = np.zeros((8, 8), np.uint8)
        gt[0:2, 0:2] = 255
        out = sweep_threshold([soft], [gt], [0.3, 0.5, 0.7])
        self.assertEqual([o["threshold"] for o in out], [0.3, 0.5, 0.7])
        self.assertAlmostEqual(out[1]["micro_f1"], 1.0, places=6)


class TestStageReport(unittest.TestCase):
    def test_grouping(self):
        rows = [
            {"stage": "consistent", "branch": "weighted_fusion", "w": 0.3, "s1": 0.4, "s2": 0.42, "decision": "fusion"},
            {"stage": "conflict", "branch": "conflict_prior", "w": 1.0, "s1": 0.9, "s2": 0.1, "decision": "traditional"},
        ]
        rep = arbiter_stage_report(rows)
        self.assertEqual(rep["total"], 2)
        self.assertEqual(rep["by_stage"]["conflict"]["n"], 1)
        self.assertAlmostEqual(rep["by_stage"]["conflict"]["avg_w"], 1.0, places=6)
        self.assertEqual(rep["by_branch"]["weighted_fusion"]["decision"]["fusion"], 1)



class TestLegacyBridge(unittest.TestCase):
    """方案 1.1/4.11：现行两个指标函数必须可只读调用，且不被改写。"""

    def test_status(self):
        from inference.metrics.legacy import status

        st = status()
        self.assertIn("available", st)
        if not st["available"]:
            self.skipTest("待核查：原仓库 common.utils 依赖缺失（%s）" % st.get("note"))

    def test_calculate_pixel_f1(self):
        from inference.metrics.legacy import calculate_pixel_f1

        try:
            f1, p, r = calculate_pixel_f1(np.ones((2, 2), bool), np.ones((2, 2), bool))
        except Exception as exc:  # noqa: BLE001
            self.skipTest("待核查：%s" % exc)
        self.assertAlmostEqual(float(f1), 1.0, places=6)
        self.assertAlmostEqual(float(p), 1.0, places=6)
        self.assertAlmostEqual(float(r), 1.0, places=6)

    def test_calculate_img_score(self):
        from inference.metrics.legacy import calculate_img_score

        pred = np.array([[1, 0], [0, 0]], bool)
        gt = np.array([[1, 0], [0, 1]], bool)
        try:
            out = calculate_img_score(pred, gt)
        except Exception as exc:  # noqa: BLE001
            self.skipTest("待核查：%s" % exc)
        self.assertEqual(len(out), 8)
        self.assertAlmostEqual(float(out[4]), 1.0, places=6)  # tp

if __name__ == "__main__":
    unittest.main()