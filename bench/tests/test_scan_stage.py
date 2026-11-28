"""A-M1 阶段统计（B2）：scan.json 含 stage_summary；无数据时显式 null。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

import numpy as np

_DG_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _DG_ROOT not in sys.path:
    sys.path.insert(0, _DG_ROOT)

from bench import scan_arbiter as scan  # noqa: E402
from inference.dgcommon.config import load_config  # noqa: E402


def _item(peak=0.9, pairs=18, area=0.02):
    soft = np.zeros((32, 32), dtype=np.float32)
    soft[8:16, 8:16] = peak
    trad = np.zeros((32, 32), dtype=np.uint8)
    trad[8:16, 8:16] = 1
    return {"soft": soft, "trad_mask": trad, "pair_count": pairs, "peak": float(soft.max()), "area_ratio": area}


class TestStageSummary(unittest.TestCase):
    def test_groups_by_stage_and_branch(self):
        cfg = load_config()
        summary = scan.stage_summary(cfg, [_item(), _item(peak=0.1, pairs=0, area=0.0)])
        self.assertEqual(summary["total"], 2)
        self.assertEqual(sum(row["n"] for row in summary["by_stage"].values()), 2)
        self.assertEqual(sum(row["n"] for row in summary["by_branch"].values()), 2)
        for row in summary["by_stage"].values():
            self.assertIn("avg_w", row)
            self.assertIn("decision", row)

    def test_pending_payload_has_null_summary(self):
        cfg = load_config()
        out = tempfile.mkdtemp(prefix="dg-stage-")
        scan.write_pending(out, cfg, scan.parse_operators(None), ["a.png"], "待核查：测试")
        with open(os.path.join(out, "scan.json"), encoding="utf-8") as fh:
            payload = json.load(fh)
        self.assertEqual(payload["status"], "待核查")
        self.assertIn("stage_summary", payload)
        self.assertIsNone(payload["stage_summary"])
        self.assertEqual(payload["combos"], 420)


if __name__ == "__main__":
    unittest.main()
