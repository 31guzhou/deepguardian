"""深度通道 + 现行资产桥单测（契约 4.1/4.2/4.7；方案 3.1、7.4 节 deep 用例）。

本机无 torch / cv2：真实权重前向一律不跑，只验证
1) 原仓库四项权重与 4 组样例可读且只读（不改原仓库任何文件）；
2) stub 后端确定性、soft/peak/pixel_cov 自洽、notes 显式标待核查；
3) 无 torch 且不允许 stub 时 build_channel 抛 DGError("detector_unavailable")；
4) registry.status 汇总结构稳定、不因 traditional 缺失而失败。
"""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np

from inference.assets import legacy
from inference.channels import deep, registry
from inference.dgcommon.config import Config, load_config
from inference.dgcommon.errors import DGError


def _torch_available() -> bool:
    try:
        return importlib.util.find_spec("torch") is not None
    except (ImportError, ValueError):
        return False


class _Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config()

    def cfg_with(self, **deep_overrides):
        raw = self.cfg.as_dict()
        raw.setdefault("deep", {}).update(deep_overrides)
        return Config(raw, self.cfg.root, self.cfg.source)

    @property
    def stub_cfg(self):
        return self.cfg_with(backend="stub", allow_stub=True)


class TestLegacyAssets(_Case):
    """契约 4.7：legacy_root / weight_path / check_assets。"""

    def test_legacy_root(self):
        root = legacy.legacy_root(self.cfg)
        self.assertTrue(root.is_dir())
        for name in ("app.py", "models", "common"):
            self.assertTrue((root / name).exists(), name)
        self.assertTrue((root / "infer.py").is_file())

    def test_legacy_root_missing_raises(self):
        raw = self.cfg.as_dict()
        raw["app"]["legacy_root"] = str(Path(self.cfg.root) / "__no_such_legacy__")
        bad = Config(raw, self.cfg.root, self.cfg.source)
        with self.assertRaises(DGError) as ctx:
            legacy.legacy_root(bad)
        self.assertEqual(ctx.exception.code, "detector_unavailable")

    def test_weight_path_all_four(self):
        names = ("mvssnet_casia", "resfcn_casia", "mvssnet_defacto", "resfcn_defacto")
        for name in names:
            path = legacy.weight_path(self.cfg, name)
            self.assertTrue(path.is_file(), name)
            self.assertEqual(path.parent.name, "pre_model")
            # 接受带 .pt 的文件名与 pre_model/ 相对路径写法
            self.assertEqual(legacy.weight_path(self.cfg, name + ".pt"), path)
            self.assertEqual(legacy.weight_path(self.cfg, "pre_model/" + name + ".pt"), path)

    def test_weight_meta_sha(self):
        meta = legacy.weight_meta(self.cfg, "mvssnet_casia")
        self.assertTrue(meta["exists"])
        self.assertGreater(meta["bytes"], 0)
        self.assertIsInstance(meta["sha256_8"], str)
        self.assertEqual(len(meta["sha256_8"]), 8)
        self.assertEqual(meta["sha256_8"], legacy.sha256_8(meta["path"]))

    def test_check_assets_real_assets(self):
        report = legacy.check_assets(self.cfg)
        self.assertTrue(report["ok"], report.get("weights_missing"))
        self.assertEqual(report["weights_count"], 4)
        self.assertEqual(report["weights_present"], 4)
        for item in report["weights"]:
            self.assertTrue(item["exists"], item["name"])
            self.assertGreater(item["bytes"], 0, item["name"])  # 断言 >0，不写死 588MB 等数值
            self.assertEqual(len(item["sha256_8"]), 8)
        # 合计字节数 = 实际 stat 求和（不写死 1.57GB）
        self.assertEqual(report["weights_total_bytes"],
                         sum(int(item["bytes"]) for item in report["weights"]))
        self.assertGreater(report["weights_total_bytes"], 0)
        self.assertEqual(report["sample_count"], 4)
        for sample in report["samples"]:
            self.assertTrue(sample["image_exists"], sample["name"])
            self.assertTrue(sample["gt_exists"], sample["name"])
            self.assertGreater(sample["image_bytes"], 0)
            self.assertGreater(sample["gt_bytes"], 0)

    def test_check_assets_is_read_only(self):
        names = ("mvssnet_casia", "resfcn_casia", "mvssnet_defacto", "resfcn_defacto")
        before = {name: legacy.weight_path(self.cfg, name).stat() for name in names}
        legacy.check_assets(self.cfg)
        for name in names:
            after = legacy.weight_path(self.cfg, name).stat()
            self.assertEqual(after.st_size, before[name].st_size, name)
            self.assertEqual(after.st_mtime_ns, before[name].st_mtime_ns, name)

    def test_add_to_sys_path_prepend(self):
        saved = list(sys.path)
        try:
            root = legacy.add_to_sys_path(self.cfg)
            self.assertEqual(sys.path[0], str(root))
        finally:
            sys.path[:] = saved

    @unittest.skipIf(_torch_available(), "torch 可用，本用例只验证缺依赖时的错误码")
    def test_import_legacy_without_torch(self):
        with self.assertRaises(DGError) as ctx:
            legacy.import_legacy("models.mvssnet", self.cfg)
        self.assertEqual(ctx.exception.code, "detector_unavailable")
        with self.assertRaises(DGError):
            legacy.import_legacy("os.path", self.cfg)


class TestStubChannel(_Case):
    """契约第 9 节：stub 必须确定性、自洽、显式标注待核查。"""

    def _image(self, height=48, width=64):
        return np.zeros((height, width, 3), dtype=np.uint8)

    def test_stub_available_and_notes(self):
        channel = deep.build_channel(self.stub_cfg)
        try:
            self.assertTrue(channel.available)
            self.assertEqual(channel.backend, "stub")
            self.assertEqual(channel.device, "cpu")
            evidence = channel.infer(self._image())
            joined = " ".join(evidence.notes)
            self.assertIn("stub_backend=true, 非真实推理（待核查）", joined)
            self.assertIn("aspect_preserved=false", joined)
            self.assertFalse(evidence.aspect_preserved)
            self.assertEqual(evidence.model_ver.get("mvssnet"), "stub")
        finally:
            deep.reset_channel()

    def test_stub_deterministic_pixels(self):
        channel = deep.build_channel(self.stub_cfg)
        first = channel.infer(self._image())
        second = channel.infer(self._image())
        self.assertTrue(np.array_equal(first.soft, second.soft))
        self.assertTrue(np.array_equal(first.deep_mask, second.deep_mask))
        self.assertEqual(first.peak, second.peak)
        self.assertEqual(first.pixel_cov_deep, second.pixel_cov_deep)

    def test_stub_metrics_self_consistent(self):
        channel = deep.build_channel(self.stub_cfg)
        evidence = channel.infer(self._image())
        soft = evidence.soft
        self.assertEqual(soft.dtype, np.float32)
        self.assertEqual(soft.shape, (48, 64))
        self.assertGreaterEqual(float(soft.min()), 0.0)
        self.assertLessEqual(float(soft.max()), 1.0)
        self.assertAlmostEqual(evidence.peak, float(soft.max()), places=6)
        self.assertAlmostEqual(evidence.max_score, evidence.peak, places=6)
        expected_cov = float((evidence.deep_mask > 0).mean())
        self.assertAlmostEqual(evidence.pixel_cov_deep, expected_cov, places=6)
        self.assertTrue(set(np.unique(evidence.deep_mask)).issubset({0, 255}))
        expected_tampered = bool(evidence.peak >= 0.50 and expected_cov >= 0.001)
        self.assertEqual(evidence.is_tampered, expected_tampered)
        expected_conf = round(100.0 * evidence.peak if expected_tampered else 100.0 * (1 - evidence.peak), 1)
        self.assertAlmostEqual(evidence.confidence, expected_conf, places=1)
        self.assertEqual(evidence.timings.keys() >= {"pre", "deep"}, True)

    def test_stub_images(self):
        channel = deep.build_channel(self.stub_cfg)
        evidence = channel.infer(self._image())
        for key in ("deep_mask", "deep_heatmap", "deep_overlay"):
            self.assertIn(key, evidence.images)
            self.assertEqual(evidence.images[key].shape[:2], (48, 64))
            self.assertEqual(evidence.images[key].dtype, np.uint8)
        self.assertEqual(evidence.images["deep_mask"].ndim, 2)
        self.assertEqual(evidence.images["deep_heatmap"].ndim, 3)
        self.assertEqual(evidence.images["deep_overlay"].ndim, 3)

    def test_singleton_and_health(self):
        deep.reset_channel()
        try:
            first = deep.get_channel(self.stub_cfg)
            second = deep.get_channel()
            self.assertIs(first, second)
            info = deep.health()
            self.assertTrue(info["available"])
            self.assertEqual(info["backend"], "stub")
        finally:
            deep.reset_channel()
        empty = deep.health()
        self.assertFalse(empty["available"])
        self.assertEqual(empty["backend"], "unavailable")
        self.assertEqual(empty["detail"], "not_initialised")


class TestUnavailable(_Case):
    """无 torch 且 allow_stub=false 时：available=false 语义由 build_channel 抛错体现。"""

    @unittest.skipIf(_torch_available(), "torch 可用，跳过无 torch 断言")
    def test_build_channel_raises_without_torch(self):
        deep.reset_channel()
        with self.assertRaises(DGError) as ctx:
            deep.build_channel(self.cfg)
        self.assertEqual(ctx.exception.code, "detector_unavailable")
        with self.assertRaises(DGError) as ctx2:
            deep.build_channel(self.cfg_with(backend="torch"))
        self.assertEqual(ctx2.exception.code, "detector_unavailable")

    def test_probe_stub_vs_unavailable(self):
        deep.reset_channel()
        stub = deep.probe(self.stub_cfg)
        self.assertTrue(stub["available"])
        self.assertEqual(stub["backend"], "stub")
        if not _torch_available():
            plain = deep.probe(self.cfg)
            self.assertFalse(plain["available"])
            self.assertEqual(plain["backend"], "unavailable")


class TestRegistry(_Case):
    def test_status_shape(self):
        deep.reset_channel()
        info = registry.status(self.stub_cfg)
        self.assertIsInstance(info, dict)
        self.assertIn("deep", info)
        self.assertIn("traditional", info)
        self.assertEqual(info["deep"]["backend"], "stub")
        self.assertTrue(info["deep"]["available"])
        self.assertIn("backend", info["traditional"])
        self.assertIn("available", info["traditional"])
        self.assertIsInstance(info["traditional"]["backend"], str)
        self.assertIsInstance(info["any_available"], bool)

    def test_status_never_raises(self):
        deep.reset_channel()
        info = registry.status(None)  # 允许 None：内部自行 load_config，失败也不抛
        self.assertIsInstance(info, dict)
        self.assertIn("deep", info)


if __name__ == "__main__":
    unittest.main()
