"""K5-C 稠密通道单测（P6：CHFM + PatchMatch + DLF；docs/CRAF_DESIGN.md §3.6、§4.5）。

只依赖 numpy / 标准库 / dgcommon：CHFM 基、特征、PatchMatch、DLF 全部纯 numpy 实跑；
analyze 需要缩放（dgcommon.imaging 优先 cv2、PIL 兜底），因此不假设 cv2 存在。
"""
from __future__ import annotations

import unittest

import numpy as np

from inference.channels.dense import analyze, status
from inference.channels.dense import chfm, dlf, patchmatch


class Cfg:
    """点路径配置替身（值取自 config/config.yaml 的 dense.* 段，不读文件避免并行改写污染）。"""

    def __init__(self, data=None):
        self._data = data if data is not None else {
            "dense": {
                "enabled": False,
                "variant": "chfm",
                "work_size": [384, 512],
                "chfm": {"pairs": "s16", "patch": 16, "stride": 8, "norm": "minmax"},
                "pm": {"iters": 5, "exclude_below": 8, "search": "halving",
                       "metric": "l1", "seed": 42},
                "dlf": {"radius": 6, "thr": 300.0},
                "post": {"median_radius": 4, "min_dist": 50, "min_area": 600,
                         "morph": {"k": 3, "dilate": 1}},
            },
            "arbiter": {"s1": {"pixel": 0.6, "peak": 0.4}},
        }

    def get(self, dotted, default=None):
        node = self._data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return default if node is None else node


def smooth_texture(h, w, seed=0, cell=8):
    """纯 numpy 平滑纹理：低分辨率随机块 + 最近邻放大 + 均值模糊。"""
    rng = np.random.default_rng(seed)
    bh, bw = (h + cell - 1) // cell, (w + cell - 1) // cell
    base = rng.integers(0, 256, (bh, bw)).astype(np.float64)
    up = np.kron(base, np.ones((cell, cell)))[:h, :w]
    for _ in range(3):
        p = np.pad(up, 1, mode="edge")
        up = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + p[1:-1, 1:-1]) / 5.0
    return np.clip(up, 0, 255).astype(np.uint8)


class TestChfm(unittest.TestCase):
    def test_build_filters_shape_energy(self):
        filters = chfm.build_filters()
        self.assertEqual(filters.shape, (16, 16, 16))
        self.assertEqual(filters.dtype, np.float64)
        norms = np.linalg.norm(filters.reshape(16, -1), axis=1)
        self.assertTrue(np.allclose(norms, 1.0, atol=1e-12))
        self.assertTrue(np.all(np.isfinite(filters)))

    def test_features_separate_constant_and_texture(self):
        img = np.full((48, 96), 100, dtype=np.uint8)
        img[:, 48:] = smooth_texture(48, 48, seed=1, cell=4)
        feat, pos = chfm.chfm_features(img, chfm.build_filters(), stride=4)
        y, x = pos[:, 0], pos[:, 1]
        const = (x + 16 <= 48) & (y + 16 <= 48)          # 块完全落在常数区
        tex = x >= 48                                     # 块完全落在纹理区
        self.assertGreater(int(const.sum()), 2)
        self.assertGreater(int(tex.sum()), 2)
        norms_c = np.linalg.norm(feat[const], axis=1)
        norms_t = np.linalg.norm(feat[tex], axis=1)
        # 常数块之间特征应完全相同，纹理块之间应有明显差异且能量更高
        self.assertLess(float(np.max(np.std(feat[const], axis=0))), 1e-12)
        self.assertGreater(float(np.median(norms_t)), 1.5 * float(np.median(norms_c)))
        self.assertGreater(float(np.std(norms_t)), 0.0)


class TestPatchMatch(unittest.TestCase):
    def test_recovers_translation_20px(self):
        h = w = 128
        img = smooth_texture(h, w, seed=7, cell=6)
        img[40:80, 60:100] = img[40:80, 40:80]           # 40×40 块整体 +20px 平移
        feat, pos = chfm.chfm_features(img, chfm.build_filters(), stride=1)
        ny = h - 16 + 1
        nx = w - 16 + 1
        off = patchmatch.offsets(feat, (ny, nx), iters=5, exclude_below=8, seed=42)
        self.assertEqual(off.shape, (ny, nx, 2))
        self.assertEqual(off.dtype, np.int32)
        y, x = pos[:, 0], pos[:, 1]
        sel = (y >= 40) & (y <= 60) & (x >= 40) & (x <= 59)   # 源块：应有 +20 匹配
        self.assertGreater(int(sel.sum()), 100)
        sel_off = off[y[sel], x[sel]]
        self.assertLessEqual(abs(float(np.median(sel_off[:, 1])) - 20.0), 3.0)
        self.assertLessEqual(abs(float(np.median(sel_off[:, 0])) - 0.0), 3.0)
        # 初始化排除 <8 的自匹配域应全程保持：不存在 |dy|<8 且 |dx|<8 的偏移
        self.assertEqual(int(np.count_nonzero(
            (np.abs(off[..., 0]) < 8) & (np.abs(off[..., 1]) < 8))), 0)


class TestDlf(unittest.TestCase):
    def test_consistent_field_low_residual(self):
        h, w = 40, 50
        yy, xx = np.mgrid[0:h, 0:w]
        off = np.zeros((h, w, 2), dtype=np.float32)
        off[..., 0] = 0.1 * xx + 2.0
        off[..., 1] = -0.2 * yy + 5.0
        soft = dlf.consistency(off, radius=6, thr=300.0)
        self.assertEqual(soft.shape, (h, w))
        self.assertEqual(soft.dtype, np.float32)
        self.assertLess(float(np.median(soft)), 0.01)

    def test_outlier_region_high_residual(self):
        h, w = 40, 50
        yy, xx = np.mgrid[0:h, 0:w]
        off = np.zeros((h, w, 2), dtype=np.float32)
        off[..., 0] = 0.1 * xx + 2.0
        off[..., 1] = -0.2 * yy + 5.0
        off[20, 25] = (400.0, 400.0)
        soft = dlf.consistency(off, radius=6, thr=300.0)
        self.assertGreater(float(soft[20, 25]), 0.5)


class TestChannel(unittest.TestCase):
    def test_status(self):
        info = status(Cfg())
        self.assertTrue(info["available"])
        self.assertEqual(info["variant"], "chfm")
        self.assertEqual(info["backend"], "numpy")

    def test_analyze_texture_image(self):
        cfg = Cfg()
        img = np.stack([smooth_texture(256, 256, seed=3, cell=8)] * 3, axis=-1)
        ev = analyze(img, cfg)
        self.assertEqual(ev.status, "ok")
        self.assertEqual(ev.variant, "chfm")
        self.assertEqual(ev.soft.shape, (256, 256))
        self.assertEqual(ev.soft.dtype, np.float32)
        self.assertTrue(np.all(ev.soft >= 0.0) and np.all(ev.soft <= 1.0))
        self.assertEqual(ev.mask.shape, (256, 256))
        self.assertEqual(ev.mask.dtype, bool)
        # 工作图只缩不放（放大重采样会破坏"复制块逐像素一致"，见 channel.py 注释）
        self.assertEqual(ev.offset_field.shape, (256, 256, 2))
        self.assertAlmostEqual(ev.peak, float(ev.soft.max()), places=6)
        for key in ("chfm_ms", "pm_ms", "dlf_ms", "post_ms", "total_ms"):
            self.assertIn(key, ev.timings)
        self.assertIn("自定", ev.params_used["chfm_pairs_source"])
        self.assertIn("自定", ev.params_used["pm_iters_source"])
        self.assertGreaterEqual(ev.score, 0.0)
        self.assertLessEqual(ev.score, 1.0)

    def test_analyze_never_raises(self):
        ev = analyze(np.zeros((0, 0, 3), dtype=np.uint8), Cfg())
        self.assertEqual(ev.status, "failed")
        self.assertTrue(ev.notes)


if __name__ == "__main__":
    unittest.main()
