"""L2 判据：频谱周期指纹（GAN 上采样棋盘伪影）。

原理（自定）：生成网络的上采样层在频域留下**规则间隔的谱峰**；对幅度谱做径向平均后，
这些峰表现为等距局部极大。做法：
1) 灰度、去均值、加 Hann 窗后 FFT；
2) log 幅度，**挖掉中心低频与十字轴**（有窗也会残留能量堆积）；
3) 径向平均成 1 维谱；
4) 减滑动中值取残差谱，用稳健尺度（MAD）归一，取最大残差作峰值显著性；
5) 显著性经"1 → 0、peak_sigma → 1"的线性映射到 [0,1]。

边界（必须写进报告）：
- **只对 GAN/上采样类生成器成立**；扩散模型逐步去噪、谱更接近自然图像，本判据预期无效（AUC≈0.5）；
- 强重压缩/缩放会抹掉周期峰 → 假阴性；
- `radial_bins` / `peak_sigma` 全部自定，M2 标定前不得对外报指标。
"""
from __future__ import annotations

from typing import Any

import numpy as np

from .base import PredicateOut, clip01
from .util import hann2d, median_filter_1d, radial_profile, to_gray_f32

__all__ = ["analyze"]

APPLICABLE_TO = "generated_image"


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def analyze(image_bgr: np.ndarray, cfg: Any = None) -> PredicateOut:
    gray = to_gray_f32(image_bgr)
    h, w = gray.shape
    if min(h, w) < 64:
        return PredicateOut(name="spectral", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="skipped", notes=["图像短边小于 64px，不做频谱判据"])

    win = hann2d(h, w)
    hp = (gray - np.float32(gray.mean())) * win
    spec = np.fft.fftshift(np.fft.fft2(hp))
    mag = np.log1p(np.abs(spec)) * win

    cy, cx = h // 2, w // 2
    keep = np.ones((h, w), dtype=bool)
    keep[max(0, cy - 2):cy + 3, :] = False
    keep[:, max(0, cx - 2):cx + 3] = False
    mag = np.where(keep, mag, 0.0)

    bins = max(8, int(_get(cfg, "generated.predicates.spectral.radial_bins", 64)))
    prof = radial_profile(mag, bins)
    # 尺度无关：先按谱均值归一，再取"高于平滑趋势"的残差峰（避免平滑图的 MAD 塌陷导致饱和）
    pn = prof / (float(prof[2:].mean()) + 1e-9)
    resid = pn - median_filter_1d(pn, 9)
    start = max(2, pn.size // 8)      # 跳过低频段：那里是内容与掩模边缘的斜坡，不是周期峰
    peak = float(resid[start:].max()) if resid.size > start + 2 else 0.0

    k = float(_get(cfg, "generated.predicates.spectral.peak_k", 0.5))
    score = clip01(peak / max(k, 1e-6))
    return PredicateOut(
        name="spectral",
        score_raw=score,
        score_p=None,
        soft=None,  # 全局判据：不产出空间后验
        density=1.0,
        applicable_to=APPLICABLE_TO,
        calibrated=False,
        meta={"peak_rel": round(peak, 6), "k": k, "radial_bins": int(prof.size)},
        notes=["频谱周期指纹；仅对 GAN/上采样类生成器预期有效，扩散模型预期无效（判据衰减）"],
    )