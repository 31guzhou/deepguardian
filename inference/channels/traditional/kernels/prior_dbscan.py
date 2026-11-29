"""K3 先验密度聚类内核（P3《先验密度聚类与点密度_社交媒体图像复制移动伪造检测》Springer 2025, pp.239-257）。

实现链（docs/CRAF_DESIGN.md §4.3）：式(4) G2NN 比值过滤 → 式(2) 点密度门限
→ 式(6) 统一匹配方向 → 式(7) 自适应半径 r1 = α·mean(‖start-end‖) → 式(8) DBSCAN(r1, MinPts)
→ 式(9) 先验圆（βσ）→ 式(10) 等面积圆 r=√(Ap/π) → 式(11) 新半径 r2=γ·r → 用 r2 重跑 DBSCAN
（迭代 n_iter 次，多数票保留）→ 每簇 RANSAC（式(13)）→ 仿射（式(12)）→ bbox → ZNCC（式(16)(17) T2）掩膜。

不可替代能力 = **半径自校正**：r2 由每个簇自己的先验面积给出。固定 Eps 只能取全局折中值
（为大区调大 → 小区被吞/误并；为小区调小 → 大区碎成多簇），而本内核逐簇把聚类半径缩到
"该簇先验区域等面积圆半径的 γ=1/3"，因此同图大区与小区并存时两者都能保持。

口径红线（CRAF_DESIGN §10）：
- 自定参数（论文未给，不得写成论文值）集中在 params_used["self_defined"]：merge_vote（多数票阈值）、
  sigma_mode（σ→像素换算）、prior_area_mode（先验面积栅格化）、seed、track_jaccard。
- 式(13) 原文为平方范数 0‖Hk-k'‖²₂ ≤ T1=9；本实现按**距离 ≤ sqrt(T1)=3px** 判定并注明。
- 式(2) 不满足时论文动作是**上采样提升点密度**；本引擎不二次上采样（避免重跑 SIFT、破坐标口径），
  故只标记 degraded 后继续（见 density_gate）。
- 本模块顶层只 import numpy/标准库/本项目；cv2 不 import（RANSAC 走 numpy 兜底，保证确定性）。
"""
from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ....dgcommon.types import Cluster, Keypoint, MatchPair
from .base import KernelContext, KernelResult, mask_from_clusters, register
from .density import as_points, dbscan
from .locate import bbox_from_points
from ..ransac import affine_from_pairs, residuals
from ..zncc import score_cluster

__all__ = ["PriorDBSCAN"]

# 自定项（P3 未给；CRAF_DESIGN §4.3 "状态=自定"）
_SELF_DEFINED = ("merge_vote", "sigma_mode", "prior_area_mode", "seed", "track_jaccard")
_SEED = 42                 # 自定：固定 RNG 种子，保证两次运行 bbox 完全一致
_TRACK_JACCARD = 0.5       # 自定：跨迭代"同一簇"的成员 Jaccard 匹配下限（容许多数票）
_MIN_EPS = 1e-6

_DEFAULTS: Dict[str, Any] = {
    "n_p": 10000.0,
    "t_rho": 0.005,
    "r_ratio": 0.6,
    "r_alpha": 0.1,
    "min_pts": 5,
    "min_pairs": 5,
    "beta": 14.0,
    "gamma": 0.3333,
    "t1": 9.0,
    "t2": 0.5,
    "ransac_iters": 50,
    "n_iter": 10,
    "merge_vote": 6,
    "sigma_mode": "approx",
}


def _get(cfg: Any, key: str, default: Any) -> Any:
    if cfg is not None and hasattr(cfg, "get"):
        value = cfg.get(key, None)
        if value is not None:
            return value
    return default


def _params(cfg: Any) -> Dict[str, Any]:
    """读 kernels.prior_dbscan.*（缺省值 = DG/config/config.yaml 同值）。"""
    g = lambda k: _get(cfg, "kernels.prior_dbscan." + k, _DEFAULTS[k])
    return {
        "n_p": float(g("n_p")),
        "t_rho": float(g("t_rho")),
        "r_ratio": float(g("r_ratio")),
        "r_alpha": float(g("r_alpha")),
        "min_pts": int(g("min_pts")),
        "min_pairs": int(g("min_pairs")),
        "beta": float(g("beta")),
        "gamma": float(g("gamma")),
        "t1": float(g("t1")),
        "t2": float(g("t2")),
        "ransac_iters": int(g("ransac_iters")),
        "n_iter": int(g("n_iter")),
        "merge_vote": int(g("merge_vote")),
        "sigma_mode": str(g("sigma_mode")),
    }


def _clip01(value: float) -> float:
    return float(min(1.0, max(0.0, float(value))))


# ---------------------------------------------------------------------------
# 式(9) 的 σ→像素换算（自定）与先验面积
# ---------------------------------------------------------------------------


def _sigma_px(kp: Optional[Keypoint]) -> float:
    """自定（P3 未给）：σ_px = σ_kp × 2^(octave/3)，缺失取 1.0。

    本项目 Keypoint 无独立 σ 字段：σ_kp 取 kp.size（SIFT 关键点尺寸，已是原图像素），
    octave 取 kp.layer（灰度分层号，作为八度近似），见 CRAF_DESIGN §4.3 末行。
    """
    try:
        size = float(getattr(kp, "size", 0.0) or 0.0)
    except (TypeError, ValueError):
        size = 0.0
    if size <= 0.0:
        return 1.0
    try:
        layer = int(getattr(kp, "layer", 0) or 0)
    except (TypeError, ValueError):
        layer = 0
    return float(size) * float(2.0 ** (layer / 3.0))


def _sigma_lookup(keypoints: Sequence[Keypoint]) -> Dict[Tuple[float, float], float]:
    table: Dict[Tuple[float, float], float] = {}
    for kp in keypoints or []:
        try:
            table[(round(float(kp.x), 3), round(float(kp.y), 3))] = _sigma_px(kp)
        except (TypeError, ValueError):
            continue
    return table


def _point_sigmas(points: np.ndarray, table: Dict[Tuple[float, float], float]) -> np.ndarray:
    out = np.ones(int(points.shape[0]), dtype=np.float64)
    for i, (x, y) in enumerate(points.tolist()):
        value = table.get((round(float(x), 3), round(float(y), 3)))
        if value is not None:
            out[i] = float(max(value, _MIN_EPS))
    return out


def _prior_equal_radius(points: np.ndarray, sigmas: np.ndarray, beta: float) -> float:
    """式(9)+(10)：先验区域 = 每个关键点的圆盘 ∪；等面积圆 r = √(Ap/π)。

    面积用自适应栅格估计（每圆盘直径 ≤ ~64 格、总格数 ≤ 4e6），属自定实现
    （prior_area_mode=raster）；Ap 只用于式(11) 的半径换算，量化步长相对簇尺度很小。
    """
    n = int(points.shape[0])
    if n == 0:
        return 0.0
    radii = np.maximum(float(beta) * np.asarray(sigmas, dtype=np.float64).reshape(-1), _MIN_EPS)
    rmax = float(radii.max())
    xs = np.asarray(points, dtype=np.float64)[:, 0]
    ys = np.asarray(points, dtype=np.float64)[:, 1]
    x0 = float(np.floor(xs.min() - rmax))
    y0 = float(np.floor(ys.min() - rmax))
    x1 = float(np.ceil(xs.max() + rmax))
    y1 = float(np.ceil(ys.max() + rmax))
    width = max(1.0, x1 - x0)
    height = max(1.0, y1 - y0)
    step = max(1.0, rmax / 32.0)
    gw = max(1, int(math.ceil(width / step)))
    gh = max(1, int(math.ceil(height / step)))
    cap = 4_000_000
    if gw * gh > cap:
        step *= math.sqrt((gw * gh) / float(cap))
        gw = max(1, int(math.ceil(width / step)))
        gh = max(1, int(math.ceil(height / step)))
    grid = np.zeros((gh, gw), dtype=bool)
    inv = 1.0 / step
    for i in range(n):
        cx = (float(xs[i]) - x0) * inv
        cy = (float(ys[i]) - y0) * inv
        k = int(math.ceil(float(radii[i]) * inv))
        if k <= 0:
            k = 1
        ix0 = max(0, int(math.floor(cx)) - k)
        ix1 = min(gw, int(math.floor(cx)) + k + 1)
        iy0 = max(0, int(math.floor(cy)) - k)
        iy1 = min(gh, int(math.floor(cy)) + k + 1)
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        ox = np.arange(ix0, ix1, dtype=np.float64) - cx
        oy = np.arange(iy0, iy1, dtype=np.float64) - cy
        rr = float(radii[i]) * inv
        disc = (oy[:, None] ** 2 + ox[None, :] ** 2) <= (rr * rr)
        grid[iy0:iy1, ix0:ix1] |= disc
    area = float(np.count_nonzero(grid)) * step * step
    if area <= 0.0:
        return 0.0
    return float(math.sqrt(area / math.pi))


# ---------------------------------------------------------------------------
# 式(8) 的聚类：按起点/终点分集聚 + 按匹配对数配对（>4 对）
# ---------------------------------------------------------------------------


def _split_and_match(
    pair_ids: np.ndarray,
    starts: np.ndarray,
    ends: np.ndarray,
    eps_start: float,
    eps_end: float,
    min_pts: int,
    min_pairs: int,
) -> List[np.ndarray]:
    """对 pair_ids 的起点集/终点集分别 DBSCAN，再按"共享匹配对数 ≥ min_pairs"配对。"""
    idx = np.asarray(pair_ids, dtype=np.int64).reshape(-1)
    if idx.size == 0:
        return []
    labels_s = dbscan(as_points(starts[idx]), float(eps_start), int(min_pts))
    labels_e = dbscan(as_points(ends[idx]), float(eps_end), int(min_pts))
    counts: Dict[Tuple[int, int], int] = {}
    members: Dict[Tuple[int, int], List[int]] = {}
    for pos in range(idx.size):
        cs, ce = int(labels_s[pos]), int(labels_e[pos])
        if cs < 0 or ce < 0:
            continue
        key = (cs, ce)
        counts[key] = counts.get(key, 0) + 1
        members.setdefault(key, []).append(int(idx[pos]))
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))
    used_s: set = set()
    used_e: set = set()
    groups: List[np.ndarray] = []
    for (cs, ce), count in ordered:
        if count < int(min_pairs):
            break  # 已按对数降序，后续不可能达标
        if cs in used_s or ce in used_e:
            continue
        used_s.add(cs)
        used_e.add(ce)
        groups.append(np.asarray(sorted(members[(cs, ce)]), dtype=np.int64))
    groups.sort(key=lambda g: int(g[0]))
    return groups


def _refine_groups(
    groups: Sequence[np.ndarray],
    starts: np.ndarray,
    ends: np.ndarray,
    sig_s: np.ndarray,
    sig_e: np.ndarray,
    params: Dict[str, Any],
    diag: Dict[str, List[float]],
) -> List[np.ndarray]:
    """式(9)-(11)：用每簇自己的先验半径 r2 重跑 DBSCAN（簇内），再配对。

    细化不出新配对时保留原簇（半径已收敛，避免迭代把有效簇缩没）。
    """
    out: List[np.ndarray] = []
    beta = float(params["beta"])
    gamma = float(params["gamma"])
    for g in groups:
        idx = np.asarray(g, dtype=np.int64).reshape(-1)
        if idx.size < int(params["min_pairs"]):
            continue
        r_s = gamma * _prior_equal_radius(starts[idx], sig_s[idx], beta)
        r_e = gamma * _prior_equal_radius(ends[idx], sig_e[idx], beta)
        eps_s = max(r_s, _MIN_EPS)
        eps_e = max(r_e, _MIN_EPS)
        diag.setdefault("r2_px", []).extend([eps_s, eps_e])
        sub = _split_and_match(
            idx, starts, ends, eps_s, eps_e, int(params["min_pts"]), int(params["min_pairs"])
        )
        if sub:
            out.extend(sub)
        else:
            out.append(idx)
    out.sort(key=lambda g: int(g[0]) if g.size else 0)
    return out


# ---------------------------------------------------------------------------
# 式(13) RANSAC：按平方范数阈值 T1=9 的等价欧氏距离 ≤3px 判内点
# ---------------------------------------------------------------------------


def _ransac_affine(
    pair_objs: Sequence[MatchPair],
    src: np.ndarray,
    dst: np.ndarray,
    iters: int,
    inlier_dist: float,
    seed: int,
) -> Tuple[Optional[np.ndarray], np.ndarray]:
    """确定性 RANSAC（固定 seed）：3 对采样 → 6 自由度仿射（式(12)）→ 内点计数 → 重拟合。

    原文式(13) 为平方范数 ‖Hk-k'‖²₂ ≤ T1=9，故内点判据取欧氏距离 ≤ √T1 = 3px。
    """
    n = int(src.shape[0])
    mask_none = np.zeros(n, dtype=bool)
    if n < 3:
        return None, mask_none
    src = np.asarray(src, dtype=np.float64).reshape(-1, 2)
    dst = np.asarray(dst, dtype=np.float64).reshape(-1, 2)
    rng = np.random.default_rng(int(seed))
    best_aff: Optional[np.ndarray] = None
    best_mask = mask_none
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
        mask = res <= float(inlier_dist)
        count = int(mask.sum())
        err = float(res[mask].sum()) if count else float("inf")
        if count > best_count or (count == best_count and err < best_err - 1e-9):
            best_aff, best_mask, best_count, best_err = aff, mask, count, err
    if best_aff is None or best_count < 3:
        return None, mask_none
    refit = affine_from_pairs([pair_objs[i] for i in np.where(best_mask)[0]], model="affine")
    if refit is not None and np.all(np.isfinite(refit)):
        res = residuals(refit, src, dst)
        mask = res <= float(inlier_dist)
        if int(mask.sum()) >= 3:
            return refit, mask
    return best_aff, best_mask


# ---------------------------------------------------------------------------
# 多数票（n_iter 次迭代中 ≥ merge_vote 次命中）
# ---------------------------------------------------------------------------


def _sig(group: np.ndarray) -> frozenset:
    return frozenset(int(v) for v in np.asarray(group).reshape(-1).tolist())


def _vote(tracks: List[Dict[str, Any]], groups: Sequence[np.ndarray], weight: int) -> None:
    """簇身份跟踪：与已有 track 成员 Jaccard ≥ track_jaccard 视为同一簇并累加票数。"""
    weight = int(weight)
    if weight <= 0:
        return
    used: set = set()
    order = sorted(range(len(groups)), key=lambda i: (int(np.min(groups[i])), len(groups[i])))
    for gi in order:
        gset = _sig(groups[gi])
        best_i = -1
        best_j = 0.0
        for ti, tr in enumerate(tracks):
            if ti in used:
                continue
            inter = len(gset & tr["sig"])
            union = len(gset) + len(tr["sig"]) - inter
            jac = (inter / float(union)) if union else 0.0
            if jac > best_j + 1e-12:
                best_i, best_j = ti, jac
        if best_i >= 0 and best_j >= _TRACK_JACCARD:
            tracks[best_i]["votes"] += weight
            tracks[best_i]["sig"] = gset
            tracks[best_i]["pairs"] = np.asarray(sorted(gset), dtype=np.int64)
            used.add(best_i)
        else:
            tracks.append(
                {"votes": weight, "sig": gset, "pairs": np.asarray(sorted(gset), dtype=np.int64)}
            )


# ---------------------------------------------------------------------------
# 内核
# ---------------------------------------------------------------------------


class _CfgView:
    """只覆盖个别键的 cfg 视图（把式(17) 的 T2 传给 zncc.score_cluster）。"""

    def __init__(self, base: Any, overrides: Dict[str, Any]) -> None:
        self._base = base
        self._ov = dict(overrides)

    def get(self, key: str, default: Any = None) -> Any:
        if key in self._ov:
            return self._ov[key]
        if self._base is not None and hasattr(self._base, "get"):
            return self._base.get(key, default)
        return default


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


class PriorDBSCAN:
    """K3 先验密度聚类内核（P3）。"""

    kernel_id = "K3"

    def available(self, ctx: KernelContext) -> bool:
        """关键点数 ≥ 30 且存在匹配对（任务要求）。"""
        try:
            n_kp = len(ctx.keypoints or [])
            n_pairs = len(ctx.pairs or [])
        except Exception:  # noqa: BLE001
            return False
        return n_kp >= 30 and n_pairs > 0

    def run(self, ctx: KernelContext) -> KernelResult:
        """永不抛异常；内部异常落 status="failed"（CRAF §8 由仲裁降级）。"""
        t0 = time.perf_counter()
        try:
            return self._run(ctx, t0)
        except Exception as exc:  # noqa: BLE001
            return KernelResult(
                kernel_id="K3",
                status="failed",
                notes=["K3 异常: %s: %s" % (type(exc).__name__, exc)],
                timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)},
            )

    # -- 内部实现 ---------------------------------------------------------

    def _empty(
        self,
        shape: Tuple[int, int],
        params: Dict[str, Any],
        notes: List[str],
        timings: Dict[str, float],
        t0: float,
    ) -> KernelResult:
        h, w = int(shape[0]), int(shape[1])
        timings["kernel_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        return KernelResult(
            kernel_id="K3",
            status="ok",
            pairs=[],
            clusters=[],
            mask=np.zeros((max(0, h), max(0, w)), dtype=bool),
            score=0.0,
            params_used=dict(params),
            notes=list(notes),
            timings=dict(timings),
        )

    def _run(self, ctx: KernelContext, t0: float) -> KernelResult:
        cfg = getattr(ctx, "cfg", None)
        params = _params(cfg)
        timings: Dict[str, float] = {}
        diag: Dict[str, List[float]] = {}
        notes: List[str] = [
            "自定项（P3 未给，不得写成论文值）：merge_vote=%d、sigma_mode=%s、prior_area_mode=raster、seed=%d、track_jaccard=%.1f"
            % (params["merge_vote"], params["sigma_mode"], _SEED, _TRACK_JACCARD),
            "式(13) 原文为平方范数 ‖Hk-k'‖²₂≤T1=9，本实现按距离≤sqrt(T1)=3px 判内点",
        ]

        shape = tuple(int(v) for v in ctx.shape)
        if shape[0] <= 0 or shape[1] <= 0:
            timings["kernel_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
            return KernelResult(
                kernel_id="K3",
                status="failed",
                notes=["图像尺寸未知（ctx.image_shape / ctx.gray 均无效）"],
                timings=dict(timings),
            )
        h, w = shape
        pixel_total = int(h * w)

        # --- a) 式(4)：G2NN 比值过滤 -------------------------------------
        t = time.perf_counter()
        pairs_all = list(getattr(ctx, "pairs", None) or [])
        work: List[MatchPair] = []
        for pair in pairs_all:
            try:
                ratio = float(getattr(pair, "ratio", 0.0) or 0.0)
            except (TypeError, ValueError):
                ratio = 0.0
            if ratio < float(params["r_ratio"]):
                work.append(pair)
        timings["filter_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        if len(work) < 2:
            notes.append(
                "式(4) 比值过滤后仅剩 %d 对（<2），无簇可聚类（r_ratio=%.3f）"
                % (len(work), params["r_ratio"])
            )
            return self._empty(shape, params, notes, timings, t0)

        # --- 式(2)：点密度门限 -------------------------------------------
        t = time.perf_counter()
        n_kp = len(getattr(ctx, "keypoints", None) or [])
        rho = float(n_kp) / float(pixel_total)
        density_gate = "pass"
        if float(n_kp) <= params["n_p"] or rho <= params["t_rho"]:
            density_gate = "degraded"
            notes.append(
                "degraded: 式(2) 点密度门限不满足（n=%d，ρ=%.6f；N_p=%.0f、T_ρ=%.3f）——"
                "论文动作是上采样提密，本引擎不二次上采样，仅标记 degraded 后继续"
                % (n_kp, rho, params["n_p"], params["t_rho"])
            )
        timings["density_gate_ms"] = round((time.perf_counter() - t) * 1000.0, 3)

        # --- 式(6)：统一匹配方向（起点 = 较小坐标点） ---------------------
        src = np.asarray([pair.src_xy for pair in work], dtype=np.float64).reshape(-1, 2)
        dst = np.asarray([pair.dst_xy for pair in work], dtype=np.float64).reshape(-1, 2)
        swap = (src[:, 0] > dst[:, 0]) | ((src[:, 0] == dst[:, 0]) & (src[:, 1] > dst[:, 1]))
        starts = np.where(swap[:, None], dst, src)
        ends = np.where(swap[:, None], src, dst)

        sigma_table = _sigma_lookup(getattr(ctx, "keypoints", None) or [])
        sig_s = _point_sigmas(starts, sigma_table)
        sig_e = _point_sigmas(ends, sigma_table)

        # --- 式(7)：自适应半径 r1 ----------------------------------------
        t = time.perf_counter()
        mean_disp = float(np.linalg.norm(ends - starts, axis=1).mean())
        r1 = max(_MIN_EPS, float(params["r_alpha"]) * mean_disp)

        # --- 式(8)：初始 DBSCAN(起点集)、DBSCAN(终点集) → 配对 -----------
        all_idx = np.arange(len(work), dtype=np.int64)
        groups = _split_and_match(
            all_idx,
            starts,
            ends,
            r1,
            r1,
            int(params["min_pts"]),
            int(params["min_pairs"]),
        )
        n_init_groups = len(groups)
        timings["init_cluster_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        if not groups:
            notes.append(
                "式(8) 初始 DBSCAN(r1=%.3fpx, MinPts=%d) 无 ≥%d 对的匹配簇"
                % (r1, params["min_pts"], params["min_pairs"])
            )
            return self._empty(shape, params, notes, timings, t0)

        # --- 式(9)-(11)：逐簇先验半径重跑 DBSCAN + 多数票 -----------------
        t = time.perf_counter()
        tracks: List[Dict[str, Any]] = []
        prev_sig: Optional[Tuple] = None
        iterations_run = 0
        fixed_point_iter: Optional[int] = None
        n_iter = max(1, int(params["n_iter"]))
        for it in range(n_iter):
            _vote(tracks, groups, 1)
            iterations_run = it + 1
            sig = tuple(sorted(_sig(g) for g in groups))
            if prev_sig is not None and sig == prev_sig:
                # 不动点：后续迭代的簇成员完全相同，剩余票一次性计入（等价 N 次迭代）
                remaining = n_iter - iterations_run
                if remaining > 0:
                    _vote(tracks, groups, remaining)
                fixed_point_iter = it
                iterations_run = n_iter
                break
            prev_sig = sig
            new_groups = _refine_groups(groups, starts, ends, sig_s, sig_e, params, diag)
            if not new_groups:
                notes.append(
                    "先验半径细化在第 %d 次迭代无匹配簇，保留上一轮结果" % iterations_run
                )
                break
            groups = new_groups
        timings["refine_ms"] = round((time.perf_counter() - t) * 1000.0, 3)

        # --- 多数票筛选（≥ merge_vote 次命中） ---------------------------
        required = int(min(int(params["merge_vote"]), n_iter))
        final_sigs = {_sig(g) for g in groups}
        candidates = [tr for tr in tracks if tr["votes"] >= required and tr["sig"] in final_sigs]
        if not candidates:
            fallback = [tr for tr in tracks if tr["sig"] in final_sigs]
            if fallback:
                best_votes = max(tr["votes"] for tr in fallback)
                candidates = [tr for tr in fallback if tr["votes"] == best_votes]
                notes.append(
                    "degraded: 无簇达到 merge_vote=%d/%d，回退保留最高票（%d 票）簇"
                    % (required, n_iter, best_votes)
                )
            else:
                notes.append("degraded: 无簇通过多数票，回退保留末轮全部簇")
        if candidates:
            pair_sets = [np.asarray(tr["pairs"], dtype=np.int64) for tr in candidates]
        else:
            pair_sets = [np.asarray(g, dtype=np.int64) for g in groups]
        pair_sets.sort(key=lambda a: int(a[0]) if a.size else 0)

        # --- f) 每簇 RANSAC → 仿射 → bbox → 掩膜 -------------------------
        t = time.perf_counter()
        gray = getattr(ctx, "gray", None)
        gray_ok = gray is not None and tuple(np.asarray(gray).shape[:2]) == (h, w)
        zncc_fallback = 0
        inlier_dist = float(math.sqrt(max(0.0, float(params["t1"]))))
        clusters: List[Cluster] = []
        out_pairs: List[MatchPair] = []
        for ps in pair_sets:
            idx = np.asarray(ps, dtype=np.int64).reshape(-1)
            if idx.size < int(params["min_pairs"]):
                continue
            member = [work[i] for i in idx.tolist()]
            cid = len(clusters)
            aff, inl = _ransac_affine(
                member,
                starts[idx],
                ends[idx],
                int(params["ransac_iters"]),
                inlier_dist,
                _SEED + cid,
            )
            if aff is None or int(inl.sum()) < 3:
                notes.append("簇 %d 丢弃：RANSAC 有效内点 < 3（T1 距离阈值 %.3fpx）" % (cid, inlier_dist))
                continue
            fit_pts = np.vstack([starts[idx][inl], ends[idx][inl]])
            bbox = bbox_from_points(fit_pts, shape)
            cl = Cluster(
                cluster_id=cid,
                pair_ids=[int(pair.pair_id) for pair in member],
                affine=[float(v) for v in aff],
                bbox=bbox,
                inlier_count=int(inl.sum()),
                kernel_id="K3",
            )
            # 式(16)(17)：T2 相关系数阈值 → 双向 ZNCC 掩膜；无灰度/无命中回退 bbox
            zres: Dict[str, Any] = {}
            if gray_ok and bbox is not None:
                view = _CfgView(cfg, {"traditional.zncc.threshold": float(params["t2"])})
                zres = score_cluster(gray, [member[i] for i in np.where(inl)[0]], cl.affine, view)
                zmask = zres.get("mask") if zres else None
                zmask = None if zmask is None else np.asarray(zmask, dtype=bool)
                if zmask is not None and zmask.shape == (h, w) and bool(zmask.any()):
                    cl.mask = zmask
                else:
                    cl.mask = _bbox_mask(bbox, shape)
                    zncc_fallback += 1
            else:
                cl.mask = _bbox_mask(bbox, shape)
                zncc_fallback += 1
            cl.mask_area = int(np.count_nonzero(cl.mask))
            cl.area_ratio = float(cl.mask_area) / float(pixel_total)
            cl.zncc_peak = float(zres.get("peak", 0.0)) if zres else 0.0
            cl.zncc_side = zres.get("side") if zres else None
            clusters.append(cl)
            for pos, ok in zip(idx.tolist(), np.asarray(inl, dtype=bool).tolist()):
                pair = work[pos]
                pair.cluster_id = int(cid)
                pair.inlier = bool(ok)
            out_pairs.extend(member)
        timings["ransac_ms"] = round((time.perf_counter() - t) * 1000.0, 3)

        if not clusters:
            notes.append("所有候选簇均未通过 RANSAC 定位，无输出簇")
            return self._empty(shape, params, notes, timings, t0)
        if zncc_fallback:
            notes.append(
                "ZNCC 无命中或灰度不可用：%d 个簇的掩膜回退 bbox（T2=%.2f）" % (zncc_fallback, params["t2"])
            )

        # --- 证据分（与仲裁 s2 同口径：0.65·匹配密度 + 0.35·簇面积比） ----
        t = time.perf_counter()
        mask = mask_from_clusters(clusters, shape)
        area_ratio = float(np.count_nonzero(mask)) / float(pixel_total)
        m_sat = float(_get(cfg, "arbiter.m_sat", 60.0))
        pair_count = len(out_pairs)
        per_mpx = float(pair_count) / (float(pixel_total) / 1e6)
        match_density = _clip01(per_mpx / m_sat) if m_sat > 0 else 0.0
        score = _clip01(0.65 * match_density + 0.35 * area_ratio)
        timings["localize_ms"] = round((time.perf_counter() - t) * 1000.0, 3)
        timings["total_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        timings["kernel_ms"] = timings["total_ms"]

        r2_values = diag.get("r2_px", [])
        params_used = dict(params)
        params_used.update(
            {
                "r1_px": round(float(r1), 6),
                "mean_pair_dist_px": round(float(mean_disp), 6),
                "t1_distance_px": round(float(inlier_dist), 6),
                "rho": round(float(rho), 8),
                "density_gate": density_gate,
                "iterations_run": int(iterations_run),
                "fixed_point_iter": fixed_point_iter,
                "required_votes": int(required),
                "n_init_groups": int(n_init_groups),
                "n_keys": int(n_kp),
                "n_pairs_in": int(len(work)),
                "n_pairs_out": int(pair_count),
                "cluster_count": int(len(clusters)),
                "r2_px_median": round(float(np.median(r2_values)), 6) if r2_values else None,
                "sigma_default_px": 1.0,
                "prior_area_mode": "raster",
                "seed": _SEED,
                "track_jaccard": _TRACK_JACCARD,
                "m_sat": m_sat,
                "work_scale": float(getattr(ctx, "work_scale", 1.0) or 1.0),
                "self_defined": list(_SELF_DEFINED),
            }
        )
        notes.append(
            "结果：%d 簇 / %d 对；r1=%.3fpx；多数票 %d/%d（实际迭代 %d）"
            % (len(clusters), pair_count, r1, required, n_iter, min(iterations_run, n_iter))
        )
        return KernelResult(
            kernel_id="K3",
            status="ok",
            pairs=out_pairs,
            clusters=clusters,
            mask=mask,
            score=score,
            params_used=params_used,
            notes=notes,
            timings=dict(timings),
        )


register(PriorDBSCAN())
