"""传统通道单测（方案 3.2 T1-T6；契约 7.4 节自己的模块用例）。

只依赖 numpy/标准库/dgcommon：本机无 cv2，涉及 SIFT 提取的用例按 cv2 可用性 skip；
纯几何函数（分层/匹配/倾向/聚类/RANSAC 兜底/ZNCC/掩膜）全部实跑。
"""
from __future__ import annotations

import copy
import unittest

import numpy as np

from inference.channels.traditional import (
    TIMING_KEYS,
    analyze,
    analyze_stub,
    backend_kind,
    evidence,
    g2nn,
    have_cv2,
    ransac,
    sift,
    spectral,
    status,
    tendency,
    zncc,
)
from inference.dgcommon.config import load_config
from inference.dgcommon.types import Cluster, Keypoint, MatchPair


class Cfg:
    """点路径配置替身（get/覆盖），避免污染 DG/config。"""

    def __init__(self, data=None):
        self._data = data if data is not None else load_config().as_dict()

    def get(self, dotted, default=None):
        node = self._data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return default if node is None else node

    def set(self, dotted, value):
        node = self._data
        parts = dotted.split(".")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
        return self


def make_cfg(**overrides):
    """make_cfg(traditional__backend="stub") -> traditional.backend="stub"。"""
    cfg = Cfg()
    for key, value in overrides.items():
        cfg.set(key.replace("__", "."), value)
    return cfg


def similarity_pairs(n=20, tx=40.0, ty=-20.0, rot=3.0, scale=1.0, layer=0, seed=0, bits=None, start_id=0):
    """按相似变换生成 n 个匹配对（src 随机、dst=相似变换）。"""
    rng = np.random.default_rng(seed)
    src = rng.uniform(30.0, 280.0, size=(n, 2))
    theta = np.deg2rad(rot)
    R = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]]) * scale
    dst = src @ R.T + np.array([tx, ty])
    out = []
    for i, (p, q) in enumerate(zip(src, dst)):
        pair = MatchPair(
            pair_id=int(start_id) + i,
            layer=int(layer),
            src_xy=(float(p[0]), float(p[1])),
            dst_xy=(float(q[0]), float(q[1])),
            dist=float(1.0 + 0.01 * i),
            ratio=0.5,
        )
        if bits is not None:
            pair.tendency_bits = [int(v) for v in bits]
            pair.n_hits = int(sum(bits))
        out.append(pair)
    return out


def outlier_pairs(n=4, seed=3, start_id=30, layer=0):
    """随机错配对（dst 与 src 无一致性）。"""
    rng = np.random.default_rng(seed)
    src = rng.uniform(30.0, 280.0, size=(n, 2))
    dst = rng.uniform(30.0, 280.0, size=(n, 2))
    return [
        MatchPair(
            pair_id=int(start_id) + i,
            layer=int(layer),
            src_xy=(float(src[i, 0]), float(src[i, 1])),
            dst_xy=(float(dst[i, 0]), float(dst[i, 1])),
            dist=float(2.0 + 0.01 * i),
            ratio=0.9,
        )
        for i in range(n)
    ]


class TestG2NN(unittest.TestCase):
    """方案 3.2.3 T2：自匹配排除、反向去重、G2NN 比值停止。"""

    def test_brute_knn_excludes_self(self):
        rng = np.random.default_rng(1)
        base = rng.normal(size=(8, 16)).astype(np.float32)
        desc = np.vstack([base, base])  # 每个点都有一个距离 0 的复制点
        idx, dist = g2nn.brute_knn(desc, k=4)
        self.assertEqual(idx.shape, (16, 4))
        self.assertTrue((idx != np.arange(16)[:, None]).all(), "自匹配必须被排除")
        self.assertAlmostEqual(float(dist[:, 0].max()), 0.0, places=6)
        # 最近邻是复制点而不是自身
        for i in range(8):
            self.assertIn(int(idx[i, 0]), (i, i + 8))
            self.assertTrue(int(idx[i, 0]) != i)

    def test_knn_pairs_no_self_and_no_reverse_duplicate(self):
        rng = np.random.default_rng(2)
        base = rng.normal(size=(8, 16)).astype(np.float32)
        desc = np.vstack([base, base])
        pairs = g2nn.knn_pairs(desc, k=4, cfg=make_cfg())
        self.assertTrue(len(pairs) > 0)
        keys = set()
        for i, j, dist, ratio in pairs:
            self.assertNotEqual(i, j, "不得出现自匹配")
            key = (min(i, j), max(i, j))
            self.assertNotIn(key, keys, "反向重复对只能保留一个")
            keys.add(key)
            self.assertAlmostEqual(float(dist), 0.0, places=6)
        self.assertEqual(len(pairs), 8)

    def test_select_g2nn_ratio_stop(self):
        # 先剥掉首位自匹配 0；1.0/2.5 < 0.5 保留第 1 个，随后 2.5/2.6 停止
        self.assertEqual(g2nn.select_g2nn([0.0, 1.0, 2.5, 2.6, 50.0], 0.5), [0])
        # 1.0/1.8 >= 0.5 立即停止
        self.assertEqual(g2nn.select_g2nn([0.0, 1.0, 1.8, 3.0], 0.5), [])
        # 无自匹配项时按原序列判断，第一个比值 2.0/1.0 不满足即停
        self.assertEqual(g2nn.select_g2nn([2.0, 1.0, 5.0], 0.5), [])
        # exclude_self=False 时首位 0 会作为"近邻"参与（0/1=0 < 0.5），即自匹配被保留
        self.assertEqual(g2nn.select_g2nn([0.0, 1.0, 1.8], 0.5, exclude_self=False), [0])

    def test_truncate_pairs_by_dist(self):
        class P:
            def __init__(self, pid, dist):
                self.pair_id = pid
                self.dist = dist

        pairs = [P(i, float(100 - i)) for i in range(10)]
        kept, truncated = g2nn.truncate_pairs(pairs, max_pairs=4)
        self.assertTrue(truncated)
        self.assertEqual(len(kept), 4)
        self.assertEqual(sorted(p.dist for p in kept), [91.0, 92.0, 93.0, 94.0])
        self.assertEqual([p.pair_id for p in kept], sorted(p.pair_id for p in kept))
        same, truncated2 = g2nn.truncate_pairs(pairs, max_pairs=100)
        self.assertFalse(truncated2)
        self.assertEqual(len(same), 10)


class TestTendency(unittest.TestCase):
    """方案 3.2.4 T3：倾向位串与 rho 过滤、direction_bin 稀疏度过滤。"""

    def test_affine_bits_and_rho_filter(self):
        pairs = similarity_pairs(n=30, seed=11) + outlier_pairs(n=4, seed=12)
        for i, pair in enumerate(pairs):
            pair.pair_id = i
        kept, stats = tendency.filter_pairs(pairs, make_cfg())
        self.assertEqual(stats["mode"], "affine_hypothesis")
        self.assertEqual(stats["n_hypotheses"], 500)  # E01 τ=500
        self.assertEqual(stats["neighbors"], 12)      # E01 w=12
        self.assertEqual(stats["sample_distance"], 200.0)  # E01 D_dis=200
        self.assertEqual(len(kept), 30, "一致匹配对全部保留、4 个错配被剔除")
        self.assertTrue(all(p.pair_id < 30 for p in kept))
        K = float(stats["n_hypotheses"])
        for pair in kept:
            self.assertIn(len(pair.tendency_bits), (int(K),))
            self.assertTrue(set(pair.tendency_bits) <= {0, 1})
            self.assertEqual(sum(pair.tendency_bits), pair.n_hits)
            self.assertGreaterEqual(pair.n_hits / K, 0.5, "rho=0.5 过滤门限")

    def test_rho_one_keeps_only_full_consensus(self):
        pairs = similarity_pairs(n=12, seed=21)
        kept, stats = tendency.filter_pairs(pairs, make_cfg(traditional__tendency__rho=1.0))
        self.assertEqual(stats["n_hypotheses"], 500)
        for pair in kept:
            self.assertEqual(pair.n_hits, stats["n_hypotheses"])

    def test_direction_bin_sparsity(self):
        same = similarity_pairs(n=10, tx=10.0, ty=0.0, rot=0.0, seed=31)
        unique = [MatchPair(pair_id=10, layer=0, src_xy=(50.0, 50.0), dst_xy=(50.0, 140.0), dist=1.0, ratio=0.9)]
        pairs = same + unique
        kept, stats = tendency.filter_pairs(pairs, make_cfg(traditional__tendency__mode="direction_bin"))
        self.assertEqual(stats["mode"], "direction_bin")
        self.assertEqual(len(kept), 10)
        self.assertEqual([p.sparsity_count for p in kept], [10] * 10)
        self.assertEqual(unique[0].sparsity_count, 1, "同格对数 1 < s_min=2 被剔除")


class TestSpectral(unittest.TestCase):
    """方案 3.2.5 T4：两簇可分、<3 对兜底、簇合并。"""

    @staticmethod
    def _two_groups():
        group_a = similarity_pairs(n=20, tx=40.0, ty=-20.0, rot=3.0, seed=41, layer=1, bits=[1, 1, 0, 0, 0])
        group_b = similarity_pairs(n=20, tx=180.0, ty=60.0, rot=-8.0, seed=42, layer=1, bits=[0, 0, 1, 1, 0])
        pairs = group_a + group_b
        for i, pair in enumerate(pairs):
            pair.pair_id = i
        return pairs, set(range(20)), set(range(20, 40))

    def test_two_clusters_separable(self):
        pairs, ids_a, ids_b = self._two_groups()
        clusters, stats = spectral.cluster(pairs, make_cfg())
        self.assertEqual(len(clusters), 2, "两组合成数据应聚成两簇")
        self.assertGreaterEqual(stats["k_eff"], 2, "E01 σ=0.2 更尖锐：预聚类可能多于 2 簇，合并后仍为 2")
        got = [set(c.pair_ids) for c in clusters]
        self.assertIn(ids_a, got, "A 组 20 对应在同一簇内")
        self.assertIn(ids_b, got, "B 组 20 对应在同一簇内")
        self.assertFalse(stats["fallback"])

    def test_fallback_under_three_pairs(self):
        pairs = similarity_pairs(n=2, seed=51)
        clusters, stats = spectral.cluster(pairs, make_cfg())
        self.assertTrue(stats["fallback"])
        self.assertEqual(len(clusters), 1, "<3 对兜底为单簇")
        self.assertTrue(clusters[0].fallback)
        self.assertEqual(sorted(clusters[0].pair_ids), [0, 1])
        self.assertEqual([p.cluster_id for p in pairs], [0, 0])

    def test_merge_clusters_same_affine(self):
        pairs_a = similarity_pairs(n=4, tx=30.0, ty=10.0, rot=2.0, seed=61, start_id=0)
        pairs_b = similarity_pairs(n=4, tx=30.0, ty=10.0, rot=2.0, seed=62, start_id=4)
        by_id = {p.pair_id: p for p in pairs_a + pairs_b}
        clusters = [Cluster(cluster_id=0, pair_ids=[0, 1, 2, 3]), Cluster(cluster_id=1, pair_ids=[4, 5, 6, 7])]
        merged = spectral.merge_clusters(clusters, by_id, make_cfg())
        self.assertEqual(len(merged), 1, "同一仿射的两个簇应合并")
        self.assertEqual(sorted(merged[0].pair_ids), list(range(8)))
        self.assertEqual(sorted(merged[0].merged_from), [0, 1])

    def test_merge_clusters_different_affine(self):
        pairs_a = similarity_pairs(n=4, tx=30.0, ty=10.0, seed=63, start_id=0)
        pairs_b = similarity_pairs(n=4, tx=200.0, ty=-80.0, seed=64, start_id=4)
        by_id = {p.pair_id: p for p in pairs_a + pairs_b}
        clusters = [Cluster(cluster_id=0, pair_ids=[0, 1, 2, 3]), Cluster(cluster_id=1, pair_ids=[4, 5, 6, 7])]
        merged = spectral.merge_clusters(clusters, by_id, make_cfg())
        self.assertEqual(len(merged), 2, "平移差远大于 T_t 不得合并")


class TestRansac(unittest.TestCase):
    """方案 3.2.6 T5：仿射估计与内点（无 cv2 时走 numpy 兜底并标 note）。"""

    def test_estimate_recovers_similarity_and_inliers(self):
        pairs = similarity_pairs(n=20, tx=40.0, ty=-20.0, rot=5.0, seed=71)
        cluster = Cluster(cluster_id=0, pair_ids=[p.pair_id for p in pairs])
        result = ransac.estimate(cluster, pairs, make_cfg())
        self.assertIn(result["backend"], ("cv2", "numpy"))
        self.assertEqual(len(result["inliers"]), 20)
        affine = np.array(result["affine"], dtype=float)
        params = ransac.decompose_affine(affine)
        self.assertAlmostEqual(params["rot"], 5.0, places=3)
        self.assertAlmostEqual(params["scale"], 1.0, places=6)
        self.assertAlmostEqual(params["tx"], 40.0, places=3)
        self.assertAlmostEqual(params["ty"], -20.0, places=3)
        if result["backend"] == "numpy":
            self.assertIn("cv2 缺失", result["note"], "numpy 兜底必须标注待核查")

    def test_estimate_too_few_pairs(self):
        pairs = similarity_pairs(n=1, seed=72)
        cluster = Cluster(cluster_id=0, pair_ids=[pairs[0].pair_id])
        result = ransac.estimate(cluster, pairs, make_cfg())
        self.assertIsNone(result["affine"])
        self.assertEqual(result["inliers"], [])
        self.assertIn("无法估计", result["note"])

    def test_apply_affine_and_invert(self):
        affine = np.array([0.0, -1.0, 10.0, 1.0, 0.0, 20.0])  # 90 度旋转 + 平移
        pts = np.array([[0.0, 0.0], [5.0, 5.0]])
        mapped = ransac.apply_affine(affine, pts)
        inv = ransac.invert_affine(affine)
        back = ransac.apply_affine(inv, mapped)
        self.assertTrue(np.allclose(back, pts, atol=1e-9))


class TestZncc(unittest.TestCase):
    """方案 3.2.6 T5：双向 ZNCC（纯 numpy 实现）。"""

    def test_synthetic_copy_translation(self):
        h, w = 80, 100
        rng = np.random.default_rng(5)
        base = rng.integers(0, 255, size=(h, w), dtype=np.uint8)
        img = base.copy()
        img[20:60, 5:45] = base[20:60, 45:85]  # 把 45..85 列复制到 5..45 列（不重叠）
        src, dst = [], []
        for y in range(24, 61, 4):
            for x in range(49, 86, 4):
                src.append((float(x), float(y)))
                dst.append((float(x - 40), float(y)))
        pairs = [
            MatchPair(pair_id=i, layer=0, src_xy=src[i], dst_xy=dst[i], dist=1.0, ratio=0.5)
            for i in range(len(src))
        ]
        affine = [1.0, 0.0, -40.0, 0.0, 1.0, 0.0]
        res = zncc.score_cluster(img, pairs, affine, make_cfg())
        self.assertEqual(res["mask"].shape, (h, w))
        self.assertEqual(res["mask"].dtype, bool)
        self.assertGreater(res["peak"], 0.9, "复制区域的 NCC 峰值应接近 1")
        self.assertEqual(res["side"], "both", "源侧与目标侧都应命中")
        self.assertGreater(res["area"], 100)
        self.assertTrue(res["mask"][30, 60], "复制区域内部应命中")

    def test_window_ncc_identical_is_one(self):
        rng = np.random.default_rng(6)
        img = rng.integers(0, 255, size=(40, 40), dtype=np.uint8)
        value = zncc.window_ncc(img, img, [1.0, 0.0, 0.0, 0.0, 1.0, 0.0], 20, 20)
        self.assertAlmostEqual(value, 1.0, places=6)
        self.assertEqual(zncc.window_ncc(img, img, None, 0, 0), 0.0, "窗口越界返回 0")


class TestEvidence(unittest.TestCase):
    """方案 3.2.7 T6：簇掩膜并集面积占比、调色板索引、匹配线图。"""

    def test_area_ratio_matches_mask_union(self):
        h, w = 50, 60
        m0 = np.zeros((h, w), dtype=bool)
        m0[10:30, 5:25] = True
        m1 = np.zeros((h, w), dtype=bool)
        m1[20:40, 15:35] = True
        clusters = [
            Cluster(cluster_id=0, pair_ids=[1, 2, 3], bbox=[5, 10, 20, 20]),
            Cluster(cluster_id=1, pair_ids=[4, 5, 6], bbox=[15, 20, 20, 20]),
        ]
        mask = evidence.render_mask(clusters, (h, w), {0: m0, 1: m1})
        stats = evidence.mask_stats(mask, (h, w))
        union = int(np.count_nonzero(m0 | m1))
        self.assertEqual(stats["area"], union, "并集不重复计数")
        self.assertEqual(union, 400 + 400 - 100)
        self.assertEqual(stats["area"], int(np.count_nonzero(mask)))
        self.assertAlmostEqual(stats["ratio"], union / float(h * w), places=12)
        self.assertEqual(mask.dtype, np.uint8)
        self.assertEqual(sorted(np.unique(mask).tolist()), [0, 1, 2])
        self.assertEqual(int(mask[25, 17]), 2, "重叠区按后写入簇取索引")
        summary = evidence.summarize(clusters, [MatchPair(pair_id=1, layer=0, src_xy=(1, 1), dst_xy=(2, 2), dist=1.0, ratio=0.5),
                                               MatchPair(pair_id=4, layer=0, src_xy=(3, 3), dst_xy=(4, 4), dist=1.0, ratio=0.5)],
                                     mask, (h, w), 60.0)
        self.assertEqual(summary["pair_count"], 2)
        self.assertEqual(summary["cluster_count"], 2)
        self.assertAlmostEqual(summary["cluster_area_ratio"], stats["ratio"], places=12)
        self.assertAlmostEqual(summary["match_density"], min(1.0, (2 / (3000 / 1e6)) / 60.0), places=9)

    def test_render_lines_draws_cluster_colored(self):
        h, w = 60, 80
        rng = np.random.default_rng(7)
        original = rng.integers(0, 255, size=(h, w, 3), dtype=np.uint8)
        src = [(12.0, 15.0), (20.0, 30.0), (35.0, 22.0), (50.0, 40.0), (60.0, 18.0)]
        dst = [(x + 10.0, y + 8.0) for x, y in src]
        pairs = [
            MatchPair(pair_id=i, layer=0, src_xy=src[i], dst_xy=dst[i], dist=1.0, ratio=0.5, cluster_id=0)
            for i in range(len(src))
        ]
        clusters = [Cluster(cluster_id=0, pair_ids=[p.pair_id for p in pairs], bbox=[10, 10, 50, 40])]
        lines = evidence.render_lines(original, pairs, clusters)
        self.assertEqual(lines.shape, original.shape)
        self.assertEqual(lines.dtype, np.uint8)
        self.assertGreater(int(np.count_nonzero(lines != original)), 0, "应画出匹配线")

    def test_palette_image_rgb(self):
        mask = np.zeros((10, 12), dtype=np.uint8)
        mask[2:5, 3:6] = 1
        rgb = evidence.palette_image(mask)
        self.assertEqual(rgb.shape, (10, 12, 3))
        self.assertEqual(tuple(int(v) for v in rgb[3, 4]), evidence.PALETTE_RGB[0])


class TestE01Params(unittest.TestCase):
    """D1：E01 参数族落进配置并有可断言行为（500 维倾向向量、可疑区、5×5 ZNCC）。"""

    def test_config_defaults_follow_e01(self):
        cfg = make_cfg()
        self.assertEqual(int(cfg.get("traditional.tendency.k")), 500, "τ=500")
        self.assertEqual(int(cfg.get("traditional.tendency.neighbors")), 12, "w=12")
        self.assertEqual(float(cfg.get("traditional.tendency.sample_distance")), 200.0, "D_dis=200")
        self.assertEqual(float(cfg.get("traditional.tendency.t_res")), 5.0, "Ts=5")
        # JVCI 2026 终版 Φ=0.05；0.5 是早期版本值（CRAF_DESIGN §4.1 已记为口径校正）
        self.assertEqual(float(cfg.get("traditional.tendency.rho")), 0.05, "稀疏阈值 Φ=0.05（终版）")
        self.assertEqual(float(cfg.get("traditional.spectral.sigma")), 0.2, "σ=0.2")
        self.assertEqual(int(cfg.get("traditional.spectral.alpha")), 5, "α=5")
        self.assertEqual(int(cfg.get("traditional.zncc.window")), 5, "5×5 ZNCC")
        self.assertEqual(float(cfg.get("traditional.zncc.threshold")), 0.55, "T_zncc=0.55")
        self.assertEqual(float(cfg.get("traditional.zncc.sigma_factor")), 20.0, "ξ=20")

    def test_bits_are_500_dim_and_deterministic(self):
        pairs_a = similarity_pairs(n=12, seed=101)
        pairs_b = similarity_pairs(n=12, seed=101)
        _, stats_a = tendency.filter_pairs(pairs_a, make_cfg())
        _, stats_b = tendency.filter_pairs(pairs_b, make_cfg())
        self.assertEqual(stats_a["n_hypotheses"], 500)
        self.assertEqual([p.tendency_bits for p in pairs_a], [p.tendency_bits for p in pairs_b],
                         "同输入两次倾向位串必须逐位一致")
        for pair in pairs_a:
            self.assertEqual(len(pair.tendency_bits), stats_a["n_hypotheses"], "每对对应 500 维 0/1 向量")

    def test_patch_window_is_five(self):
        rng = np.random.default_rng(102)
        img = rng.integers(0, 255, size=(40, 40), dtype=np.uint8)
        patches, valid = zncc.patch_matrix(img, np.array([[20.0, 20.0]]), 5)
        self.assertEqual(patches.shape, (1, 25), "5×5 窗口 = 25 像素")
        self.assertTrue(bool(valid[0]))

    def test_suspect_region_subset_of_pair_bbox(self):
        h, w = 100, 120
        rng = np.random.default_rng(103)
        img = rng.integers(0, 255, size=(h, w), dtype=np.uint8)
        pairs = []
        for i in range(9):
            x = 40.0 + (i % 3) * 8.0
            y = 30.0 + (i // 3) * 8.0
            pairs.append(MatchPair(pair_id=i, layer=0, src_xy=(x, y), dst_xy=(x + 20.0, y + 6.0),
                                   dist=1.0, ratio=0.5, src_scale=2.0, dst_scale=2.0))
        res = zncc.score_cluster(img, pairs, None, make_cfg())
        mask = res["mask"]
        ys, xs = np.where(mask)
        bbox = [min(p.src_xy[0] for p in pairs), min(p.src_xy[1] for p in pairs),
                max(p.dst_xy[0] for p in pairs), max(p.dst_xy[1] for p in pairs)]
        if ys.size:
            self.assertGreaterEqual(xs.min(), bbox[0])
            self.assertGreaterEqual(ys.min(), bbox[1])
            self.assertLessEqual(xs.max(), bbox[2])
            self.assertLessEqual(ys.max(), bbox[3])
            self.assertLessEqual(int(res["area"]), (bbox[2] - bbox[0] + 1) * (bbox[3] - bbox[1] + 1))

    def test_threshold_from_config_still_applied(self):
        rng = np.random.default_rng(104)
        img = rng.integers(0, 255, size=(60, 60), dtype=np.uint8)
        pairs = [MatchPair(pair_id=0, layer=0, src_xy=(30.0, 30.0), dst_xy=(30.0, 30.0), dist=1.0, ratio=0.5)]
        res = zncc.score_cluster(img, pairs, None, make_cfg(traditional__zncc__threshold=1.01))
        self.assertEqual(int(res["area"]), 0, "阈值 >1 不得有任何命中像素")


class TestStubBackend(unittest.TestCase):
    """契约第 9 节：stub 确定性、自洽、吞吐字段与待核查标注。"""

    def setUp(self):
        self.cfg = make_cfg(traditional__backend="stub", traditional__allow_stub=True)
        rng = np.random.default_rng(8)
        self.img = rng.integers(0, 255, size=(60, 80, 3), dtype=np.uint8)

    def test_stub_deterministic_and_self_consistent(self):
        ev1 = analyze_stub(self.img, self.cfg)
        ev2 = analyze_stub(self.img, self.cfg)
        self.assertEqual(ev1.status, "ok")
        self.assertEqual(ev1.to_dict(), ev2.to_dict())
        self.assertTrue(np.array_equal(ev1.trad_mask, ev2.trad_mask))
        self.assertEqual([p.to_dict() for p in ev1.pairs], [p.to_dict() for p in ev2.pairs])
        # 自洽：pair_count / cluster_count / mask 面积
        self.assertEqual(ev1.pair_count, len(ev1.pairs))
        self.assertEqual(ev1.pair_count, 18)
        self.assertEqual(ev1.cluster_count, 1)
        self.assertEqual(len(ev1.clusters), 1)
        self.assertEqual(len(ev1.clusters[0].pair_ids), 18)
        mask_area = int(np.count_nonzero(ev1.trad_mask))
        self.assertEqual(mask_area, ev1.clusters[0].mask_area)
        self.assertAlmostEqual(ev1.cluster_area_ratio, mask_area / float(ev1.pixel_total), places=12)
        self.assertEqual(ev1.pixel_total, 60 * 80)
        self.assertEqual(ev1.image_shape, [60, 80])
        self.assertEqual(ev1.trad_mask.shape, (60, 80))
        self.assertEqual(ev1.trad_mask.dtype, np.uint8)
        # timings 全 0、notes 标注 stub
        self.assertEqual(sorted(ev1.timings), sorted(TIMING_KEYS))
        self.assertTrue(all(float(v) == 0.0 for v in ev1.timings.values()))
        self.assertIn("stub_backend=true, 非真实推理（待核查）", ev1.notes)

    def test_stub_rect_geometry_and_backend(self):
        ev = analyze_stub(self.img, self.cfg)
        y0, y1 = int(round(0.35 * 60)), int(round(0.65 * 60))
        x0, x1 = int(round(0.35 * 80)), int(round(0.65 * 80))
        self.assertEqual(sorted(np.unique(ev.trad_mask).tolist()), [0, 1])
        self.assertTrue(bool(ev.trad_mask[y0, x0]))
        self.assertFalse(bool(ev.trad_mask[y0 - 1, x0]))
        self.assertFalse(bool(ev.trad_mask[y0, x1]))
        self.assertEqual(ev.clusters[0].bbox, [x0, y0, x1 - x0, y1 - y0])
        self.assertEqual(backend_kind(self.cfg), "stub")
        self.assertEqual(status(self.cfg)["backend"], "stub")

    def test_analyze_uses_stub_backend(self):
        ev_direct = analyze_stub(self.img, self.cfg)
        timings = {"trad_ms": 0.0}
        ev = analyze(self.img, self.cfg, timings)
        self.assertEqual(ev.to_dict(), ev_direct.to_dict())
        self.assertEqual(timings["trad_ms"], 0.0, "调用方已有键必须保留")
        self.assertEqual(sorted(timings), sorted(list(TIMING_KEYS) + ["trad_ms"]))


class TestAnalyzeSafety(unittest.TestCase):
    """契约 4.3：传统通道异常不得向上抛；无 cv2 时返回 failed。"""

    def test_analyze_bad_images_return_failed(self):
        cfg = make_cfg(traditional__backend="stub", traditional__allow_stub=True)
        for bad in (None, np.zeros((5,), dtype=np.uint8), np.zeros((0, 0, 3), dtype=np.uint8),
                    np.zeros((1, 1, 3), dtype=np.uint8)):
            ev = analyze(bad, cfg)
            self.assertEqual(ev.status, "failed")
            self.assertTrue(ev.notes, "failed 必须带原因 note")
            self.assertEqual(sorted(ev.timings), sorted(TIMING_KEYS))

    def test_analyze_without_cv2_does_not_raise(self):
        if have_cv2():
            self.skipTest("本机已装 cv2，该用例只覆盖无 cv2 分支（待核查）")
        cfg = make_cfg(traditional__backend="cv2")
        rng = np.random.default_rng(9)
        img = rng.integers(0, 255, size=(40, 48, 3), dtype=np.uint8)
        ev = analyze(img, cfg)
        self.assertEqual(ev.status, "failed")
        self.assertTrue(any(("cv2" in n) or ("不可用" in n) for n in ev.notes))
        self.assertEqual(sorted(ev.timings), sorted(TIMING_KEYS))

    def test_status_and_backend_kind_contract(self):
        cfg = make_cfg(traditional__backend="auto", traditional__allow_stub=False)
        info = status(cfg)
        self.assertIn(info["backend"], ("cv2", "stub", "unavailable"))
        self.assertEqual(backend_kind(cfg), "cv2" if have_cv2() else "unavailable")
        stub_cfg = make_cfg(traditional__backend="auto", traditional__allow_stub=True)
        self.assertEqual(backend_kind(stub_cfg), "cv2" if have_cv2() else "stub")


class TestSiftPureNumpy(unittest.TestCase):
    """方案 3.2.2 T1：5x5 灰度分层纯 numpy 部分（方案 9.1）。"""

    def test_bin_layers_formula(self):
        h, w = 40, 40
        gray = np.zeros((h, w), dtype=np.uint8)
        gray[:, :] = 0
        gray[10:15, 10:15] = 255  # 5x5 全白 -> g=255 -> layer=min(12, floor(255/19.69))=12
        gray[20:25, 20:25] = 128  # g=128 -> floor(128/19.69)=6
        kps = [Keypoint(x=12, y=12, size=2.0, angle=0.0, layer=-1),
               Keypoint(x=22, y=22, size=2.0, angle=0.0, layer=-1)]
        sift.bin_layers(gray, kps, levels=13)
        self.assertEqual([kp.layer for kp in kps], [12, 6])
        self.assertEqual(round(256.0 / 13, 2), 19.69)

    @unittest.skipUnless(have_cv2(), "需要 cv2 才能跑 SIFT 提取（待核查）")
    def test_extract_optional(self):
        rng = np.random.default_rng(10)
        img = rng.integers(0, 255, size=(240, 320, 3), dtype=np.uint8)
        kps, scale = sift.extract(img, make_cfg(traditional__s_std=128))
        self.assertGreater(scale, 0.0)
        self.assertTrue(all(0 <= kp.x <= 320 and 0 <= kp.y <= 240 for kp in kps))


if __name__ == "__main__":
    unittest.main()
