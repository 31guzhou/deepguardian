"""T2：层内匹配与 G2NN（方案 3.2.3 T2）。纯 numpy 暴力 kNN，可在无 cv2 环境单测。

流程：① 按 layer 分组（分组由调用方完成，本模块只处理同层描述子矩阵）；
② 组内 knnMatch(k=10) 等价暴力 kNN；③ 排除自匹配与反向重复对；
④ G2NN 迭代：对最近邻距离序列 d1,d2,...，d_i/d_{i+1} < R_ratio 保留第 i 个，否则停止。
⑤ 匹配对超过 max_pairs（默认 20000）时按 dist 升序截断（truncated=true）。

注意：B03 3.3.1 指出自匹配会让比值检验全部通过，故 brute_knn 强制排除自身
（对角线距离置 +inf），knn_pairs 再按无序键去重反向对。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

__all__ = [
    "pairwise_distances",
    "brute_knn",
    "select_g2nn",
    "knn_pairs",
    "truncate_pairs",
    "group_by_layer",
]

_EPS = 1e-12


def pairwise_distances(desc: np.ndarray, other: Optional[np.ndarray] = None) -> np.ndarray:
    """欧氏距离矩阵（N x M）；描述子按 float32 计算，降低内存。"""
    raw = np.asarray(desc, dtype=np.float64)
    if raw.ndim != 2:
        raw = raw.reshape(1, -1)
    a = raw
    b = a if other is None else np.asarray(other, dtype=np.float64).reshape(-1, a.shape[1])
    aa = np.einsum("ij,ij->i", a, a)[:, None]
    bb = np.einsum("ij,ij->i", b, b)[None, :]
    d2 = aa + bb - 2.0 * (a @ b.T)
    np.maximum(d2, 0.0, out=d2)
    return np.sqrt(d2)


def brute_knn(desc: np.ndarray, k: int = 10, block: int = 0) -> Tuple[np.ndarray, np.ndarray]:
    """组内 k 近邻（排除自匹配）；返回 (idx Nxk, dist Nxk) 均按距离升序。"""
    X = np.asarray(desc, dtype=np.float32)
    if X.ndim != 2 or X.shape[0] < 2:
        n = 0 if X.ndim != 2 else X.shape[0]
        return np.zeros((n, 0), dtype=np.int64), np.zeros((n, 0), dtype=np.float32)
    n = X.shape[0]
    k = int(max(1, min(int(k), n - 1)))
    if block <= 0:
        block = int(max(8, min(512, 4_000_000 // max(n, 1))))
    idx = np.zeros((n, k), dtype=np.int64)
    dist = np.zeros((n, k), dtype=np.float64)
    rows = np.arange(n)
    for start in range(0, n, block):
        end = min(n, start + block)
        d = pairwise_distances(X[start:end], X)
        m = end - start
        d[rows[:m], rows[start:end]] = np.inf  # 排除自匹配（B03 3.3.1）
        part = np.argpartition(d, kth=k - 1, axis=1)[:, :k]
        part_d = np.take_along_axis(d, part, axis=1)
        order = np.argsort(part_d, axis=1)
        idx[start:end] = np.take_along_axis(part, order, axis=1)
        dist[start:end] = np.take_along_axis(part_d, order, axis=1)
    return idx, dist


def _ratio(d1: float, d2: float) -> float:
    """最近邻/次近邻比值；d2=0 时返回 0（两者同点）或 inf（退化）。"""
    if d2 <= _EPS:
        return 0.0 if d1 <= _EPS else float("inf")
    return float(d1) / float(d2)


def select_g2nn(seq: Sequence[float], r_ratio: float = 0.5, exclude_self: bool = True) -> List[int]:
    """对单查询的近邻距离序列做 G2NN 迭代（方案 3.2.3 第④步）。

    seq 为升序近邻距离序列；exclude_self=True 时先剥掉首位的自匹配距离 0。
    返回被保留的"第 i 个近邻"在剥离后序列中的下标（0 基）。
    """
    d = np.asarray(seq, dtype=np.float64).reshape(-1)
    if exclude_self and d.size and d[0] <= _EPS:
        d = d[1:]
    out: List[int] = []
    for i in range(max(0, d.size - 1)):
        if _ratio(d[i], d[i + 1]) < float(r_ratio):
            out.append(i)
        else:
            break
    return out


def knn_pairs(descriptors: np.ndarray, k: int = 10, cfg: Any = None) -> List[Tuple[int, int, float, float]]:
    """同层描述子的 G2NN 匹配；返回 [(i, j, dist, ratio), ...]。

    i/j 为本组描述子下标；排除自匹配与反向重复对；结果按 (dist, i, j) 升序。
    """
    get = cfg.get if hasattr(cfg, "get") else (lambda key, default=None: default)
    r_ratio = float(get("traditional.r_ratio", 0.5))
    X = np.asarray(descriptors, dtype=np.float32)
    if X.ndim != 2 or X.shape[0] < 2:
        return []
    idx, dist = brute_knn(X, k=max(2, int(k)), block=0)
    if idx.size == 0:
        return []
    pairs: List[Tuple[int, int, float, float]] = []
    seen: Dict[Tuple[int, int], float] = {}
    for i in range(X.shape[0]):
        accepted = select_g2nn(dist[i], r_ratio, exclude_self=False)
        for pos in accepted:
            j = int(idx[i, pos])
            d1 = float(dist[i, pos])
            d2 = float(dist[i, pos + 1]) if pos + 1 < dist.shape[1] else d1
            ratio = _ratio(d1, d2)
            key = (int(i), j) if i < j else (j, int(i))
            if key in seen and seen[key] <= d1:
                continue
            seen[key] = d1
            pairs.append((int(i), j, d1, ratio))
    # 去重（同一无序键可能被两个方向各产生一次），保留 dist 更小者
    uniq: Dict[Tuple[int, int], Tuple[int, int, float, float]] = {}
    for i, j, d, r in pairs:
        key = (i, j) if i < j else (j, i)
        cur = uniq.get(key)
        if cur is None or d < cur[2]:
            uniq[key] = (i, j, d, r)
    out = sorted(uniq.values(), key=lambda t: (t[2], t[0], t[1]))
    return out


def truncate_pairs(
    pairs: Sequence[Any], max_pairs: int = 20000
) -> Tuple[List[Any], bool]:
    """匹配对 > max_pairs 时按 dist 升序截断；返回 (保留列表, truncated)。"""
    limit = int(max_pairs)
    seq = list(pairs)
    if limit <= 0 or len(seq) <= limit:
        return seq, False
    ordered = sorted(seq, key=lambda p: (float(getattr(p, "dist", 0.0)), int(getattr(p, "pair_id", 0))))
    kept = ordered[:limit]
    kept.sort(key=lambda p: int(getattr(p, "pair_id", 0)))
    return kept, True


def group_by_layer(keypoints: Sequence[Any]) -> Dict[int, List[int]]:
    """按 layer 分组，返回 {layer: [关键点下标]}（跳过无描述子的点）。"""
    groups: Dict[int, List[int]] = {}
    for i, kp in enumerate(keypoints):
        if getattr(kp, "descriptor", None) is None:
            continue
        layer = int(getattr(kp, "layer", 0))
        groups.setdefault(layer, []).append(i)
    return groups
