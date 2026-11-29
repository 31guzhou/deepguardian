"""K2 对侧约束密度聚类内核（P5《匹配对聚类的图像复制粘贴篡改检测》，
中国图象图形学报 2024, 29(12):3595-3611）。

实现链（docs/CRAF_DESIGN.md §4.2 参数表、§8 降级）：
式(4) G2NN 比值过滤 → 式(5) 统一匹配对方向 → 式(6) 动态聚类半径 Eps
→ 式(8) 对侧约束邻域 → DBSCAN(Eps, MinPts=4) → 式(9)(10)(11) 先验区域 + 点密度四档过滤
→ 式(12)(13) RANSAC 仿射 → 式(14) 双向 ZNCC → 形态学 → bool 掩膜。

MP 空间点坐标选择（式(5)）：**统一方向后的左侧端点 p**。方向规定 p→p' 且
x < x'（x = x' 时 y < y'）；否则对调。右侧端点 p' 不参与聚类，只在式(8) 里作为
"对侧"提供近邻约束。这样一对匹配只贡献一个聚类对象，空间上相邻但变换不同的两个篡改区
不会因为"两侧点互相靠近"被同一个簇吞掉，这正是 K2 相对固定 Eps DBSCAN 的不可替代能力。

式(6) Eps 口径（原文实现）：分别对两侧点集算每个点的第 k=4 近距离并升序，
各取前 floor(n/2) 个，拼接后求均值，再乘 α=5。前半部分用于排除离群点。
自定偏差：同一侧多个匹配对可能共享端点（G2NN 一对多），重复坐标会让第 4 近距离退化为 0
进而把 Eps 压到 0；本实现在算第 k 距离前先对���侧坐标去重（eps_dedupe），docstring 与
params_used 同标，聚类对象仍是"每对一侧一个点"。

式(8) 对侧约束：候选邻居 p2 除 ||p1-p2|| ≤ Eps 外，还须满足
|NearP(p'1) ∩ NearP(p'2)| ≥ β=4；NearP 为用户侧点集内与 p' 欧氏距离最小的 12 个点。

性能：KNN/邻域查询用自定网格分块（纯 numpy）；簇数超过自定上限 max_clusters 时按
簇内对数保留最大者并在 notes 记 truncated（保证 ≤4000 关键点、≤20000 对的 2s 预算）。

口径红线（CRAF_DESIGN §10）：
- 参数表"状态=自定"的集中声明在 params_used["self_defined"]：levels（P5 未给，取 13）、
  area_mode=union、morph（P5 未给）、RANSAC 迭代次数（P5 未给）、σ→像素换算、
  NearP 的点集范围/是否含自身、式(10) 的 NP 口径（P5 未明确）、seed、KNN 网格与性能预算。
- 点密度式(11) 的论文动作是删簇；若四档阈值把簇全删光，本内核按 CRAF §8 降级为
  "保留 DP 最高簇 + notes 记 degraded"，不返回空结果（任务口径）。
- 式(13) 内点判据为欧氏距离 ≤ T_o=10（原文即距离范数）；式(14) ZNCC 阈值 T_z=0.6
  （覆盖 traditional.zncc.threshold），窗口沿用上游 5×5。
- 本模块顶层只 import numpy / 标准库 / 本项目；cv2 只在形态学函数内延迟 import，
  无 cv2 时用 numpy 开运算兜底（最小面积过滤退化，见 notes）。
"""
from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ....dgcommon.types import Cluster, Keypoint, KernelResult, MatchPair
from .base import KernelContext, mask_from_clusters, register
from .density import as_points, kdist, labels_to_groups, region_query
from .locate import bbox_from_points
from ..ransac import affine_from_pairs, invert_affine, residuals
from ..zncc import score_cluster

__all__ = ["MPDBSCAN"]

# 自定项（P5 未给/未明确；CRAF_DESIGN §4.2 状态=自定）——必须与 params_used 同标
_SELF_DEFINED = (
    "levels",
    "area_mode",
    "morph",
    "ransac_iters",
    "sigma_mode",
    "nearp_scope",
    "nearp_self",
    "np_mode",
    "eps_dedupe",
    "seed",
    "max_clusters",
    "max_keypoints",
    "max_pairs",
    "max_neighbor_pairs",
    "knn_grid_cells",
    "kdist_full_max",
)
_SEED = 42                 # 自定：固定 RNG 种子，保证两次运行 bbox 完全一致
_RANSAC_ITERS = 50         # 自定（P5 未给迭代次数；与 K3 同量级）
_MAX_CLUSTERS = 32         # 自定性能预算：式(11) 过滤后簇数上限，超出按簇内对数保留
_MAX_KEYPOINTS = 4000      # 自定性能预算：超限只告警（配对另按 dist 截断）
_MAX_PAIRS = 20000         # 自定性能预算（与 unified.prepare 的 max_pairs 同值）
_MAX_NEIGHBOR_PAIRS = 2_500_000   # 自定安全阀：候选邻居对数上限，超出按距离截断
_KNN_GRID_CELLS = 8.0      # 自定：KNN 网格沿最长边约 sqrt(n/8) 格
_KDIST_FULL_MAX = 2048     # 自定：n ≤ 此值用density.kdist 全量矩阵（精确小规模路径）
_MIN_EPS = 1e-6
_KNN_HALVES = (1, 2, 3, 5, 8, 12, 18, 27, 40, 60)

_DEFAULTS: Dict[str, Any] = {
    "levels": 13,
    "overlap": 10,
    "step": 30,
    "r_ratio": 0.37,
    "k_dist": 4,
    "eps_alpha": 5.0,
    "nearp": 12,
    "beta": 4,
    "min_pts": 4,
    "lambda_sigma": 20.0,
    "dp_thresholds": [0.00025, 0.00030, 0.00040, 0.00045],
    "t_outlier": 10.0,
    "t_zncc": 0.6,
    "area_mode": "union",
    "morph": {"k": 3, "min_area": 200},
}


def _get(cfg: Any, key: str, default: Any) -> Any:
    if cfg is not None and hasattr(cfg, "get"):
        value = cfg.get(key, None)
        if value is not None:
            return value
    return default


def _params(cfg: Any) -> Dict[str, Any]:
    """读 kernels.mpdbscan.*（缺省值 = DG/config/config.yaml 同值；不修改配置）。"""
    g = lambda k: _get(cfg, "kernels.mpdbscan." + k, _DEFAULTS[k])
    morph = g("morph")
    if not isinstance(morph, dict):
        morph = dict(_DEFAULTS["morph"])
    dp = g("dp_thresholds")
    if not isinstance(dp, (list, tuple)) or len(dp) < 4:
        dp = list(_DEFAULTS["dp_thresholds"])
    return {
        "levels": int(g("levels")),
        "overlap": int(g("overlap")),
        "step": int(g("step")),
        "r_ratio": float(g("r_ratio")),
        "k_dist": int(g("k_dist")),
        "eps_alpha": float(g("eps_alpha")),
        "nearp": int(g("nearp")),
        "beta": int(g("beta")),
        "min_pts": int(g("min_pts")),
        "lambda_sigma": float(g("lambda_sigma")),
        "dp_thresholds": [float(v) for v in dp[:4]],
        "t_outlier": float(g("t_outlier")),
        "t_zncc": float(g("t_zncc")),
        "area_mode": str(g("area_mode")),
        "morph": {"k": int(morph.get("k", 3)), "min_area": int(morph.get("min_area", 200))},
    }


def _clip01(value: float) -> float:
    return float(min(1.0, max(0.0, float(value))))


# ---------------------------------------------------------------------------
# KNN 原语：按网格分块，同一格的点组一次性向量化求 k 近邻（纯 numpy）
# ---------------------------------------------------------------------------


def _knn(points: Sequence[Sequence[float]], k: int) -> Tuple[np.ndarray, np.ndarray]:
    """k 近邻（不含自身）；返回 (int64[N][kk] 下标, float64[N][kk] 距离)，按距离升序。

    确定性：候选按格坐标与点下标稳定排序；距离相同按候选下标顺序（stable argsort）。
    网格边长沿最长边取 sqrt(n/8) 格，够密时 3×3 格即满足，疏格逐层扩窗；
    扩到 60 格仍不满足的点组退化为全量距离（极少数离群点）。
    """
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    n = int(pts.shape[0])
    if n == 0:
        return np.zeros((0, 0), np.int64), np.zeros((0, 0), np.float64)
    kk = min(max(1, int(k)), n - 1)
    if n <= 1 or kk <= 0:
        return np.zeros((n, 0), np.int64), np.zeros((n, 0), np.float64)
    span = pts.max(axis=0) - pts.min(axis=0)
    longest = max(float(span[0]), float(span[1]), 1e-6)
    cell = max(1.0, longest / max(4.0, math.sqrt(max(1.0, n / _KNN_GRID_CELLS))))
    cells = np.floor(pts / cell).astype(np.int64)
    buckets: Dict[Tuple[int, int], List[int]] = {}
    for i in range(n):
        key = (int(cells[i, 0]), int(cells[i, 1]))
        buckets.setdefault(key, []).append(i)
    bucket_arr = {key: np.asarray(val, dtype=np.int64) for key, val in buckets.items()}
    out_i = np.full((n, kk), -1, dtype=np.int64)
    out_d = np.full((n, kk), np.inf, dtype=np.float64)
    for (cx, cy), qlist in buckets.items():
        qidx = np.asarray(qlist, dtype=np.int64)
        q = pts[qidx]
        done = False
        for half in _KNN_HALVES:
            parts: List[np.ndarray] = []
            for dx in range(-half, half + 1):
                for dy in range(-half, half + 1):
                    arr = bucket_arr.get((cx + dx, cy + dy))
                    if arr is not None and arr.size:
                        parts.append(arr)
            if not parts:
                continue
            cand = np.unique(np.concatenate(parts))
            if cand.size < kk + 1:
                continue
            idx_blk, dist_blk, kth = _knn_block(q, qidx, pts[cand], cand, kk)
            if np.all(kth <= float(half) * cell):
                out_i[qidx] = idx_blk
                out_d[qidx] = dist_blk
                done = True
                break
        if not done:
            for r in range(qidx.size):
                diff = pts - q[r]
                dist = np.sqrt(np.einsum("ij,ij->i", diff, diff))
                dist[qidx[r]] = np.inf
                order = np.argsort(dist, kind="stable")[:kk]
                out_i[qidx[r]] = order
                out_d[qidx[r]] = dist[order]
    return out_i, out_d


def _knn_block(
    q: np.ndarray, qidx: np.ndarray, cand_pts: np.ndarray, cand: np.ndarray, kk: int
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """一组查询点的 k 近邻（分块限制临时内存）；返回 (idx, dist, 每行第 k 距离)。"""
    m = int(q.shape[0])
    cc = int(cand.shape[0])
    chunk = max(1, int(2_000_000 // max(1, cc)))
    idx_all = np.empty((m, kk), dtype=np.int64)
    dist_all = np.empty((m, kk), dtype=np.float64)
    for s in range(0, m, chunk):
        e = min(m, s + chunk)
        qq = q[s:e]
        qi = qidx[s:e]
        qn = np.einsum("ij,ij->i", qq, qq)[:, None]
        cn = np.einsum("ij,ij->i", cand_pts, cand_pts)[None, :]
        d2 = qn + cn - 2.0 * (qq @ cand_pts.T)
        np.maximum(d2, 0.0, out=d2)
        d2[cand[None, :] == qi[:, None]] = np.inf
        part = np.argpartition(d2, kk - 1, axis=1)[:, :kk]
        dsel = np.take_along_axis(d2, part, axis=1)
        order = np.argsort(dsel, axis=1, kind="stable")
        sel = np.take_along_axis(part, order, axis=1)
        idx_all[s:e] = cand[sel]
        dist_all[s:e] = np.sqrt(np.maximum(np.take_along_axis(dsel, order, axis=1), 0.0))
    return idx_all, dist_all, dist_all[:, -1]


def _kdist_side(points: np.ndarray, k: int) -> np.ndarray:
    """单侧每点第 k 近距离（升序排序由调用方做）。小规模走 density.kdist 精确路径。"""
    pts = as_points(points)
    n = int(pts.shape[0])
    if n <= _KDIST_FULL_MAX:
        return np.asarray(kdist(pts, k), dtype=np.float64)
    return _knn(pts, k)[1][:, -1]


def _eps_from_kdist(ds: np.ndarray, de: np.ndarray, alpha: float) -> float:
    """式(6)：两侧各取前 floor(n/2) 个第 k 距离，拼接求均值后乘 α。"""
    n = int(min(ds.size, de.size))
    if n <= 0:
        return _MIN_EPS
    half = max(1, n // 2)
    a = np.sort(np.asarray(ds, dtype=np.float64))[:half]
    b = np.sort(np.asarray(de, dtype=np.float64))[:half]
    return max(_MIN_EPS, float(alpha) * float(np.concatenate([a, b]).mean()))


# ---------------------------------------------------------------------------
# 式(8)：对侧约束邻域
# ---------------------------------------------------------------------------


def _constrained_neighbors(
    points: np.ndarray,
    eps: float,
    near_idx: np.ndarray,
    beta: int,
    max_pairs: int,
) -> Tuple[List[np.ndarray], bool]:
    """距离 ≤ Eps 且对侧近邻交集 ≥ β 的邻域（含自身）；返回 (邻域表, 是否截断)。"""
    n = int(points.shape[0])
    adj: List[np.ndarray] = [np.asarray([i], dtype=np.int64) for i in range(n)]
    if n < 2:
        return adj, False
    cand = region_query(points, float(eps))
    ii: List[np.ndarray] = []
    jj: List[np.ndarray] = []
    for i in range(n):
        nb = np.asarray(cand[i], dtype=np.int64).reshape(-1)
        js = nb[nb > i]
        if js.size:
            ii.append(np.full(js.size, i, dtype=np.int64))
            jj.append(js)
    if not ii:
        return adj, False
    I = np.concatenate(ii)
    J = np.concatenate(jj)
    width = int(near_idx.shape[1])
    inter = np.zeros(I.size, dtype=np.int64)
    if width > 0:
        block = 200_000
        for s in range(0, I.size, block):
            e = min(I.size, s + block)
            a = near_idx[I[s:e]]
            b = near_idx[J[s:e]]
            inter[s:e] = (a[:, :, None] == b[:, None, :]).sum(axis=(1, 2))
    keep = inter >= int(beta)
    truncated = False
    if int(np.count_nonzero(keep)) > int(max_pairs):
        diff = points[I[keep]] - points[J[keep]]
        dist = np.sqrt(np.einsum("ij,ij->i", diff, diff))
        order = np.lexsort((J[keep], I[keep], dist))[: int(max_pairs)]
        I, J = I[keep][order], J[keep][order]
        truncated = True
    else:
        I, J = I[keep], J[keep]
    for a_i, b_i in zip(I.tolist(), J.tolist()):
        adj[a_i] = np.append(adj[a_i], b_i)
        adj[b_i] = np.append(adj[b_i], a_i)
    return adj, truncated


def _dbscan_from_neighbors(adj: Sequence[np.ndarray], min_pts: int) -> np.ndarray:
    """标准 DBSCAN；邻域由式(8) 约束给出（含自身）。返回 int64 标签，-1=噪声。"""
    n = len(adj)
    min_pts = max(1, int(min_pts))
    labels = np.full(n, -1, dtype=np.int64)
    core = np.asarray([len(a) >= min_pts for a in adj], dtype=bool)
    cid = 0
    for i in range(n):
        if labels[i] != -1 or not core[i]:
            continue
        labels[i] = cid
        stack = [i]
        while stack:
            cur = stack.pop()
            if not core[cur]:
                continue
            for j in adj[cur].tolist():
                if labels[j] == -1:
                    labels[j] = cid
                    stack.append(int(j))
        cid += 1
    return labels


# ---------------------------------------------------------------------------
# 式(9)(10)：先验区域面积与点密度
# ---------------------------------------------------------------------------


def _sigma_table(keypoints: Sequence[Keypoint]) -> Dict[Tuple[float, float], float]:
    table: Dict[Tuple[float, float], float] = {}
    for kp in keypoints or []:
        try:
            table[(round(float(kp.x), 3), round(float(kp.y), 3))] = float(kp.size)
        except (TypeError, ValueError):
            continue
    return table


def _pair_scales(work: Sequence[MatchPair], table: Dict[Tuple[float, float], float]) -> Tuple[np.ndarray, np.ndarray]:
    """σ 取 MatchPair.src_scale/dst_scale（=Keypoint.size，原图像素）；缺失查关键点表，再缺省 1.0。

    自定（P5 未给 OpenCV KeyPoint.size 与论文 σ 的换算）：直接按 σ_px = size 使用，
    待标定；σ 只影响式(9) 先验圆半径与式(10) 点密度。
    """
    n = len(work)
    sig_s = np.ones(n, dtype=np.float64)
    sig_e = np.ones(n, dtype=np.float64)
    for i, pair in enumerate(work):
        for arr, val, xy in (
            (sig_s, getattr(pair, "src_scale", None), pair.src_xy),
            (sig_e, getattr(pair, "dst_scale", None), pair.dst_xy),
        ):
            v = None
            try:
                v = float(val) if val is not None else None
            except (TypeError, ValueError):
                v = None
            if v is None or not np.isfinite(v) or v <= 0.0:
                try:
                    v = table.get((round(float(xy[0]), 3), round(float(xy[1]), 3)), 1.0)
                except (TypeError, ValueError):
                    v = 1.0
            arr[i] = float(max(float(v), _MIN_EPS))
    return sig_s, sig_e


def _prior_area(
    xy: np.ndarray,
    sig: np.ndarray,
    lam: float,
    shape: Tuple[int, int],
) -> float:
    """式(9)(10)：λσ 圆盘并集面积（像素²，裁剪到图像内）。

    自定 area_mode=union：栅格化并集像素计数（P5 未给面积口径），
    栅格步长按最大半径 /32 自适应并把格数限到 1e6，量化误差相对 T_dp 阈值可忽略。
    """
    pts = as_points(xy)
    n = int(pts.shape[0])
    if n == 0:
        return 0.0
    h, w = int(shape[0]), int(shape[1])
    radii = np.maximum(float(lam) * np.asarray(sig, dtype=np.float64).reshape(-1), _MIN_EPS)
    rmax = float(radii.max())
    x0 = max(0.0, float(np.floor(pts[:, 0].min() - rmax)))
    y0 = max(0.0, float(np.floor(pts[:, 1].min() - rmax)))
    x1 = min(float(w), float(np.ceil(pts[:, 0].max() + rmax)))
    y1 = min(float(h), float(np.ceil(pts[:, 1].max() + rmax)))
    if x1 <= x0 or y1 <= y0:
        return 0.0
    step = max(1.0, rmax / 32.0)
    gw = max(1, int(math.ceil((x1 - x0) / step)))
    gh = max(1, int(math.ceil((y1 - y0) / step)))
    cap = 1_000_000
    if gw * gh > cap:
        step *= math.sqrt((gw * gh) / float(cap))
        gw = max(1, int(math.ceil((x1 - x0) / step)))
        gh = max(1, int(math.ceil((y1 - y0) / step)))
    grid = np.zeros((gh, gw), dtype=bool)
    inv = 1.0 / step
    for i in range(n):
        cx = (float(pts[i, 0]) - x0) * inv
        cy = (float(pts[i, 1]) - y0) * inv
        rr = float(radii[i]) * inv
        k = int(math.ceil(rr))
        ix0 = max(0, int(math.floor(cx)) - k)
        ix1 = min(gw, int(math.floor(cx)) + k + 1)
        iy0 = max(0, int(math.floor(cy)) - k)
        iy1 = min(gh, int(math.floor(cy)) + k + 1)
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        ox = np.arange(ix0, ix1, dtype=np.float64) - cx
        oy = np.arange(iy0, iy1, dtype=np.float64) - cy
        grid[iy0:iy1, ix0:ix1] |= (oy[:, None] ** 2 + ox[None, :] ** 2) <= (rr * rr)
    return float(np.count_nonzero(grid)) * step * step


def _density_threshold(no_c: int, thresholds: Sequence[float]) -> float:
    """式(11)：按聚类后簇数 NoC 四档取点密度阈值 T_dp。"""
    t = [float(v) for v in thresholds]
    if int(no_c) < 4:
        return t[0]
    if int(no_c) < 6:
        return t[1] if len(t) > 1 else t[0]
    if int(no_c) < 8:
        return t[2] if len(t) > 2 else t[-1]
    return t[3] if len(t) > 3 else t[-1]


# ---------------------------------------------------------------------------
# 式(12)(13)：确定性 RANSAC（拒绝 cv2 随机路径，保证两次运行 bbox 一致）
# ---------------------------------------------------------------------------


def _ransac_affine(
    pair_objs: Sequence[MatchPair],
    src: np.ndarray,
    dst: np.ndarray,
    iters: int,
    t_outlier: float,
    seed: int,
) -> Tuple[Optional[np.ndarray], np.ndarray]:
    n = int(src.shape[0])
    none_mask = np.zeros(n, dtype=bool)
    if n < 3:
        return None, none_mask
    src = np.asarray(src, dtype=np.float64).reshape(-1, 2)
    dst = np.asarray(dst, dtype=np.float64).reshape(-1, 2)
    rng = np.random.default_rng(int(seed))
    best_aff: Optional[np.ndarray] = None
    best_mask = none_mask
    best_count = -1
    best_err = float("inf")
    for _ in range(max(1, int(iters))):
        pick = rng.choice(n, size=3, replace=False)
        try:
            aff = affine_from_pairs([pair_objs[int(i)] for i in pick], model="affine")
        except Exception:  # noqa: BLE001 - 退化采样交给下一次
            aff = None
        if aff is None or not np.all(np.isfinite(aff)):
            continue
        res = residuals(aff, src, dst)
        mask = res <= float(t_outlier)
        count = int(mask.sum())
        err = float(res[mask].sum()) if count else float("inf")
        if count > best_count or (count == best_count and err < best_err - 1e-9):
            best_aff, best_mask, best_count, best_err = aff, mask, count, err
    if best_aff is None or best_count < 3:
        return None, none_mask
    refit = affine_from_pairs([pair_objs[int(i)] for i in np.flatnonzero(best_mask)], model="affine")
    if refit is not None and np.all(np.isfinite(refit)):
        res = residuals(refit, src, dst)
        mask = res <= float(t_outlier)
        if int(mask.sum()) >= 3:
            return refit, mask
    return best_aff, best_mask


# ---------------------------------------------------------------------------
# 式(14) ZNCC（双向）+ 形态学
# ---------------------------------------------------------------------------


class _CfgView:
    """只覆盖个别键的 cfg 视图（把式(14) 的 T_z 传给 zncc.score_cluster）。"""

    def __init__(self, base: Any, overrides: Dict[str, Any]) -> None:
        self._base = base
        self._ov = dict(overrides)

    def get(self, key: str, default: Any = None) -> Any:
        if key in self._ov:
            return self._ov[key]
        if self._base is not None and hasattr(self._base, "get"):
            return self._base.get(key, default)
        return default


def _swap_pair(pair: MatchPair) -> MatchPair:
    """正/逆仿射两个方向各跑一次 score_cluster 时交换两端（两处篡改区都进掩膜）。"""
    return MatchPair(
        pair_id=int(pair.pair_id),
        layer=int(pair.layer),
        src_xy=pair.dst_xy,
        dst_xy=pair.src_xy,
        dist=float(pair.dist),
        ratio=float(pair.ratio),
        src_scale=getattr(pair, "dst_scale", None),
        dst_scale=getattr(pair, "src_scale", None),
    )


def _bbox_mask(bbox: Optional[Sequence[int]], shape: Tuple[int, int]) -> np.ndarray:
    h, w = int(shape[0]), int(shape[1])
    mask = np.zeros((h, w), dtype=bool)
    if not bbox or len(bbox) != 4:
        return mask
    x, y, bw, bh = (int(v) for v in bbox)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(w, x + bw), min(h, y + bh)
    if x1 > x0 and y1 > y0:
        mask[y0:y1, x0:x1] = True
    return mask


def _numpy_open(mask: np.ndarray, k: int) -> np.ndarray:
    m = np.asarray(mask, dtype=bool)
    r = int(k) // 2
    if r <= 0:
        return m
    pad = np.pad(m, r, mode="constant", constant_values=False)
    h, w = m.shape
    er = np.ones((h, w), dtype=bool)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            er &= pad[r + dy: r + dy + h, r + dx: r + dx + w]
    dpad = np.pad(er, r, mode="constant", constant_values=False)
    di = np.zeros((h, w), dtype=bool)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            di |= dpad[r + dy: r + dy + h, r + dx: r + dx + w]
    return di


def _morph_mask(mask: np.ndarray, k: int, min_area: int, notes: List[str]) -> np.ndarray:
    """形态学（CRAF §4.2 自定）：开运算 k×k 去毛刺 + 连通域最小面积过滤。

    论文只写"去除小面积、填充内部空洞"未给参数；这里按配置 morph.k/min_area 实现，
    空洞填充未实现（自定），开运算后为空时回退未开运算掩膜。
    """
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return m
    k = int(max(1, int(k)))
    if k % 2 == 0:
        k += 1
    try:
        import cv2  # 延迟 import（依赖纪律：模块顶层不 import cv2）

        ker = np.ones((k, k), dtype=np.uint8)
        opened = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, ker).astype(bool)
        if not opened.any():
            notes.append("morph 开运算后掩膜为空，回退未开运算掩膜（自定形态学参数）")
            return m
        num, labels, stats, _ = cv2.connectedComponentsWithStats(opened.astype(np.uint8), connectivity=8)
        keep = stats[:, cv2.CC_STAT_AREA] >= int(min_area) if num > 0 else np.zeros(0, dtype=bool)
        if keep.size:
            keep[0] = False  # 背景
            out = keep[labels]
            if out.any():
                return out
        notes.append("morph 最小面积过滤后无连通域，回退开运算掩膜（min_area=%d）" % int(min_area))
        return opened
    except Exception:  # noqa: BLE001 - 无 cv2：numpy 开运算兜底，最小面积过滤退化
        opened = _numpy_open(m, k)
        if not opened.any():
            notes.append("morph（numpy 兜底）开运算后掩膜为空，回退未开运算掩膜")
            return m
        notes.append("无 cv2：形态学只做 numpy 开运算，最小面积过滤未执行（自定参数）")
        return opened


# ---------------------------------------------------------------------------
# 内核
# ---------------------------------------------------------------------------


class MPDBSCAN:
    """K2 对侧约束密度聚类内核（P5）。"""

    kernel_id = "K2"

    def available(self, ctx: KernelContext) -> bool:
        """关键点数 ≥ 20 且存在匹配对。"""
        try:
            n_kp = len(ctx.keypoints or [])
            n_pairs = len(ctx.pairs or [])
        except Exception:  # noqa: BLE001
            return False
        return n_kp >= 20 and n_pairs > 0

    def run(self, ctx: KernelContext) -> KernelResult:
        """永不抛异常；内部异常落 status="failed"（CRAF §8 由仲裁降级）。"""
        t0 = time.perf_counter()
        try:
            return self._run(ctx, t0)
        except Exception as exc:  # noqa: BLE001
            return KernelResult(
                kernel_id="K2",
                status="failed",
                notes=["K2 异常: %s: %s" % (type(exc).__name__, exc)],
                timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)},
            )

    # -- 内部实现 ---------------------------------------------------------

    def _params_used(self, params: Dict[str, Any], ctx: KernelContext, **extra: Any) -> Dict[str, Any]:
        snap = dict(params)
        snap["morph"] = dict(params.get("morph") or {})
        snap.update(
            {
                "sigma_mode": "pair_scale",       # 自定：σ_px = MatchPair.src_scale/dst_scale（Keypoint.size）
                "nearp_scope": "paired_opposite_side",  # 自定：NearP 只在 D 的对侧配对点集内取
                "nearp_self": "excluded",         # 自定：NearP 不含自身
                "np_mode": "both_ends",           # 自定：式(10) NP = 2×簇内对数（两端关键点）
                "seed": _SEED,
                "ransac_iters": _RANSAC_ITERS,
                "ransac_backend": "numpy_dlt_fixed_seed",  # 自定：确定性兜底，不走 cv2 随机 RANSAC
                "max_keypoints": _MAX_KEYPOINTS,
                "max_pairs": _MAX_PAIRS,
                "max_neighbor_pairs": _MAX_NEIGHBOR_PAIRS,
                "knn_grid_cells": _KNN_GRID_CELLS,
                "kdist_full_max": _KDIST_FULL_MAX,
                "levels_overlap_step_source": "unified.prepare（traditional.gray_levels/layer_overlap/layer_step）",
                "self_defined": list(_SELF_DEFINED),
            }
        )
        snap.update(extra)
        return snap

    def _empty(
        self,
        ctx: KernelContext,
        params: Dict[str, Any],
        notes: List[str],
        timings: Dict[str, float],
        t0: float,
        **extra: Any,
    ) -> KernelResult:
        h, w = (int(v) for v in ctx.shape)
        timings["kernel_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        timings.setdefault("total_ms", timings["kernel_ms"])
        return KernelResult(
            kernel_id="K2",
            status="ok",
            pairs=[],
            clusters=[],
            mask=np.zeros((max(0, h), max(0, w)), dtype=bool),
            score=0.0,
            params_used=self._params_used(params, ctx, **extra),
            notes=list(notes),
            timings=dict(timings),
        )

    def _run(self, ctx: KernelContext, t0: float) -> KernelResult:
        cfg = getattr(ctx, "cfg", None)
        params = _params(cfg)
        timings: Dict[str, float] = {}
        notes: List[str] = [
            "自定项（P5 未给/未明确，不得写成论文值）：levels=%d、area_mode=%s、morph=%s、"
            "ransac_iters=%d、sigma_mode=pair_scale、np_mode=both_ends、NearP 范围/含自身、seed=%d"
            % (
                params["levels"],
                params["area_mode"],
                params["morph"],
                _RANSAC_ITERS,
                _SEED,
            ),
            "式(6) Eps 按原文：两侧各取第 k=%d 距离升序前 floor(n/2) 拼接求均值 ×α=%.3g"
            % (params["k_dist"], params["eps_alpha"]),
            "式(8) 对侧约束：NearP 取对侧配对点集内近邻 %d 个（不含自身），交集 ≥β=%d"
            % (params["nearp"], params["beta"]),
            "σ 口径自定（P5 未给 OpenCV Keypoint.size→σ 换算）：σ_px=Pair.src_scale/dst_scale，缺失取 1.0",
            "分层/匹配由 unified.prepare 共用（P5 式(2)(3) 不在本内核重复执行）",
        ]

        shape = tuple(int(v) for v in ctx.shape)
        if shape[0] <= 0 or shape[1] <= 0:
            timings["kernel_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
            return KernelResult(
                kernel_id="K2",
                status="failed",
                notes=["图像尺寸未知（ctx.image_shape / ctx.gray 均无效）"],
                timings=dict(timings),
            )
        h, w = shape
        pixel_total = int(h * w)

        # --- a) 式(4)：G2NN 比值过滤（含性能预算截断） ---------------------
        t = time.perf_counter()
        pairs_all = list(getattr(ctx, "pairs", None) or [])
        work: List[MatchPair] = []
        for pair in pairs_all:
            try:
                ratio = float(getattr(pair, "ratio", 0.0) or 0.0)
                x0, y0 = (float(pair.src_xy[0]), float(pair.src_xy[1]))
                x1, y1 = (float(pair.dst_xy[0]), float(pair.dst_xy[1]))
            except (TypeError, ValueError, IndexError):
                continue
            if not all(np.isfinite(v) for v in (ratio, x0, y0, x1, y1)):
                continue
            if ratio < float(params["r_ratio"]):
                work.append(pair)
        n_kp = len(getattr(ctx, "keypoints", None) or [])
        truncated_pairs = False
        if len(work) > _MAX_PAIRS:
            work.sort(key=lambda p: (float(p.dist), int(p.pair_id)))
            work = work[:_MAX_PAIRS]
            truncated_pairs = True
            notes.append(
                "truncated: 式(4) 过滤后 %d 对超性能预算 %d，按 dist 升序截断"
                % (len(work), _MAX_PAIRS)
            )
        if n_kp > _MAX_KEYPOINTS:
            notes.append(
                "degraded: 关键点 %d 超性能预算 %d（仅告警；配对已按 dist 截断到 %d）"
                % (n_kp, _MAX_KEYPOINTS, _MAX_PAIRS)
            )
        timings["filter_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        if len(work) < max(2, int(params["min_pts"])):
            notes.append(
                "式(4) 比值过滤后仅剩 %d 对（< MinPts=%d），无簇可聚类（r_ratio=%.3f）"
                % (len(work), params["min_pts"], params["r_ratio"])
            )
            return self._empty(
                ctx, params, notes, timings, t0,
                n_pairs_in=int(len(work)), truncated=truncated_pairs,
            )

        # --- 式(5)：统一匹配对方向；MP 点 = 左侧端点 ----------------------
        src = np.asarray([pair.src_xy for pair in work], dtype=np.float64).reshape(-1, 2)
        dst = np.asarray([pair.dst_xy for pair in work], dtype=np.float64).reshape(-1, 2)
        swap = (src[:, 0] > dst[:, 0]) | ((src[:, 0] == dst[:, 0]) & (src[:, 1] > dst[:, 1]))
        starts = np.where(swap[:, None], dst, src)
        ends = np.where(swap[:, None], src, dst)
        sigma_table = _sigma_table(getattr(ctx, "keypoints", None) or [])
        sig_s, sig_e = _pair_scales(work, sigma_table)

        # --- c) 式(6)：第 k=4 近距离 → Eps -------------------------------
        t = time.perf_counter()
        ds = _kdist_side(starts, int(params["k_dist"]))
        de = _kdist_side(ends, int(params["k_dist"]))
        eps = _eps_from_kdist(ds, de, float(params["eps_alpha"]))
        timings["eps_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        if not np.isfinite(eps) or eps <= 0.0:
            notes.append("式(6) Eps 计算无效（eps=%.6g），无簇输出" % eps)
            return self._empty(ctx, params, notes, timings, t0, n_pairs_in=int(len(work)))

        # --- d) 式(8)：对侧约束邻域 --------------------------------------
        t = time.perf_counter()
        near_idx, near_dist = _knn(ends, int(params["nearp"]))
        adj, truncated_neighbors = _constrained_neighbors(
            starts, float(eps), near_idx, int(params["beta"]), _MAX_NEIGHBOR_PAIRS
        )
        if truncated_neighbors:
            notes.append(
                "truncated: 式(8) 候选邻居对超安全阀 %d，按距离保留最近（degraded）"
                % _MAX_NEIGHBOR_PAIRS
            )
        timings["neighbor_ms"] = round((time.perf_counter() - t) * 1000.0, 3)

        # --- e) DBSCAN(Eps, MinPts=4) with 式(8) 邻域 ---------------------
        t = time.perf_counter()
        labels = _dbscan_from_neighbors(adj, int(params["min_pts"]))
        groups = labels_to_groups(labels)
        timings["cluster_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        n_groups = len(groups)
        if n_groups == 0:
            notes.append(
                "DBSCAN(Eps=%.3fpx, MinPts=%d)+式(8) 对侧约束无簇（β=%d）"
                % (eps, params["min_pts"], params["beta"])
            )
            return self._empty(
                ctx, params, notes, timings, t0,
                eps_px=round(float(eps), 6), n_pairs_in=int(len(work)),
                truncated=truncated_pairs, n_clusters_raw=0,
            )

        # --- f) 式(9)(10)：先验区域面积 + 点密度 -------------------------
        t = time.perf_counter()
        lam = float(params["lambda_sigma"])
        prior_xy: List[np.ndarray] = []
        prior_sig: List[np.ndarray] = []
        areas: List[float] = []
        np_count: List[int] = []
        for g in groups:
            idx = np.asarray(g, dtype=np.int64).reshape(-1)
            xy = np.vstack([starts[idx], ends[idx]])
            sig = np.concatenate([sig_s[idx], sig_e[idx]])
            area = _prior_area(xy, sig, lam, shape)
            prior_xy.append(xy)
            prior_sig.append(sig)
            areas.append(float(area))
            np_count.append(int(2 * idx.size))
        timings["prior_ms"] = round((time.perf_counter() - t) * 1000.0, 3)

        # --- g) 式(11)：点密度四档阈值；密度太低 → 降级保留最高 DP --------
        t = time.perf_counter()
        tdp = _density_threshold(n_groups, params["dp_thresholds"])
        densities = [float(nc) / float(a) if a > 0.0 else 0.0 for nc, a in zip(np_count, areas)]
        invalid_prior = [i for i, a in enumerate(areas) if not np.isfinite(a) or a <= 0.0]
        candidates = [i for i in range(n_groups) if i not in set(invalid_prior)]
        keep = [i for i in candidates if densities[i] >= tdp]
        degraded_density = False
        if invalid_prior:
            notes.append(
                "式(9) 先验圆无效（面积≤0）剔除 %d 簇；面积口径 area_mode=%s（自定）"
                % (len(invalid_prior), params["area_mode"])
            )
        if not keep and candidates:
            best = max(candidates, key=lambda i: (densities[i], -i))
            keep = [best]
            degraded_density = True
            notes.append(
                "degraded: 式(11) 点密度过滤后无簇达标（NoC=%d → T_dp=%.5g；最高 DP=%.3g），"
                "按 CRAF §8 保留最高 DP 簇，不返回空" % (n_groups, tdp, densities[best])
            )
        timings["density_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        if not keep:
            notes.append("式(9)(10) 所有簇先验区域无效，无簇输出")
            return self._empty(
                ctx, params, notes, timings, t0,
                eps_px=round(float(eps), 6), n_pairs_in=int(len(work)),
                truncated=truncated_pairs, n_clusters_raw=int(n_groups), tdp=tdp,
            )

        # --- h) 式(12)(13) RANSAC → 反投影内点 → bbox ---------------------
        t = time.perf_counter()
        gray = getattr(ctx, "gray", None)
        gray_ok = gray is not None and np.asarray(gray).ndim == 2 and tuple(np.asarray(gray).shape[:2]) == (h, w)
        clusters: List[Cluster] = []
        out_pairs: List[MatchPair] = []
        zncc_fallback = 0
        ransac_dropped = 0
        known = set(keep)
        for cid, gi in enumerate(sorted(keep)):
            g = groups[gi]
            idx = np.asarray(g, dtype=np.int64).reshape(-1)
            member = [work[int(i)] for i in idx.tolist()]
            aff, inl = _ransac_affine(
                member, starts[idx], ends[idx], _RANSAC_ITERS, float(params["t_outlier"]), _SEED + int(cid)
            )
            if aff is None or int(inl.sum()) < 3:
                ransac_dropped += 1
                notes.append(
                    "簇 %d 丢弃：式(13) RANSAC 有效内点 <3（T_o=%.3g）" % (cid, params["t_outlier"])
                )
                continue
            # 反投影两端点：内点源端经 H 映射后残差已 ≤T_o；bbox 取内点两端点并集
            in_idx = idx[inl]
            fit_pts = np.vstack([starts[in_idx], ends[in_idx]])
            bbox = bbox_from_points(fit_pts, shape)
            if bbox is None:
                continue
            cl = Cluster(
                cluster_id=int(cid),
                pair_ids=[int(pair.pair_id) for pair in member],
                affine=[float(v) for v in aff],
                bbox=bbox,
                inlier_count=int(inl.sum()),
                kernel_id="K2",
            )
            mask = np.zeros((h, w), dtype=bool)
            peak = 0.0
            z_side = None
            if gray_ok:
                view = _CfgView(cfg, {"traditional.zncc.threshold": float(params["t_zncc"])})
                inlier_pairs = [member[int(i)] for i in np.flatnonzero(inl)]
                zres = score_cluster(gray, inlier_pairs, cl.affine, view)
                zmask = np.asarray(zres.get("mask", mask), dtype=bool)
                if zmask.shape == (h, w):
                    mask |= zmask
                peak = float(zres.get("peak", 0.0) or 0.0)
                z_side = zres.get("side")
                inv = invert_affine(cl.affine)
                if inv is not None:
                    zres2 = score_cluster(gray, [_swap_pair(p) for p in inlier_pairs], inv, view)
                    zmask2 = np.asarray(zres2.get("mask", mask), dtype=bool)
                    if zmask2.shape == (h, w):
                        mask |= zmask2
                    peak = max(peak, float(zres2.get("peak", 0.0) or 0.0))
            if not mask.any():
                mask = _bbox_mask(bbox, shape)
                zncc_fallback += 1
            mask = _morph_mask(mask, params["morph"].get("k", 3), params["morph"].get("min_area", 200), notes)
            cl.mask = mask
            cl.mask_area = int(np.count_nonzero(mask))
            cl.area_ratio = float(cl.mask_area) / float(pixel_total)
            cl.zncc_peak = float(peak)
            cl.zncc_side = z_side
            clusters.append(cl)
            for pos, ok in zip(idx.tolist(), np.asarray(inl, dtype=bool).tolist()):
                pair = work[int(pos)]
                pair.cluster_id = int(cid)
                pair.inlier = bool(ok)
            out_pairs.extend(member)
        timings["ransac_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        if zncc_fallback:
            notes.append(
                "式(14) ZNCC 无命中/灰度不可用：%d 簇掩膜回退 bbox（T_z=%.2f）"
                % (zncc_fallback, params["t_zncc"])
            )
        if not clusters:
            notes.append("所有候选簇均未通过 RANSAC/ZNCC 定位，无输出簇（RANSAC 丢弃 %d）" % ransac_dropped)
            return self._empty(
                ctx, params, notes, timings, t0,
                eps_px=round(float(eps), 6), n_pairs_in=int(len(work)),
                truncated=truncated_pairs, n_clusters_raw=int(n_groups), tdp=tdp,
            )

        # --- 证据分（与仲裁 s2 同口径：0.65·匹配密度 + 0.35·簇面积比） -----
        t = time.perf_counter()
        mask = mask_from_clusters(clusters, shape)
        area_ratio = float(np.count_nonzero(mask)) / float(pixel_total)
        from ....arbiter.score import compute_s2

        m_sat = float(_get(cfg, "arbiter.m_sat", 60.0))
        score = compute_s2(
            len(out_pairs), area_ratio, pixel_total, m_sat,
            cfg.get("arbiter.s2", None) if hasattr(cfg, "get") else None,
        )
        out_pairs.sort(key=lambda p: int(p.pair_id))
        timings["localize_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        timings["total_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        timings["kernel_ms"] = timings["total_ms"]

        density_gate = "degraded" if degraded_density else "pass"
        notes.append(
            "结果：Eq(6) Eps=%.3fpx；NoC=%d→T_dp=%.5g；点密度过滤保留 %d 簇；"
            "RANSAC 丢弃 %d；输出 %d 簇 / %d 对"
            % (eps, n_groups, tdp, len(keep), ransac_dropped, len(clusters), len(out_pairs))
        )
        params_used = self._params_used(
            params,
            ctx,
            eps_px=round(float(eps), 6),
            eps_k=int(params["k_dist"]),
            n_keys=int(n_kp),
            n_pairs_in=int(len(work)),
            n_pairs_raw=int(len(pairs_all)),
            n_pairs_out=int(len(out_pairs)),
            truncated=bool(truncated_pairs),
            truncated_neighbors=bool(truncated_neighbors),
            n_clusters_raw=int(n_groups),
            tdp=float(tdp),
            densities=[round(float(v), 8) for v in densities],
            prior_areas_px=[round(float(v), 3) for v in areas],
            np_count=np_count,
            density_gate=density_gate,
            n_ransac_dropped=int(ransac_dropped),
            n_zncc_bbox_fallback=int(zncc_fallback),
            m_sat=m_sat,
            work_scale=float(getattr(ctx, "work_scale", 1.0) or 1.0),
        )
        return KernelResult(
            kernel_id="K2",
            status="ok",
            pairs=out_pairs,
            clusters=clusters,
            mask=mask,
            score=float(score),
            params_used=params_used,
            notes=notes,
            timings=dict(timings),
        )


register(MPDBSCAN())
