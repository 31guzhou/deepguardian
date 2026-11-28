"""仲裁层入口：A1-A5 五步串接（3.3 节），并处理 3.3.6 的降级面。"""
from __future__ import annotations

import time
from typing import Any, Optional, Tuple

import numpy as np

from ..dgcommon.types import ArbiterResult, DeepEvidence, TraditionalEvidence
from .fusion import fuse_masks
from .rationale import build_rationale
from .score import evidence_scores
from .stage import decide_stage
from .weight import adaptive_weight

__all__ = ["arbitrate", "trad_soft", "verdict_of"]


def trad_soft(trad: Optional[TraditionalEvidence], shape: Tuple[int, int]) -> Optional[np.ndarray]:
    """把传统簇掩膜转成 0/1 软图（调色板索引 > 0 视为簇内像素）。"""
    if trad is None or trad.trad_mask is None:
        return None
    mask = np.asarray(trad.trad_mask)
    if mask.ndim == 3:
        mask = np.any(mask > 0, axis=2)
    soft = (mask > 0).astype(np.float32)
    if soft.shape != tuple(shape):
        # 尺寸不一致时视为不可用，由调用方决定是否降级（不静默 resize）
        return None
    return soft


def verdict_of(is_tampered: bool, need_review: bool, available: bool) -> str:
    if not available:
        return "undetermined"
    if is_tampered:
        return "fake"
    if need_review:
        return "suspicious"
    return "real"


def arbitrate(
    deep: Optional[DeepEvidence],
    trad: Optional[TraditionalEvidence],
    cfg: Any,
    image_shape: Optional[Tuple[int, int]] = None,
) -> ArbiterResult:
    """执行 A1-A5；两路都不可用时抛 ValueError，由 pipeline 转 503。"""
    t_start = time.perf_counter()
    result = ArbiterResult(operator=str(cfg.get("arbiter.operator", "noisy_or_2d")) if hasattr(cfg, "get") else "noisy_or_2d")
    tau_weight = float(cfg.get("arbiter.tau_weight", 0.5)) if hasattr(cfg, "get") else 0.5
    thr_prob = float(cfg.get("arbiter.thr_prob", 0.5)) if hasattr(cfg, "get") else 0.5
    peak_thr = float(cfg.get("deep.peak_threshold", 0.5)) if hasattr(cfg, "get") else 0.5
    min_area = float(cfg.get("deep.min_area_ratio", 0.001)) if hasattr(cfg, "get") else 0.001

    deep_ok = deep is not None and deep.soft is not None and not deep.degraded
    trad_ok = trad is not None and trad.status == "ok" and trad.trad_mask is not None

    shape: Optional[Tuple[int, int]] = None
    if image_shape is not None:
        shape = (int(image_shape[0]), int(image_shape[1]))
    elif deep is not None and deep.soft is not None:
        shape = (int(deep.soft.shape[0]), int(deep.soft.shape[1]))
    elif trad is not None and trad.trad_mask is not None:
        shape = (int(np.asarray(trad.trad_mask).shape[0]), int(np.asarray(trad.trad_mask).shape[1]))

    if shape is None:
        raise ValueError("两路都没有可用的概率图/掩膜，无法仲裁")

    # A1 证据分
    scores = evidence_scores(deep if deep is not None else DeepEvidence(), trad, cfg)
    s1, s2 = float(scores["s1"]), float(scores["s2"])

    # A2 权重（冲突分支由 A3 覆盖）
    w_base = adaptive_weight(int(scores["pair_count"]), cfg)

    # A3 三段判定
    stage_info = decide_stage(s1, s2, trad, cfg) if (trad is not None and trad.status == "ok") else {
        "stage": "insufficient_traditional",
        "branch": "deep_only",
        "w": 0.15,  # 3.3.2：传统不可用按 0.15 展示，不改变融合结果
        "need_review": False,
        "decision": "deep",
        "divergence": abs(s1 - s2),
        "reason": "traditional_unavailable",
        "pair_count": 0,
        "cluster_area_ratio": 0.0,
    }
    stage = stage_info["stage"]
    branch = stage_info["branch"]
    decision = stage_info["decision"]
    need_review = bool(stage_info["need_review"])
    w = float(stage_info["w"]) if stage_info["w"] is not None else float(w_base)

    # 深度通道不可用：s1=0、w=1.0，只用传统结果（3.3.6）
    deep_unavailable = deep is None or deep.soft is None
    if deep_unavailable:
        s1 = 0.0
        w = 1.0
        stage = "insufficient_deep"
        branch = "trad_only"
        decision = "traditional"
        need_review = True
        stage_info = dict(stage_info)
        stage_info["reason"] = "deep_unavailable"
        stage_info["stage"] = stage
        stage_info["branch"] = branch
        stage_info["decision"] = decision

    # A4 融合
    d = np.zeros(shape, dtype=np.float32) if deep is None or deep.soft is None else deep.soft
    t = trad_soft(trad, shape)
    if t is None:
        t = np.zeros(shape, dtype=np.float32)
    p_final, final_mask = fuse_masks(
        d,
        t,
        w,
        tau_weight=tau_weight,
        thr_prob=thr_prob,
        operator=result.operator,
    )
    tampered_ratio = float(final_mask.mean()) if final_mask.size else 0.0
    peak = float(deep.peak) if deep is not None else 0.0

    if deep_unavailable:
        is_tampered = tampered_ratio >= min_area
        confidence = round(100.0 * max(0.0, min(1.0, tampered_ratio)), 1) if is_tampered else round(
            100.0 * (1.0 - min(1.0, tampered_ratio)), 1
        )
    else:
        is_tampered = bool(peak >= peak_thr and tampered_ratio >= min_area)
        confidence = round(100.0 * peak if is_tampered else 100.0 * (1.0 - peak), 1)

    verdict = verdict_of(is_tampered, need_review, available=True)

    # A5 依据
    items = build_rationale(
        pair_count=int(scores["pair_count"]),
        w=w,
        s1=s1,
        s2=s2,
        divergence=float(abs(s1 - s2)),
        stage=stage,
        decision=decision,
        peak=peak,
        tampered_ratio=tampered_ratio,
        conflict_reason=str(stage_info.get("reason", "")),
        cluster_area_ratio=float(stage_info.get("cluster_area_ratio", 0.0)),
    )

    result.s1 = s1
    result.s2 = s2
    result.divergence = float(abs(s1 - s2))
    result.w = w
    result.stage = stage
    result.branch = branch
    result.need_review = need_review
    result.p_final = p_final
    result.final_mask = final_mask
    result.tampered_ratio = tampered_ratio
    result.is_tampered = is_tampered
    result.confidence = confidence
    result.verdict = verdict
    result.rationale = items
    result.decision = decision
    result.degraded = bool(deep_unavailable or stage == "insufficient_traditional")
    result.degraded_reason = stage_info.get("reason") if result.degraded else None
    result.extras = {
        "pair_count": int(scores["pair_count"]),
        "cluster_area_ratio": float(scores["cluster_area_ratio"]),
        "match_density": float(scores["match_density"]),
        "pixel_cov_deep": float(scores["pixel_cov_deep"]),
        "peak": float(scores["peak"]),
        "m_sat": float(scores["m_sat"]),
        "stage_reason": str(stage_info.get("reason", "")),
        "tau_weight": tau_weight,
        "thr_prob": thr_prob,
        "w_base": round(float(w_base), 6),
        "w_curve": str(cfg.get("arbiter.w_curve", "linear")) if hasattr(cfg, "get") else "linear",
    }
    result.timings = {"arb_ms": round((time.perf_counter() - t_start) * 1000.0, 3)}
    return result
