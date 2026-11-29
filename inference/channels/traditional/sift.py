"""T1：预处理与 SIFT 关键点（方案 3.2.2 T1）。

流程：① 长边缩放到 S_std（默认 1024）得工作图，记录 scale 供回投；
② 工作图灰度上 cv2.SIFT_create(contrastThreshold=0.01, edgeThreshold=10, sigma=1.6)
提关键点；③ 对每个关键点取原图 5x5 邻域灰度均值 g，
   layer = min(12, floor(g / (256/13)))（L=13 灰度分层）。

依赖纪律：模块顶层只 import numpy/标准库/dgcommon；cv2 在 extract() 内延迟 import。
bin_layers / to_gray 为纯 numpy，可在无 cv2 环境单测（方案 9.1）。
坐标约定：返回的关键点坐标已是原图坐标系（已回投）。
"""
from __future__ import annotations

from typing import Any, List, Optional, Sequence, Tuple

import numpy as np

from ...dgcommon.types import Keypoint

__all__ = ["to_gray", "extract", "bin_layers", "descriptor_matrix", "s_std_of", "resize_work"]

_LAYER_MIN = 0


def to_gray(image_bgr: np.ndarray) -> np.ndarray:
    """BGR uint8 -> 灰度 uint8（BT.601 系数，纯 numpy，保证跨环境确定性）。"""
    arr = np.asarray(image_bgr)
    if arr.ndim == 2:
        return np.clip(arr, 0, 255).astype(np.uint8)
    rgb = arr[:, :, :3][:, :, ::-1].astype(np.float64)
    gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    return np.clip(np.rint(gray), 0, 255).astype(np.uint8)


def s_std_of(cfg: Any, default: int = 1024) -> int:
    get = cfg.get if hasattr(cfg, "get") else (lambda k, d=None: d)
    return int(get("traditional.s_std", default))


def resize_work(
    image_bgr: np.ndarray,
    s_std: int,
    upscale: bool = False,
    max_pixels: int = 0,
) -> Tuple[np.ndarray, float]:
    """长边归一到 s_std；返回 (工作图, scale=工作图/原图)。

    P1 的"尺度归一化"是**双向**的：长边 > s_std 缩下来，长边 < s_std 放大上去
    （论文原文 normalizes the image scale to obtain a sufficient number of keypoints）。
    upscale=True 才放大（由 tradicional.scale_normalize 控制），并用 max_pixels 限预算；
    upscale=False 时保持历史行为（只缩小、不放大，legacy 逐位不变）。
    """
    arr = np.asarray(image_bgr)
    h, w = arr.shape[:2]
    long_side = max(h, w)
    if s_std <= 0:
        return arr, 1.0
    if long_side > s_std:
        scale = float(s_std) / float(long_side)
    elif upscale and long_side < s_std:
        scale = float(s_std) / float(long_side)
        if max_pixels > 0:
            cap = float(np.sqrt(float(max_pixels) / float(max(1, h * w))))
            scale = max(1.0, min(scale, cap))
        if scale < 1.2:
            return arr, 1.0
    else:
        return arr, 1.0
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    # cv2 优先，无 cv2 用 PIL；两者都不改 dtype
    try:
        import cv2

        return cv2.resize(arr, (new_w, new_h), interpolation=cv2.INTER_LINEAR), scale
    except Exception:
        from PIL import Image

        out = Image.fromarray(arr).resize((new_w, new_h), Image.BILINEAR)
        return np.asarray(out), scale


def bin_layers(
    gray: np.ndarray,
    kps: Sequence[Keypoint],
    levels: int = 13,
    overlap: int = 0,
    step: int = 0,
) -> None:
    """5x5 灰度分层：原地写 kp.layer（方案 3.2.2 第③步，纯 numpy）。

    两种风格（styles）：
    - 默认（overlap=0 / step=0）：等宽分箱 layer = min(L-1, floor(g / (256/L)))，
      legacy 通道沿用，逐位不变；
    - P1 式(2)（step>0）：区间 [a_i, b_i] = [i*(step-overlap), min(i*(step-overlap)+step, 255)]，
      13 层、ω1=10（重叠）、ω2=30（步长）。区间互相重叠，一个点可属相邻两层，
      因此同时回填 kp.layers（多归属）与 kp.layer（中心最近层，供单层消费者）。
    用积分图一次算完所有关键点邻域均值。
    """
    g = np.asarray(gray)
    if g.ndim == 3:
        g = to_gray(g)
    h, w = g.shape
    if not kps or h == 0 or w == 0:
        return
    levels = max(2, int(levels))
    r = 2  # 5x5 邻域
    ii = np.zeros((h + 1, w + 1), dtype=np.float64)
    ii[1:, 1:] = g.astype(np.float64).cumsum(axis=0).cumsum(axis=1)
    xs = np.clip(np.round([float(k.x) for k in kps]).astype(int), 0, max(0, w - 1))
    ys = np.clip(np.round([float(k.y) for k in kps]).astype(int), 0, max(0, h - 1))
    x0 = np.clip(xs - r, 0, w)
    x1 = np.clip(xs + r + 1, 0, w)
    y0 = np.clip(ys - r, 0, h)
    y1 = np.clip(ys + r + 1, 0, h)
    sums = ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0]
    counts = np.maximum((x1 - x0) * (y1 - y0), 1)
    means = sums / counts.astype(np.float64)
    if int(step) > 0 and int(step) > int(overlap):
        # P1 式(2)：重叠分层，a_i = i*(ω2-ω1)，b_i = min(a_i+ω2, 255)
        width = float(step)
        stride = float(step) - float(overlap)
        for kp, mean in zip(kps, means):
            members = [
                i for i in range(levels)
                if i * stride <= mean <= min(i * stride + width, 255.0)
            ]
            if not members:
                members = [int(min(levels - 1, max(_LAYER_MIN, round((mean - width / 2.0) / stride))))]
            kp.layers = [int(v) for v in members]
            kp.layer = int(members[len(members) // 2])
        return
    width = 256.0 / float(levels)
    layers = np.floor(means / width).astype(int)
    layers = np.clip(layers, _LAYER_MIN, levels - 1)
    for kp, layer in zip(kps, layers):
        kp.layer = int(layer)


def extract(
    image_bgr: np.ndarray,
    cfg: Any = None,
    work_w: Optional[int] = None,
    layer_style: Optional[str] = None,
) -> Tuple[List[Keypoint], float]:
    """提取 SIFT 关键点（需 cv2）；返回 (keypoints 原图坐标, scale)。

    work_w 可覆盖配置里的工作长边 S_std（便于测试固定分辨率）。
    无 cv2 时抛 RuntimeError（由通道入口捕获为 status="failed"）。
    """
    get = cfg.get if hasattr(cfg, "get") else (lambda k, d=None: d)
    s_std = int(work_w) if work_w else s_std_of(cfg)
    contrast = float(get("traditional.contrast_threshold", 0.1))
    edge = float(get("traditional.edge_threshold", 10.0))
    sigma = float(get("traditional.sigma", 1.6))
    levels = int(get("traditional.gray_levels", 13))

    try:
        import cv2
    except Exception as exc:  # 无 cv2 只影响提取，不影响纯几何函数
        raise RuntimeError("cv2 unavailable: %s" % exc)

    arr = np.asarray(image_bgr)
    scale_norm = bool(get("traditional.scale_normalize", False))
    max_px = int(get("traditional.max_upscale_pixels", 4000000))
    up_gate = int(get("routing.upscale_px", 1200))
    do_upscale = bool(scale_norm) and work_w is None and min(arr.shape[0], arr.shape[1]) < up_gate
    work, scale = resize_work(arr, s_std, upscale=do_upscale, max_pixels=max_px)
    gray_work = to_gray(work)
    gray_full = to_gray(arr)

    sift = cv2.SIFT_create(contrastThreshold=contrast, edgeThreshold=edge, sigma=sigma)
    raw_kps, desc = sift.detectAndCompute(gray_work, None)
    if raw_kps is None:
        return [], scale
    inv = 1.0 / scale if scale > 0 else 1.0
    kps: List[Keypoint] = []
    for idx, kp in enumerate(raw_kps):
        d = None if desc is None else np.asarray(desc[idx], dtype=np.float32)
        kps.append(
            Keypoint(
                x=float(kp.pt[0]) * inv,  # 回投原图坐标系
                y=float(kp.pt[1]) * inv,
                size=float(kp.size) * inv,
                angle=float(kp.angle),
                layer=0,
                index=idx,
                descriptor=d,
            )
        )
    style = str(get("traditional.layer_style", "equal"))
    if layer_style is not None:
        style = str(layer_style)
    if style == "paper":
        bin_layers(gray_full, kps, levels,
                   int(get("traditional.layer_overlap", 10)),
                   int(get("traditional.layer_step", 30)))
    else:
        bin_layers(gray_full, kps, levels)
    return kps, scale


def descriptor_matrix(kps: Sequence[Keypoint]) -> Tuple[np.ndarray, List[int]]:
    """把带描述子的关键点拼成矩阵；返回 (Nx128 float32, 原始下标列表)。"""
    kept: List[int] = []
    rows: List[np.ndarray] = []
    for i, kp in enumerate(kps):
        if kp.descriptor is None:
            continue
        kept.append(i)
        rows.append(np.asarray(kp.descriptor, dtype=np.float32).reshape(-1))
    if not rows:
        return np.zeros((0, 0), dtype=np.float32), kept
    return np.stack(rows, axis=0), kept
