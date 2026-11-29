"""L2 判据：频谱周期指纹（GAN 上采样棋盘伪影）。

原理（自定）：生成网络的上采样层在频域留下**规则间隔的谱峰**；对幅度谱做径向平均后，
这些峰表现为等距局部极大。做法：
1) 灰度、去均值、加 Hann 窗后 FFT；
2) log 幅度，**挖掉中心低频与十字轴**（有窗也会残留能量堆积）；
3) 径向平均成 1 维谱；
4) 减滑动中值取残差谱，取高于平滑趋势的最大残差作峰值；
5) 峰值按 `peak_k` 线性映射到 [0,1]。

**单向判据**（实测决定）：峰值只证明"有 GAN 式周期"，低分**不代表真实**。真图 2100 张里
q90=q95=0（95% 的分数恰好为 0），扩散模型（Midjourney/Wukong/SD15）同样是 0，GAN
（BigGAN 1.000 / VQDM 0.844 / ADM 0.803 / GLIDE 0.684）才是高分。所以：
- 高分 → "存在上采样周期伪影"（唯一的肯定结论）；
- 低分 → `meta.abstained=True`，即"本判据无意见"，不得读成"真实"；
- `peak_k=0.15` 是按实测分的尺度定的（真图 q99=0.009，GAN 假 q50=0.04–0.34）：
  旧值 1.0 把所有样本压到 0–0.48，导致阈值指标全废（F1@0.5=0）。
- 按生成器分表（GAN 一表 / 扩散不适用）只对**评测报告**有意义，运行期不知道生成器族，
  所以不做运行期分表；报告里显式标注"对扩散模型无效"。

边界：强重压缩/缩放会抹掉周期峰 → 假阴性；`radial_bins` / `peak_k` 自定，标定表只覆盖 GAN 类。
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

    k = float(_get(cfg, "generated.predicates.spectral.peak_k", 0.15))
    score = clip01(peak / max(k, 1e-6))
    # 单向：低分 = 本判据无意见（真图 95% 落在 0；扩散模型同样 0），不得读成"真实"
    abstained = score <= 0.0
    return PredicateOut(
        name="spectral",
        score_raw=score,
        score_p=None,
        soft=None,  # 全局判据：不产出空间后验
        density=1.0,
        applicable_to=APPLICABLE_TO,
        calibrated=False,
        meta={"peak_rel": round(peak, 6), "k": k, "radial_bins": int(prof.size),
              "one_sided": True, "family": "gan_upsampling", "abstained": abstained},
        notes=["频谱周期指纹：高分=存在 GAN 上采样周期伪影；低分=本判据无意见（不等于真实）；"
               "实测对 GAN 有效、对扩散模型无效（Midjourney/Wukong/SD15 AUC≈0）"],
    )