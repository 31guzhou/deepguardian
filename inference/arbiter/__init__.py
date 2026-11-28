"""B 线证据级仲裁（A1-A5）。A 线的中央仲裁智能体不在此包，见 orchestrator。"""
from .fusion import OPERATORS, fuse_masks, fuse_scores
from .rationale import build_rationale
from .runner import arbitrate, trad_soft, verdict_of
from .score import compute_s1, compute_s2, evidence_scores, match_density
from .stage import decide_stage
from .weight import adaptive_weight

__all__ = [
    "arbitrate",
    "trad_soft",
    "verdict_of",
    "fuse_masks",
    "fuse_scores",
    "OPERATORS",
    "build_rationale",
    "compute_s1",
    "compute_s2",
    "evidence_scores",
    "match_density",
    "decide_stage",
    "adaptive_weight",
]
