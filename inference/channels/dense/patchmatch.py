"""PatchMatch 偏移场（P6 p.29-30 §2.2；docs/CRAF_DESIGN.md §3.6、§4.5）。

论文口径：
- 偏移量 = 两个匹配块中心坐标的差值；初始化随机偏移并**排除 <8 的自匹配域**（p.29 §2.2.1）；
- 迭代 = 传播（奇数次用左/上邻、偶数次用右/下邻，p.29 式(10)、图 3）+ 随机搜索
  （半径从图像最长边逐轮减半至 1，p.30 式(12)(13)）。

自定项（P6 未给，CRAF §4.5 同标，不得写成论文值）：
- 块距离度量 D：L1（论文只写"距离"）；
- 迭代次数：默认 5；
- 偏移量的存储单位：**块格（feature 网格）单位**；调用方乘 stride 还原为像素位移。

实现说明（代码看不出来的为什么）：
- 严格逐像素扫描的传播在 Python 里太慢，改为按反对角线批量处理：奇数次迭代按 y+x
  递增处理，左邻/上邻都在上一条反对角线上，等价于"从左上到右下顺序扫描"；偶数次对称。
- 随机搜索对整个偏移场向量化：半径逐轮减半，候选 = 当前偏移 + 方形均匀随机变量。
- 纯 numpy，无 cv2。
"""
from __future__ import annotations

from typing import Tuple

import numpy as np

__all__ = ["offsets"]


def offsets(
    features: np.ndarray,
    shape: Tuple[int, int],
    iters: int = 5,
    exclude_below: int = 8,
    seed: int = 42,
) -> np.ndarray:
    """随机初始化 + 传播 + 随机搜索，返回每块的最近邻偏移 int32[ny][nx][2]（(dy,dx)，块格单位）。

    features: (ny*nx, K) 行优先块特征；shape = (ny, nx) 块格形状。
    exclude_below: 自匹配域半边长（P6 p.29 §2.2.1 原值 8）：|dy| 与 |dx| 同时小于它视为自匹配。
    iters 为自定（P6 未给）；距离度量为自定 L1。
    """
    feat = np.asarray(features, dtype=np.float64)
    ny, nx = int(shape[0]), int(shape[1])
    if ny <= 0 or nx <= 0:
        raise ValueError("shape 必须为正的 (ny, nx)")
    if feat.ndim != 2 or feat.shape[0] != ny * nx:
        raise ValueError("features 行数与 shape 不一致：%r vs %r" % (feat.shape, (ny, nx)))
    f = feat.reshape(ny, nx, feat.shape[1])
    iters = max(1, int(iters))
    exb = max(1, int(exclude_below))
    rng = np.random.default_rng(int(seed))
    yy, xx = np.mgrid[0:ny, 0:nx]

    # 初始化：每块在合法范围内随机取偏移，并把落在自匹配域内的推出边界（P6 §2.2.1）
    dy = rng.integers(-yy, ny - yy).astype(np.int64)
    dx = rng.integers(-xx, nx - xx).astype(np.int64)
    bad = (np.abs(dy) < exb) & (np.abs(dx) < exb)
    if bad.any():
        dy = np.where(bad, np.where(yy + exb <= ny - 1, exb, -exb), dy)
        dx = np.where(bad, np.where(xx + exb <= nx - 1, exb, -exb), dx)
    dy = np.clip(dy, -yy, ny - 1 - yy)
    dx = np.clip(dx, -xx, nx - 1 - xx)
    off = np.stack([dy, dx], axis=-1)
    cur = np.abs(f[yy + dy, xx + dx] - f).sum(axis=-1)

    def _try(cand: np.ndarray, yidx: np.ndarray, xidx: np.ndarray) -> None:
        """候选偏移批量比较（越界/自匹配域直接丢弃）；严格更优才更新，保持确定性。"""
        ty = yidx + cand[:, 0]
        tx = xidx + cand[:, 1]
        ok = (ty >= 0) & (ty < ny) & (tx >= 0) & (tx < nx)
        ok &= ~((np.abs(cand[:, 0]) < exb) & (np.abs(cand[:, 1]) < exb))
        if not ok.any():
            return
        c = cand[ok]
        ys = yidx[ok]
        xs = xidx[ok]
        dist = np.abs(f[ys + c[:, 0], xs + c[:, 1]] - f[ys, xs]).sum(axis=-1)
        better = dist < cur[ys, xs]
        if better.any():
            by, bx = ys[better], xs[better]
            off[by, bx] = c[better]
            cur[by, bx] = dist[better]

    for it in range(iters):
        if it % 2 == 0:      # 奇数次迭代：左上 → 右下，用左邻/上邻（式(10)）
            for s in range(ny + nx - 1):
                lo = max(0, s - (nx - 1))
                hi = min(ny - 1, s)
                ys = np.arange(lo, hi + 1)
                xs = s - ys
                m = xs > 0
                if m.any():
                    _try(off[ys[m], xs[m] - 1], ys[m], xs[m])
                m = ys > 0
                if m.any():
                    _try(off[ys[m] - 1, xs[m]], ys[m], xs[m])
        else:                # 偶数次迭代：右下 → 左上，用右邻/下邻
            for s in range(ny + nx - 2, -1, -1):
                lo = max(0, s - (nx - 1))
                hi = min(ny - 1, s)
                ys = np.arange(lo, hi + 1)
                xs = s - ys
                m = xs < nx - 1
                if m.any():
                    _try(off[ys[m], xs[m] + 1], ys[m], xs[m])
                m = ys < ny - 1
                if m.any():
                    _try(off[ys[m] + 1, xs[m]], ys[m], xs[m])

        # 随机搜索（式(12)(13)）：半径从最长边逐轮减半至 1
        radius = max(ny, nx)
        while radius >= 1:
            jy = rng.integers(-radius, radius + 1, size=(ny, nx)).astype(np.int64)
            jx = rng.integers(-radius, radius + 1, size=(ny, nx)).astype(np.int64)
            cy = off[..., 0] + jy
            cx = off[..., 1] + jx
            ty = yy + cy
            tx = xx + cx
            valid = (ty >= 0) & (ty < ny) & (tx >= 0) & (tx < nx)
            valid &= ~((np.abs(cy) < exb) & (np.abs(cx) < exb))
            iy = np.clip(ty, 0, ny - 1)
            ix = np.clip(tx, 0, nx - 1)
            dist = np.abs(f[iy, ix] - f).sum(axis=-1)
            dist = np.where(valid, dist, np.inf)
            better = dist < cur
            if better.any():
                off[..., 0] = np.where(better, cy, off[..., 0])
                off[..., 1] = np.where(better, cx, off[..., 1])
                cur = np.where(better, dist, cur)
            radius //= 2
    return off.astype(np.int32)
