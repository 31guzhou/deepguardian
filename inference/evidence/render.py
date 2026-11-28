"""证据六件套渲染（B-E1，契约 4.4 / 方案 3.4 与 5.1）。

输出约定（契约 4.4 + 任务书）：键固定 original / deep_mask / deep_heatmap / deep_overlay /
trad_mask / trad_lines；尺寸一律与原图 (H,W) 一致；deep_mask、trad_mask 为单通道 uint8，
其余为 3 通道 **RGB** uint8（落盘时由 evidence.files 转 BGR 交 write_png）。
无传统通道（trad=None）时不返回 trad_* 键。

顶层只依赖 numpy / dgcommon / 本包；cv2 在需要时延迟 import，缺失时用 numpy 近似实现：
- 热力图：COLORMAP_JET LUT（近似），soft<heat_low_cut 的像素置黑；
- 叠加图：α=0.45、红色 (220,40,40)，只叠 mask>0 像素；
- 匹配线图：按簇着色画两端点连线，无 cv2 时用 numpy 采样栅格化（线宽 2px，note 见函数）。
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np

from ..dgcommon.errors import DGError
from ..dgcommon.types import DeepEvidence, TraditionalEvidence

__all__ = ["compose", "heatmap", "overlay", "trad_mask", "trad_lines", "PALETTE"]

# 方案 3.4：传统簇 8 色调色板（RGB）
PALETTE = np.array([
    (230, 25, 75), (60, 180, 75), (255, 225, 25), (0, 130, 200),
    (245, 130, 48), (145, 30, 180), (70, 240, 240), (240, 50, 230),
], dtype=np.uint8)
_OVERLAY_RED = np.array((220, 40, 40), dtype=np.float32)  # 方案 3.4 / 5.2
_NEUTRAL = np.array((150, 150, 150), dtype=np.uint8)
_LINE_WIDTH = 2  # lineWidth=1.5 -> 2px 栅格
_MAX_LINE_PAIRS = 2000  # 防止超大 pair 集合拖慢出图（确定性截断）
_JET_LUT: Optional[np.ndarray] = None


def _cfg_get(cfg: Any, dotted: str, default: Any = None) -> Any:
    if cfg is None:
        return default
    getter = getattr(cfg, "get", None)
    if callable(getter):
        try:
            value = getter(dotted, default)
        except TypeError:
            value = getter(dotted)
        return default if value is None else value
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return default if node is None else node


def _to_uint8(arr: np.ndarray) -> np.ndarray:
    if arr.dtype == np.uint8:
        return arr
    out = arr.astype(np.float32)
    if out.size and float(np.nanmax(out)) <= 1.0 and float(np.nanmin(out)) >= 0.0:
        out = out * 255.0
    return np.clip(out, 0, 255).astype(np.uint8)


def _nearest_2d(arr: np.ndarray, height: int, width: int) -> np.ndarray:
    arr = np.asarray(arr)
    if arr.ndim != 2:
        arr = np.squeeze(arr)
    if arr.ndim != 2:
        raise DGError("internal_error", "期望二维图，收到 shape=%s" % (arr.shape,))
    if arr.shape == (height, width):
        return arr
    ys = np.linspace(0, arr.shape[0] - 1, height).round().astype(np.int64)
    xs = np.linspace(0, arr.shape[1] - 1, width).round().astype(np.int64)
    return arr[np.ix_(ys, xs)]


def _nearest_3d(arr: np.ndarray, height: int, width: int) -> np.ndarray:
    if arr.shape[:2] == (height, width):
        return arr
    ys = np.linspace(0, arr.shape[0] - 1, height).round().astype(np.int64)
    xs = np.linspace(0, arr.shape[1] - 1, width).round().astype(np.int64)
    return arr[ys][:, xs]


def _as_rgb(img: np.ndarray, height: int, width: int) -> np.ndarray:
    arr = np.asarray(img)
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
    if arr.ndim != 3:
        raise DGError("invalid_image", "渲染需要 HxW 或 HxWx3 图像，收到 shape=%s" % (arr.shape,))
    if arr.shape[2] == 1:
        arr = np.repeat(arr, 3, axis=2)
    if arr.shape[2] == 4:
        arr = arr[:, :, :3]
    arr = _to_uint8(arr[:, :, :3])
    arr = _nearest_3d(arr, height, width)
    return np.ascontiguousarray(arr)


def _as_bool_mask(mask: np.ndarray, height: int, width: int) -> np.ndarray:
    arr = np.asarray(mask)
    if arr.ndim == 3:
        arr = arr.any(axis=2)
    arr = _nearest_2d(arr, height, width)
    return arr > 0


def _jet_lut(gray: np.ndarray) -> np.ndarray:
    """numpy 近似 JET：r=clip(1.5-|4x-3|)、g=clip(1.5-|4x-2|)、b=clip(1.5-|4x-1|)。"""
    global _JET_LUT
    if _JET_LUT is None:
        x = np.linspace(0.0, 1.0, 256, dtype=np.float32)
        table = np.stack([
            np.clip(1.5 - np.abs(4.0 * x - 3.0), 0.0, 1.0),
            np.clip(1.5 - np.abs(4.0 * x - 2.0), 0.0, 1.0),
            np.clip(1.5 - np.abs(4.0 * x - 1.0), 0.0, 1.0),
        ], axis=1)
        _JET_LUT = (table * 255.0 + 0.5).astype(np.uint8)
    return _JET_LUT[gray]


def heatmap(soft: np.ndarray, cfg: Any) -> np.ndarray:
    """soft(0-1) -> 3 通道 RGB uint8 热力图（契约 4.4；cv2 优先，缺失用近似 JET LUT）。"""
    values = np.clip(np.asarray(soft, dtype=np.float32), 0.0, 1.0)
    if values.ndim != 2:
        values = np.squeeze(values)
    if values.ndim != 2:
        raise DGError("internal_error", "heatmap 需要二维 soft，收到 shape=%s" % (values.shape,))
    gray = (values * 255.0 + 0.5).astype(np.uint8)
    low_cut = float(_cfg_get(cfg, "evidence.heat_low_cut", 0.05))
    try:
        import cv2  # 延迟 import：无 cv2 时走 LUT

        rgb = cv2.applyColorMap(gray, cv2.COLORMAP_JET)[:, :, ::-1].copy()
    except Exception:  # noqa: BLE001 - 无 cv2/异常均退回 numpy 近似
        rgb = _jet_lut(gray).copy()
    rgb[values < low_cut] = 0  # 低值端透明化 -> 黑色（方案 3.4 / 5.1）
    return np.ascontiguousarray(rgb)


def overlay(original_bgr: np.ndarray, mask: np.ndarray, cfg: Any) -> np.ndarray:
    """红色叠加图（契约 4.4）：α=0.45，只叠 mask>0 像素，输出 RGB uint8。"""
    raw = np.asarray(original_bgr)
    height, width = raw.shape[0], raw.shape[1]
    rgb = _as_rgb(original_bgr, height, width).astype(np.float32)
    alpha = float(_cfg_get(cfg, "evidence.overlay_alpha", 0.45))
    alpha = min(1.0, max(0.0, alpha))
    mask_bool = _as_bool_mask(mask, height, width)
    rgb[mask_bool] = rgb[mask_bool] * (1.0 - alpha) + _OVERLAY_RED * alpha
    return np.ascontiguousarray(np.clip(rgb, 0, 255).astype(np.uint8))


def trad_mask(trad: TraditionalEvidence, height: int, width: int) -> np.ndarray:
    """传统簇掩膜（单通道 uint8 调色板索引 0-7；B-T6 trad_mask 或簇 bbox 兜底）。"""
    idx = np.zeros((height, width), dtype=np.uint8)
    mask = getattr(trad, "trad_mask", None)
    if mask is not None:
        arrived = np.asarray(mask)
        if arrived.ndim == 3:
            base = arrived.any(axis=2).astype(np.uint8)
        elif arrived.dtype == np.bool_:
            base = arrived.astype(np.uint8)
        else:
            base = np.clip(arrived, 0, 255).astype(np.uint8)
        idx = _nearest_2d(base, height, width).astype(np.uint8, copy=True)
        if int(idx.max(initial=0)) > 7:
            idx = (idx > 0).astype(np.uint8)  # 二值/灰度端 -> 前景索引 1
    if int(idx.max(initial=0)) == 0:
        for cluster in list(getattr(trad, "clusters", None) or []):
            if getattr(cluster, "dropped", False):
                continue
            bbox = getattr(cluster, "bbox", None)
            if not bbox or len(bbox) < 4:
                continue
            x, y, w, h = [int(round(float(v))) for v in bbox[:4]]
            x0, y0 = max(0, min(width, x)), max(0, min(height, y))
            x1, y1 = max(x0, min(width, x0 + max(0, w))), max(y0, min(height, y0 + max(0, h)))
            if x1 <= x0 or y1 <= y0:
                continue
            idx[y0:y1, x0:x1] = (int(getattr(cluster, "cluster_id", 0)) % 7) + 1
    return np.ascontiguousarray(idx)


def _draw_line_np(img: np.ndarray, p0: tuple, p1: tuple, color: np.ndarray, width: int = _LINE_WIDTH) -> None:
    """numpy 栅格化直线（无 cv2 兜底，线宽 2px；note：不做抗锯齿）。"""
    height, width_img = img.shape[:2]
    x0, y0 = int(round(float(p0[0]))), int(round(float(p0[1])))
    x1, y1 = int(round(float(p1[0]))), int(round(float(p1[1])))
    steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    xs = np.linspace(x0, x1, steps).round().astype(np.int64)
    ys = np.linspace(y0, y1, steps).round().astype(np.int64)
    color_tuple = (int(color[0]), int(color[1]), int(color[2]))
    for offset in range(max(1, int(width))):
        px, py = xs + offset, ys
        valid = (px >= 0) & (px < width_img) & (py >= 0) & (py < height)
        if valid.any():
            img[py[valid], px[valid]] = color_tuple


def trad_lines(original_bgr: np.ndarray, trad: TraditionalEvidence, cfg: Any) -> np.ndarray:
    """匹配线图（方案 3.4 / T6）：原图按簇着色画 src_xy 与 dst_xy 两端点连线。"""
    raw = np.asarray(original_bgr)
    height, width = raw.shape[0], raw.shape[1]
    rgb = _as_rgb(original_bgr, height, width).copy()
    pairs = list(getattr(trad, "pairs", None) or [])
    clusters = list(getattr(trad, "clusters", None) or [])
    dropped = {int(getattr(c, "cluster_id", -1)) for c in clusters if getattr(c, "dropped", False)}
    try:
        import cv2  # 延迟 import
    except Exception:  # noqa: BLE001
        cv2 = None
    for pair in pairs[:_MAX_LINE_PAIRS]:
        cluster_id = getattr(pair, "cluster_id", None)
        if cluster_id is not None and int(cluster_id) in dropped:
            continue
        src_xy, dst_xy = getattr(pair, "src_xy", None), getattr(pair, "dst_xy", None)
        if not src_xy or not dst_xy or len(src_xy) < 2 or len(dst_xy) < 2:
            continue
        color = _NEUTRAL if cluster_id is None else PALETTE[int(cluster_id) % len(PALETTE)]
        p0 = (int(round(float(src_xy[0]))), int(round(float(src_xy[1]))))
        p1 = (int(round(float(dst_xy[0]))), int(round(float(dst_xy[1]))))
        if cv2 is not None:
            cv2.line(rgb, p0, p1, (int(color[0]), int(color[1]), int(color[2])), _LINE_WIDTH, cv2.LINE_AA)
        else:
            _draw_line_np(rgb, p0, p1, color)
    return np.ascontiguousarray(rgb)


def compose(original_bgr: np.ndarray, deep: Optional[DeepEvidence],
            trad: Optional[TraditionalEvidence], p_final: Optional[np.ndarray],
            cfg: Any) -> Dict[str, np.ndarray]:
    """六件套合成（契约 4.4）：所有图尺寸 == 原图 (H,W)；trad=None 时省略 trad_* 键。"""
    raw = np.asarray(original_bgr)
    if raw.ndim < 2 or raw.shape[0] < 1 or raw.shape[1] < 1:
        raise DGError("invalid_image", "compose 需要非空图像，收到 shape=%s" % (raw.shape,))
    height, width = int(raw.shape[0]), int(raw.shape[1])
    original = _as_rgb(original_bgr, height, width)
    soft: Optional[np.ndarray] = None
    if deep is not None:
        soft = getattr(deep, "soft", None)
        if soft is None and getattr(deep, "deep_mask", None) is not None:
            soft = np.asarray(deep.deep_mask, dtype=np.float32) / 255.0
    if soft is None:
        soft = p_final if p_final is not None else np.zeros((height, width), dtype=np.float32)
    soft = np.clip(_nearest_2d(np.asarray(soft, dtype=np.float32), height, width), 0.0, 1.0)
    raw_mask = getattr(deep, "deep_mask", None) if deep is not None else None
    if raw_mask is not None:
        deep_mask = _nearest_2d(np.asarray(raw_mask), height, width)
        deep_mask = _to_uint8(deep_mask) if deep_mask.dtype != np.uint8 else deep_mask.copy()
        if int(deep_mask.max(initial=0)) == 1:  # upstream 给 0/1 时补成 0/255
            deep_mask = (deep_mask > 0).astype(np.uint8) * 255
    else:
        deep_mask = (soft >= 0.50).astype(np.uint8) * 255
    out = {
        "original": original,
        "deep_mask": np.ascontiguousarray(deep_mask),
        "deep_heatmap": heatmap(soft, cfg),
        "deep_overlay": overlay(original_bgr, deep_mask, cfg),
    }
    if trad is not None:
        out["trad_mask"] = trad_mask(trad, height, width)
        out["trad_lines"] = trad_lines(original_bgr, trad, cfg)
    return out
