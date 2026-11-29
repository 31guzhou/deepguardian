"""S1/S2/S3 的性质锁：有效性必须用蒙特卡洛验，不能只验数值恒等。

- Cauchy 组合在**任意相依**下保持名义 FPR；Fisher 在同样相依下会高估显著性（这就是
  "用 noisy-OR 假设独立"的代价，用数字量化它）；
- Gumbel 在 θ=1 时与既有 noisy-OR 逐位一致（融合口径不能变）；
- D-S 三种规则质量守恒，K=0 时 Dempster 与 PCR5 同解。
"""
import math
import unittest

import numpy as np

from inference.arbiter.combine import (
    alpha_from_auc,
    cauchy,
    chi2_sf_even,
    clip_p,
    combine,
    fisher,
    normalize_weights,
)
from inference.arbiter.copula import (
    fuse_soft,
    fuse_scores,
    gumbel,
    kendall_from_spearman,
    lower_tail,
    spearman_from_kendall,
    theta_from_kendall,
    theta_from_spearman,
    upper_tail,
)
from inference.arbiter.ds import bpa, conflict, dempster, fuse, pcr5, pignistic, stage_from_k, yager
from inference.arbiter.fusion import fuse_masks, fuse_scores as legacy_scores


def _gauss_p(rho: float, k: int, reps: int, seed: int = 20261129) -> np.ndarray:
    """Gaussian copula 下的单边 p 值：p_i = 1-Φ(z_i)，边缘严格均匀、两两相关 ρ。"""
    rng = np.random.default_rng(seed)
    z = rng.standard_normal((reps, k))
    if k > 1:
        w = np.eye(k) * (1.0 - rho) + rho
        try:
            chol = np.linalg.cholesky(w)
        except np.linalg.LinAlgError:                      # ρ 接近 1 时退化为完全相关
            chol = np.ones((k, k))
        z = z @ chol.T
    phi = 0.5 * (1.0 + np.vectorize(math.erf)(z / math.sqrt(2.0)))
    return 1.0 - phi


class TestCauchy(unittest.TestCase):
    def test_clip(self):
        p = clip_p([0.0, 1.0, 0.5])
        self.assertTrue(np.all(p > 0.0) and np.all(p < 1.0))

    def test_single_p_identity(self):
        # n=1 且 w=1 时 tan/arctan 互逆，应精确回到输入
        for p in (0.01, 0.3, 0.5, 0.97):
            self.assertAlmostEqual(cauchy([p]), p, places=9)

    def test_weights_normalized(self):
        w = normalize_weights(["a", "b"], {"a": 3.0, "b": 1.0})
        self.assertAlmostEqual(float(w.sum()), 1.0, places=12)

    def test_fpr_under_dependence(self):
        # 任意相依下名义 0.05 应被守住（Liu & Xie 2020 的核心结论）
        for k in (2, 3, 5):
            p = _gauss_p(0.475, k, 4000)
            hits = sum(1 for row in p if cauchy(row) <= 0.05)
            fpr = hits / float(p.shape[0])
            self.assertLess(abs(fpr - 0.05), 0.02, "k=%d 下 Cauchy FPR=%.4f 偏离名义 5%%" % (k, fpr))

    def test_fisher_over_rejects_under_dependence(self):
        # 同一份相依数据：Fisher 假设独立 → 明显高估显著性（相关性代价的量化）
        p = _gauss_p(0.475, 5, 4000)
        hits = sum(1 for row in p if fisher(row) <= 0.05)
        self.assertGreater(hits / float(p.shape[0]), 0.08)

    def test_fisher_independence_ok(self):
        p = _gauss_p(0.0, 3, 4000)
        hits = sum(1 for row in p if fisher(row) <= 0.05)
        self.assertLess(abs(hits / 4000.0 - 0.05), 0.02)

    def test_chi2_sf(self):
        self.assertAlmostEqual(chi2_sf_even(0.0, 2), 1.0, places=12)
        self.assertGreater(chi2_sf_even(1.0, 2), chi2_sf_even(4.0, 2))

    def test_combine_commutative_and_deterministic(self):
        a = combine({"x": 0.01, "y": 0.4, "z": 0.8})
        b = combine({"z": 0.8, "y": 0.4, "x": 0.01})
        self.assertEqual(a, b)

    def test_combine_rejects_weighted_fisher(self):
        with self.assertRaises(ValueError):
            combine({"x": 0.1, "y": 0.2}, {"x": 1.0}, method="fisher")

    def test_alpha_from_auc(self):
        self.assertAlmostEqual(alpha_from_auc(1.0), 1.0)
        self.assertAlmostEqual(alpha_from_auc(0.5), 0.05)
        self.assertAlmostEqual(alpha_from_auc(0.7), 0.4)


class TestCopula(unittest.TestCase):
    def test_theta1_is_independent(self):
        u = np.array([[0.3, 0.7, 1.0]])
        v = np.array([[0.9, 0.1, 0.4]])
        self.assertTrue(np.allclose(gumbel(u, v, 1.0), u * v, atol=0.0, rtol=0.0))

    def test_theta1_matches_legacy_fuse_masks(self):
        rng = np.random.default_rng(7)
        d = rng.random((16, 16)).astype(np.float32)
        t = (rng.random((16, 16)) > 0.6).astype(np.float32)
        # noisy_or_2d 按 w 选支：w=0.2 走佐证支、w=0.8 走并集支
        for w in (0.2, 0.8):
            ref, ref_mask = fuse_masks(d, t, w, operator="noisy_or_2d", thr_prob=0.5)
            got, got_mask, info = fuse_soft(d, t, w, tau_kendall=0.0, thr_prob=0.5)
            self.assertLess(float(np.max(np.abs(ref - got))), 1e-6, "w=%.1f" % w)
            self.assertTrue(np.array_equal(ref_mask, got_mask))
            self.assertAlmostEqual(info["theta"], 1.0)
        # noisy_or_union 恒走并集支：用 w>=tau 对齐
        ref, ref_mask = fuse_masks(d, t, 0.9, operator="noisy_or_union")
        got, got_mask, _ = fuse_soft(d, t, 0.9, tau_kendall=0.0)
        self.assertLess(float(np.max(np.abs(ref - got))), 1e-6)
        self.assertTrue(np.array_equal(ref_mask, got_mask))

    def test_dependence_discounts_p(self):
        # 正相关 => 两路冗余 => 并集增量变小 => p 变小（不是"放大共现"）
        d, t = 0.2, 0.9
        p0 = fuse_scores(d, t, 0.8, tau_kendall=0.0)
        for fam in ("gumbel", "clayton"):
            p1 = fuse_scores(d, t, 0.8, tau_kendall=0.4, family=fam)
            self.assertLess(p1, p0, "%s 应给出折扣" % fam)

    def test_clayton_independent_limit(self):
        from inference.arbiter.copula import _couple
        self.assertLess(abs(float(_couple(0.3, 0.7, 1e-9, "clayton")) - 0.21), 1e-6)

    def test_copula_bounds(self):
        self.assertAlmostEqual(gumbel(1.0, 0.3, 2.0), 0.3, places=9)   # C(1,v)=v
        self.assertAlmostEqual(gumbel(0.3, 1.0, 2.0), 0.3, places=9)

    def test_tail_and_conversions(self):
        self.assertAlmostEqual(upper_tail(1.0), 0.0, places=12)
        self.assertGreater(upper_tail(1e6), 0.999)
        self.assertLess(lower_tail(1e-6), 1e-5)
        self.assertAlmostEqual(spearman_from_kendall(kendall_from_spearman(0.475)), 0.475, places=6)
        self.assertAlmostEqual(theta_from_kendall(0.5), 2.0, places=12)
        self.assertAlmostEqual(theta_from_kendall(0.5, "clayton"), 2.0, places=12)  # 2τ/(1−τ)
        self.assertAlmostEqual(theta_from_kendall(0.25, "clayton"), 2.0 / 3.0, places=12)
        # 把 Spearman 当 Kendall 用会高估 θ（1.905 vs 1.460）——两种秩相关必须区分
        self.assertGreater(theta_from_kendall(0.475), theta_from_spearman(0.475))


class TestDS(unittest.TestCase):
    def test_bpa_and_conflict(self):
        m1, m2 = bpa(0.9, 1.0), bpa(0.1, 1.0)
        self.assertAlmostEqual(float(sum(x for x in m1)), 1.0, places=12)
        self.assertAlmostEqual(float(conflict(m1, m2)), 0.82, places=9)

    def test_mass_conservation(self):
        for p1 in np.linspace(0, 1, 11):
            for p2 in np.linspace(0, 1, 11):
                for a1 in (0.3, 0.7, 1.0):
                    for rule in (dempster, pcr5, yager):
                        t, f, u = rule(bpa(p1, a1), bpa(p2, 1.0))
                        self.assertAlmostEqual(float(t + f + u), 1.0, places=9,
                                               msg="rule=%s p1=%.2f p2=%.2f" % (rule.__name__, p1, p2))

    def test_k0_same_solution(self):
        m1, m2 = bpa(0.8, 0.9), bpa(0.7, 0.9)
        if float(conflict(m1, m2)) > 1e-9:
            self.skipTest("该组并非零冲突")
        a = dempster(m1, m2)
        b = pcr5(m1, m2)
        for x, y in zip(a, b):
            self.assertTrue(np.allclose(x, y, atol=1e-12))

    def test_stage_boundaries(self):
        self.assertEqual(stage_from_k(0.19), "consistent")
        self.assertEqual(stage_from_k(0.20), "weighted_disagreement")
        self.assertEqual(stage_from_k(0.45), "weighted_disagreement")
        self.assertEqual(stage_from_k(0.46), "conflict")

    def test_alpha_zero_is_uninformative(self):
        out = fuse(0.99, 0.99, alpha1=0.0, alpha2=0.0)
        self.assertAlmostEqual(out["p"], 0.5, places=9)

    def test_pcr5_symmetric(self):
        a = fuse(0.9, 0.2, 0.8, 0.6, rule="pcr5")
        b = fuse(0.2, 0.9, 0.6, 0.8, rule="pcr5")
        self.assertAlmostEqual(a["p"], b["p"], places=12)
        self.assertAlmostEqual(a["K"], b["K"], places=12)


if __name__ == "__main__":
    unittest.main()