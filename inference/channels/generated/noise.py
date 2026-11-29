"""L2/L3 判据：噪声一致性（**v2**，依据 GenImage 真实数据选型）。

背景（v1 的教训）：v1 把"残差块自相关 rho"与"分块残差标准差变异系数 cv"两项**各自线性映射后加权**，
但真实照片的 rho 已经落在映射区间之外 → 两项同时饱和 → 判别力被夹平，实测分组 AUC 0.148–0.713（多数 <0.5）。
在 GenImage validation 分片 0 上做的单特征分组 AUC 分析（`D:\\work\\scripts\\analyze_noise_features.py`，
real=60，每生成器≤60）：

| 特征 | ADM | BigGAN | GLIDE | Midjourney | SD15 | VQDM | Wukong |
|---|---|---|---|---|---|---|---|
| `rho_mean`（全块残差自相关均值） | 0.794 | 0.836 | 0.850 | 0.620 | 0.754 | 0.599 | 0.699 |
| `rho_med_hi`（残差大的块的自相关中值） | 0.709 | 0.754 | 0.990 | 0.703 | 0.746 | 0.561 | 0.757 |
| `sd_cv`（v1 第二项） | 0.490 | 0.255 | 0.666 | 0.792 | 0.660 | 0.433 | 0.604 |
| `hf_ratio` / `lap_mean` / `flat_noise` | 0.16 | 0.16 | 0.00 | 0.13 | 0.15 | 0.32 | 0.17 |

结论：**只保留两个自相关统计量**，用大区间（lo=0.20, hi=0.65）做单调映射避免饱和；
`sd_cv` 方向在各生成器之间不稳定，直接弃用。v1 保留为 `variant: v1` 以便对照。

诚实边界：v2 的区间是在分片 0 上观察后设定的（**非独立验证**）；独立验证用分片 1 做 holdout，
结果写在 docs/AIGC_PREDICATES.md §10。参数仍属"自定"，标定前不得对外报指标。
"""
from __future__ import annotations

from typing import Any

import numpy as np

from .base import PredicateOut, clip01
from .util import block_stats, box_blur, to_gray_f32

__all__ = ["analyze"]

APPLICABLE_TO = "any"
LO = 0.20
HI = 0.65


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _map(x: float, lo: float = LO, hi: float = HI) -> float:
    return clip01((float(x) - lo) / max(hi - lo, 1e-6))


def analyze(image_bgr: np.ndarray, cfg: Any = None) -> PredicateOut:
    gray = to_gray_f32(image_bgr)
    hp_radius = max(1, int(_get(cfg, "generated.predicates.noise.hp_radius", 3)))
    win = max(8, int(_get(cfg, "generated.predicates.noise.win", 16)))
    variant = str(_get(cfg, "generated.predicates.noise.variant", "v2")).lower()

    hp = gray - box_blur(gray, hp_radius)
    try:
        sd, rho = block_stats(hp, win)
    except ValueError as exc:
        return PredicateOut(name="noise", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="skipped", notes=[str(exc)])

    rho_mean = float(rho.mean())
    hi_mask = sd > float(np.median(sd))
    rho_med_hi = float(np.median(rho[hi_mask])) if hi_mask.any() else rho_mean
    sd_v = sd[hi_mask] if hi_mask.any() else sd.reshape(-1)
    sd_cv = float(sd_v.std() / (sd_v.mean() + 1e-6))

    if variant == "v1":  # 旧实现，保留对照；已知在自然图像上失效
        rho_term = clip01((rho_mean - 0.02) / 0.25)
        cv_term = clip01((0.55 - sd_cv) / 0.45)
        score = clip01(0.60 * rho_term + 0.40 * cv_term)
        notes = ["v1（自相关+分块均匀性线性加权；在自然图像上实测失效，仅作对照）"]
    else:
        score = clip01(0.5 * (_map(rho_mean) + _map(rho_med_hi)))
        notes = ["v2：残差块自相关（全块均值 + 高残差块中值）单调映射；区间在 GenImage 分片 0 观察设定，未做独立验证"]

    rho_norm = np.clip((rho - LO) / (HI - LO), 0.0, 1.0).astype(np.float32)
    soft = np.repeat(np.repeat(rho_norm, win, axis=0), win, axis=1)
    h, w = gray.shape
    soft = np.pad(soft, ((0, h - soft.shape[0]), (0, w - soft.shape[1])), mode="edge")
    soft = np.clip(soft, 0.0, 1.0).astype(np.float32)

    return PredicateOut(
        name="noise",
        score_raw=score,
        score_p=None,
        soft=soft,
        density=float((soft >= 0.5).mean()),
        applicable_to=APPLICABLE_TO,
        calibrated=False,
        meta={"variant": variant, "rho_mean": round(rho_mean, 6),
              "rho_med_hi": round(rho_med_hi, 6), "sd_cv": round(sd_cv, 6),
              "blocks": int(rho.size), "lo": LO, "hi": HI},
        notes=notes,
    )