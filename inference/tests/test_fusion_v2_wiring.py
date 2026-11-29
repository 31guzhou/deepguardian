"""旁路接线的硬约束：默认关闭时逐字节不变；打开时只多一段上报，裁决不动。"""
import unittest

import numpy as np

from inference.arbiter.nsource import SourceEvidence, arbitrate_sources


def _cfg(enabled: bool) -> dict:
    return {
        "fusion_v2.enabled": enabled,
        "fusion_v2.operator": "cauchy",
        "arbiter.tau_weight": 0.5,
        "arbiter.thr_prob": 0.5,
        "arbiter.w_range": [0.15, 0.8],
        "arbiter.w_pairs": [5, 30],
        "arbiter.stage_thresholds": {"consistent": 0.2, "conflict": 0.45},
        "arbiter.block_weight": 0.4,
        "deep.peak_threshold": 0.5,
        "deep.min_area_ratio": 0.001,
    }


def _sources() -> list:
    soft = np.zeros((16, 16), dtype=np.float32)
    soft[4:8, 4:8] = 0.9
    sparse = SourceEvidence(kind="sparse", score=0.3, soft=(soft > 0).astype(np.float32),
                            mask=soft > 0, pair_count=12, status="ok",
                            meta={"keypoint_count": 100})
    block = SourceEvidence(kind="block", score=0.4, soft=soft, mask=soft > 0,
                           peak=0.9, area_ratio=0.25, uniform_outside=0.8, status="ok",
                           meta={"score_p": 0.02})
    gen = SourceEvidence(kind="gen:layout", score=0.8, soft=None, mask=None, status="ok",
                         meta={"score_p": 0.004, "predicate": "layout", "calibrated": True})
    return [sparse, block, gen]


class TestWiring(unittest.TestCase):
    def test_off_is_absent_and_unchanged(self):
        res = arbitrate_sources(_sources(), _cfg(False), image_shape=(16, 16),
                                scene="free", q=None)
        self.assertNotIn("fusion_v2", res.extras)
        self.assertIn("weights", res.extras)
        # 关闭时 extras 不含任何 v2 键（parity 面）
        self.assertFalse(any(str(k).startswith("fusion_v2") for k in res.extras))

    def test_on_reports_without_changing_verdict(self):
        off = arbitrate_sources(_sources(), _cfg(False), image_shape=(16, 16), scene="free", q=None)
        on = arbitrate_sources(_sources(), _cfg(True), image_shape=(16, 16), scene="free", q=None)
        rep = on.extras.get("fusion_v2")
        self.assertIsInstance(rep, dict)
        self.assertEqual(rep["operator"], "cauchy")
        self.assertTrue(0.0 < rep["p"] < 1.0)
        self.assertEqual(sorted(rep["sources"]), ["block", "gen:layout"])
        # 裁决字段逐项不变
        for k in ("is_tampered", "verdict", "stage", "confidence", "tampered_ratio", "w"):
            self.assertEqual(getattr(on, k), getattr(off, k), k)
        self.assertEqual(on.extras["weights"], off.extras["weights"])

    def test_on_with_one_calibrated_source_is_skipped(self):
        srcs = [s for s in _sources() if s.kind != "gen:layout"]
        on = arbitrate_sources(srcs, _cfg(True), image_shape=(16, 16), scene="free", q=None)
        rep = on.extras["fusion_v2"]
        self.assertIn("skipped", rep)     # 只有 1 个已标定 p：不猜

    def test_bad_operator_does_not_break_pipeline(self):
        cfg = _cfg(True)
        cfg["fusion_v2.operator"] = "nonsense"
        on = arbitrate_sources(_sources(), cfg, image_shape=(16, 16), scene="free", q=None)
        self.assertIn("error", on.extras["fusion_v2"])   # 上报失败不影响裁决


if __name__ == "__main__":
    unittest.main()