"""CRAF 前置/内核/融合单测（CRAF_DESIGN §3.2/§3.3）。"""
from __future__ import annotations

import unittest

import numpy as np

from inference.channels.traditional import unified
from inference.channels.traditional.kernels import base as kbase
from inference.dgcommon.config import load_config
from inference.dgcommon.types import Cluster, KernelResult, Keypoint, MatchPair


class Cfg:
    def __init__(self, overrides=None):
        self._data = load_config().as_dict()
        for key, val in (overrides or {}).items():
            node = self._data
            parts = key.split(".")
            for p in parts[:-1]:
                node = node.setdefault(p, {})
            node[parts[-1]] = val

    def get(self, dotted, default=None):
        node = self._data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return default if node is None else node


def textured(h=192, w=192, seed=5):
    rng = np.random.default_rng(seed)
    base = np.zeros((h, w, 3), np.int16)
    n = rng.normal(0, 1, (h // 2 + 2, w // 2 + 2)).astype(np.float32)
    for dy in range(2):
        for dx in range(2):
            base += np.clip(n[dy:dy + h // 2, dx:dx + w // 2].repeat(2, 0).repeat(2, 1)[:h, :w, None] * 40,
                            -70, 70).astype(np.int16)
    return np.clip(base + 128, 0, 255).astype(np.uint8)


def synthetic_pairs(n=40, dx=24, seed=11):
    rng = np.random.default_rng(seed)
    pairs = []
    for i in range(n):
        x, y = rng.integers(10, 120, 2).tolist()
        pairs.append(MatchPair(pair_id=i, layer=i % 3, src_xy=(float(x), float(y)),
                               dst_xy=(float(x + dx), float(y + dx)), dist=float(40 + i),
                               ratio=float(0.2 + 0.01 * i)))
    return pairs


class TestPrepare(unittest.TestCase):
    @unittest.skipUnless(__import__("importlib").util.find_spec("cv2"), "需要 cv2")
    def test_prepare_builds_context(self):
        cfg = Cfg({"routing.upscale_px": 0, "traditional.s_std": 192})
        ctx, tim = unified.prepare(textured(), cfg)
        self.assertEqual(ctx.image_shape, (192, 192))
        self.assertGreater(len(ctx.keypoints), 0)
        self.assertTrue(all(0 <= kp.x < 192 and 0 <= kp.y < 192 for kp in ctx.keypoints))
        for key in ("n_kp", "pair_count", "coverage", "eigengap", "sigma_ratio", "norm_iqr_ratio"):
            self.assertIn(key, ctx.stats)
        self.assertIn("sift_ms", tim)
        for p in ctx.pairs:
            self.assertGreaterEqual(int(p.pair_id), 0)
            self.assertGreaterEqual(float(p.ratio), 0.0)

    def test_prepare_rejects_bad_image(self):
        with self.assertRaises(ValueError):
            unified.prepare(np.zeros((1, 1, 3), np.uint8), Cfg())


class TestKernels(unittest.TestCase):
    def test_missing_kernel_fails_without_raise(self):
        res = kbase.run_kernel("K9", kbase.KernelContext())
        self.assertEqual(res.status, "failed")

    def test_unknown_kernel_returns_none(self):
        self.assertIsNone(kbase.get("K9"))

    def test_k1_and_k4_run_on_synthetic_pairs(self):
        cfg = Cfg({"routing.upscale_px": 0})
        gray = np.full((192, 192), 128, np.uint8)
        ctx = kbase.KernelContext(pairs=synthetic_pairs(), keypoints=[], gray=gray,
                                  image_shape=(192, 192), work_scale=1.0, cfg=cfg,
                                  stats={"n_kp": 40})
        for kid in ("K1", "K4"):
            if not kbase.has(kid):
                self.skipTest("%s 未落地" % kid)
            res = kbase.run_kernel(kid, ctx)
            self.assertIn(res.status, ("ok", "skipped", "failed"), kid)
            if res.status == "ok":
                self.assertEqual(res.mask.shape, (192, 192))
                self.assertEqual(res.mask.dtype, bool)
                self.assertIn("_status", res.params_used, "params 快照必须带来源标注")

    def test_kernel_params_snapshot_matches_config(self):
        cfg = Cfg({"routing.upscale_px": 0})
        ctx = kbase.KernelContext(pairs=synthetic_pairs(), keypoints=[],
                                  gray=np.full((192, 192), 128, np.uint8),
                                  image_shape=(192, 192), cfg=cfg, stats={})
        res = kbase.run_kernel("K1", ctx)
        self.assertAlmostEqual(res.params_used["rho"], 0.05, places=6)
        self.assertAlmostEqual(res.params_used["r_ratio"], 0.5, places=6)


class TestFusion(unittest.TestCase):
    def test_union_renumbers_and_tags_kernel(self):
        shape = (32, 32)
        c1 = Cluster(cluster_id=3, pair_ids=[0], bbox=[2, 2, 8, 8])
        c2 = Cluster(cluster_id=7, pair_ids=[1], bbox=[16, 16, 6, 6])
        r1 = KernelResult(kernel_id="K1", clusters=[c1], pairs=synthetic_pairs(4),
                          mask=np.zeros(shape, dtype=bool), score=0.2)
        r2 = KernelResult(kernel_id="K3", clusters=[c2], pairs=synthetic_pairs(3),
                          mask=np.zeros(shape, dtype=bool), score=0.3)
        ctx = kbase.KernelContext(image_shape=shape, cfg=Cfg())
        pairs, clusters, mask, score, stats = unified.fuse_kernels([r1, r2], ctx, Cfg())
        self.assertEqual([c.cluster_id for c in clusters], [0, 1])
        self.assertEqual([c.kernel_id for c in clusters], ["K1", "K3"])
        self.assertEqual(mask.dtype, np.uint8)
        self.assertGreater(stats["cluster_count"], 1)

    def test_duplicate_pairs_deduped(self):
        shape = (32, 32)
        pairs = synthetic_pairs(6)
        r1 = KernelResult(kernel_id="K1", pairs=pairs[:4], mask=np.zeros(shape, bool))
        r2 = KernelResult(kernel_id="K3", pairs=pairs[2:], mask=np.zeros(shape, bool))
        ctx = kbase.KernelContext(image_shape=shape, cfg=Cfg())
        fused, _, _, _, stats = unified.fuse_kernels([r1, r2], ctx, Cfg())
        self.assertEqual(len(fused), 6)
        self.assertEqual(len({p.pair_id for p in fused}), 6)


if __name__ == "__main__":
    unittest.main()
