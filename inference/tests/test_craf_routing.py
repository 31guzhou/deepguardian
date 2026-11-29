"""CRAF 路由规则单测（docs/CRAF_DESIGN.md §5，规则 R0-R8）。"""
from __future__ import annotations

import unittest

from inference.dgcommon.config import load_config
from inference.dgcommon.types import QualityPrior
from inference.orchestrator.routing import plan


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


def q(qf=60.0, conf=0.8):
    return QualityPrior(q1=[8.0] * 15, qf_est=qf, confidence=conf, status="ok")


RICH = {"n_kp": 900, "pair_count": 400, "coverage": 0.2, "flat_ratio": 0.05,
        "eigengap": 2, "sigma_ratio": 1.4, "short_side": 1600}


class TestRouting(unittest.TestCase):
    def test_disabled_goes_legacy(self):
        p = plan(q(), RICH, Cfg({"craf.enabled": False}))
        self.assertEqual(p.mode, "legacy")

    def test_conservative_default(self):
        p = plan(None, dict(RICH), Cfg())
        self.assertEqual(p.mode, "unified")
        self.assertEqual(p.kernels, ["K1", "K3"], "无 Q/无统计量时必须等于固定双内核基线")
        self.assertFalse(p.dense)
        self.assertTrue(p.blocks)

    def test_low_confidence_gates_all_q_rules(self):
        # QF=30 本应触发 R5（加 K4），但 confidence 只有 0.2 → 必须全部不生效
        p = plan(q(qf=30.0, conf=0.2), dict(RICH), Cfg())
        self.assertEqual(p.kernels, ["K1", "K3"])
        self.assertEqual(p.degraded_reason, "q_low_conf")
        self.assertFalse(p.dense)
        self.assertNotIn("K4", p.kernels)

    def test_high_compress_adds_k4_and_rlhf(self):
        p = plan(q(qf=30.0, conf=0.9), dict(RICH), Cfg())
        self.assertIn("K4", p.kernels)
        self.assertIn("rlhf", p.filters)
        self.assertAlmostEqual(p.weights_hint["sparse"], 0.9, places=6)

    def test_low_compress_enables_dense(self):
        cfg = Cfg({"dense.enabled": True})
        p = plan(q(qf=92.0, conf=0.9), dict(RICH), cfg)
        self.assertTrue(p.dense)
        self.assertGreater(p.weights_hint["dense"], 1.0)

    def test_multi_region_adds_k2(self):
        st = dict(RICH, eigengap=4)
        p = plan(None, st, Cfg())
        self.assertIn("K2", p.kernels)

    def test_sparse_evidence_reduces_to_k3(self):
        st = dict(RICH, pair_count=5, n_kp=120)
        p = plan(None, st, Cfg())
        self.assertEqual(p.kernels, ["K3"])
        self.assertAlmostEqual(p.weights_hint["sparse"], 0.8)

    def test_flat_region_enables_dense_but_k5_off_guard(self):
        st = dict(RICH, flat_ratio=0.8)
        p = plan(None, st, Cfg({"dense.enabled": False}))
        self.assertFalse(p.dense, "dense.enabled=false 时计划必须被关门规则覆盖")
        self.assertTrue(any(r["rule"] == "K5-OFF" for r in p.reasons))

    def test_reasons_explain_every_hit(self):
        cfg = Cfg({"dense.enabled": True})
        p = plan(q(qf=92.0, conf=0.9), dict(RICH, flat_ratio=0.6), cfg)
        rules = [r["rule"] for r in p.reasons]
        self.assertIn("R1", rules)
        self.assertIn("R6", rules)
        self.assertIn("R7", rules)
        for r in p.reasons:
            self.assertTrue(r["why"], "每条命中规则都必须带 why")


if __name__ == "__main__":
    unittest.main()
