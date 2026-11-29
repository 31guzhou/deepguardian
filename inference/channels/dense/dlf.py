"""P6 后处理：DLF 残差 + 中值/距离/面积/膨胀（docs/CRAF_DESIGN.md §3.6、§4.5）。

P6 p.30 式(14)：对 a 的半径 6 圆形邻域内的偏移量做仿射拟合 δ ≈ a·x + b·y + c，
    ε²(a) = (δᵀδ) - (δᵀv1)² - (δᵀv2)² - (δᵀv3)²
即 δ 对 [1, x, y] 张成的列空间做投影后的残差平方和；两个方向（dy、dx）各拟合一次再相加。
ε² > thr(300) 判为不一致。

口径说明：
- 拟合坐标用块格下标 [1, gx, gy]，与论文的像素坐标 [1, x, y] 张成**同一列空间**
  （y_px = stride·gy），所以残差仍是像素² 量纲，阈值 300 可直接用（P6 原值）。
- 软值映射 soft = ε² / (ε² + thr)：单调递增且 thr 处恰为 0.5，故 soft > 0.5 ⇔ 论文二值判决；
  这样输出的仍是 0-1 软证据，可被统一仲裁消费（CRAF §2.3 的 DenseEvidence.soft）。
- 圆形邻域的边缘用复制填充（P6 未给边缘处理方式，自定）；邻域按块格计（radius=6 块）。
- 中值滤波（P6 p.30 后处理(1)）作用对象是**偏移场**，必须在 consistency() 之前完成，
  故单独提供 median_offsets()；postprocess() 只拿到 soft 时退化为对残差图中值平滑（调试用）。
"""
from __future__ import annotations

from typing import Any, List, Optional, Tuple

import numpy as np

__all__ = ["median_offsets", "consistency", "postprocess"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _disk(radius: int) -> List[Tuple[int, int]]:
    """圆形域相对坐标 (dy, dx)，含中心 (0,0)。"""
    r = max(1, int(radius))
    out = [(dy, dx) for dy in range(-r, r + 1) for dx in range(-r, r + 1)
           if dy * dy + dx * dx <= r * r]
    return out


def _gather(arr: np.ndarray, rel: List[Tuple[int, int]]) -> np.ndarray:
    """按圆形域取邻域，边缘复制填充；返回 (K, H, W[, C])。"""
    h, w = int(arr.shape[0]), int(arr.shape[1])
    yy, xx = np.mgrid[0:h, 0:w]
    stack = [arr[np.clip(yy + dy, 0, h - 1), np.clip(xx + dx, 0, w - 1)] for dy, dx in rel]
    return np.stack(stack, axis=0)


def median_offsets(off: np.ndarray, radius: int = 4) -> np.ndarray:
    """P6 后处理(1)：圆形域半径 4 顺序统计中值滤波，作用于偏移场 (H,W,2)。"""
    arr = np.asarray(off, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[2] != 2:
        raise ValueError("off 必须为 (H,W,2) 偏移场")
    return np.median(_gather(arr, _disk(radius)), axis=0).astype(np.float32)


def consistency(off: np.ndarray, radius: int = 6, thr: float = 300.0) -> np.ndarray:
    """P6 式(14) 的 DLF 残差软图 float32[H][W]，0-1（残差越大值越高）。

    off 为像素位移场 (H,W,2)；radius=6、thr=300 为 P6 p.30 原值。
    """
    delta = np.asarray(off, dtype=np.float64)
    if delta.ndim != 3 or delta.shape[2] != 2:
        raise ValueError("off 必须为 (H,W,2) 偏移场")
    rel = _disk(radius)                          # (dy, dx) 块格相对坐标
    nb = _gather(delta, rel)                     # (K, H, W, 2)
    k = len(rel)
    a = np.empty((k, 3), dtype=np.float64)       # 设计矩阵列：[1, gx, gy]
    a[:, 0] = 1.0
    a[:, 1] = [float(dx) for _, dx in rel]
    a[:, 2] = [float(dy) for dy, _ in rel]
    coef = np.tensordot(np.linalg.pinv(a), nb, axes=([1], [0]))   # (3, H, W, 2)
    pred = np.tensordot(a, coef, axes=([1], [0]))                 # (K, H, W, 2)
    res = np.sum((nb - pred) ** 2, axis=(0, 3))                   # 两方向残差平方和
    soft = res / (res + float(thr))
    return np.clip(soft, 0.0, 1.0).astype(np.float32)


def _label8(mask: np.ndarray) -> Tuple[np.ndarray, int]:
    """8-连通域标号（纯 numpy/标准库；块格很小，BFS 足够）。0 为背景。"""
    h, w = int(mask.shape[0]), int(mask.shape[1])
    labels = np.zeros((h, w), dtype=np.int32)
    count = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if labels[y0, x0]:
            continue
        count += 1
        labels[y0, x0] = count
        stack = [(int(y0), int(x0))]
        while stack:
            y, x = stack.pop()
            for ny in (y - 1, y, y + 1):
                if ny < 0 or ny >= h:
                    continue
                for nx in (x - 1, x, x + 1):
                    if 0 <= nx < w and mask[ny, nx] and labels[ny, nx] == 0:
                        labels[ny, nx] = count
                        stack.append((ny, nx))
    return labels, count


def _dilate(mask: np.ndarray, k: int, iters: int) -> np.ndarray:
    """k×k 全 1 结构元的二值膨胀；P6 未给形态学参数，3×3/1 次为自定（CRAF §4.5）。"""
    k = max(1, int(k))
    out = np.asarray(mask, dtype=bool)
    if k % 2 == 0:
        k += 1
    pad = k // 2
    h, w = out.shape
    for _ in range(max(0, int(iters))):
        padded = np.pad(out, pad, mode="constant", constant_values=False)
        acc = np.zeros((h, w), dtype=bool)
        for dy in range(k):
            for dx in range(k):
                acc |= padded[dy:dy + h, dx:dx + w]
        out = acc
    return out


def postprocess(
    soft: np.ndarray,
    cfg: Any,
    off: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """P6 p.30 后处理 (1)-(4) 的软证据版，返回 (soft, mask)，尺寸与输入块格一致。

    - (1) 中值滤波 radius=4：给出 off 时表示已在 consistency 之前由 median_offsets() 完成
      （P6 原义：滤波对象是偏移场）；未给 off 时退化为对 soft 的中值平滑，仅用于单独调试。
    - (2) DLF 阈值：soft > 0.5 ⇔ ε² > thr（映射关系见 consistency）。
    - (3) 偏移距离阈值：|off| ≥ min_dist(50px) 才保留（需 off；未给则跳过并在返回 mask 中体现）。
    - (4) 面积阈值 600px（按 stride² 换算为块格面积）→ 8-连通域剔除小区域；3×3 膨胀 1 次（自定）；
      论文的"镜像检测"步骤语义不明且与自定形态学重叠，本实现不做（只能在 notes 注明）。
    边缘填充由调用方最近邻上采样覆盖全图（P6 未给填充方式，自定）。
    """
    arr = np.asarray(soft, dtype=np.float32)
    if arr.ndim != 2:
        raise ValueError("soft 必须为二维残差图")
    min_dist = float(_get(cfg, "dense.post.min_dist", 50))
    min_area = float(_get(cfg, "dense.post.min_area", 600))
    morph = _get(cfg, "dense.post.morph", {}) or {}
    k = int(morph.get("k", 3))
    dilate_iters = int(morph.get("dilate", 1))
    stride = max(1, int(_get(cfg, "dense.chfm.stride", 8)))

    if off is None:
        radius = int(_get(cfg, "dense.post.median_radius", 4))
        arr = np.median(_gather(arr, _disk(radius)), axis=0).astype(np.float32)

    mask = arr > 0.5
    if off is not None:
        dist = np.linalg.norm(np.asarray(off, dtype=np.float64)[..., :2], axis=-1)
        gate = dist >= min_dist
        mask &= gate
        arr = np.where(gate, arr, 0.0).astype(np.float32)

    # 面积阈值：P6 的 600px 定义在工作图分辨率上，块格面积为 stride²
    min_cells = max(1, int(round(min_area / float(stride * stride))))
    labels, count = _label8(mask)
    if count:
        areas = np.bincount(labels.ravel(), minlength=count + 1)
        small = areas < min_cells
        small[0] = False
        mask &= ~small[labels]
        arr = np.where(mask, arr, 0.0).astype(np.float32)
    mask = _dilate(mask, k, dilate_iters)
    return np.clip(arr, 0.0, 1.0).astype(np.float32), mask
