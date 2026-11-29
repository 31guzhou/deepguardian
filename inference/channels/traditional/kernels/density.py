"""密度类内核共用的几何原语（K2 MP-DBSCAN / K3 Prior-DBSCAN / K4 RDC）。

纯 numpy，无 cv2。所有距离为原图像素距离（内核负责把工作图坐标回投）。
DBSCAN 主体是标准算法（Ester 1996）：此处只做一次，避免三个内核各抄一份；
eps / MinPts / 先验半径等**参数**由各内核按论文取值并回填 params_used。
"""
from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

import numpy as np

__all__ = [
    "as_points",
    "region_query",
    "dbscan",
    "labels_to_groups",
    "kdist",
    "grid_counts",
    "check_density",
]


def as_points(xy: Sequence[Sequence[float]]) -> np.ndarray:
    """任意点序列 → float64[N][2]。"""
    if len(xy) == 0:
        return np.zeros((0, 2), dtype=np.float64)
    return np.asarray(list(xy), dtype=np.float64).reshape(-1, 2)


def region_query(points: np.ndarray, eps: float) -> List[np.ndarray]:
    """返回每个点的 eps 邻域下标数组（含自身）。

    网格哈希实现：格子边长 eps，只查相邻 3x3 格，复杂度近似 O(n)。
    eps <= 0 时邻域只有自身。
    """
    pts = as_points(points)
    n = int(pts.shape[0])
    if n == 0:
        return []
    if eps <= 0:
        return [np.array([i], dtype=np.int64) for i in range(n)]
    cells = np.floor(pts / float(eps)).astype(np.int64)
    buckets: Dict[Tuple[int, int], List[int]] = {}
    for i in range(n):
        buckets.setdefault((int(cells[i, 0]), int(cells[i, 1])), []).append(i)
    out: List[np.ndarray] = []
    eps2 = float(eps) * float(eps)
    for i in range(n):
        cx, cy = int(cells[i, 0]), int(cells[i, 1])
        cand: List[int] = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cand.extend(buckets.get((cx + dx, cy + dy), ()))
        if not cand:
            out.append(np.array([i], dtype=np.int64))
            continue
        arr = np.asarray(cand, dtype=np.int64)
        diff = pts[arr] - pts[i]
        d2 = np.einsum("ij,ij->i", diff, diff)
        keep = arr[d2 <= eps2 + 1e-12]
        out.append(keep if keep.size else np.array([i], dtype=np.int64))
    return out


def dbscan(points: np.ndarray, eps: float, min_pts: int) -> np.ndarray:
    """标准 DBSCAN；返回 int32 标签，-1 = 噪声。"""
    pts = as_points(points)
    n = int(pts.shape[0])
    min_pts = max(1, int(min_pts))
    labels = np.full(n, -1, dtype=np.int64)
    if n == 0:
        return labels.astype(np.int32)
    neigh = region_query(pts, eps)
    core = np.array([len(nb) >= min_pts for nb in neigh], dtype=bool)
    cluster_id = 0
    for i in range(n):
        if labels[i] != -1 or not core[i]:
            continue
        labels[i] = cluster_id
        stack = [i]
        while stack:
            cur = stack.pop()
            nb = neigh[cur]
            if not core[cur]:
                continue
            for j in nb.tolist():
                if labels[j] == -1:
                    labels[j] = cluster_id
                    stack.append(int(j))
                elif labels[j] == cluster_id:
                    continue
        cluster_id += 1
    return labels.astype(np.int32)


def labels_to_groups(labels: np.ndarray) -> List[np.ndarray]:
    """标签数组 → 每簇的点下标列表（跳过 -1）。"""
    lab = np.asarray(labels).reshape(-1)
    out: List[np.ndarray] = []
    for cid in sorted({int(v) for v in lab.tolist() if int(v) >= 0}):
        out.append(np.where(lab == cid)[0])
    return out


def kdist(points: np.ndarray, k: int = 4) -> np.ndarray:
    """每个点到第 k 近邻的距离（k 从 1 计，含自身时取第 k 个非自身邻居）。"""
    pts = as_points(points)
    n = int(pts.shape[0])
    k = max(1, int(k))
    if n <= 1:
        return np.zeros(n, dtype=np.float64)
    diff = pts[:, None, :] - pts[None, :, :]
    d = np.sqrt(np.einsum("ijk,ijk->ij", diff, diff))
    np.fill_diagonal(d, np.inf)
    kk = min(k, n - 1)
    part = np.partition(d, kk - 1, axis=1)
    return part[:, kk - 1]


def grid_counts(points: np.ndarray, cell: float) -> Dict[Tuple[int, int], int]:
    """按边长 cell 的方格统计点数（K4 式(9) 的方格设置）。"""
    pts = as_points(points)
    out: Dict[Tuple[int, int], int] = {}
    if pts.size == 0:
        return out
    c = np.floor(pts / max(1e-9, float(cell))).astype(np.int64)
    for gx, gy in c.tolist():
        out[(int(gx), int(gy))] = out.get((int(gx), int(gy)), 0) + 1
    return out


def check_density(n_pairs: int, pixel_total: int, t_rho: float = 0.005) -> bool:
    """P3 式(2) 的密度门限：点密度 = n_pairs / (H*W) ≥ T_ρ。"""
    total = max(1, int(pixel_total))
    return (float(n_pairs) / float(total)) >= float(t_rho)
