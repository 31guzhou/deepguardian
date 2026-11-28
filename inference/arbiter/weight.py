"""A2：证据密度自适应权重（B03 3.4.2）。

w = 0.15 + (0.80 - 0.15) * clip((pair_count - 5) / (30 - 5), 0, 1)
区间 0.15-0.80、对应匹配对 5 -> 30；插值形式文档只写"平滑升至"，本方案默认线性，
smoothstep 作为备选（X-03 待确认）。
"""
from __future__ import annotations

from typing import Any, Optional

__all__ = ["adaptive_weight", "curve_linear", "curve_smoothstep"]


def curve_linear(x: float) -> float:
    return float(min(1.0, max(0.0, x)))


def curve_smoothstep(x: float) -> float:
    t = curve_linear(x)
    return t * t * (3.0 - 2.0 * t)


def adaptive_weight(pair_count: Optional[int], cfg: Any) -> float:
    w_range = cfg.get("arbiter.w_range", [0.15, 0.80]) if hasattr(cfg, "get") else [0.15, 0.80]
    w_pairs = cfg.get("arbiter.w_pairs", [5, 30]) if hasattr(cfg, "get") else [5, 30]
    curve = cfg.get("arbiter.w_curve", "linear") if hasattr(cfg, "get") else "linear"
    lo, hi = float(w_range[0]), float(w_range[1])
    p_lo, p_hi = float(w_pairs[0]), float(w_pairs[1])
    if pair_count is None or p_hi <= p_lo:
        return lo
    x = (float(pair_count) - p_lo) / (p_hi - p_lo)
    if str(curve).lower() == "smoothstep":
        return float(lo + (hi - lo) * curve_smoothstep(x))
    return float(lo + (hi - lo) * curve_linear(x))
