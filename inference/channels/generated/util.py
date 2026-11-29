"""判据共用的纯 numpy 小工具（不依赖 cv2，保证判据在无 cv2 环境也能跑）。"""
from __future__ import annotations

from typing import Tuple

import numpy as np

__all__ = ["to_gray_f32", "box_blur", "hann2d", "radial_profile", "median_filter_1d", "block_stats"]


def to_gray_f32(bgr: np.ndarray) -> np.ndarray:
    a = np.asarray(bgr)
    if a.ndim == 3:
        a = 0.299 * a[:, :, 2] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 0]
    return a.astype(np.float32)


def box_blur(img: np.ndarray, radius: int) -> np.ndarray:
    """积分图均值滤波（边界 replicate）。"""
    r = max(1, int(radius))
    a = np.asarray(img, dtype=np.float64)
    k = 2 * r + 1
    pad = np.pad(a, r, mode="edge")
    ii = pad.cumsum(axis=0).cumsum(axis=1)
    ii = np.pad(ii, ((1, 0), (1, 0)), mode="constant")
    h, w = a.shape
    y0 = np.arange(h)
    x0 = np.arange(w)
    s = (
        ii[y0 + k][:, x0 + k]
        - ii[y0][:, x0 + k]
        - ii[y0 + k][:, x0]
        + ii[y0][:, x0]
    )
    return (s / float(k * k)).astype(np.float32)


def hann2d(h: int, w: int) -> np.ndarray:
    wy = np.hanning(max(2, h)).astype(np.float32)
    wx = np.hanning(max(2, w)).astype(np.float32)
    return np.outer(wy, wx)


def radial_profile(mag: np.ndarray, bins: int) -> np.ndarray:
    """把二维幅度谱按半径做均值，bins 等距。"""
    h, w = mag.shape
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    rmax = float(r.max()) or 1.0
    idx = np.clip((r / rmax * bins).astype(np.int64), 0, bins - 1)
    sums = np.bincount(idx.ravel(), weights=mag.ravel().astype(np.float64), minlength=bins)
    cnts = np.bincount(idx.ravel(), minlength=bins).astype(np.float64)
    return (sums / np.maximum(cnts, 1.0)).astype(np.float32)


def median_filter_1d(v: np.ndarray, k: int = 9) -> np.ndarray:
    """一维滑动中值（边界 replicate），k 取奇数。"""
    a = np.asarray(v, dtype=np.float64)
    k = max(3, int(k) | 1)
    r = k // 2
    pad = np.pad(a, r, mode="edge")
    out = np.empty_like(a)
    for i in range(a.size):
        out[i] = float(np.median(pad[i:i + k]))
    return out.astype(np.float32)


def block_stats(hp: np.ndarray, win: int) -> Tuple[np.ndarray, np.ndarray]:
    """把高通残差切成 win 窗，返回 (每窗标准差, 每窗 lag1 自相关) 的网格图。"""
    h, w = hp.shape
    ny, nx = h // win, w // win
    if ny < 2 or nx < 2:
        raise ValueError("图像太小，无法分窗（需 >= 2*win）")
    a = hp[: ny * win, : nx * win].astype(np.float64)
    tiles = a.reshape(ny, win, nx, win).transpose(0, 2, 1, 3).reshape(ny * nx, win, win)
    sd = tiles.std(axis=(1, 2))
    c = tiles - tiles.mean(axis=(1, 2), keepdims=True)
    num = (c[:, :, :-1] * c[:, :, 1:]).mean(axis=(1, 2)) + (c[:, :-1, :] * c[:, 1:, :]).mean(axis=(1, 2))
    den = (c ** 2).mean(axis=(1, 2)) + 1e-9
    rho = num / (2.0 * den)
    return sd.reshape(ny, nx), rho.reshape(ny, nx)