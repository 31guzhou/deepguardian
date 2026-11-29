"""P6 的 CHFM 块特征（docs/CRAF_DESIGN.md §3.6、§4.5、§6.1）。

论文 P6 式(5) 的径向基 R_n^(CHFM)(r) 在 PDF 文本层里排版残缺（(1-r)/r 的幂次、
(4r-2) 多项式与 2/π 因子无法唯一还原），因此本实现按 CRAF §6.1 的落地口径改为
**可分离实值基**：

    坐标（P = patch 尺寸）：
        u_i = (2i - (P-1)) / (P-1)      i = 0..P-1，横向归一化坐标 ∈ [-1, 1]
        v_j = (2j - (P-1)) / (P-1)      j = 0..P-1，纵向归一化坐标
    径向项（自定）：
        r_ij = sqrt(u_i^2 + v_j^2) / sqrt(2)                ∈ [0, 1]
        w(r) = cos(pi * r / 2)                              中心 1、四角 0
    基函数与单位化：
        g_nm(i, j) = T_n(u_i) * T_m(v_j) * w(r_ij)          T_n 为第 n 阶切比雪夫多项式
        B_nm = g_nm / ||g_nm||_F                            在 16×16 上 Frobenius 单位化
    块特征（P6 式(6) 的离散近似 + §6.1 的幅值口径）：
        F_nm(p) = | Σ_{i,j} I(p_y+i, p_x+j) * B_nm(i, j) |

    式(7) 的最小-最大归一化在 chfm_features 内按**特征维**做。

口径纪律：
- (n,m) 清单为自定：论文 P6 p.28 只写"选取 16 对 (n,m)"未列清单，本实现取 CRAF §6.1 的 S16；
- 径向权重 w 与"实值可分离"形式为自定（论文给的是复值 V_nm = R_nm(r)·e^{jmθ}/√(2π)），
  注释不得把自定项写成论文值。
"""
from __future__ import annotations

from typing import Sequence, Tuple

import numpy as np

__all__ = ["CHFM_PAIRS", "build_filters", "chfm_features"]

# 自定清单（CRAF §6.1）：论文只给"16 对 (n,m)"，未列具体清单。
CHFM_PAIRS: Tuple[Tuple[int, int], ...] = (
    (0, 1), (1, 1), (2, 0), (2, 2), (3, 1), (3, 3), (4, 0), (4, 2),
    (4, 4), (5, 1), (5, 3), (5, 5), (6, 0), (6, 2), (6, 4), (6, 6),
)


def _chebyshev(order: int, u: np.ndarray) -> np.ndarray:
    coef = np.zeros(int(order) + 1, dtype=np.float64)
    coef[int(order)] = 1.0
    return np.polynomial.chebyshev.chebval(u, coef)


def build_filters(pairs: Sequence[Tuple[int, int]] = CHFM_PAIRS, patch: int = 16) -> np.ndarray:
    """构造 (len(pairs), patch, patch) float64 实值 CHFM 基，每片 Frobenius 范数 = 1。

    patch 为块/滤波尺寸（P6 p.28 §2.1 原值 16×16）；pairs 默认 S16（自定清单，见 CHFM_PAIRS）。
    公式见模块 docstring；径向权重与可分离实值形式为自定（P6 未给可用的离散公式）。
    """
    p = int(patch)
    if p < 2:
        raise ValueError("patch 必须 ≥ 2（归一化坐标需要 P-1 > 0）")
    pairs = tuple((int(n), int(m)) for n, m in pairs)
    if not pairs:
        raise ValueError("pairs 不能为空")
    idx = np.arange(p, dtype=np.float64)
    u = (2.0 * idx - (p - 1)) / (p - 1)
    r = np.sqrt(u[None, :] ** 2 + u[:, None] ** 2) / np.sqrt(2.0)
    weight = np.cos(np.pi * r / 2.0)
    top = max(max(n, m) for n, m in pairs)
    ts = [_chebyshev(k, u) for k in range(top + 1)]
    out = np.empty((len(pairs), p, p), dtype=np.float64)
    for k, (n, m) in enumerate(pairs):
        basis = ts[m][:, None] * ts[n][None, :] * weight
        norm = float(np.sqrt(np.sum(basis * basis)))
        if norm <= 0.0:
            raise ValueError("基函数 (n,m)=%r 范数为 0，无法单位化" % ((n, m),))
        out[k] = basis / norm
    return out


def chfm_features(
    work_gray: np.ndarray,
    filters: np.ndarray,
    stride: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """按 stride 切 16×16 块，算 CHFM 特征并做式(7) 最小-最大归一化。

    返回 (features, positions)：
    - features: float64[N, K]；按 P6 式(7) 对**每个特征维**在全图块间做 min-max。
      某维全图恒定导致分母为 0 时该维置 0（式(7) 未定义的退化情形，自定处理）。
    - positions: int32[N, 2]，每块左上角坐标 (y, x)（工作图坐标系）。
    行优先展开：N = ny*nx，ny = (H-patch)//stride+1。
    """
    gray = np.asarray(work_gray, dtype=np.float64)
    if gray.ndim != 2:
        raise ValueError("work_gray 必须是二维灰度图")
    filt = np.asarray(filters, dtype=np.float64)
    if filt.ndim != 3 or filt.shape[1] != filt.shape[2]:
        raise ValueError("filters 必须为 (K, patch, patch)")
    p = int(filt.shape[1])
    s = max(1, int(stride))
    h, w = int(gray.shape[0]), int(gray.shape[1])
    if h < p or w < p:
        raise ValueError("工作图 %dx%d 小于块尺寸 %d" % (h, w, p))
    ny = (h - p) // s + 1
    nx = (w - p) // s + 1
    windows = np.lib.stride_tricks.sliding_window_view(gray, (p, p))[::s, ::s]
    patches = windows.reshape(ny * nx, p * p)
    feat = np.abs(patches @ filt.reshape(filt.shape[0], p * p).T)   # §6.1：取矩幅值
    lo = feat.min(axis=0)
    span = feat.max(axis=0) - lo
    span[span == 0.0] = 1.0
    feat = (feat - lo) / span
    ypos = np.arange(ny, dtype=np.int32) * s
    xpos = np.arange(nx, dtype=np.int32) * s
    pos = np.stack([np.repeat(ypos, nx), np.tile(xpos, ny)], axis=1).astype(np.int32)
    return feat, pos
