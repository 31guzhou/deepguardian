"""T5 几何核心：仿射估计（优先 cv2 RANSAC，无 cv2 时 numpy DLT + 最小二乘兜底）。

方案依据：
- 3.2.6 T5：cv2.estimateAffinePartial2D(src, dst, method=RANSAC,
  ransacReprojThreshold=T_rep=3.0, maxIters=2000, confidence=0.99)，内点 < 3 丢弃。
- 本模块顶层只 import numpy / dgcommon / 标准库；cv2 在函数内延迟 import。
- dlt_affine / apply_affine / residuals 为纯几何工具，T3 倾向假设与 T4 簇合并复用。

备注（待核查）：numpy 兜底为 6 自由度全仿射，与 cv2 partial affine（4 自由度）
模型不同；无 cv2 环境下的指标不能当作 cv2 路径实测值。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ...dgcommon.types import Cluster, MatchPair

__all__ = [
    "have_cv2",
    "similarity_affine",
    "dlt_affine",
    "affine_from_pairs",
    "apply_affine",
    "residuals",
    "invert_affine",
    "decompose_affine",
    "estimate",
]


def have_cv2() -> bool:
    """cv2 是否可用（延迟探测，模块顶层不 import）。"""
    try:
        import cv2  # noqa: F401

        return True
    except Exception:
        return False


def _load_cv2():
    try:
        import cv2

        return cv2
    except Exception:
        return None


def _normalize_points(pts: np.ndarray) -> Tuple[np.ndarray, float]:
    """Hartley 归一化：去均值 + 平均距离缩放到 sqrt(2)，改善 DLT 条件数。"""
    center = pts.mean(axis=0)
    d = np.linalg.norm(pts - center, axis=1).mean()
    scale = math.sqrt(2.0) / d if d > 1e-9 else 1.0
    return center, float(scale)


def similarity_affine(src: np.ndarray, dst: np.ndarray) -> Optional[np.ndarray]:
    """最小二乘相似变换（4 自由度，与 cv2.estimateAffinePartial2D 同模型）。

    返回 [a, b, tx, c, d, ty]（x' = a*x + b*y + tx，y' = c*x + d*y + ty），
    点数 < 2 或退化时返回 None。
    """
    X = np.asarray(src, dtype=np.float64).reshape(-1, 2)
    Y = np.asarray(dst, dtype=np.float64).reshape(-1, 2)
    n = X.shape[0]
    if n < 2 or Y.shape[0] != n:
        return None
    A = np.zeros((2 * n, 4), dtype=np.float64)
    b = np.zeros(2 * n, dtype=np.float64)
    A[0::2, 0] = X[:, 0]
    A[0::2, 1] = -X[:, 1]
    A[0::2, 2] = 1.0
    A[1::2, 0] = X[:, 1]
    A[1::2, 1] = X[:, 0]
    A[1::2, 3] = 1.0
    b[0::2] = Y[:, 0]
    b[1::2] = Y[:, 1]
    theta, *_ = np.linalg.lstsq(A, b, rcond=None)
    a, bb, tx, ty = (float(v) for v in theta)
    return np.array([a, -bb, tx, bb, a, ty], dtype=np.float64)


def dlt_affine(src: np.ndarray, dst: np.ndarray) -> Optional[np.ndarray]:
    """归一化 DLT + 最小二乘求 6 自由度仿射；点数 < 3 时退化为相似变换。"""
    X = np.asarray(src, dtype=np.float64).reshape(-1, 2)
    Y = np.asarray(dst, dtype=np.float64).reshape(-1, 2)
    n = X.shape[0]
    if n < 2 or Y.shape[0] != n:
        return None
    if n < 3:
        return similarity_affine(X, Y)
    mc, ms = _normalize_points(X)
    md, sd = _normalize_points(Y)
    Xn = (X - mc) * ms
    Yn = (Y - md) * sd
    A = np.zeros((2 * n, 6), dtype=np.float64)
    b = np.zeros(2 * n, dtype=np.float64)
    A[0::2, 0] = Xn[:, 0]
    A[0::2, 1] = Xn[:, 1]
    A[0::2, 2] = 1.0
    A[1::2, 3] = Xn[:, 0]
    A[1::2, 4] = Xn[:, 1]
    A[1::2, 5] = 1.0
    b[0::2] = Yn[:, 0]
    b[1::2] = Yn[:, 1]
    theta, *_ = np.linalg.lstsq(A, b, rcond=None)
    an, bn, tnx, cn, dn, tny = (float(v) for v in theta)
    # 反归一化：dst = md + (An * ms * (src - mc) + tn) / sd
    a = an * ms / sd
    bcoef = bn * ms / sd
    c = cn * ms / sd
    d = dn * ms / sd
    tx = float(md[0] - (an * ms * mc[0] + bn * ms * mc[1]) / sd + tnx / sd)
    ty = float(md[1] - (cn * ms * mc[0] + dn * ms * mc[1]) / sd + tny / sd)
    return np.array([a, bcoef, tx, c, d, ty], dtype=np.float64)


def affine_from_pairs(pairs: Sequence[MatchPair], model: str = "similarity") -> Optional[np.ndarray]:
    """由匹配对估计仿射；model='similarity'（4 自由度）或 'affine'（6 自由度）。"""
    if not pairs:
        return None
    src = np.array([p.src_xy for p in pairs], dtype=np.float64)
    dst = np.array([p.dst_xy for p in pairs], dtype=np.float64)
    if str(model) == "affine":
        return dlt_affine(src, dst)
    return similarity_affine(src, dst)


def apply_affine(affine, pts) -> np.ndarray:
    """把仿射作用到点集（Nx2）；affine=[a,b,tx,c,d,ty]。"""
    P = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
    a, b, tx, c, d, ty = (float(v) for v in affine)
    out = np.empty_like(P)
    out[:, 0] = a * P[:, 0] + b * P[:, 1] + tx
    out[:, 1] = c * P[:, 0] + d * P[:, 1] + ty
    return out


def residuals(affine, src, dst) -> np.ndarray:
    """重投影残差（像素欧氏距离），供内点判定与 T3 倾向位使用。"""
    mapped = apply_affine(affine, src)
    target = np.asarray(dst, dtype=np.float64).reshape(-1, 2)
    return np.linalg.norm(mapped - target, axis=1)


def invert_affine(affine) -> Optional[np.ndarray]:
    """求 2x3 仿射逆；2x2 部分奇异时返回 None。"""
    a, b, tx, c, d, ty = (float(v) for v in affine)
    M = np.array([[a, b], [c, d]], dtype=np.float64)
    det = float(np.linalg.det(M))
    if abs(det) < 1e-12:
        return None
    Minv = np.linalg.inv(M)
    theta = np.array([tx, ty], dtype=np.float64)
    offset = -Minv @ theta
    return np.array(
        [Minv[0, 0], Minv[0, 1], offset[0], Minv[1, 0], Minv[1, 1], offset[1]],
        dtype=np.float64,
    )


def decompose_affine(affine) -> Dict[str, float]:
    """把仿射分解为平移 / 旋转(度) / 尺度，供 T4 簇合并比较。"""
    a, b, tx, c, d, ty = (float(v) for v in affine)
    det = a * d - b * c
    scale = math.sqrt(abs(det)) if abs(det) > 1e-12 else 0.0
    rot = math.degrees(math.atan2(c, a))
    return {"tx": tx, "ty": ty, "rot": rot, "scale": scale}


def estimate(cluster: Cluster, pairs: Sequence[MatchPair], cfg: Any = None) -> Dict[str, Any]:
    """T5 每簇仿射估计（方案 3.2.6）。

    返回 {"affine": list[6]|None, "inliers": [pair_id], "backend": "cv2"|"numpy",
    "note": str}。簇内对 < 2 时 affine=None，由调用方按"内点<3 丢弃"处理。
    """
    get = cfg.get if hasattr(cfg, "get") else (lambda k, d=None: d)
    thr = float(get("traditional.ransac.reproj_threshold", 3.0))
    max_iters = int(get("traditional.ransac.max_iters", 2000))
    confidence = float(get("traditional.ransac.confidence", 0.99))
    pid_set = {int(i) for i in (cluster.pair_ids or [])}
    cps = [p for p in pairs if int(p.pair_id) in pid_set]
    out: Dict[str, Any] = {"affine": None, "inliers": [], "backend": "none", "note": ""}
    if len(cps) < 2:
        out["note"] = "簇内匹配对 < 2，无法估计仿射（待核查）"
        return out
    src = np.array([p.src_xy for p in cps], dtype=np.float64)
    dst = np.array([p.dst_xy for p in cps], dtype=np.float64)

    cv2 = _load_cv2()
    if cv2 is not None:
        try:
            M, mask = cv2.estimateAffinePartial2D(
                src,
                dst,
                method=cv2.RANSAC,
                ransacReprojThreshold=thr,
                maxIters=max_iters,
                confidence=confidence,
                refineIters=10,
            )
        except Exception as exc:  # 交给 numpy 兜底
            M, mask = None, None
            out["note"] = "cv2.estimateAffinePartial2D 失败（%s），改走 numpy 兜底" % exc
        if M is not None and mask is not None:
            aff = [float(M[0, 0]), float(M[0, 1]), float(M[0, 2]),
                   float(M[1, 0]), float(M[1, 1]), float(M[1, 2])]
            inl = [int(cps[i].pair_id) for i in range(len(cps)) if bool(mask[i])]
            out.update(affine=aff, inliers=inl, backend="cv2")
            return out

    # numpy 兜底：DLT + 最小二乘，再按内点重拟合一次
    aff = dlt_affine(src, dst)
    if aff is None:
        out["note"] = "numpy 兜底仿射估计失败（点数不足或退化，待核查）"
        return out
    res = residuals(aff, src, dst)
    inl_mask = res <= thr
    if int(inl_mask.sum()) >= 3 and int(inl_mask.sum()) < len(cps):
        refit = dlt_affine(src[inl_mask], dst[inl_mask])
        if refit is not None:
            aff = refit
            res = residuals(aff, src, dst)
            inl_mask = res <= thr
    out.update(
        affine=[float(v) for v in aff],
        inliers=[int(cps[i].pair_id) for i in range(len(cps)) if bool(inl_mask[i])],
        backend="numpy",
        note="cv2 缺失：numpy DLT+最小二乘兜底（6 自由度全仿射，与 cv2 partial 4 自由度模型不同，待核查）",
    )
    return out
