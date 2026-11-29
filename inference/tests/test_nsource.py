"""N 源仲裁单测（CRAF_DESIGN §3.5）：两源逐位退化 + 三源锚定 + 移除联合判据。"""
from __future__ import annotations

import unittest

import numpy as np

from inference.arbiter.fusion import fuse_masks
from inference.arbiter.nsource import (
    SourceEvidence,
    arbitrate_sources,
    fuse_n,
    removal_joint,
)
from inference.dgcommon.types import DeepEvidence, TraditionalEvidence
from inference.dgcommon.config import load_config
from inference.arbiter.runner import arbitrate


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


def _data(seed=3, n=48):
    rng = np.random.default_rng(seed)
    d = rng.random((n, n)).astype(np.float32)
    t = (rng.random((n, n)) > 0.6).astype(np.float32)
    return d, t


class TestFuseNDegeneration(unittest.TestCase):
    def test_two_source_bit_identical_to_fuse_masks(self):
        """dense 权重恒 1、sparse 权重任意 w 都必须与 B03 的两分支逐像素一致。"""
        d, t = _data()
        for w in (0.0, 0.15, 0.3, 0.49, 0.5, 0.6, 0.8, 1.0):
            p_a, m_a = fuse_masks(d, t, w)
            p_b, m_b = fuse_n([d, t], [1.0, w])
            np.testing.assert_allclose(p_a, p_b, atol=1e-6, err_msg="w=%s" % w)
            self.assertTrue(np.array_equal(m_a, m_b), "w=%s 的二值掩膜不一致" % w)

    def test_union_operator_forces_full_union(self):
        d, t = _data()
        p_union, _ = fuse_n([d, t], [1.0, 0.0], operator="noisy_or_union")
        p_ref, _ = fuse_masks(d, t, 0.9)
        np.testing.assert_allclose(p_union, p_ref, atol=1e-6)

    def test_weak_source_needs_anchor(self):
        """弱源（w<tau）锚定为 0 时必须被完全压制（这正是"传统需深度佐证"的语义）。"""
        d, t = _data()
        zeros = np.zeros_like(d)
        p_weak, _ = fuse_n([zeros, t], [1.0, 0.1])
        np.testing.assert_allclose(p_weak, np.zeros_like(t), atol=1e-6,
                                   err_msg="锚定值为 0 时弱源必须被压制")

    def test_weak_source_takes_effect_with_anchor(self):
        """同一弱源在有锚定时才抬升概率：证明 anchor 项不是空转。"""
        d = np.full((8, 8), 0.5, dtype=np.float32)
        t = np.full((8, 8), 0.4, dtype=np.float32)
        p_anchored, _ = fuse_n([d, t], [1.0, 0.1])
        p_alone, _ = fuse_n([np.zeros_like(d), t], [1.0, 0.1])
        self.assertGreater(float(p_anchored.mean()), float(p_alone.mean()))

    def test_shape_mismatch_raises(self):
        with self.assertRaises(ValueError):
            fuse_n([np.zeros((4, 4)), np.zeros((4, 5))], [1.0, 0.5])


class TestTwoSourceCompatibility(unittest.TestCase):
    def test_arbitrate_sources_equals_runner(self):
        """两源 (dense, sparse) 时仲裁结果必须与既有 B03 路径完全一致。"""
        cfg = Cfg()
        d, t = _data()
        area = int(d.shape[0] * d.shape[1])
        deep = DeepEvidence(soft=d, peak=float(d.max()), pixel_cov_deep=0.3)
        # 与真实传统通道同形：pixel_total 必须给（s2 的 match_density 依赖它）
        trad = TraditionalEvidence(pair_count=25, cluster_area_ratio=0.05,
                                   pixel_total=area, image_shape=list(d.shape),
                                   trad_mask=np.where(t > 0, np.uint8(1), np.uint8(0)))
        ref = arbitrate(deep, trad, cfg, image_shape=d.shape)
        self.assertGreater(float(ref.s2), 0.0, "回归基准本身必须有非零 s2")
        got = arbitrate_sources(
            [SourceEvidence(kind="dense", score=0.5, soft=d, peak=float(d.max()), area_ratio=0.3),
             SourceEvidence(kind="sparse", score=0.3, pair_count=25, area_ratio=0.05,
                            soft=t, mask=t > 0)],
            cfg, image_shape=d.shape)
        np.testing.assert_allclose(ref.p_final, got.p_final, atol=1e-6)
        self.assertTrue(np.array_equal(ref.final_mask, got.final_mask))
        self.assertEqual(ref.stage, got.stage)
        self.assertEqual(ref.w, got.w)
        self.assertEqual(ref.verdict, got.verdict)


class TestRemovalCriterion(unittest.TestCase):
    def test_removal_joint_true(self):
        block = SourceEvidence(kind="block", score=0.8, peak=0.9, area_ratio=0.1,
                               uniform_outside=0.9)
        sparse = SourceEvidence(kind="sparse", score=0.1, pair_count=2)
        self.assertTrue(removal_joint(block, sparse, None, Cfg()))

    def test_removal_joint_false_when_sparse_strong(self):
        block = SourceEvidence(kind="block", score=0.8, peak=0.9, area_ratio=0.1,
                               uniform_outside=0.9)
        sparse = SourceEvidence(kind="sparse", score=0.7, pair_count=80)
        self.assertFalse(removal_joint(block, sparse, None, Cfg()))

    def test_removal_joint_false_when_area_tiny(self):
        block = SourceEvidence(kind="block", score=0.9, peak=0.9, area_ratio=0.0001,
                               uniform_outside=0.9)
        self.assertFalse(removal_joint(block, None, None, Cfg()))


if __name__ == "__main__":
    unittest.main()
