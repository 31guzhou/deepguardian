"""A1：证据分映射（B03 3.4.1）。输入来源见方案 3.3.1。

s1 = 0.6 * pixel_cov_deep + 0.4 * peak
s2 = 0.65 * match_density + 0.35 * cluster_area_ratio
match_density = clip((pair_count / (H*W/1e6)) / m_sat, 0, 1)
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np

from ..dgcommon.types import DeepEvidence, TraditionalEvidence

__all__ = ["clip01", "compute_s1", "compute_s2", "match_density", "evidence_scores"]


def clip01(value: float) -> float:
    return float(min(1.0, max(0.0, float(value))))


def match_density(pair_count: Optional[int], pixel_total: Optional[int], m_sat: float) -> float:
    """对/百万像素，再按饱和常数归一化。pixel_total 缺省时按 0 处理（退化为 0）。"""
    if not pair_count or not pixel_total or not m_sat or m_sat <= 0:
        return 0.0
    per_mpx = float(pair_count) / (float(pixel_total) / 1e6)
    return clip01(per_mpx / float(m_sat))


def compute_s1(pixel_cov_deep: float, peak: float, weights: Optional[Dict[str, float]] = None) -> float:
    w = {"pixel": 0.6, "peak": 0.4}
    if weights:
        w.update(weights)
    return clip01(w["pixel"] * clip01(pixel_cov_deep) + w["peak"] * clip01(peak))


def compute_s2(
    pair_count: Optional[int],
    cluster_area_ratio: float,
    pixel_total: Optional[int],
    m_sat: float,
    weights: Optional[Dict[str, float]] = None,
) -> float:
    w = {"density": 0.65, "area": 0.35}
    if weights:
        w.update(weights)
    density = match_density(pair_count, pixel_total, m_sat)
    return clip01(w["density"] * density + w["area"] * clip01(cluster_area_ratio))


def evidence_scores(deep: DeepEvidence, trad: Optional[TraditionalEvidence], cfg: Any) -> Dict[str, Any]:
    """返回仲裁需要的全部中间量，便于写入 metrics 与复核。"""
    s1_weights = cfg.get("arbiter.s1", {}) if hasattr(cfg, "get") else {}
    s2_weights = cfg.get("arbiter.s2", {}) if hasattr(cfg, "get") else {}
    m_sat = cfg.get("arbiter.m_sat", 60.0) if hasattr(cfg, "get") else 60.0

    pixel_cov = float(deep.pixel_cov_deep or 0.0)
    peak = float(deep.peak or 0.0)
    s1 = compute_s1(pixel_cov, peak, s1_weights)

    if trad is None or trad.status != "ok":
        s2 = 0.0
        density = 0.0
        area = 0.0 if trad is None else float(trad.cluster_area_ratio or 0.0)
        pair_count = 0 if trad is None else int(trad.pair_count or 0)
    else:
        pair_count = int(trad.pair_count or 0)
        area = float(trad.cluster_area_ratio or 0.0)
        density = match_density(pair_count, int(trad.pixel_total or 0), float(m_sat))
        s2 = compute_s2(pair_count, area, int(trad.pixel_total or 0), float(m_sat), s2_weights)

    return {
        "s1": round(s1, 6),
        "s2": round(s2, 6),
        "pixel_cov_deep": round(pixel_cov, 6),
        "peak": round(peak, 6),
        "pair_count": int(pair_count),
        "cluster_area_ratio": round(float(area), 6),
        "match_density": round(float(density), 6),
        "m_sat": float(m_sat),
        "s1_weights": dict(s1_weights or {}),
        "s2_weights": dict(s2_weights or {}),
    }
