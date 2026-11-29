"""CRAF 主流程接线单测：unified 通道可跑通，legacy 通道行为不变。"""
from __future__ import annotations

import importlib.util
import unittest

import numpy as np

from inference.dgcommon.config import load_config
from inference.dgcommon.types import VERDICTS
from inference.orchestrator.pipeline import analyze_image


def base_cfg(**extra):
    """真实 Config + 单点覆盖（with_override 是仓库既有的测试/联调入口）。"""
    overrides = {
        "deep.backend": "stub",
        "deep.allow_stub": True,
        "craf.enabled": True,
        "routing.upscale_px": 0,
        "traditional.s_std": 384,
        "blocks.enabled": False,
        "dense.enabled": False,
    }
    overrides.update(extra)
    cfg = load_config()
    for key, val in overrides.items():
        cfg.with_override(key, val)
    return cfg


def copymove_image(h=224, w=224, seed=9):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (h // 4 + 2, w // 4 + 2)).astype(np.float32)
    base = np.clip(n.repeat(4, 0).repeat(4, 1)[:h, :w, None] * 40 + 128, 0, 255).astype(np.uint8)
    img = np.repeat(base, 3, axis=2)
    patch = img[30:80, 30:80].copy()
    img[70:120, 90:140] = patch
    return img


def encode(img):
    import cv2

    ok, buf = cv2.imencode(".png", img)
    return buf.tobytes()


@unittest.skipUnless(importlib.util.find_spec("cv2"), "需要 cv2")
class TestPipelineCraf(unittest.TestCase):
    def test_unified_mode_reaches_arbitration(self):
        cfg = base_cfg()
        res = analyze_image(encode(copymove_image()), "smoke.png", cfg, "free", save_evidence=False)
        self.assertEqual(res["metrics"]["craf_mode"], "unified")
        self.assertIn(res["verdict"], VERDICTS)
        craf = res.get("craf") or {}
        self.assertTrue(craf.get("plan"), "必须带路由快照")
        self.assertIn("kernels", craf["plan"])
        self.assertGreaterEqual(len(craf.get("sources") or []), 1)
        graph = craf.get("evidence_graph") or {}
        self.assertGreaterEqual(len(graph.get("nodes") or []), 3)
        self.assertTrue(all("why" in e for e in graph.get("edges") or []))
        # 参数快照可复现：每个跑过的内核都必须回填实参
        for k in craf.get("kernels") or []:
            self.assertTrue(k.get("params_used"), k.get("kernel_id"))

    def test_legacy_mode_unchanged(self):
        cfg = base_cfg(**{"craf.enabled": False})
        res = analyze_image(encode(copymove_image()), "smoke.png", cfg, "free", save_evidence=False)
        self.assertEqual(res["metrics"]["craf_mode"], "legacy")
        self.assertFalse(res.get("craf"), "legacy 路径不得出现 craf 字段内容")
        # legacy 的形状契约不变
        self.assertIn("s1", res["metrics"])
        self.assertIn("stage", res["metrics"])
        self.assertIn("traditional", res)
        self.assertIn("pair_count", res["traditional"])

    def test_unified_keeps_legacy_contract_fields(self):
        cfg = base_cfg()
        res = analyze_image(encode(copymove_image()), "smoke.png", cfg, "free", save_evidence=False)
        for key in ("task_id", "verdict", "is_tampered", "confidence", "metrics",
                    "evidence", "rationale", "traditional", "deep", "image"):
            self.assertIn(key, res, "统一通道不得破坏既有响应字段 %s" % key)
        self.assertIn("pair_count", res["traditional"])
        self.assertIn("cluster_count", res["traditional"])


if __name__ == "__main__":
    unittest.main()
