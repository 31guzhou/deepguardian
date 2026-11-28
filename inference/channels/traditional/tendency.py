"""T3：倾向向量与稀疏度过滤（方案 3.2.4 T3）。

两种模式（配置 traditional.tendency.mode，默认 affine_hypothesis）：
- affine_hypothesis：随机抽 sample_size 对估一组相似变换（重复 K 次得 K 个候选），
  每对求残差 < T_res 记 1 得 tendency_bits；n_hits/K < rho 的对剔除；sparsity_count
  取"倾向位串完全相同"的同格对数。
- direction_bin：把 (dx,dy) 归一化方向投到 32x32 网格，同格对数 < s_min 的对剔除。

稳健性：K 次随机抽样用 MAD 迭代剔除离群点后再最小二乘，避免少量错配把 20 对样本
的仿射估歪（否则票数结构会让所有对都过不了 rho 门限）。随机数种子固定，
同一输入两次结果完全一致。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ...dgcommon.types import MatchPair
from .ransac import residuals, similarity_affine

__all__ = [
    "DEFAULT_SEED",
    "affine_hypotheses",
    "build_bits",
    "direction_bin",
    "filter_pairs",
]

DEFAULT_SEED = 1234
_MODE_AFFINE = "affine_hypothesis"
_MODE_DIRECTION = "direction_bin"


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _rng(cfg: Any = None) -> np.random.Generator:
    seed = int(_get(cfg, "traditional.tendency.seed", DEFAULT_SEED))
    return np.random.default_rng(seed)


def _src_dst(pairs: Sequence[MatchPair]) -> Tuple[np.ndarray, np.ndarray]:
    src = np.array([p.src_xy for p in pairs], dtype=np.float64).reshape(-1, 2)
    dst = np.array([p.dst_xy for p in pairs], dtype=np.float64).reshape(-1, 2)
    return src, dst


def _robust_similarity(
    xs: np.ndarray, ys: np.ndarray, t_res: float = 3.0, iters: int = 3
) -> Optional[np.ndarray]:
    """MAD 迭代剔除离群点后的相似变换最小二乘（避免 20 对样本被错配带偏）。"""
    aff = similarity_affine(xs, ys)
    if aff is None:
        return None
    for _ in range(int(iters)):
        res = residuals(aff, xs, ys)
        med = float(np.median(res))
        mad = float(np.median(np.abs(res - med))) * 1.4826
        thr = max(float(t_res) * 0.5, med + 3.0 * mad)
        keep = res <= thr
        if int(keep.sum()) < 4 or bool(keep.all()):
            break
        refit = similarity_affine(xs[keep], ys[keep])
        if refit is None:
            break
        aff = refit
    return aff


def affine_hypotheses(
    pairs: Sequence[MatchPair],
    k: int = 500,
    rng: Optional[np.random.Generator] = None,
    sample_size: int = 20,
    t_res: float = 5.0,
    neighbors: int = 0,
    sample_distance: float = 0.0,
) -> List[np.ndarray]:
    """估 k 个候选相似变换（E01：w=12 近邻 + D_dis=200 约束、τ=500 次循环）。

    neighbors>=3 时按 E01 的邻域约束采样：随机锚点 -> 取源端距离 <= sample_distance
    的对 -> 抽 neighbors 个（不足 3 个回退全量）；否则退回全局随机抽 sample_size 对。
    邻域约束为 E01 文本语义的“假设实现”（原文公式不可读，见 docs/PARAMS_E01.md）。
    """
    n = len(pairs)
    if n < 3:
        return []
    src, dst = _src_dst(pairs)
    generator = rng if rng is not None else np.random.default_rng(DEFAULT_SEED)
    use_local = int(neighbors) >= 3
    global_size = int(min(max(3, int(sample_size)), n))
    out: List[np.ndarray] = []
    for _ in range(int(max(1, k))):
        if use_local:
            anchor = int(generator.integers(n))
            dist = np.hypot(src[:, 0] - src[anchor, 0], src[:, 1] - src[anchor, 1])
            cand = np.where(dist <= float(sample_distance))[0] if float(sample_distance) > 0 else np.arange(n)
            if cand.size < 3:
                cand = np.arange(n)
            size = int(min(max(3, int(neighbors)), cand.size))
            idx = generator.choice(cand, size=size, replace=False)
        elif global_size < n:
            idx = generator.choice(n, size=global_size, replace=False)
        else:
            idx = np.arange(n)
        aff = _robust_similarity(src[idx], dst[idx], t_res=t_res)
        if aff is not None:
            out.append(aff)
    return out


def build_bits(pairs: Sequence[MatchPair], affines: Sequence[np.ndarray], t_res: float = 3.0) -> np.ndarray:
    """逐对计算与 K 个候选变换的符合位，返回 int8 [N, K]（残差 < T_res 记 1）。"""
    n = len(pairs)
    m = len(affines)
    bits = np.zeros((n, m), dtype=np.int8)
    if n == 0 or m == 0:
        return bits
    src, dst = _src_dst(pairs)
    for t, aff in enumerate(affines):
        res = residuals(aff, src, dst)
        bits[:, t] = (res < float(t_res)).astype(np.int8)
    return bits


def _tendency_counts(bits: np.ndarray) -> List[int]:
    """倾向空间（位串）同格对数。"""
    counts: Dict[bytes, int] = {}
    keys = [row.tobytes() for row in bits]
    for key in keys:
        counts[key] = counts.get(key, 0) + 1
    return [counts[key] for key in keys]


def direction_bin(
    pairs: Sequence[MatchPair], grid: int = 32, s_min: int = 2
) -> List[bool]:
    """方向网格稀疏度过滤（方案 3.2.4 表第 2 行）；写 sparsity_count，返回保留标志。"""
    if not pairs:
        return []
    src, dst = _src_dst(pairs)
    delta = dst - src
    norm = np.hypot(delta[:, 0], delta[:, 1])
    norm = np.where(norm < 1e-9, 1.0, norm)
    u = delta[:, 0] / norm
    v = delta[:, 1] / norm
    g = int(max(2, grid))
    ix = np.clip(np.floor((u + 1.0) * 0.5 * g).astype(int), 0, g - 1)
    iy = np.clip(np.floor((v + 1.0) * 0.5 * g).astype(int), 0, g - 1)
    cell: Dict[Tuple[int, int], int] = {}
    keys = list(zip(ix.tolist(), iy.tolist()))
    for key in keys:
        cell[key] = cell.get(key, 0) + 1
    sc = [cell[key] for key in keys]
    for pair, cnt in zip(pairs, sc):
        pair.sparsity_count = int(cnt)
    return [int(cnt) >= int(s_min) for cnt in sc]


def filter_pairs(
    pairs: Sequence[MatchPair], cfg: Any = None, rng: Optional[np.random.Generator] = None
) -> Tuple[List[MatchPair], Dict[str, Any]]:
    """T3 主入口：返回 (过滤后匹配对, 统计)。默认 affine_hypothesis 模式。"""
    mode = str(_get(cfg, "traditional.tendency.mode", _MODE_AFFINE)).strip().lower()
    t_res = float(_get(cfg, "traditional.tendency.t_res", 5.0))
    rho = float(_get(cfg, "traditional.tendency.rho", 0.5))
    s_min = int(_get(cfg, "traditional.tendency.s_min", 2))
    k = int(_get(cfg, "traditional.tendency.k", 500))
    neighbors = int(_get(cfg, "traditional.tendency.neighbors", 12))
    sample_distance = float(_get(cfg, "traditional.tendency.sample_distance", 200.0))
    stats: Dict[str, Any] = {
        "mode": mode,
        "n_before": len(pairs),
        "n_after": 0,
        "k": k,
        "n_hypotheses": 0,
        "t_res": t_res,
        "rho": rho,
        "s_min": s_min,
        "neighbors": neighbors,
        "sample_distance": sample_distance,
        "skipped": False,
        "notes": [],
    }
    if not pairs:
        return [], stats

    if mode == _MODE_DIRECTION:
        flags = direction_bin(pairs, grid=32, s_min=s_min)
        for pair in pairs:
            pair.tendency_bits = []
            pair.n_hits = 0
        kept = [pair for pair, flag in zip(pairs, flags) if flag]
        stats["n_after"] = len(kept)
        stats["notes"].append("direction_bin：同格对数 < s_min=%d 剔除" % s_min)
        return kept, stats

    if len(pairs) < 3:
        for pair in pairs:
            pair.tendency_bits = []
            pair.n_hits = 0
            pair.sparsity_count = len(pairs)
        stats["skipped"] = True
        stats["n_after"] = len(pairs)
        stats["notes"].append("匹配对 < 3，跳过倾向假设过滤")
        return list(pairs), stats

    generator = rng if rng is not None else _rng(cfg)
    affines = affine_hypotheses(
        pairs, k=k, rng=generator, t_res=t_res, neighbors=neighbors, sample_distance=sample_distance
    )
    if not affines:
        stats["skipped"] = True
        stats["n_after"] = len(pairs)
        stats["notes"].append("候选仿射全为退化，跳过倾向过滤（待核查）")
        return list(pairs), stats

    bits = build_bits(pairs, affines, t_res)
    counts = _tendency_counts(bits)
    frac = bits.sum(axis=1).astype(np.float64) / float(len(affines))
    kept: List[MatchPair] = []
    for i, pair in enumerate(pairs):
        pair.tendency_bits = [int(v) for v in bits[i].tolist()]
        pair.n_hits = int(bits[i].sum())
        pair.sparsity_count = int(counts[i])
        if frac[i] >= rho:
            kept.append(pair)
    stats["n_hypotheses"] = len(affines)
    stats["n_after"] = len(kept)
    stats["notes"].append(
        "affine_hypothesis：K=%d 候选、T_res=%.1f、rho=%.2f，保留 %d/%d 对"
        % (len(affines), t_res, rho, len(kept), len(pairs))
    )
    return kept, stats
