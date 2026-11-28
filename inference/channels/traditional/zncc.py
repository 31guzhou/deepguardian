"""T5：双向 ZNCC（方案 3.2.6 T5）。

方案写法：源侧窗口与目标侧窗口分别滑窗算 ZNCC，取 NCC >= Z_thr 的像素并集，
zncc_side 记 src/dst/both。实现选择：**纯 numpy 向量化实现**（不依赖 cv2），
这样无 cv2 环境也能测；窗口 11、Z_thr 0.6 取自配置。

做法：在簇的源侧 bbox 内取采样网格（步长按 max_samples 自适应），
- 源侧：patch(src 网格点) 与 patch(仿射映射到的目标点) 的零均值归一化相关；
- 目标侧：在目标侧 bbox 网格上取 patch(逆仿射回到源侧的点) 与 patch(目标点)；
命中像素按步长块填充回原图坐标系后取并集。峰值 zncc_peak 为两向 NCC 的最大值。

备注：仿射含较大旋转/缩放时按整数坐标取窗会引入插值误差，故 peak 仅作近似
（生产环境应改用 cv2.remap + matchTemplate 复核，待核查）。
"""
from __future__ import annotations

import math
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np

from ...dgcommon.types import MatchPair
from .ransac import apply_affine, invert_affine

__all__ = ["to_gray", "patch_matrix", "ncc_rows", "window_ncc", "score_cluster"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def to_gray(image_bgr: np.ndarray) -> np.ndarray:
    """BGR uint8 -> 灰度 uint8（BT.601，纯 numpy，确定性）。"""
    arr = np.asarray(image_bgr)
    if arr.ndim == 2:
        return np.clip(arr, 0, 255).astype(np.uint8)
    rgb = arr[:, :, :3][:, :, ::-1].astype(np.float64)
    gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    return np.clip(np.rint(gray), 0, 255).astype(np.uint8)


def _as_gray(img: np.ndarray) -> np.ndarray:
    arr = np.asarray(img)
    return to_gray(arr) if arr.ndim == 3 else arr


def patch_matrix(gray: np.ndarray, pts: np.ndarray, window: int = 11) -> Tuple[np.ndarray, np.ndarray]:
    """取窗口矩阵：返回 (patches N×w², valid N)。越界点 valid=False。"""
    g = _as_gray(gray)
    h, w = g.shape
    side = int(max(3, window))
    if side % 2 == 0:
        side += 1
    r = side // 2
    P = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
    if P.shape[0] == 0:
        return np.zeros((0, side * side), dtype=np.float64), np.zeros(0, dtype=bool)
    xs = np.round(P[:, 0]).astype(int)
    ys = np.round(P[:, 1]).astype(int)
    valid = (xs >= r) & (xs < w - r) & (ys >= r) & (ys < h - r)
    xs = np.clip(xs, r, max(r, w - r - 1))
    ys = np.clip(ys, r, max(r, h - r - 1))
    offs = np.arange(-r, r + 1)
    ox = np.tile(offs, side)
    oy = np.repeat(offs, side)
    xx = xs[:, None] + ox[None, :]
    yy = ys[:, None] + oy[None, :]
    xx = np.clip(xx, 0, w - 1)
    yy = np.clip(yy, 0, h - 1)
    return g[yy, xx].astype(np.float64), valid


def ncc_rows(patches_a: np.ndarray, patches_b: np.ndarray, valid: Optional[np.ndarray] = None) -> np.ndarray:
    """逐行零均值归一化互相关；无效行返回 NaN。"""
    a = np.asarray(patches_a, dtype=np.float64)
    b = np.asarray(patches_b, dtype=np.float64)
    n = a.shape[0]
    out = np.full(n, np.nan, dtype=np.float64)
    if n == 0 or b.shape[0] != n:
        return out
    da = a - a.mean(axis=1, keepdims=True)
    db = b - b.mean(axis=1, keepdims=True)
    num = (da * db).sum(axis=1)
    den = np.sqrt((da * da).sum(axis=1) * (db * db).sum(axis=1))
    ok = den > 1e-9
    if valid is not None:
        ok &= np.asarray(valid, dtype=bool)
    out[ok] = num[ok] / den[ok]
    return out


def window_ncc(
    img_src: np.ndarray,
    img_dst: np.ndarray,
    affine: Optional[Sequence[float]],
    x: float,
    y: float,
    window: int = 11,
) -> float:
    """单点双向窗口 NCC（纯 numpy 版；方案里可换 cv2.matchTemplate）。"""
    aff = np.asarray(affine, dtype=np.float64) if affine is not None else np.array([1.0, 0.0, 0.0, 0.0, 1.0, 0.0])
    q = apply_affine(aff, [(x, y)])[0]
    pa, va = patch_matrix(img_src, [(x, y)], window)
    pb, vb = patch_matrix(img_dst, [(q[0], q[1])], window)
    if not (bool(va[0]) and bool(vb[0])):
        return 0.0
    val = ncc_rows(pa, pb, va & vb)[0]
    return 0.0 if not np.isfinite(val) else float(val)


def _grid(box: Tuple[int, int, int, int], max_samples: int) -> Tuple[np.ndarray, int]:
    x0, y0, x1, y1 = box
    count = float(max(1, (x1 - x0 + 1) * (y1 - y0 + 1)))
    stride = int(max(1, math.ceil(math.sqrt(count / float(max(1, int(max_samples)))))))
    gx = np.arange(x0, x1 + 1, stride, dtype=np.float64)
    gy = np.arange(y0, y1 + 1, stride, dtype=np.float64)
    if gx.size == 0 or gy.size == 0:
        return np.zeros((0, 2), dtype=np.float64), stride
    X, Y = np.meshgrid(gx, gy)
    return np.stack([X.ravel(), Y.ravel()], axis=1), stride


def _bbox_of(points: np.ndarray, pad: int, w: int, h: int) -> Optional[Tuple[int, int, int, int]]:
    if points.size == 0:
        return None
    x0 = int(math.floor(points[:, 0].min())) - pad
    x1 = int(math.ceil(points[:, 0].max())) + pad
    y0 = int(math.floor(points[:, 1].min())) - pad
    y1 = int(math.ceil(points[:, 1].max())) + pad
    x0 = max(int(pad), x0)
    y0 = max(int(pad), y0)
    x1 = min(w - int(pad) - 1, x1)
    y1 = min(h - int(pad) - 1, y1)
    if x1 < x0 or y1 < y0:
        return None
    return (x0, y0, x1, y1)


def _block_fill(pts: np.ndarray, shape: Tuple[int, int], stride: int) -> np.ndarray:
    """把命中采样点按步长块写回 bool 掩膜（原图坐标系）。"""
    h, w = int(shape[0]), int(shape[1])
    mask = np.zeros((h, w), dtype=bool)
    if pts.size == 0:
        return mask
    xs = np.round(np.asarray(pts, dtype=np.float64)[:, 0]).astype(int)
    ys = np.round(np.asarray(pts, dtype=np.float64)[:, 1]).astype(int)
    keep = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
    xs, ys = xs[keep], ys[keep]
    if xs.size == 0:
        return mask
    step = int(max(1, min(int(stride), 4)))
    for dy in range(step):
        for dx in range(step):
            yy = ys + dy
            xx = xs + dx
            ok = (yy < h) & (xx < w)
            mask[yy[ok], xx[ok]] = True
    return mask


def _discs(points: np.ndarray, radius: float, shape: Tuple[int, int]) -> np.ndarray:
    """可疑区圆盘并集（E01：r_l = ξ·σ_l；单图坐标系）。"""
    h, w = int(shape[0]), int(shape[1])
    mask = np.zeros((h, w), dtype=bool)
    r = int(max(1, round(float(radius))))
    for x, y in np.asarray(points, dtype=np.float64).reshape(-1, 2):
        cx, cy = int(round(x)), int(round(y))
        x0, x1 = max(0, cx - r), min(w, cx + r + 1)
        y0, y1 = max(0, cy - r), min(h, cy + r + 1)
        if x0 >= x1 or y0 >= y1:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1]
        mask[y0:y1, x0:x1] |= (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    return mask


def score_cluster(
    gray: np.ndarray,
    pairs: Sequence[MatchPair],
    affine: Optional[Sequence[float]] = None,
    cfg: Any = None,
) -> Dict[str, Any]:
    """T5 双向 ZNCC：返回 {mask(bool HxW), side, peak, area, samples, note}。"""
    window = int(_get(cfg, "traditional.zncc.window", 5))
    thr = float(_get(cfg, "traditional.zncc.threshold", 0.55))
    max_samples = int(_get(cfg, "traditional.zncc.max_samples", 20000))
    sigma_factor = float(_get(cfg, "traditional.zncc.sigma_factor", 20.0))
    use_suspect = bool(_get(cfg, "traditional.zncc.suspect_mask", True)) and sigma_factor > 0
    g = _as_gray(gray)
    h, w = g.shape
    out: Dict[str, Any] = {
        "mask": np.zeros((h, w), dtype=bool),
        "side": None,
        "peak": 0.0,
        "area": 0,
        "samples": 0,
        "note": "",
    }
    side = int(max(3, window))
    if side % 2 == 0:
        side += 1
    r = side // 2
    if w < 2 * r + 1 or h < 2 * r + 1:
        out["note"] = "图像小于 ZNCC 窗口，ZNCC 跳过（待核查）"
        return out
    if not pairs:
        out["note"] = "簇内无匹配对，ZNCC 跳过"
        return out
    pts_src = np.array([p.src_xy for p in pairs], dtype=np.float64).reshape(-1, 2)
    pts_dst = np.array([p.dst_xy for p in pairs], dtype=np.float64).reshape(-1, 2)
    if affine is None:
        disp = (pts_dst - pts_src).mean(axis=0)
        aff = np.array([1.0, 0.0, float(disp[0]), 0.0, 1.0, float(disp[1])], dtype=np.float64)
        out["note"] = "affine 缺失，按均值平移近似（待核查）"
    else:
        aff = np.asarray(affine, dtype=np.float64)

    src_box = _bbox_of(pts_src, r, w, h)
    if src_box is None:
        out["note"] = "源侧窗口超出图像，ZNCC 跳过"
        return out
    grid, stride = _grid(src_box, max_samples)
    dst_proj = apply_affine(aff, grid)
    ps, vs = patch_matrix(g, grid, side)
    pd, vd = patch_matrix(g, dst_proj, side)
    ncc_f = ncc_rows(ps, pd, vs & vd)
    hit_f = np.isfinite(ncc_f) & (ncc_f >= thr)
    peak = float(np.nanmax(ncc_f)) if np.isfinite(ncc_f).any() else 0.0
    mask = _block_fill(grid[hit_f], (h, w), stride)
    samples = int(grid.shape[0])
    side_f = bool(hit_f.any())
    side_d = False

    inv = invert_affine(aff)
    if inv is not None:
        corners = np.array(
            [
                [src_box[0], src_box[1]],
                [src_box[2], src_box[1]],
                [src_box[0], src_box[3]],
                [src_box[2], src_box[3]],
            ],
            dtype=np.float64,
        )
        dst_box = _bbox_of(apply_affine(aff, corners), r, w, h)
        if dst_box is not None:
            dgrid, dstride = _grid(dst_box, max_samples)
            src_back = apply_affine(inv, dgrid)
            pa, va = patch_matrix(g, src_back, side)
            pb, vb = patch_matrix(g, dgrid, side)
            ncc_b = ncc_rows(pa, pb, va & vb)
            hit_b = np.isfinite(ncc_b) & (ncc_b >= thr)
            if np.isfinite(ncc_b).any():
                peak = max(peak, float(np.nanmax(ncc_b)))
            mask = mask | _block_fill(src_back[hit_b], (h, w), dstride)
            samples += int(dgrid.shape[0])
            side_d = bool(hit_b.any())

    if use_suspect:
        # E01：只在可疑区（两端关键点圆盘并集，r=ξ·σ）内保留命中像素
        scales = [float(p.src_scale) for p in pairs if getattr(p, "src_scale", None)]
        scale_ref = float(np.median(scales)) if scales else 1.0
        radius = sigma_factor * max(scale_ref, 1e-6)
        suspect = _discs(np.vstack([pts_src, pts_dst]), radius, (h, w))
        box = _bbox_of(np.vstack([pts_src, pts_dst]), 0, w, h)
        if box is not None:
            x0, y0, x1, y1 = box
            keep = np.zeros((h, w), dtype=bool)
            keep[y0:y1 + 1, x0:x1 + 1] = True
            suspect &= keep
        dropped = int(np.count_nonzero(mask)) - int(np.count_nonzero(mask & suspect))
        mask = mask & suspect
        if dropped:
            out["note"] = (out["note"] + "；" if out["note"] else "") + (
                "可疑区外剔除 %d 像素（r=ξ·σ=%.1f×%.3f，E01 假设实现，待核查）"
                % (dropped, sigma_factor, scale_ref)
            )

    if side_f and side_d:
        out["side"] = "both"
    elif side_f:
        out["side"] = "src"
    elif side_d:
        out["side"] = "dst"
    out.update(mask=mask, peak=float(peak), area=int(np.count_nonzero(mask)), samples=samples)
    return out
