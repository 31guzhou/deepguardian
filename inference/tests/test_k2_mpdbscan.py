"""K2 对侧约束密度聚类内核单测（P5；不依赖真实图片，全部合成点集 + 合成纹理灰度）。

覆盖：
1. 两组篡改区（A 圆内点 + 平移 (40,0)；B 另一圆 + 远处平移且旋转 30°）→ ok、簇数 ≥2、
   掩膜面积 >0、params_used 的 r_ratio/min_pts/eps_alpha 等于 config 实参；
2. 单组点 → 簇数 ≥1 且不抛；空 pairs / 关键点不足 → available False；
3. 同入参跑两次 clusters 的 bbox 完全一致（确定性）。
"""
from __future__ import annotations

import math
import unittest

import numpy as np

from inference.channels.traditional.kernels import get as get_kernel
from inference.channels.traditional.kernels.base import KernelContext
from inference.dgcommon.config import load_config
from inference.dgcommon.types import Keypoint, MatchPair

SHAPE = (800, 1100)


class Cfg:
    """点路径配置替身（复制 DG/config，避免测试改动真实配置）。"""

    def __init__(self, data=None):
        self._data = data if data is not None else load_config().as_dict()

    def get(self, dotted, default=None):
        node = self._data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return default if node is None else node


def _circle(cx, cy, r, n):
    return [
        (float(cx + r * math.cos(2.0 * math.pi * i / n)), float(cy + r * math.sin(2.0 * math.pi * i / n)))
        for i in range(n)
    ]


def _rot_shift(xy, center, deg, shift):
    th = math.radians(float(deg))
    c, s = math.cos(th), math.sin(th)
    dx, dy = float(xy[0]) - float(center[0]), float(xy[1]) - float(center[1])
    return (
        float(center[0] + c * dx - s * dy + shift[0]),
        float(center[1] + s * dx + c * dy + shift[1]),
    )


def _make_ctx(cfg, groups=None):
    """两组篡改区：A 圆内点 + 平移 (40,0)；B 另一圆 + 平移到远处且旋转 30°。"""
    if groups is None:
        groups = [
            {"center": (150.0, 200.0), "r": 45.0, "n": 12, "deg": 0.0, "shift": (40.0, 0.0)},
            {"center": (700.0, 550.0), "r": 60.0, "n": 12, "deg": 30.0, "shift": (250.0, -100.0)},
        ]
    pairs = []
    kps = []
    pid = 0
    for g in groups:
        for x, y in _circle(g["center"][0], g["center"][1], g["r"], g["n"]):
            dst = _rot_shift((x, y), g["center"], g["deg"], g["shift"])
            pairs.append(
                MatchPair(
                    pair_id=pid,
                    layer=0,
                    src_xy=(x, y),
                    dst_xy=dst,
                    dist=10.0 + 0.01 * pid,
                    ratio=0.2,          # < r_ratio=0.37，过式(4)
                    src_scale=2.0,
                    dst_scale=2.0,
                )
            )
            kps.append(Keypoint(x=x, y=y, size=2.0, angle=0.0, layer=0, index=len(kps)))
            kps.append(Keypoint(x=dst[0], y=dst[1], size=2.0, angle=0.0, layer=0, index=len(kps)))
            pid += 1
    # 合成纹理：棋盘周期 4，A 的平移 40 是周期整数倍 → ZNCC 命中；B 旋转 30° → bbox 回退
    h, w = SHAPE
    yy, xx = np.mgrid[0:h, 0:w]
    gray = ((((xx // 4) + (yy // 4)) % 2) * 255).astype(np.uint8)
    ctx = KernelContext(
        pairs=pairs,
        keypoints=kps,
        gray=gray,
        image_shape=SHAPE,
        work_scale=1.0,
        cfg=cfg,
    )
    return ctx


class TestK2MPDBSCAN(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = Cfg()
        cls.kernel = get_kernel("K2")
        assert cls.kernel is not None, "K2 未注册"

    # -- 用例 1：两组篡改区 ----------------------------------------------
    def test_two_regions(self):
        ctx = _make_ctx(self.cfg)
        self.assertTrue(self.kernel.available(ctx))
        res = self.kernel.run(ctx)

        self.assertEqual(res.status, "ok")
        self.assertGreaterEqual(len(res.clusters), 2, "两组篡改区至少应有 2 个簇")
        self.assertIsNotNone(res.mask)
        self.assertEqual(tuple(res.mask.shape), SHAPE)
        self.assertGreater(int(np.count_nonzero(res.mask)), 0, "掩膜面积必须 >0")
        self.assertGreaterEqual(res.score, 0.0)
        self.assertLessEqual(res.score, 1.0)

        used = res.params_used
        for key in ("r_ratio", "min_pts", "eps_alpha"):
            self.assertIn(key, used)
            self.assertEqual(
                used[key],
                self.cfg.get("kernels.mpdbscan." + key),
                "params_used[%s] 必须等于 config 实参" % key,
            )
        self.assertIn("self_defined", used)
        self.assertGreater(used["eps_px"], 0.0)
        self.assertGreaterEqual(used["n_clusters_raw"], 2)
        for c in res.clusters:
            self.assertIsNotNone(c.bbox)
            self.assertEqual(len(c.bbox), 4)
            self.assertEqual(c.kernel_id, "K2")

    # -- 用例 2：单组点 / available 门槛 ---------------------------------
    def test_single_region_and_available(self):
        single = [
            {"center": (150.0, 200.0), "r": 45.0, "n": 12, "deg": 0.0, "shift": (40.0, 0.0)},
        ]
        ctx = _make_ctx(self.cfg, single)
        self.assertTrue(self.kernel.available(ctx))
        res = self.kernel.run(ctx)
        self.assertEqual(res.status, "ok")
        self.assertGreaterEqual(len(res.clusters), 1, "单组点应至少保留 1 簇")
        self.assertTrue(bool(np.asarray(res.mask).any()))

        empty = KernelContext(
            pairs=[],
            keypoints=ctx.keypoints,
            gray=ctx.gray,
            image_shape=SHAPE,
            cfg=self.cfg,
        )
        self.assertFalse(self.kernel.available(empty), "空 pairs 应不可用")
        few = KernelContext(
            pairs=ctx.pairs,
            keypoints=ctx.keypoints[:19],
            gray=ctx.gray,
            image_shape=SHAPE,
            cfg=self.cfg,
        )
        self.assertFalse(self.kernel.available(few), "关键点 <20 应不可用")

    # -- 用例 3：确定性 ---------------------------------------------------
    def test_deterministic_bbox(self):
        res1 = self.kernel.run(_make_ctx(self.cfg))
        res2 = self.kernel.run(_make_ctx(self.cfg))
        self.assertEqual(res1.status, res2.status)
        self.assertEqual(len(res1.clusters), len(res2.clusters))
        b1 = [(tuple(c.bbox), tuple(int(i) for i in c.pair_ids)) for c in res1.clusters]
        b2 = [(tuple(c.bbox), tuple(int(i) for i in c.pair_ids)) for c in res2.clusters]
        self.assertEqual(b1, b2, "同入参两次运行的 bbox/pair_ids 必须完全一致")
        m1 = np.asarray(res1.mask)
        m2 = np.asarray(res2.mask)
        self.assertTrue(np.array_equal(m1, m2), "同入参两次运行的掩膜必须完全一致")


if __name__ == "__main__":
    unittest.main(verbosity=2)
