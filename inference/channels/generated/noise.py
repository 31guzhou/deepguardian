"""L2/L3 判据：噪声一致性（NPR-lite）。

判据（自定）：真实相机成像的高通残差近似"白"且随纹理/亮度变化；整幅生成（尤其经上采样或
扩散逐步去噪）的残差更平滑、块间更均匀，即：
1) 残差的空间自相关（lag1）偏高 → 不是白噪声；
2) 分块残差标准差的变异系数偏低 → 噪声场与内容解耦，过于均匀。

两项各自映射到 [0,1] 后加权，空间后验取分块自相关的归一化图（整幅生成 → 全图偏高）。

边界：
- 强重压缩/降噪后处理会把残差抹平，两项都会失真 → 假阳性风险；
- 平坦区域多的材料（白底单据）分块统计不稳，需按材料分批标定；
- 未训练模型、纯统计，属基线判据，M2 前 report_only。
"""
from __future__ import annotations

from typing import Any

import numpy as np

from .base import PredicateOut, clip01
from .util import block_stats, box_blur, to_gray_f32

__all__ = ["analyze"]

APPLICABLE_TO = "any"


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def analyze(image_bgr: np.ndarray, cfg: Any = None) -> PredicateOut:
    gray = to_gray_f32(image_bgr)
    hp_radius = max(1, int(_get(cfg, "generated.predicates.noise.hp_radius", 3)))
    win = max(8, int(_get(cfg, "generated.predicates.noise.win", 16)))
    hp = gray - box_blur(gray, hp_radius)

    try:
        sd, rho = block_stats(hp, win)
    except ValueError as exc:
        return PredicateOut(name="noise", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="skipped", notes=[str(exc)])

    flat = sd <= float(np.percentile(sd, 10))
    rho_mean = float(rho[~flat].mean()) if (~flat).any() else float(rho.mean())
    sd_v = sd[~flat] if (~flat).any() else sd.reshape(-1)
    cv = float(sd_v.std() / (sd_v.mean() + 1e-6))

    rho_term = clip01((rho_mean - 0.02) / 0.25)
    cv_term = clip01((0.55 - cv) / 0.45)
    score = clip01(0.60 * rho_term + 0.40 * cv_term)

    rho_norm = np.clip((rho - 0.02) / 0.25, 0.0, 1.0).astype(np.float32)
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
        meta={"rho_mean": round(rho_mean, 6), "sd_cv": round(cv, 6),
              "blocks": int(rho.size), "flat_blocks": int(flat.sum()),
              "rho_term": round(rho_term, 6), "cv_term": round(cv_term, 6)},
        notes=["NPR-lite：残差自相关 + 分块均匀性；无模型，参数自定，未标定"],
    )