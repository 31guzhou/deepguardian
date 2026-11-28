"""DG/bench 单元测试（unittest，纯 numpy/PIL 可跑；无 cv2/torch 也全绿）。

覆盖：
- GT 形状断言：不等抛 ValueError（禁止静默 resize）；
- CSV 列固定 16 列且顺序不变；
- 网格组合数 = 2×21×10 = 420；
- 合成集确定性（同参数两次 sha256 一致）、GT 与图同尺寸、patch_bbox 内 GT>0；
- 三通道键固定；无依赖路径 status="待核查" 且不抛。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

_DG_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _DG_ROOT not in sys.path:
    sys.path.insert(0, _DG_ROOT)

from bench import eval_channels as ec  # noqa: E402
from bench import scan_arbiter as scan  # noqa: E402
from bench import synthetic as syn  # noqa: E402

EXPECTED_COLUMNS = (
    "image",
    "channel",
    "tp",
    "fp",
    "fn",
    "precision",
    "recall",
    "f1",
    "iou",
    "pred_ratio",
    "gt_ratio",
    "peak",
    "pair_count",
    "fallback",
    "backend",
    "note",
)
TINY_SIZES = {"ideal": (48, 40), "jpeg": (48, 40), "feather": (48, 40)}


def _write_jpeg_pair(root, stem, size_wh, gt_size_wh=None):
    """在 root 下写一张 jpg + 同名 _gt.png（默认 GT 与图同尺寸）。"""
    os.makedirs(root, exist_ok=True)
    width, height = size_wh
    image = np.full((height, width, 3), 128, dtype=np.uint8)
    image_path = os.path.join(root, stem + ".jpg")
    Image.fromarray(image).save(image_path, format="JPEG", quality=90)
    gt_w, gt_h = gt_size_wh or size_wh
    gt = np.zeros((gt_h, gt_w), dtype=np.uint8)
    gt[gt_h // 4 : gt_h // 2, gt_w // 4 : gt_w // 2] = 255
    gt_path = os.path.join(root, stem + "_gt.png")
    Image.fromarray(gt).save(gt_path, format="PNG")
    return image_path, gt_path


def _tree_hashes(root):
    result = {}
    for dirpath, _, filenames in os.walk(root):
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            with open(path, "rb") as fh:
                result[os.path.relpath(path, root).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
    return result


def _no_inference_deps():
    return (not ec.have_torch()) and (not ec.have_cv2())


def _temp_cfg(gt_dir):
    cfg = ec.load_bench_config()
    cfg.with_override("bench.gt_dir", gt_dir)
    return cfg


class TestGtShape(unittest.TestCase):
    def test_mismatch_raises(self):
        with tempfile.TemporaryDirectory() as root:
            image_path, gt_path = _write_jpeg_pair(root, "case", (20, 30), gt_size_wh=(30, 40))
            with self.assertRaises(ValueError):
                ec.assert_gt_shape(image_path, gt_path)

    def test_equal_returns_hw(self):
        with tempfile.TemporaryDirectory() as root:
            image_path, gt_path = _write_jpeg_pair(root, "case", (20, 30))
            self.assertEqual(ec.assert_gt_shape(image_path, gt_path), (30, 20))
            gt = ec.load_gt_mask(gt_path, (30, 20))
            self.assertEqual(gt.shape, (30, 20))
            self.assertEqual(gt.dtype, np.bool_)
            self.assertTrue(gt.any())


class TestColumns(unittest.TestCase):
    def test_csv_columns_fixed(self):
        columns = ec.csv_columns()
        self.assertEqual(len(columns), 16)
        self.assertEqual(tuple(columns), EXPECTED_COLUMNS)
        self.assertEqual(columns[:14], EXPECTED_COLUMNS[:14])
        self.assertEqual(columns[14:], ("backend", "note"))


class TestGrid(unittest.TestCase):
    def test_grid_counts(self):
        self.assertEqual(len(scan.WEIGHTS), 21)
        self.assertEqual(len(scan.THRESHOLDS), 10)
        self.assertEqual(scan.grid_combos(), 420)
        self.assertEqual(scan.grid_combos(2), 2 * 21 * 10)
        self.assertEqual(scan.grid_combos(1), 210)
        self.assertEqual(scan.grid_combos(4), 840)

    def test_grid_range(self):
        self.assertAlmostEqual(scan.WEIGHTS[0], 0.15, places=6)
        self.assertAlmostEqual(scan.WEIGHTS[-1], 0.80, places=6)
        self.assertAlmostEqual(scan.THRESHOLDS[0], 0.30, places=6)
        self.assertAlmostEqual(scan.THRESHOLDS[-1], 0.75, places=6)
        steps = {round(scan.WEIGHTS[i + 1] - scan.WEIGHTS[i], 6) for i in range(len(scan.WEIGHTS) - 1)}
        self.assertEqual(steps, {0.0325})

    def test_operator_family(self):
        self.assertEqual(tuple(scan.OPERATORS), ("noisy_or_2d", "noisy_or_union"))
        self.assertEqual(scan.parse_operators(None), ["noisy_or_2d", "noisy_or_union"])
        with self.assertRaises(ValueError):
            scan.parse_operators("weighted_mean")


class TestChannels(unittest.TestCase):
    def test_channel_keys(self):
        self.assertEqual(ec.CHANNELS, ("deep_only", "trad_only", "fused"))


class TestSynthetic(unittest.TestCase):
    def test_deterministic_same_sha256(self):
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            entries_left = syn.generate_set(os.path.join(left, "run"), limit=2, sizes=TINY_SIZES)
            entries_right = syn.generate_set(os.path.join(right, "run"), limit=2, sizes=TINY_SIZES)
            self.assertEqual(len(entries_left), 3 * 2)
            self.assertEqual(entries_left, entries_right)
            hashes_left = _tree_hashes(os.path.join(left, "run", "synthetic_set"))
            hashes_right = _tree_hashes(os.path.join(right, "run", "synthetic_set"))
            self.assertEqual(hashes_left, hashes_right)
            self.assertEqual(len(hashes_left), 3 * 2 * 2 + 1)  # 每级 2 图 ×（jpg+gt）+ manifest

    def test_gt_size_and_patch_bbox(self):
        with tempfile.TemporaryDirectory() as root:
            entries = syn.generate_set(os.path.join(root, "run"), limit=2, sizes=TINY_SIZES)
            for entry in entries:
                level_dir = os.path.join(root, "run", "synthetic_set", entry["level"])
                with Image.open(os.path.join(level_dir, entry["id"] + ".jpg")) as image:
                    self.assertEqual(image.size, (entry["w"], entry["h"]))
                with Image.open(os.path.join(level_dir, entry["id"] + "_gt.png")) as gt_image:
                    gt = np.array(gt_image.convert("L"), dtype=np.uint8)
                self.assertEqual(gt.shape, (entry["h"], entry["w"]))
                x, y, width, height = entry["patch_bbox"]
                self.assertTrue(0 <= x and 0 <= y and x + width <= entry["w"] and y + height <= entry["h"])
                self.assertTrue(np.all(gt[y : y + height, x : x + width] > 0))
                self.assertEqual(int((gt > 0).sum()), width * height)

    def test_manifest_fields(self):
        with tempfile.TemporaryDirectory() as root:
            syn.generate_set(os.path.join(root, "run"), limit=1, sizes=TINY_SIZES)
            manifest_path = os.path.join(root, "run", "synthetic_set", "manifest.json")
            with open(manifest_path, encoding="utf-8") as fh:
                entries = json.load(fh)
            self.assertEqual(len(entries), 3)
            for entry in entries:
                self.assertEqual(set(entry), {"level", "id", "h", "w", "patch_bbox", "seed"})


class TestPendingWithoutDeps(unittest.TestCase):
    @unittest.skipUnless(_no_inference_deps(), "本机存在 torch/cv2，走真实路径，不测待核查分支")
    def test_eval_channels_pending_ok(self):
        with tempfile.TemporaryDirectory() as root:
            gt_dir = os.path.join(root, "gt")
            _write_jpeg_pair(gt_dir, "sample", (20, 30))
            out_dir = os.path.join(root, "out")
            result = ec.evaluate(_temp_cfg(gt_dir), out_dir, limit=0, backend="auto")
            self.assertEqual(result["status"], "待核查")
            self.assertTrue(os.path.exists(os.path.join(out_dir, "env.json")))
            with open(result["csv"], encoding="utf-8") as fh:
                lines = [line for line in fh.read().splitlines() if line]
            self.assertEqual(lines[0], ",".join(EXPECTED_COLUMNS))
            self.assertEqual(len(lines), 2)
            self.assertIn("待核查", lines[1])
            env = json.load(open(os.path.join(out_dir, "env.json"), encoding="utf-8"))
            self.assertEqual(env["status"], "待核查")
            self.assertEqual(env["legacy_root"], ec.load_bench_config().get("app.legacy_root"))

    @unittest.skipUnless(_no_inference_deps(), "本机存在 torch/cv2，走真实路径，不测待核查分支")
    def test_scan_pending_ok(self):
        with tempfile.TemporaryDirectory() as root:
            gt_dir = os.path.join(root, "gt")
            _write_jpeg_pair(gt_dir, "sample", (20, 30))
            out_dir = os.path.join(root, "out")
            result = scan.run(_temp_cfg(gt_dir), out_dir, limit=1, operators_text="noisy_or_2d,noisy_or_union")
            self.assertEqual(result["status"], "待核查")
            self.assertEqual(result["rows"], 0)
            self.assertEqual(result["combos"], 420)
            with open(result["json"], encoding="utf-8") as fh:
                payload = json.load(fh)
            self.assertEqual(payload["status"], "待核查")
            self.assertEqual(payload["rows"], [])
            self.assertEqual(payload["operator_count"], 2)
            self.assertEqual(payload["weight_count"], 21)
            self.assertEqual(payload["threshold_count"], 10)
            self.assertEqual(payload["combos"], 420)

    @unittest.skipUnless(_no_inference_deps(), "本机存在 torch/cv2，走真实路径，不测待核查分支")
    def test_synthetic_evaluate_pending_ok(self):
        with tempfile.TemporaryDirectory() as root:
            out_dir = os.path.join(root, "out")
            syn.generate_set(out_dir, limit=1, sizes=TINY_SIZES)
            result = syn.evaluate_set(_temp_cfg(os.path.join(root, "gt")), out_dir)
            self.assertEqual(result["status"], "待核查")
            with open(result["csv"], encoding="utf-8") as fh:
                lines = [line for line in fh.read().splitlines() if line]
            self.assertEqual(lines[0], ",".join(syn.SYNTHETIC_COLUMNS))
            self.assertIn("待核查", lines[1])


if __name__ == "__main__":
    unittest.main()
