"""L1 判据：压缩史不一致。

判据（自定）：「真实成像链路」通常留下**中度 JPEG 量化 + 可能的二次压缩**；整幅生成的
证件/流水/报告常是**无编码网格（PNG）或单次高质量 JPEG**。据此看三件事：
1) 编码网格的局部强度（块边界梯度 / 块内梯度，按 8×8 块局部统计）；
2) 一次压缩质量 qf1（复用 K6 的 DCT 直方图估计，**只取标量、不复用其后验图**，避免与块通道重复计证据）；
3) 是否存在二次压缩（qf2 明显低于 qf1）。

边界：
- 与 K6 块通道同源，因此本判据**只用压缩史的标量 + 局部网格强度**，不搬运 `block_posterior`；
- 业务材料若被统一重存为 PNG/高质量 JPEG，判据会偏向"生成"，需按材料类型分组标定；
- 判据本身不含语义，不能区分"生成"与"翻拍+重存"，M2 靠分组标定与 `layout` 补。
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ..blocks import dct
from .base import PredicateOut, clip01
from .util import box_blur, to_gray_f32

__all__ = ["analyze"]

APPLICABLE_TO = "any"
BLOCK = 8


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _local_grid(gray: np.ndarray, block: int = BLOCK) -> np.ndarray:
    """局部编码网格强度图（与输入同尺寸，0-1 越大表示越像有 JPEG 网格）。"""
    h, w = gray.shape
    dx = np.abs(np.diff(gray, axis=1))
    dy = np.abs(np.diff(gray, axis=0))
    if dx.size == 0 or dy.size == 0:
        return np.zeros((h, w), dtype=np.float32)

    cols = np.arange(dx.shape[1])
    rows = np.arange(dy.shape[0])
    cx = (cols + 1) % block == 0
    ry = (rows + 1) % block == 0
    bx = np.zeros_like(dx)
    bx[:, cx] = dx[:, cx]
    ix = dx.copy()
    ix[:, cx] = 0.0
    by = np.zeros_like(dy)
    by[ry, :] = dy[ry, :]
    iy = dy.copy()
    iy[ry, :] = 0.0

    r = block
    frac = 1.0 / float(block)  # 边界列/行占比（每 block 一条）
    gx = box_blur(bx, r) / frac
    gx = gx / (box_blur(ix, r) / (1.0 - frac) + 1e-3)
    gy = box_blur(by, r) / frac
    gy = gy / (box_blur(iy, r) / (1.0 - frac) + 1e-3)
    gx = np.pad(gx, ((0, 0), (0, 1)), mode="edge")
    gy = np.pad(gy, ((0, 1), (0, 0)), mode="edge")
    g = np.minimum(gx, gy)          # 边界/内部梯度比，≈1 表示没有编码网格
    grid = np.clip((g - 1.0) / 1.0, 0.0, 1.0)
    return grid.astype(np.float32)


def analyze(image_bgr: np.ndarray, cfg: Any = None) -> PredicateOut:
    gray = to_gray_f32(image_bgr)
    h, w = gray.shape
    if min(h, w) < 64:
        return PredicateOut(name="compress_history", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="skipped", notes=["图像短边小于 64px，不做压缩史判据"])

    n_coef = int(_get(cfg, "blocks.n_coef", 15))
    h2 = dct.low_freq_hist(image_bgr, n_coef=n_coef, cfg=cfg)
    q1: list = []
    qf1 = 0.0
    q2: list = []
    qf2 = 0.0
    try:
        q1, qf1 = dct.estimate_q1(h2, cfg)
        q2, qf2 = dct.estimate_q2(h2, q1, cfg)
    except Exception:  # noqa: BLE001  估计失败 → 只用网格项
        q1, qf1, q2, qf2 = [], 0.0, [], 0.0

    soft = _local_grid(gray)
    grid_level = float(soft.mean())

    grid_ref = float(_get(cfg, "generated.predicates.compress_history.grid_ref", 0.25))
    no_grid = clip01(1.0 - grid_level / max(grid_ref, 1e-6))
    q_hi = clip01((float(qf1) - 90.0) / 10.0) if qf1 else 0.0
    double = bool(qf2) and float(qf2) < float(qf1) - 3.0
    single = 0.0 if double else 1.0

    score = clip01(0.60 * no_grid + 0.25 * q_hi + 0.15 * single)
    return PredicateOut(
        name="compress_history",
        score_raw=score,
        score_p=None,
        soft=np.clip(soft / max(grid_ref, 1e-6), 0.0, 1.0).astype(np.float32),
        density=float((soft >= 0.5).mean()),
        applicable_to=APPLICABLE_TO,
        calibrated=False,
        meta={
            "q1": None if not q1 else [round(float(v), 3) for v in q1[:n_coef]],
            "qf1": round(float(qf1), 3),
            "qf2": round(float(qf2), 3),
            "double_compressed": double,
            "grid_level": round(grid_level, 6),
            "grid_ref": grid_ref,
        },
        notes=["压缩史判据：无编码网格 / 高质量单次 / 无二次压缩 三项加权；参数自定，未标定"],
    )