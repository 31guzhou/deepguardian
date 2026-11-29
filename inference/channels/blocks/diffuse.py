"""K6 块后验各向异性扩散（P4 p.1792 §3.4 的 PDE 去噪；纯 numpy，无 cv2）。

P4 只说"基于 PDE 的非线性扩散滤波"，**未给**传导函数形式与参数；本实现取
Perona-Malik 4 邻域（CRAF §4.6 blocks.diffuse.* 同标自定）：
    c(∇I) = 1 / (1 + (∇I/K)^2)            # 自定：PM 式(4) 的第二种传导函数
    I ← I + Δt · Σ_{4 邻域} c·∇I
- K=blocks.diffuse.k（自定，0.1）、Δt=blocks.diffuse.dt（自定，0.2）、
  iters=blocks.diffuse.iters（自定，5）；
- 边界用 edge padding；输出 float32，同形状。
在 0-1 的块后验尺度上，K=0.1 对强边界几乎不扩散（保边），对 <K 的噪声扩散。
"""
from __future__ import annotations

from typing import Optional

import numpy as np

__all__ = ["smooth"]


def smooth(post: np.ndarray, k: float = 0.1, dt: float = 0.2, iters: int = 5) -> np.ndarray:
    """Perona-Malik 各向异性扩散（4 邻域，纯 numpy；参数自定，P4 未给）。"""
    arr = np.asarray(post, dtype=np.float32)
    if arr.ndim != 2:
        raise ValueError("smooth 需要二维后验图")
    out = np.array(arr, dtype=np.float32, copy=True)
    iters = int(iters)
    kk = float(k)
    step = float(dt)
    if iters <= 0 or kk <= 1e-9 or step <= 0.0 or min(out.shape) < 2 or out.size == 0:
        return out
    for _ in range(iters):
        p = np.pad(out, 1, mode="edge")
        c = out
        dn = p[:-2, 1:-1] - c
        ds = p[2:, 1:-1] - c
        de = p[1:-1, 2:] - c
        dw = p[1:-1, :-2] - c
        cn = 1.0 / (1.0 + (dn / kk) ** 2)
        cs = 1.0 / (1.0 + (ds / kk) ** 2)
        ce = 1.0 / (1.0 + (de / kk) ** 2)
        cw = 1.0 / (1.0 + (dw / kk) ** 2)
        out = (c + step * (cn * dn + cs * ds + ce * de + cw * dw)).astype(np.float32)
    return out
