"""A5：中文依据生成（B03 3.4.5）。固定 4 类条目，同输入逐字一致（禁时间戳/随机数）。

数字格式（X-15）：s/w/d 两位小数，peak 两位，tampered_ratio 四位。
"""
from __future__ import annotations

from typing import Any, Dict, List

from ..dgcommon.types import STAGE_ZH

__all__ = ["build_rationale", "DECISION_ZH"]

DECISION_ZH = {
    "fusion": "采信融合",
    "traditional": "采信传统",
    "deep": "采信深度",
}


def build_rationale(
    pair_count: int,
    w: float,
    s1: float,
    s2: float,
    divergence: float,
    stage: str,
    decision: str,
    peak: float,
    tampered_ratio: float,
    conflict_reason: str = "",
    cluster_area_ratio: float = 0.0,
) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    items.append(
        {
            "code": "R-WEIGHT",
            "text": "匹配对 %d 个，权重取 %.2f（区间 0.15-0.80）" % (int(pair_count), float(w)),
            "inputs": {"pair_count": int(pair_count), "w": round(float(w), 3)},
        }
    )
    items.append(
        {
            "code": "R-DIVERGENCE",
            "text": "s1=%.2f、s2=%.2f，分歧度 %.2f，属%s"
            % (float(s1), float(s2), float(divergence), STAGE_ZH.get(stage, stage)),
            "inputs": {
                "s1": round(float(s1), 3),
                "s2": round(float(s2), 3),
                "d": round(float(divergence), 3),
                "stage": stage,
            },
        }
    )
    if stage == "conflict":
        if conflict_reason == "small_area_many_pairs":
            text = "小篡改区且匹配对>=10，判局部拼贴类，采信传统"
        else:
            text = "非小篡改区，判生成/全局类，采信深度"
        items.append(
            {
                "code": "R-RULE",
                "text": text,
                "inputs": {
                    "cluster_area_ratio": round(float(cluster_area_ratio), 4),
                    "pair_count": int(pair_count),
                    "decision": decision,
                    "reason": conflict_reason,
                },
            }
        )
    items.append(
        {
            "code": "R-DECISION",
            "text": "最终%s；峰值 %.2f、篡改占比 %.4f"
            % (DECISION_ZH.get(decision, decision), float(peak), float(tampered_ratio)),
            "inputs": {
                "branch": decision,
                "peak": round(float(peak), 3),
                "tampered_ratio": round(float(tampered_ratio), 4),
            },
        }
    )
    return items
