"""CRAF 三通道仲裁单测（dense+sparse+block → N 源；含移除联合判据与证据图谱）。"""
from __future__ import annotations

import unittest

import numpy as np

from inference.dgcommon.config import load_config
from inference.dgcommon.types import (
    BlockEvidence,
    Cluster,
    DeepEvidence,
    DenseEvidence,
    KernelResult,
    QualityPrior,
    SparseEvidence,
)
from inference.orchestrator import craf


def cfg_with(**extra):
    cfg = load_config()
    for key, val in extra.items():
        cfg.with_override(key, val)
    return cfg


SHAPE = (64, 64)


def sparse_ev(area=0.05):
    mask = np.zeros(SHAPE, dtype=np.uint8)
    mask[8:16, 8:16] = 1
    ev = SparseEvidence(status="ok", mask=mask, score=0.3, pair_count=20,
                        keypoint_count=200, selected=["K1", "K3"])
    ev.stats = {"match_density": 0.2}
    ev.kernels = [KernelResult(kernel_id="K1", pairs=[], clusters=[
        Cluster(cluster_id=0, pair_ids=[], bbox=[8, 8, 8, 8], mask=mask[8:16, 8:16] > 0)],
        mask=mask[8:16, 8:16] > 0, score=0.3, params_used={"rho": 0.05})]
    ev.plan = {"mode": "unified", "kernels": ["K1", "K3"], "dense": False, "upscale": False}
    return ev


def block_ev(post_val=0.9, uniform=0.9, area=0.2):
    post = np.full(SHAPE, 0.1, dtype=np.float32)
    post[16:48, 16:48] = post_val
    q = QualityPrior(q1=[8.0] * 15, qf_est=75.0, confidence=0.8, status="ok")
    ev = BlockEvidence(post=post, mask=post >= 0.8, peak=float(post.max()),
                       area_ratio=area, uniform_outside=uniform, score=0.6, quality=q,
                       params_used={"threshold": 0.8})
    return ev


def dense_ev(val=0.4):
    soft = np.full(SHAPE, val, dtype=np.float32)
    return DenseEvidence(soft=soft, mask=soft >= 0.5, peak=float(soft.max()),
                         pixel_cov=float((soft >= 0.5).mean()), score=0.3, variant="chfm")


class TestCrafArbitration(unittest.TestCase):
    def test_three_sources_use_nsource_mode(self):
        cfg = cfg_with(**{"craf.enabled": True})
        ev = {"q": block_ev().quality, "sparse": sparse_ev(), "dense": dense_ev(),
              "block": block_ev(), "plan": {"kernels": ["K1"], "dense": True}}
        arb, trad, extra = craf.arbitrate(ev, None, cfg, "free", SHAPE)
        self.assertEqual(arb.extras["mode"], "nsource")
        self.assertEqual(set(arb.extras["sources"]), {"dense", "sparse", "block"})
        for key in ("dense", "sparse", "block"):
            self.assertIn(key, arb.extras["weights"])
        self.assertEqual(trad.image_shape, list(SHAPE))
        self.assertEqual(extra["plan"]["kernels"], ["K1"])
        graph = extra["evidence_graph"]
        node_ids = {n["id"] for n in graph["nodes"]}
        self.assertTrue({"q", "plan", "verdict"} <= node_ids)
        self.assertTrue(all(n["label"] for n in graph["nodes"]))

    def test_two_sources_degrade_to_b03(self):
        cfg = cfg_with(**{"craf.enabled": True})
        ev = {"q": None, "sparse": sparse_ev(), "dense": dense_ev(), "block": None,
              "plan": {"kernels": ["K1"]}}
        arb, _, _ = craf.arbitrate(ev, None, cfg, "free", SHAPE)
        self.assertEqual(arb.extras["mode"], "b03_two_source")

    def test_removal_joint_triggers_on_block_only_evidence(self):
        cfg = cfg_with(**{"craf.enabled": True})
        weak_sparse = sparse_ev(area=0.0)
        weak_sparse.mask = np.zeros(SHAPE, dtype=np.uint8)
        weak_sparse.score = 0.05
        weak_sparse.pair_count = 0
        ev = {"q": block_ev().quality, "sparse": weak_sparse, "dense": None,
              "block": block_ev(), "plan": {"kernels": ["K3"]}}
        arb, _, _ = craf.arbitrate(ev, None, cfg, "free", SHAPE)
        self.assertTrue(arb.extras["removal_joint"])
        self.assertTrue(arb.is_tampered)

    def test_dense_source_merges_deep_and_chfm(self):
        cfg = cfg_with(**{"craf.enabled": True})
        deep = DeepEvidence(soft=np.full(SHAPE, 0.2, dtype=np.float32), peak=0.2,
                            pixel_cov_deep=0.0)
        ev = {"q": None, "sparse": None, "dense": dense_ev(0.2), "block": None,
              "plan": {}}
        arb, _, extra = craf.arbitrate(ev, deep, cfg, "free", SHAPE)
        self.assertIn("dense", arb.extras["sources"])
        self.assertEqual(extra["sources"], ["dense"])

    def test_no_sources_raises(self):
        with self.assertRaises(ValueError):
            craf.arbitrate({"q": None, "sparse": None, "dense": None, "block": None, "plan": {}},
                           None, cfg_with(), "free", SHAPE)


if __name__ == "__main__":
    unittest.main()
