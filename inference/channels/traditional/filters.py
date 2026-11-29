"""P2（JVCI 2024）的两个算子：RLHF 秩过滤与方向距离（CRAF §6.3）。

- RLHF（式(6)）：保留按描述子距离排序后秩落在 [lo*n, hi*n] 的对，
  原文写作 j∈[n_p/10, 19n_p/10]，上界超过总对数，判定为排版错误；
  本实现取 [0.1n, 0.9n] 并**必须在文档/注释里标注为自定修正**。
- 方向距离（式(8)）：原文只写"正整数"偏置 Z；本实现用 Z = 短边 × z_ratio（自定），
  语义是字典序：(‖Δ‖, θ) 先比距离，同距离下方向不同则加 Z 惩罚；
  θ 折半到 [0, π) 后分 bins 桶，桶不同即视为方向不同。
"""
from __future__ import annotations

import math
from typing import Any, List, Optional, Sequence

import numpy as np

from ...dgcommon.types import MatchPair

__all__ = [
    "P2_RLHF_LO",
    "P2_RLHF_HI",
    "rlhf_mask",
    "rlhf_filter",
    "angle_of",
    "angle_bin",
    "direction_distance",
    "z_of_shape",
    "direction_distances",
]

P2_RLHF_LO = 0.1
P2_RLHF_HI = 0.9


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def rlhf_mask(
    distances: Sequence[float], lo: float = P2_RLHF_LO, hi: float = P2_RLHF_HI
) -> np.ndarray:
    """按距离升序的秩保留 [lo*n, hi*n]；返回 bool 掩膜（True=保留）。"""
    d = np.asarray(list(distances), dtype=np.float64)
    n = int(d.size)
    keep = np.ones(n, dtype=bool)
    if n < 2:
        return keep
    order = np.argsort(d, kind="stable")
    lo_i = int(math.floor(float(lo) * n))
    hi_i = int(math.ceil(float(hi) * n))
    lo_i = max(0, min(n - 1, lo_i))
    hi_i = max(lo_i + 1, min(n, hi_i))
    keep[:] = False
    keep[order[lo_i:hi_i]] = True
    return keep


def rlhf_filter(pairs: Sequence[MatchPair], cfg: Any = None) -> List[MatchPair]:
    """RLHF 过滤（enabled=false 时原样返回，params 快照由调用方回填）。"""
    if not bool(_get(cfg, "filters.rlhf.enabled", True)):
        return list(pairs)
    seq = list(pairs)
    if len(seq) < 2:
        return seq
    lo = float(_get(cfg, "filters.rlhf.lo", P2_RLHF_LO))
    hi = float(_get(cfg, "filters.rlhf.hi", P2_RLHF_HI))
    keep = rlhf_mask([float(p.dist) for p in seq], lo, hi)
    return [p for p, k in zip(seq, keep.tolist()) if k]


def angle_of(delta: Sequence[float]) -> float:
    """向量方向角，折半到 [0, π)（复制移动的平移方向 180° 等价）。"""
    dx, dy = float(delta[0]), float(delta[1])
    ang = math.atan2(dy, dx)
    if ang < 0:
        ang += math.pi
    if ang >= math.pi:
        ang -= math.pi
    return ang


def angle_bin(angle: float, bins: int = 4) -> int:
    bins = max(1, int(bins))
    a = float(angle) % math.pi
    idx = int(math.floor(a / (math.pi / bins)))
    return min(bins - 1, max(0, idx))


def z_of_shape(shape: Sequence[int], z_ratio: float = 0.05) -> float:
    """方向距离偏置 Z（自定）：Z = 短边 × z_ratio。"""
    if len(shape) < 2:
        return 1.0
    short = float(min(int(shape[0]), int(shape[1])))
    return max(1.0, short * float(z_ratio))


def direction_distance(
    norm: float, angle_a: float, angle_b: float, z: float, bins: int = 4
) -> float:
    """方向距离（P2 式(8)）：同方向桶 → ‖Δ‖；不同桶 → ‖Δ‖ + Z（字典序的加权形式）。"""
    if angle_bin(angle_a, bins) == angle_bin(angle_b, bins):
        return float(norm)
    return float(norm) + float(z)


def direction_distances(
    src: np.ndarray, dst: np.ndarray, z: float, bins: int = 4
) -> np.ndarray:
    """批量方向距离：src/dst 为 Nx2（原图坐标）。"""
    a = np.asarray(src, dtype=np.float64).reshape(-1, 2)
    b = np.asarray(dst, dtype=np.float64).reshape(-1, 2)
    delta = b - a
    norm = np.linalg.norm(delta, axis=1)
    ang = np.arctan2(delta[:, 1], delta[:, 0])
    ang = np.where(ang < 0, ang + math.pi, ang)
    ang = np.where(ang >= math.pi, ang - math.pi, ang)
    nb = max(1, int(bins))
    idx = np.minimum(nb - 1, np.maximum(0, np.floor(ang / (math.pi / nb)).astype(int)))
    # 方向桶两两不同即加 Z（成对比较在核内做，这里返回桶号供 ff 使用）
    out = norm.copy()
    out_idx = idx
    return np.stack([out, out_idx.astype(np.float64)], axis=1)
