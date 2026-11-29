"""L2′ 判据：重建误差（**确定性代理版**）。

真 AEROBLADE/DIRE 的做法是"用生成模型/AE 重建输入，看重建误差"：扩散图像落在生成器流形上，
重建更容易。本实现**没有生成模型权重**，因此用同构而无需权重的代理：

    强 JPEG（默认 q=30）往返重建 → 计算 PSNR。
    真实拍摄图像有传感器噪声与高频细节，强压缩后降质明显（PSNR 低）；
    整幅生成图像本就没有真实高频细节，压缩损失更小（PSNR 偏高）。

边界（必须写进报告）：
- 这是**代理**，不是 AEROBLADE/DIRE，不能引用那两篇的指标；
- 对"生成后再重压缩/转发"的材料会失效（被压过的生成图 PSNR 也低）；
- 与 `compress_history` 有相关性（都吃压缩），融合时要注意去相关；
- `model` 版（真 AE/DIRE）留待 M3，权重与训练脚本另立，不得混称。
"""
from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from .base import PredicateOut, clip01

__all__ = ["analyze"]

APPLICABLE_TO = "generated_image"


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def analyze(image_bgr: np.ndarray, cfg: Any = None) -> PredicateOut:
    bgr = np.asarray(image_bgr)
    if bgr.ndim != 3 or min(bgr.shape[:2]) < 32:
        return PredicateOut(name="recon_error", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="skipped", notes=["图像过小或非三通道，不做重建误差判据"])
    q = int(_get(cfg, "generated.predicates.recon_error.jpeg_q", 30))
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(q)])
    if not ok:
        return PredicateOut(name="recon_error", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="failed", notes=["JPEG 编码失败"])
    rec = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    a = bgr.astype(np.float64)
    b = rec.astype(np.float64)
    mse = float(np.mean((a - b) ** 2))
    psnr = float(10.0 * np.log10(255.0 ** 2 / max(mse, 1e-9)))

    lo = float(_get(cfg, "generated.predicates.recon_error.psnr_lo", 24.0))
    hi = float(_get(cfg, "generated.predicates.recon_error.psnr_hi", 34.0))
    score = clip01((psnr - lo) / max(hi - lo, 1e-6))

    return PredicateOut(
        name="recon_error",
        score_raw=score,
        score_p=None,
        soft=None,          # 全局判据
        density=1.0,
        applicable_to=APPLICABLE_TO,
        calibrated=False,
        meta={"proxy": "jpeg_roundtrip", "jpeg_q": q, "psnr": round(psnr, 3),
              "mse": round(mse, 3), "psnr_lo": lo, "psnr_hi": hi},
        notes=["代理版：JPEG 往返 PSNR；不是 AEROBLADE/DIRE，不得引用其指标；model 版留 M3"],
    )