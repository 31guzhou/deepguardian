"""生成判据契约单测（M0）：契约、注册表、归一化、以及"关掉即不变"的 parity。

parity 的意义：AIGC 判据族要改 `arbiter.nsource.arbitrate_sources` 的求和循环，
在 `generated.enabled=false` 时必须逐字段保持既有行为。golden 由
`python scripts/snapshot_golden.py` 生成并入库。
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from inference.arbiter.nsource import SourceEvidence, arbitrate_sources
from inference.channels.generated import PREDICATES, analyze_all, status
from inference.channels.generated import calib
from inference.channels.generated.base import PredicateOut
from inference.dgcommon.config import load_config

GOLDEN = Path(__file__).resolve().parent / "golden" / "generated_parity.json"


def cfg_with(**extra):
    cfg = load_config()
    for k, v in extra.items():
        cfg.with_override(k, v)
    return cfg


def fixed_sources(shape=(24, 24)):
    """确定性证据源：形状/取值全部固定，不依赖模型与随机种子。"""
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    dense = np.clip(1.0 - ((yy - 7.0) ** 2 + (xx - 9.0) ** 2) / 60.0, 0.0, 1.0).astype(np.float32)
    sparse = np.zeros(shape, dtype=np.float32)
    sparse[4:7, 5:9] = 0.83
    sparse[14:17, 16:19] = 0.71
    block = np.zeros(shape, dtype=np.float32)
    block[0:8, 0:8] = 0.62
    block[16:24, 16:24] = 0.44
    return [
        SourceEvidence(kind="dense", score=0.71, density=0.042, soft=dense,
                       mask=dense >= 0.5, peak=0.98, area_ratio=0.042),
        SourceEvidence(kind="sparse", score=0.58, density=0.031, soft=sparse,
                       mask=sparse > 0, pair_count=40, weight_scene=1.0),
        SourceEvidence(kind="block", score=0.63, density=0.111, soft=block,
                       mask=block > 0, peak=0.62, area_ratio=0.111, uniform_outside=0.87),
    ]


def digest(p_final):
    a = np.asarray(p_final, dtype=np.float64)
    return {
        "shape": list(a.shape),
        "sum": round(float(a.sum()), 6),
        "max": round(float(a.max()), 6),
        "mean": round(float(a.mean()), 6),
    }


class TestGeneratedParity(unittest.TestCase):
    def test_three_source_path_unchanged(self):
        self.assertTrue(GOLDEN.exists(), "缺少 golden，先跑 python scripts/snapshot_golden.py")
        golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
        cfg = cfg_with()
        res = arbitrate_sources(fixed_sources(), cfg)
        got = {
            "s1": round(float(res.s1), 6),
            "s2": round(float(res.s2), 6),
            "divergence": round(float(res.divergence), 6),
            "w": round(float(res.w), 6),
            "stage": res.stage,
            "branch": res.branch,
            "need_review": bool(res.need_review),
            "tampered_ratio": round(float(res.tampered_ratio), 6),
            "is_tampered": bool(res.is_tampered),
            "confidence": round(float(res.confidence), 6),
        }
        for k, v in got.items():
            self.assertEqual(v, golden["scalars"][k], "字段 %s 漂移" % k)
        self.assertEqual(digest(res.p_final), golden["p_final"], "p_final 漂移")


class TestGeneratedContract(unittest.TestCase):
    def test_default_off(self):
        cfg = cfg_with()
        self.assertFalse(bool(cfg.get("generated.enabled")))
        self.assertEqual(analyze_all(np.zeros((16, 16, 3), dtype=np.uint8), cfg), [])

    def test_registry_declares_five_predicates(self):
        cfg = cfg_with()
        st = status(cfg)
        self.assertEqual(set(st["predicates"]), set(PREDICATES))
        self.assertEqual(len(PREDICATES), 5)
        for name, item in st["predicates"].items():
            self.assertTrue(item["report_only"], "%s 未标定前必须 report_only" % name)

    def test_uncalibrated_predicate_cannot_fuse(self):
        st = status(cfg_with())
        for name in ("spectral", "compress_history", "noise"):
            self.assertTrue(st["predicates"][name]["report_only"],
                            "%s 无 calib 文件时必须 report_only" % name)
        self.assertIsNone(calib.load("spectral", "./var/does-not-exist"))

    def test_failed_predicate_is_isolated(self):
        out = PredicateOut.failed("spectral", RuntimeError("boom"), "generated_image")
        self.assertEqual(out.status, "failed")
        self.assertIsNone(out.score_p)
        self.assertTrue(out.notes)

    def test_predicate_out_json_safe(self):
        out = PredicateOut(name="noise", score_raw=0.31, soft=np.zeros((4, 4), dtype=np.float32))
        d = out.to_dict()
        json.dumps(d)  # 不允许出现 ndarray
        self.assertFalse(d["has_soft"] is False)


class TestCalibP(unittest.TestCase):
    def test_roundtrip_and_monotone(self):
        import tempfile

        scores = list(np.linspace(0.0, 1.0, 101))
        table = calib.CalibTable("spectral", scores, "generated_image", {"n_raw": 101})
        with tempfile.TemporaryDirectory() as td:
            calib.save(table, td)
            loaded = calib.load("spectral", td)
            self.assertIsNotNone(loaded)
            p_lo = loaded.p(0.05)
            p_hi = loaded.p(0.95)
            self.assertLess(p_lo, p_hi)
            self.assertGreater(p_lo, 0.0)
            self.assertLess(p_hi, 1.0)
            self.assertEqual(loaded.applicable_to, "generated_image")

    def test_missing_table_means_uncalibrated(self):
        self.assertIsNone(calib.load("spectral", "./var/does-not-exist"))
        self.assertIsNone(calib.to_p("spectral", 0.5, "./var/does-not-exist", "generated_image"))

    def test_applicable_to_mismatch_rejected(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            calib.save(calib.CalibTable("layout", [0.1, 0.2], "document", {"n_raw": 2}), td)
            self.assertIsNotNone(calib.to_p("layout", 0.15, td, "document"))
            self.assertIsNone(calib.to_p("layout", 0.15, td, "any"))


if __name__ == "__main__":
    unittest.main()