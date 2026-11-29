"""S1–S3 的旁路接线：只**上报** v2 可疑度，不改裁决。

口径（与 docs/FUSION_V2.md §6 一致）：
- 默认 `fusion_v2.enabled=false`，主流程逐字节不变（parity 单测锁）；
- 打开后也只在 `extras.fusion_v2` 里多一段上报，`is_tampered / verdict / stage` 不动；
- 原因：所有阈值仍 `calibrated=false`，在没有标定集的领域上改裁决 = 拿结论赌运气。

能进入上报的源：带**已标定 p**的（`SourceEvidence.meta["score_p"]`）。
没有 p（未标定的判据、无 CDF 的稀疏/块级）一律不猜，缺失即缺失。
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from .combine import combine
from .copula import fuse_scores as copula_scores
from .ds import fuse as ds_fuse

__all__ = ["suspicion"]

_OPERATORS = ("cauchy", "fisher", "gumbel", "clayton", "ds_pcr5", "ds_dempster")


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _top2(p: Mapping[str, float]) -> List[str]:
    """最可疑的两源（p 最小）；不足两源则返回不足。"""
    return [k for k, _ in sorted(p.items(), key=lambda kv: float(kv[1]))[:2]]


def suspicion(p_by_source: Mapping[str, float], cfg: Any) -> Optional[Dict[str, Any]]:
    """按配置算一个 v2 可疑度；不足两个可用源时返回 None（不猜）。"""
    p = {str(k): float(v) for k, v in (p_by_source or {}).items()
         if v is not None and 0.0 < float(v) < 1.0}
    if len(p) < 2:
        return None
    op = str(_get(cfg, "fusion_v2.operator", "cauchy")).lower()
    if op not in _OPERATORS:
        raise ValueError("未知 fusion_v2.operator=%s，可选 %s" % (op, ", ".join(_OPERATORS)))
    alpha = _get(cfg, "fusion_v2.alpha", {}) or {}
    family = str(_get(cfg, "fusion_v2.copula_family", "gumbel")).lower()
    tau = float(_get(cfg, "fusion_v2.tau_kendall", 0.0))
    w_mode = str(_get(cfg, "fusion_v2.w_mode", "gate")).lower()

    if op in ("cauchy", "fisher"):
        weights = {k: float(alpha.get(k, 1.0)) for k in p} if alpha else None
        out = combine(p, weights, method=op)
        return {"operator": op, "p": out["p"], "suspicion": round(1.0 - out["p"], 6),
                "sources": sorted(p), "weights": out["weights"], "report_only": True}
    names = _top2(p)
    if len(names) < 2:
        return None
    a, b = (float(p[n]) for n in names)
    if op in ("gumbel", "clayton"):
        sc = copula_scores(a, b, w=1.0, tau_weight=0.0, tau_kendall=tau,
                          family=op, w_mode=w_mode)
        return {"operator": op, "p": round(1.0 - sc, 6), "suspicion": round(sc, 6),
                "sources": names, "tau_kendall": tau, "w_mode": w_mode, "report_only": True}
    out = ds_fuse(a, b, float(alpha.get(names[0], 1.0)), float(alpha.get(names[1], 1.0)),
                  rule="pcr5" if op == "ds_pcr5" else "dempster")
    return {"operator": op, "p": round(1.0 - out["p"], 6), "suspicion": out["p"],
            "K": out["K"], "stage": out["stage"], "sources": names, "report_only": True}