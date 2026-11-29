# -*- coding: utf-8 -*-
"""评测资产生成器与消融执行器的单测（bench/synth_gen、bench/gen_eval_set、bench/ablation）。"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest

_DG_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _DG_ROOT not in sys.path:
    sys.path.insert(0, _DG_ROOT)

from bench import ablation as abl  # noqa: E402
from bench import gen_eval_set as ges  # noqa: E402
from bench import synth_gen  # noqa: E402

_HAS_CV2 = importlib.util.find_spec("cv2") is not None


def _sha_map(manifest):
    return [(it["id"], it["sha256_img"], it["sha256_gt"]) for it in manifest["items"]]


@unittest.skipUnless(_HAS_CV2, "需要 cv2")
class TestSynthGen(unittest.TestCase):
    def test_quick_set_is_deterministic(self):
        tmp = tempfile.mkdtemp(prefix="dg-synth-")
        try:
            a_sum = synth_gen.generate(tmp, "qa", n_per_combo=1, seed=42, dims=None, quick=True)
            b_sum = synth_gen.generate(tmp, "qa", n_per_combo=1, seed=42, dims=None, quick=True)
            a = json.load(open(a_sum["manifest"], encoding="utf-8"))
            b = json.load(open(b_sum["manifest"], encoding="utf-8"))
            self.assertGreaterEqual(len(a["items"]), 8)
            self.assertEqual(_sha_map(a), _sha_map(b), "同 seed/set 两次生成的 sha256 必须一致")
            for it in a["items"][:3]:
                self.assertTrue(os.path.exists(os.path.join(tmp, "qa", it["image"])))
                self.assertTrue(os.path.exists(os.path.join(tmp, "qa", it["gt"])))
            gt = a["items"][0]["params"]["area"]["gt_ratio"]
            self.assertGreater(float(gt), 0.0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless(_HAS_CV2, "需要 cv2")
class TestGenEvalSet(unittest.TestCase):
    def test_real_base_set_is_deterministic_and_aligned(self):
        tmp = tempfile.mkdtemp(prefix="dg-evalset-")
        try:
            a = ges.generate(tmp, "ra", seed=42, limit=6)
            b = ges.generate(tmp, "ra", seed=42, limit=6)
            self.assertGreaterEqual(len(a["items"]), 4)
            self.assertEqual(_sha_map(a), _sha_map(b), "同 seed/set 两次生成的 sha256 必须一致")
            for it in a["items"]:
                self.assertGreater(it["params"]["area"]["gt_ratio"], 0.0)
                self.assertIn(it["kind"], ("copymove", "splice"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless(_HAS_CV2, "需要 cv2")
class TestAblation(unittest.TestCase):
    def test_run_matrix_writes_schema_and_rows(self):
        tmp = tempfile.mkdtemp(prefix="dg-abl-")
        try:
            ges.generate(tmp, "ra", seed=7, limit=4)
            out_csv = os.path.join(tmp, "abl.csv")
            summary = abl.run_matrix(os.path.join(tmp, "ra"), out_csv, components=["K1"], seed=42)
            self.assertEqual(summary["set_id"], "ra")
            self.assertGreater(summary["rows"], 0)
            with open(out_csv, encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(list(rows[0].keys()),
                             ["run_id", "set_id", "remove_component", "metric", "value", "n", "seed", "note"])
            self.assertTrue(any(r["metric"] == "pixel_F1" for r in rows))
            self.assertTrue(any(r["remove_component"] == "K1" for r in rows))
            # 去掉 K1 必须是真实开关（计划里不再出现 K1）
            self.assertIn("drop_kernels", json.dumps(abl.ABLATION_OVERRIDES["K1"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_condition_of(self):
        p1 = {"compression": {"qf": 95, "passes": 1}, "regions": {"count": 1}}
        p2 = {"compression": {"qf": 20, "passes": 2}, "regions": {"count": 1}}
        p3 = {"compression": {"qf": 95, "passes": 1}, "regions": {"count": 3}}
        self.assertEqual(abl.condition_of(p1), ["clean"])
        self.assertIn("strong_compress", abl.condition_of(p2))
        self.assertIn("multi_region", abl.condition_of(p3))

    def test_unknown_component_raises(self):
        tmp = tempfile.mkdtemp(prefix="dg-abl-")
        try:
            ges.generate(tmp, "ra", seed=7, limit=2)
            with self.assertRaises(ValueError):
                abl.run_matrix(os.path.join(tmp, "ra"), os.path.join(tmp, "x.csv"), components=["K9"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
