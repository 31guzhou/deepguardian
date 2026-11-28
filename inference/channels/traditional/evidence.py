"""T6：六项传统证据的渲染与汇总（方案 3.2.7 T6）。

- 簇掩膜 render_mask：8 色调色板，值为调色板索引 uint8（1..8），0 = 背景；
- 匹配线图 render_lines：lineWidth=1.5，按簇着色，纯 numpy 绘制（无 cv2 也能出图）；
- 汇总 mask_stats：簇掩膜并集面积 / (H×W)，供 cluster_area_ratio 与复核分母使用。

坐标与尺寸：所有输出与输入原图同 H×W；trad_mask 为索引图（B 线 evidence/render
负责落盘前转 RGB PNG）。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ...dgcommon.types import Cluster, MatchPair

__all__ = [
    "PALETTE_RGB",
    "render_mask",
    "palette_image",
    "mask_stats",
    "render_lines",
    "cluster_area_ratio",
    "summarize",
]

# 8 色调色板（RGB，色盲相对友好、与深色背景对比度高）
PALETTE_RGB: Tuple[Tuple[int, int, int], ...] = (
    (230, 25, 75),
    (60, 180, 75),
    (0, 130, 200),
    (245, 130, 48),
    (145, 30, 180),
    (70, 240, 240),
    (240, 50, 230),
    (0, 0, 128),
)

_MAX_LINES = 3000


def _mask_index(cluster_id: int) -> int:
    """簇 -> 调色板索引（1..8），0 保留给背景。"""
    return int(1 + (int(cluster_id) % len(PALETTE_RGB)))


def render_mask(
    clusters: Sequence[Cluster],
    shape: Tuple[int, int],
    masks: Optional[Dict[int, np.ndarray]] = None,
) -> np.ndarray:
    """生成 trad_mask：uint8[H][W]，0=背景，1..8=簇调色板索引。

    masks 给出 {cluster_id: bool 掩膜} 时用真实簇掩膜（T5 ZNCC 并集）；
    缺省时退化为簇 bbox 矩形填充（便于 T4 阶段预览）。
    """
    h, w = int(shape[0]), int(shape[1])
    out = np.zeros((h, w), dtype=np.uint8)
    masks = masks or {}
    for cluster in clusters:
        if getattr(cluster, "dropped", False):
            continue
        cid = int(cluster.cluster_id)
        idx = _mask_index(cid)
        cm = masks.get(cid)
        if cm is not None:
            arr = np.asarray(cm).astype(bool)
            if arr.shape == (h, w):
                out[arr] = np.uint8(idx)
                continue
        bbox = getattr(cluster, "bbox", None)
        if not bbox or len(bbox) != 4:
            continue
        x, y, bw, bh = (int(v) for v in bbox)
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(w, x + bw), min(h, y + bh)
        if x1 > x0 and y1 > y0:
            out[y0:y1, x0:x1] = np.uint8(idx)
    return out


def palette_image(mask: np.ndarray) -> np.ndarray:
    """索引掩膜 -> RGB 彩色图（HxWx3 uint8），供证据落盘（落盘转 BGR 由 B 线负责）。"""
    arr = np.asarray(mask)
    h, w = arr.shape[:2]
    out = np.zeros((h, w, 3), dtype=np.uint8)
    for i, color in enumerate(PALETTE_RGB):
        out[arr == np.uint8(i + 1)] = np.array(color, dtype=np.uint8)
    return out


def mask_stats(mask: np.ndarray, shape: Optional[Tuple[int, int]] = None) -> Dict[str, Any]:
    """掩膜统计：area=非零像素数，ratio=area/(H*W)，total=H*W。"""
    arr = np.asarray(mask)
    if arr.ndim == 3:
        arr = np.any(arr > 0, axis=2)
    if shape is not None:
        h, w = int(shape[0]), int(shape[1])
    else:
        h, w = int(arr.shape[0]), int(arr.shape[1])
    total = int(h * w)
    area = int(np.count_nonzero(arr))
    ratio = float(area) / float(total) if total > 0 else 0.0
    return {"area": area, "ratio": ratio, "total": total, "height": h, "width": w}


def cluster_area_ratio(mask: np.ndarray, shape: Optional[Tuple[int, int]] = None) -> float:
    """各簇掩膜并集（不重复计数）面积占比；与 trad_mask 非零像素严格一致。"""
    return float(mask_stats(mask, shape)["ratio"])


def _draw_line(img: np.ndarray, p0, p1, color_bgr, width: float = 1.5, alpha: float = 0.85) -> None:
    """纯 numpy 线段绘制：沿线段采样 + 2x2 笔刷近似 lineWidth=1.5。"""
    h, w = img.shape[:2]
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 1e-9:
        return
    step = max(0.5, float(width) / 2.0)
    n = int(max(2, math.ceil(length / step)))
    t = np.linspace(0.0, 1.0, n)
    xs = np.round(x0 + (x1 - x0) * t).astype(int)
    ys = np.round(y0 + (y1 - y0) * t).astype(int)
    col = np.array(color_bgr, dtype=np.float64)
    for oy in (0, 1):
        for ox in (0, 1):
            yy = ys + oy
            xx = xs + ox
            ok = (yy >= 0) & (yy < h) & (xx >= 0) & (xx < w)
            if not ok.any():
                continue
            idx = (yy[ok], xx[ok])
            img[idx] = (img[idx].astype(np.float64) * (1.0 - alpha) + col * alpha).astype(np.uint8)


def render_lines(
    original_bgr: np.ndarray,
    pairs: Sequence[MatchPair],
    clusters: Sequence[Cluster],
    line_width: float = 1.5,
    max_lines: int = _MAX_LINES,
) -> np.ndarray:
    """匹配线图：在原图副本上按簇着色画匹配线（BGR 输出，与原图同尺寸）。"""
    original = np.asarray(original_bgr)
    if original.ndim == 2:
        img = np.stack([original] * 3, axis=-1).astype(np.uint8)
    else:
        img = original[:, :, :3].astype(np.uint8).copy()
    cluster_ids = {int(c.cluster_id) for c in clusters if not getattr(c, "dropped", False)}
    ordered = sorted(
        [p for p in pairs if p.cluster_id is not None and int(p.cluster_id) in cluster_ids],
        key=lambda p: int(p.pair_id),
    )
    if len(ordered) > int(max_lines):
        ordered = ordered[: int(max_lines)]
    for pair in ordered:
        idx = int(pair.cluster_id) % len(PALETTE_RGB)
        r, g, b = PALETTE_RGB[idx]
        _draw_line(img, pair.src_xy, pair.dst_xy, (b, g, r), width=line_width)
    return img


def summarize(
    clusters: Sequence[Cluster],
    pairs: Sequence[MatchPair],
    mask: np.ndarray,
    shape: Tuple[int, int],
    m_sat: float = 60.0,
) -> Dict[str, Any]:
    """T6 汇总：前三项 + match_density（口径同仲裁 A1：对/百万像素后按 m_sat 饱和）。

    cluster_count 只计未丢弃簇；cluster_area_ratio 为各簇掩膜并集 / (H×W)；
    match_density = clip((pair_count / (pixel_total/1e6)) / m_sat, 0, 1)。
    """
    stats = mask_stats(mask, shape)
    pair_count = int(len(pairs))
    live = [c for c in clusters if not getattr(c, "dropped", False)]
    density = 0.0
    if m_sat and float(m_sat) > 0 and stats["total"] > 0:
        per_mpx = float(pair_count) / (float(stats["total"]) / 1e6)
        density = float(min(1.0, max(0.0, per_mpx / float(m_sat))))
    return {
        "pair_count": pair_count,
        "cluster_count": int(len(live)),
        "cluster_area_ratio": float(stats["ratio"]),
        "mask_area": int(stats["area"]),
        "pixel_total": int(stats["total"]),
        "match_density": density,
        "m_sat": float(m_sat),
    }

