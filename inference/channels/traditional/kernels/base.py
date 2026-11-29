"""CRAF 稀疏内核统一契约（docs/CRAF_DESIGN.md §3.2）。

纪律：
- 四个稀疏内核（K1..K4）同形：run_kernel 永不抛异常，失败落 status 由仲裁按可用源数降级；
- 每个内核必须回填 params_used 的**实参快照**（不是默认值），这是消融与复现的前提；
- 本模块只依赖 numpy + dgcommon，不 import cv2 / torch。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Protocol, Tuple

import numpy as np

from ....dgcommon.types import KernelResult, Keypoint, MatchPair, QualityPrior

__all__ = [
    "KernelContext",
    "Kernel",
    "KERNEL_IDS",
    "register",
    "get",
    "has",
    "run_kernel",
    "mask_from_clusters",
]

KERNEL_IDS = ("K1", "K2", "K3", "K4")


@dataclass
class KernelContext:
    """统一输入：一次 SIFT + 分层 + G2NN 的产物，四个内核共用（不重复提取特征）。"""

    pairs: List[MatchPair] = field(default_factory=list)
    keypoints: List[Keypoint] = field(default_factory=list)
    gray: Optional[np.ndarray] = None            # uint8[H][W]，工作图灰度
    image_shape: Tuple[int, int] = (0, 0)        # 原图 (H, W)
    work_scale: float = 1.0                      # 工作图/原图
    q: Optional[QualityPrior] = None
    cfg: Any = None
    stats: Dict[str, Any] = field(default_factory=dict)
    timings: Dict[str, float] = field(default_factory=dict)

    @property
    def shape(self) -> Tuple[int, int]:
        if self.image_shape and int(self.image_shape[0]) > 0:
            return (int(self.image_shape[0]), int(self.image_shape[1]))
        if self.gray is not None:
            return (int(self.gray.shape[0]), int(self.gray.shape[1]))
        return (0, 0)

    def get(self, key: str, default: Any = None) -> Any:
        return self.cfg.get(key, default) if hasattr(self.cfg, "get") else default


class Kernel(Protocol):
    kernel_id: str

    def available(self, ctx: KernelContext) -> bool: ...

    def run(self, ctx: KernelContext) -> KernelResult: ...


_REGISTRY: Dict[str, Kernel] = {}


def register(kernel: Kernel) -> Kernel:
    kid = str(getattr(kernel, "kernel_id", ""))
    if kid not in KERNEL_IDS:
        raise ValueError("未知内核 id %r，可选 %s" % (kid, ", ".join(KERNEL_IDS)))
    _REGISTRY[kid] = kernel
    return kernel


_LAZY = {"K1": "spectral_k", "K2": "mpdbscan", "K3": "prior_dbscan", "K4": "rdc"}


def get(kernel_id: str) -> Optional[Kernel]:
    kid = str(kernel_id)
    if kid in _REGISTRY:
        return _REGISTRY[kid]
    # 惰性注册：内核模块各自 register；模块缺失/导入失败视为该内核不可用（不炸主流程）
    mod = _LAZY.get(kid)
    if mod is None:
        return None
    try:
        __import__("%s.%s" % (__name__.rsplit(".", 1)[0], mod))
    except Exception:  # noqa: BLE001
        return None
    return _REGISTRY.get(kid)


def has(kernel_id: str) -> bool:
    return get(kernel_id) is not None


def run_kernel(kernel_id: str, ctx: KernelContext) -> KernelResult:
    """运行单个内核；**永不抛异常**。不可用 → skipped，异常 → failed。"""
    t0 = time.perf_counter()
    kernel = get(kernel_id)
    if kernel is None:
        return KernelResult(kernel_id=str(kernel_id), status="failed",
                            notes=["内核未实现/未注册"])
    try:
        ok = bool(kernel.available(ctx))
    except Exception as exc:  # noqa: BLE001
        return KernelResult(kernel_id=str(kernel_id), status="failed",
                            notes=["available() 异常: %s" % exc])
    if not ok:
        return KernelResult(kernel_id=str(kernel_id), status="skipped",
                            notes=["available() 返回 False（输入不足）"])
    try:
        res = kernel.run(ctx)
    except Exception as exc:  # noqa: BLE001
        return KernelResult(kernel_id=str(kernel_id), status="failed",
                            notes=["run() 异常: %s" % exc],
                            timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)})
    if res is None:
        return KernelResult(kernel_id=str(kernel_id), status="failed", notes=["run() 返回 None"])
    res.kernel_id = str(kernel_id)
    res.timings.setdefault("kernel_ms", round((time.perf_counter() - t0) * 1000.0, 3))
    return res


def mask_from_clusters(
    clusters: List[Any],
    shape: Tuple[int, int],
    pairs: Optional[List[MatchPair]] = None,
) -> np.ndarray:
    """簇 → bool[H][W]：有真簇掩膜时用掩膜，否则退化为 bbox 矩形。"""
    h, w = int(shape[0]), int(shape[1])
    out = np.zeros((h, w), dtype=bool)
    if h <= 0 or w <= 0:
        return out
    for cl in clusters:
        if getattr(cl, "dropped", False):
            continue
        m = getattr(cl, "mask", None)
        if m is not None and np.asarray(m).shape == (h, w):
            out |= np.asarray(m).astype(bool)
            continue
        bbox = getattr(cl, "bbox", None)
        if not bbox or len(bbox) != 4:
            continue
        x, y, bw, bh = (int(v) for v in bbox)
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(w, x + bw), min(h, y + bh)
        if x1 > x0 and y1 > y0:
            out[y0:y1, x0:x1] = True
    return out


def timed(timings: Dict[str, float], key: str, value_ms: float) -> Dict[str, float]:
    timings[str(key)] = round(float(value_ms), 3)
    return timings
