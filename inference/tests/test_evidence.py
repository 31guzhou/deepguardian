"""证据渲染 / 边界框 / 落盘单测（契约 4.4-4.6；方案 3.4、5.1-5.2）。

本机无 cv2：热力图走 numpy 近似 JET，线图走 numpy 栅格化；测试只断言结构性契约
（尺寸/通道/dtype/归一化/低值透明/确定性），不引用任何方案示例数值。
"""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from inference.dgcommon import imaging
from inference.dgcommon.config import Config, load_config
from inference.dgcommon.errors import DGError
from inference.dgcommon.types import Cluster, DeepEvidence, MatchPair, TraditionalEvidence
from inference.evidence import boxes as boxes_mod
from inference.evidence import files as files_mod
from inference.evidence import render

SHAPE = (48, 64)  # (H, W)


def _deep(peak: float = 0.9, shape=SHAPE) -> DeepEvidence:
    soft = np.zeros(shape, dtype=np.float32)
    soft[8:20, 10:30] = peak
    mask = (soft >= 0.5).astype(np.uint8) * 255
    return DeepEvidence(
        soft=soft, deep_mask=mask, peak=float(soft.max()),
        pixel_cov_deep=float((mask > 0).mean()), max_score=float(soft.max()),
        is_tampered=bool(soft.max() >= 0.5), confidence=round(100.0 * float(soft.max()), 1),
        device="cpu", shape=list(shape),
    )


def _trad(shape=SHAPE) -> TraditionalEvidence:
    mask = np.zeros(shape, dtype=np.uint8)
    mask[8:20, 10:30] = 1
    pairs = [
        MatchPair(pair_id=0, layer=1, src_xy=[12.0, 10.0], dst_xy=[27.0, 18.0], dist=12.0,
                  ratio=0.6, cluster_id=0),
        MatchPair(pair_id=1, layer=1, src_xy=[14.0, 14.0], dst_xy=[29.0, 22.0], dist=14.0,
                  ratio=0.7, cluster_id=1),
    ]
    clusters = [
        Cluster(cluster_id=0, pair_ids=[0], bbox=[10, 8, 20, 12], mask_area=240,
                area_ratio=0.078, zncc_side="both"),
        Cluster(cluster_id=1, pair_ids=[1], bbox=[28, 20, 10, 8], mask_area=80,
                area_ratio=0.026, zncc_side="src"),
    ]
    return TraditionalEvidence(pairs=pairs, clusters=clusters, pair_count=2, cluster_count=2,
                               cluster_area_ratio=0.104, match_density=0.2, trad_mask=mask,
                               status="ok", keypoint_count=100, pair_count_raw=2,
                               pixel_total=shape[0] * shape[1], image_shape=list(shape))


class _Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config()

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="dg_evidence_test_")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def cfg_in_tmp(self):
        raw = self.cfg.as_dict()
        raw.setdefault("app", {})["data_dir"] = str(Path(self.tmpdir) / "var")
        raw["app"]["evidence_dir"] = str(Path(self.tmpdir) / "var" / "evidence")
        return Config(raw, self.cfg.root, self.cfg.source)


class TestCompose(_Case):
    def test_deep_only_keys_sizes_types(self):
        original = np.zeros((SHAPE[0], SHAPE[1], 3), dtype=np.uint8)
        out = render.compose(original, _deep(), None, None, self.cfg)
        self.assertEqual(set(out), {"original", "deep_mask", "deep_heatmap", "deep_overlay"})
        for key, value in out.items():
            self.assertEqual(value.shape[:2], SHAPE, key)
            self.assertEqual(value.dtype, np.uint8, key)
        self.assertEqual(out["original"].ndim, 3)
        self.assertEqual(out["deep_mask"].ndim, 2)
        self.assertEqual(out["deep_heatmap"].ndim, 3)
        self.assertEqual(out["deep_overlay"].ndim, 3)
        self.assertTrue(set(np.unique(out["deep_mask"]).tolist()).issubset({0, 255}))

    def test_with_traditional_six_keys(self):
        original = np.full((SHAPE[0], SHAPE[1], 3), 200, dtype=np.uint8)
        out = render.compose(original, _deep(), _trad(), None, self.cfg)
        self.assertEqual(set(out), {"original", "deep_mask", "deep_heatmap", "deep_overlay",
                                    "trad_mask", "trad_lines"})
        for key, value in out.items():
            self.assertEqual(value.shape[:2], SHAPE, key)
            self.assertEqual(value.dtype, np.uint8, key)
        self.assertEqual(out["trad_mask"].ndim, 2)
        self.assertEqual(out["trad_lines"].ndim, 3)
        self.assertGreater(int((out["trad_lines"] != 200).sum()), 0)  # 线确实画上去了

    def test_p_final_fallback_when_no_deep(self):
        original = np.zeros((SHAPE[0], SHAPE[1], 3), dtype=np.uint8)
        p_final = np.zeros(SHAPE, dtype=np.float32)
        p_final[0:4, 0:4] = 0.8
        out = render.compose(original, None, None, p_final, self.cfg)
        self.assertEqual(out["deep_mask"].ndim, 2)
        self.assertGreater(int((out["deep_mask"] > 0).sum()), 0)

    def test_compose_deterministic(self):
        original = np.zeros((SHAPE[0], SHAPE[1], 3), dtype=np.uint8)
        a = render.compose(original, _deep(), _trad(), None, self.cfg)
        b = render.compose(original, _deep(), _trad(), None, self.cfg)
        for key in a:
            self.assertTrue(np.array_equal(a[key], b[key]), key)

    def test_rejects_empty_image(self):
        with self.assertRaises(DGError):
            render.compose(np.zeros((0, 0, 3), np.uint8), _deep(), None, None, self.cfg)


class TestHeatmapOverlay(_Case):
    def test_heatmap_low_cut_black(self):
        soft = np.zeros(SHAPE, dtype=np.float32)
        soft[4:8, 4:8] = 1.0
        heat = render.heatmap(soft, self.cfg)
        self.assertEqual(heat.shape, (SHAPE[0], SHAPE[1], 3))
        self.assertEqual(heat.dtype, np.uint8)
        self.assertTrue(np.all(heat[soft < 0.05] == 0))
        self.assertGreater(int(heat[5, 5].sum()), 0)

    def test_heatmap_clips_out_of_range(self):
        soft = np.array([[-1.0, 2.0]], dtype=np.float32)
        heat = render.heatmap(soft, self.cfg)
        self.assertEqual(heat.shape, (1, 2, 3))
        self.assertTrue(np.all(heat[0, 0] == 0))  # -1 被 clip 到 0 且 <0.05 -> 黑

    def test_overlay_alpha_and_scope(self):
        original = np.full((SHAPE[0], SHAPE[1], 3), 255, dtype=np.uint8)
        mask = np.zeros(SHAPE, dtype=np.uint8)
        mask[8:20, 10:30] = 255
        over = render.overlay(original, mask, self.cfg)
        self.assertEqual(over.shape, (SHAPE[0], SHAPE[1], 3))
        # 掩膜外不变；掩膜内按 α=0.45 叠红 (220,40,40)
        self.assertTrue(np.all(over[0, 0] == 255))
        expected = np.array([255, 255, 255], np.float32) * 0.55 + np.array([220, 40, 40]) * 0.45
        self.assertTrue(np.allclose(over[10, 15], expected.astype(np.uint8), atol=2))


class TestBoxes(_Case):
    def test_two_components_normalized_and_score(self):
        mask = np.zeros((100, 120), dtype=bool)
        mask[10:20, 10:30] = True
        mask[50:60, 60:80] = True
        score = np.zeros((100, 120), dtype=np.float32)
        score[10:20, 10:30] = 0.8
        score[50:60, 60:80] = 0.2
        boxes = boxes_mod.boxes_from_mask(mask, self.cfg, score)
        self.assertEqual(len(boxes), 2)
        for box in boxes:
            self.assertEqual(set(box), {"x", "y", "w", "h", "score"})
            for key in ("x", "y", "w", "h"):
                self.assertGreaterEqual(box[key], 0.0, key)
                self.assertLessEqual(box[key], 1.0, key)
            self.assertLessEqual(box["x"] + box["w"], 1.0 + 1e-6)
            self.assertLessEqual(box["y"] + box["h"], 1.0 + 1e-6)
            self.assertGreaterEqual(box["score"], 0.0)
            self.assertLessEqual(box["score"], 1.0)
        scores = sorted(box["score"] for box in boxes)
        self.assertAlmostEqual(scores[0], 0.2, places=2)
        self.assertAlmostEqual(scores[1], 0.8, places=2)

    def test_max_boxes_cap(self):
        mask = np.zeros((200, 200), dtype=bool)
        for row in range(5):
            for col in range(5):
                y, x = 8 + 40 * row, 8 + 40 * col
                mask[y:y + 6, x:x + 6] = True
        boxes = boxes_mod.boxes_from_mask(mask, self.cfg)
        self.assertEqual(len(boxes), 20)  # cfg evidence.box_max

    def test_empty_mask(self):
        self.assertEqual(boxes_mod.boxes_from_mask(np.zeros((10, 10), bool), self.cfg), [])


class TestFiles(_Case):
    def test_save_roundtrip_and_metadata(self):
        cfg = self.cfg_in_tmp()
        original = np.zeros((24, 32, 3), dtype=np.uint8)
        original[:, :, 0] = 200   # RGB 红通道
        original[:, :, 1] = 30
        deep_mask = np.zeros((24, 32), dtype=np.uint8)
        deep_mask[6:12, 8:20] = 255
        images = {"original": original, "deep_mask": deep_mask}
        saved = files_mod.save("task-abc123", images, cfg)
        self.assertEqual(set(saved), {"original", "deep_mask"})
        base = Path(cfg.get("app.evidence_dir")) / "task-abc123"
        for name, info in saved.items():
            self.assertEqual(set(info), {"url", "w", "h", "bytes", "sha256"})
            self.assertEqual(info["url"], "/evidence/task-abc123/%s.png" % name)
            self.assertGreater(info["bytes"], 0)
            self.assertEqual(len(info["sha256"]), 64)
            path = base / (name + ".png")
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((saved["original"]["w"], saved["original"]["h"]), (32, 24))
        # RGB 落盘再解码回来应颜色一致（证明 files 的 RGB->BGR 约定正确）
        decoded, _ = imaging.decode_file(str(base / "original.png"))
        self.assertTrue(np.array_equal(decoded[:, :, ::-1], original))

    def test_save_rejects_path_traversal(self):
        cfg = self.cfg_in_tmp()
        images = {"original": np.zeros((4, 4, 3), np.uint8)}
        with self.assertRaises(DGError) as ctx:
            files_mod.save("../evil", images, cfg)
        self.assertEqual(ctx.exception.code, "path_traversal")
        with self.assertRaises(DGError) as ctx2:
            files_mod.save("task-ok", {"../evil": np.zeros((4, 4, 3), np.uint8)}, cfg)
        self.assertEqual(ctx2.exception.code, "path_traversal")


if __name__ == "__main__":
    unittest.main()
