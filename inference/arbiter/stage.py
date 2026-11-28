"""A3：分歧三段判定（B03 3.4.3）。

|s1-s2| < 0.20 一致；0.20 <= d <= 0.45 加权分歧；d > 0.45 冲突。
冲突时：小篡改区(area<=A_small) 且匹配对>=10 -> 局部拼贴类，采信传统(w=1.0)；
否则生成/全局类，采信深度(w=0.0)。
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from ..dgcommon.types import TraditionalEvidence

__all__ = ["decide_stage"]


def decide_stage(
    s1: float,
    s2: float,
    trad: Optional[TraditionalEvidence],
    cfg: Any,
) -> Dict[str, Any]:
    """返回 stage/branch/w/need_review/decision/divergence 与判定依据。"""
    thr = cfg.get("arbiter.stage_thresholds", {"consistent": 0.20, "conflict": 0.45}) if hasattr(cfg, "get") else {}
    t_consistent = float(thr.get("consistent", 0.20))
    t_conflict = float(thr.get("conflict", 0.45))
    conflict_cfg = cfg.get("arbiter.conflict", {"min_pairs": 10, "a_small": 0.10}) if hasattr(cfg, "get") else {}
    min_pairs = int(conflict_cfg.get("min_pairs", 10))
    a_small = float(conflict_cfg.get("a_small", 0.10))

    divergence = abs(float(s1) - float(s2))
    trad_ok = trad is not None and getattr(trad, "status", "failed") == "ok"
    pair_count = int(getattr(trad, "pair_count", 0) or 0) if trad_ok else 0
    area = float(getattr(trad, "cluster_area_ratio", 0.0) or 0.0) if trad_ok else 0.0

    if not trad_ok:
        return {
            "stage": "insufficient_traditional",
            "branch": "deep_only",
            "w": 0.15,  # 3.3.2/3.3.6：pair_count 缺失按 0.15

            "need_review": False,
            "decision": "deep",
            "divergence": round(divergence, 6),
            "reason": "traditional_unavailable",
            "pair_count": pair_count,
            "cluster_area_ratio": area,
        }

    if divergence < t_consistent:
        return {
            "stage": "consistent",
            "branch": "weighted_fusion",
            "w": None,
            "need_review": False,
            "decision": "fusion",
            "divergence": round(divergence, 6),
            "reason": "consistent",
            "pair_count": pair_count,
            "cluster_area_ratio": area,
        }

    if divergence <= t_conflict:
        return {
            "stage": "weighted_disagreement",
            "branch": "fusion_need_review",
            "w": None,
            "need_review": True,
            "decision": "fusion",
            "divergence": round(divergence, 6),
            "reason": "weighted_disagreement",
            "pair_count": pair_count,
            "cluster_area_ratio": area,
        }

    # 冲突段：两条先验分支
    if area <= a_small and pair_count >= min_pairs:
        return {
            "stage": "conflict",
            "branch": "conflict_prior",
            "w": 1.0,
            "need_review": True,
            "decision": "traditional",
            "divergence": round(divergence, 6),
            "reason": "small_area_many_pairs",
            "pair_count": pair_count,
            "cluster_area_ratio": area,
        }
    return {
        "stage": "conflict",
        "branch": "conflict_prior",
        "w": 0.0,
        "need_review": True,
        "decision": "deep",
        "divergence": round(divergence, 6),
        "reason": "global_or_generation",
        "pair_count": pair_count,
        "cluster_area_ratio": area,
    }
