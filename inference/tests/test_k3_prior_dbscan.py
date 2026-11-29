"""K3 先验密度聚类内核单测（P3；不依赖真实图片，全部合成点集 + 合成纹理灰度）。

覆盖：
1. 两大一小三组点（尺度比 5:1）——小簇不被大簇吞，bbox 中心可区分（半径自校正）；
2. available() 的两个门槛（关键点 <30 / 空 pairs）；
3. 同入参跑两次 bbox 完全一致（确定性）；
4. params_used 的 r_alpha/beta/gamma/min_pts 等于 config 值（实参快照纪律）。
"""
from __future__ import annotations

import unittest

import numpy as np

from inference.channels.traditional.kernels import get as get_kernel
from inference.channels.traditional.kernels.base import KernelContext
from inference.dgcommon.config import load_config
from inference.dgcommon.types import Keypoint, MatchPair

SHAPE = (500, 700)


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


def _grid_points(cx, cy, n, step):
    """n×n 方阵点，中心 (cx, cy)，间距 step（跨度 = (n-1)·step）。"""
    offs = np.arange(n, dtype=np.float64) - (n - 1) / 2.0
    return [(float(cx + ox * step), float(cy + oy * step)) for oy in offs for ox in offs]


def _make_ctx(cfg):
    """两组大区（跨度 30） + 一组小区（跨度 6）= 尺度比 5:1。

    三组都是平移复制（位移 (400,0)）。小区刻意贴近第一组大区的两端（最近点距 ~32px < r1=40），
    因此初始 r1（式(7)=0.1×400）聚类会把大小区并成一个簇；逐簇先验半径（式(9)-(11)）在
    第一次迭代就把小区重新拆出来——这正是固定 Eps 会吞小区、而本内核靠半径自校正的场景。
    """
    h, w = SHAPE
    groups = [
        {"center": (100.0, 100.0), "n": 7, "step": 5.0, "shift": (400.0, 0.0), "small": False},
        {"center": (100.0, 300.0), "n": 7, "step": 5.0, "shift": (400.0, 0.0), "small": False},
        {"center": (145.0, 135.0), "n": 3, "step": 3.0, "shift": (400.0, 0.0), "small": True},
    ]
    pairs = []
    kps = []
    small_ids = set()
    big_ids = set()
    pid = 0
    for g in groups:
        sx, sy = g["shift"]
        for x, y in _grid_points(g["center"][0], g["center"][1], g["n"], g["step"]):
            pairs.append(
                MatchPair(
                    pair_id=pid,
                    layer=0,
                    src_xy=(x, y),
                    dst_xy=(x + sx, y + sy),
                    dist=20.0,
                    ratio=0.4,          # < r_ratio=0.6，过式(4)
                    src_scale=1.0,
                    dst_scale=1.0,
                )
            )
            kps.append(Keypoint(x=x, y=y, size=1.0, angle=0.0, layer=0, index=len(kps)))
            kps.append(Keypoint(x=x + sx, y=y + sy, size=1.0, angle=0.0, layer=0, index=len(kps)))
            (small_ids if g["small"] else big_ids).add(pid)
            pid += 1
    # 合成纹理：棋盘周期 4，位移 400 是周期整数倍 → ZNCC 命中（掩膜走式(17) 而非 bbox 回退）
    yy, xx = np.mgrid[0:h, 0:w]
    gray = ((((xx // 4) + (yy // 4)) % 2) * 255).astype(np.uint8)
    ctx = KernelContext(
        pairs=pairs,
        keypoints=kps,
        gray=gray,
        image_shape=(h, w),
        work_scale=1.0,
        cfg=cfg,
    )
    return ctx, small_ids, big_ids


def _center(cluster):
    x, y, bw, bh = cluster.bbox
    return (float(x) + float(bw) / 2.0, float(y) + float(bh) / 2.0)


class TestK3PriorDBSCAN(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = Cfg()
        cls.kernel = get_kernel("K3")
        assert cls.kernel is not None, "K3 未注册"

    # -- 用例 1：两大一小三组点，小区不被吞 ---------------------------------
    def test_two_large_one_small_survives(self):
        ctx, small_ids, big_ids = _make_ctx(self.cfg)
        self.assertTrue(self.kernel.available(ctx))
        res = self.kernel.run(ctx)

        self.assertEqual(res.status, "ok")
        self.assertGreaterEqual(len(res.clusters), 2, "至少应有 2 个簇")
        self.assertIsNotNone(res.mask)
        self.assertEqual(tuple(res.mask.shape), SHAPE)
        self.assertTrue(bool(res.mask.any()), "总掩膜不能为空")
        self.assertGreaterEqual(res.score, 0.0)
        self.assertLessEqual(res.score, 1.0)

        # 小区必须自成一簇（成员恰好 = 小区的对；不得混入大区对）
        small_cl = [c for c in res.clusters if set(int(i) for i in c.pair_ids) == small_ids]
        self.assertEqual(len(small_cl), 1, "小区应保留为独立簇（不被大区吞并）")
        small = small_cl[0]

        # bbox 中心区分：小区 bbox 中心 = (345, 135)（源 142..148、目标 542..548，y 132..138）
        cx, cy = _center(small)
        self.assertAlmostEqual(cx, 345.0, delta=6.0)
        self.assertAlmostEqual(cy, 135.0, delta=6.0)

        # 半径自校正证据：初始 r1=40px 把大小区并成 2 簇（固定 Eps 失效的场景），
        # 逐簇先验半径迭代后拆成 3 簇；最终小簇独立。
        self.assertEqual(res.params_used["n_init_groups"], 2, "初始 r1 聚类应把小区并入大区（考验半径自校正）")
        self.assertGreaterEqual(res.params_used["fixed_point_iter"], 1)
        self.assertEqual(res.params_used["iterations_run"], 10)

        # 任何簇不得同时包含小区与大区对（即没有被并簇）
        for c in res.clusters:
            ids = set(int(i) for i in c.pair_ids)
            self.assertFalse(ids & small_ids and ids & big_ids, "小簇与大簇被错误合并")

        # 大区簇 bbox 中心与小区中心明显不同（可区分）
        large = [c for c in res.clusters if set(int(i) for i in c.pair_ids) != small_ids]
        self.assertGreaterEqual(len(large), 1)
        for c in large:
            lx, ly = _center(c)
            self.assertGreater(abs(lx - cx) + abs(ly - cy), 50.0)

        # 半径自校正证据：r1 由式(7) 给出 = 0.1×400 = 40px；向量快照必须回填
        self.assertAlmostEqual(res.params_used["r1_px"], 40.0, delta=1e-3)
        self.assertEqual(res.params_used["density_gate"], "degraded")  # n<10000，按式(2) 记 degraded

    # -- 用例 2：available 门槛 -------------------------------------------
    def test_available_thresholds(self):
        ctx, _, _ = _make_ctx(self.cfg)
        self.assertTrue(self.kernel.available(ctx))

        few = KernelContext(
            pairs=ctx.pairs[:5],
            keypoints=ctx.keypoints[:29],
            gray=ctx.gray,
            image_shape=SHAPE,
            cfg=self.cfg,
        )
        self.assertFalse(self.kernel.available(few), "关键点 <30 应不可用")

        no_pairs = KernelContext(
            pairs=[],
            keypoints=ctx.keypoints,
            gray=ctx.gray,
            image_shape=SHAPE,
            cfg=self.cfg,
        )
        self.assertFalse(self.kernel.available(no_pairs), "空 pairs 应不可用")

    # -- 用例 3：确定性 ---------------------------------------------------
    def test_deterministic_bbox(self):
        ctx1, _, _ = _make_ctx(self.cfg)
        res1 = self.kernel.run(ctx1)
        ctx2, _, _ = _make_ctx(self.cfg)
        res2 = self.kernel.run(ctx2)

        self.assertEqual(res1.status, res2.status)
        self.assertEqual(len(res1.clusters), len(res2.clusters))
        b1 = [(tuple(c.bbox), tuple(int(i) for i in c.pair_ids)) for c in res1.clusters]
        b2 = [(tuple(c.bbox), tuple(int(i) for i in c.pair_ids)) for c in res2.clusters]
        self.assertEqual(b1, b2, "同入参两次运行的 bbox/pair_ids 必须完全一致")

    # -- 用例 4：params_used 实参快照 -------------------------------------
    def test_params_used_matches_config(self):
        ctx, _, _ = _make_ctx(self.cfg)
        res = self.kernel.run(ctx)
        used = res.params_used
        for key in ("r_alpha", "beta", "gamma", "min_pts"):
            self.assertEqual(
                used[key],
                self.cfg.get("kernels.prior_dbscan." + key),
                "params_used[%s] 必须等于 config 实参" % key,
            )
        # 自定项必须显式标注
        self.assertIn("self_defined", used)
        self.assertIn("merge_vote", used["self_defined"])
        self.assertEqual(used["merge_vote"], self.cfg.get("kernels.prior_dbscan.merge_vote"))
        self.assertEqual(used["sigma_mode"], self.cfg.get("kernels.prior_dbscan.sigma_mode"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
