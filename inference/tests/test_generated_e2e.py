"""生成判据族接入 CRAF 的端到端单测：真跑 run_channels + arbitrate（小图，不需要模型权重）。"""
from __future__ import annotations

import tempfile
import unittest

import numpy as np

from inference.channels.generated import calib
from inference.dgcommon.config import load_config
from inference.orchestrator import craf


def cfg_with(**extra):
    cfg = load_config()
    for k, v in extra.items():
        cfg.with_override(k, v)
    return cfg


def doc_image(h=160, w=160, seed=0):
    """白底 + 表格线 + 一块被"重绘"的区域：让 layout/noise 有话说。"""
    rng = np.random.default_rng(seed)
    g = np.full((h, w), 240, dtype=np.uint8)
    for y in range(20, h - 20, 24):
        g[y:y + 2, 12:w - 12] = 40
    for x in range(24, w - 24, 40):
        g[20:h - 20, x:x + 1] = 40
    g[60:84, 60:110] = 246
    g[66:78, 64:104] = np.clip(60 + rng.normal(0, 6, (12, 40)), 0, 255)
    return np.repeat(g[..., None], 3, axis=2)


class TestMaterialGating(unittest.TestCase):
    """材料类型门控：文档判据不得跑自然图像，反之亦然（这是上一轮发现的真缺陷）。"""

    def test_natural_material_skips_layout(self):
        from inference.channels.generated import analyze_all

        cfg = cfg_with(**{"generated.enabled": True})
        outs = {o.name: o for o in analyze_all(doc_image(), cfg, material="natural")}
        self.assertEqual(outs["layout"].status, "skipped")
        self.assertIn("material=natural", " ".join(outs["layout"].notes))
        for name in ("compress_history", "spectral", "noise", "recon_error"):
            self.assertNotEqual(outs[name].status, "skipped", name)

    def test_document_material_skips_generated_only(self):
        from inference.channels.generated import analyze_all

        cfg = cfg_with(**{"generated.enabled": True})
        outs = {o.name: o for o in analyze_all(doc_image(), cfg, material="document")}
        self.assertEqual(outs["spectral"].status, "skipped")      # applicable_to=generated_image
        self.assertEqual(outs["recon_error"].status, "skipped")   # applicable_to=generated_image
        self.assertNotEqual(outs["layout"].status, "skipped")
        self.assertNotEqual(outs["compress_history"].status, "skipped")

    def test_any_material_runs_everything(self):
        from inference.channels.generated import analyze_all

        cfg = cfg_with(**{"generated.enabled": True})
        outs = analyze_all(doc_image(), cfg, material="any")
        self.assertEqual(len(outs), 5)
        self.assertTrue(all(o.status != "skipped" for o in outs), [(o.name, o.status) for o in outs])

    def test_scene_maps_to_material(self):
        from inference.orchestrator.craf import material_from_scene

        self.assertEqual(material_from_scene("financial"), "document")
        self.assertEqual(material_from_scene("ticket"), "document")
        self.assertEqual(material_from_scene("judicial"), "natural")
        self.assertEqual(material_from_scene(""), "natural")


class TestGeneratedEndToEnd(unittest.TestCase):
    def _run(self, cfg, img):
        ev = craf.run_channels(img, cfg)
        arb, trad, extra = craf.arbitrate(ev, None, cfg, "free", img.shape[:2])
        return ev, arb, extra

    def test_disabled_by_default_no_generated(self):
        cfg = cfg_with()
        ev, arb, extra = self._run(cfg, doc_image())
        self.assertEqual(ev.get("generated"), [])
        self.assertEqual(extra.get("generated"), [])
        self.assertEqual(extra.get("generated_report_only"), [])

    def test_enabled_uncalibrated_reports_only(self):
        cfg = cfg_with(**{"generated.enabled": True})
        ev, arb, extra = self._run(cfg, doc_image())
        names = {p["name"] for p in extra.get("generated", [])}
        self.assertTrue({"compress_history", "spectral", "noise", "layout"} <= names, names)
        self.assertEqual(len(extra.get("generated_report_only", [])), len(names))
        for kind in extra["generated_report_only"]:
            self.assertTrue(kind.startswith("gen:"))

    def test_enabled_calibrated_changes_sources(self):
        with tempfile.TemporaryDirectory() as td:
            calib.save(calib.CalibTable("noise", list(np.linspace(0, 1, 41)), "any", {"n_raw": 41}), td)
            cfg = cfg_with(**{"generated.enabled": True, "generated.calib_dir": td,
                              "generated.predicates.noise.fuse_weight": 0.5})
            ev, arb, extra = self._run(cfg, doc_image())
            self.assertIn("gen:noise", extra.get("sources", []))
            self.assertNotIn("gen:noise", extra.get("generated_report_only", []))

    def test_report_dict_is_json_safe(self):
        import json

        cfg = cfg_with(**{"generated.enabled": True})
        ev, arb, extra = self._run(cfg, doc_image())
        json.dumps(extra["generated"])  # 不允许 ndarray


if __name__ == "__main__":
    unittest.main()