"""CRAF 路由：规则 R0-R8 → RoutingPlan（docs/CRAF_DESIGN.md §5）。

设计原则（也是叙事依据）：
- **保守默认**：默认 K1+K3，任何规则不命中时行为等于固定双内核基线，路由不可能低于基线；
- **Q 是安全阀**：Q 不可信（status!=ok 或 confidence<min_confidence）时，R2-R8 全部不生效，
  退回固定阈值，结果标 degraded_reason=q_low_conf（CRAF §8）；
- 每条命中规则都写进 plan.reasons（含"为什么"），供证据图谱逐边解释。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..dgcommon.types import QualityPrior

__all__ = ["RoutingPlan", "plan", "RULES"]


@dataclass
class RoutingPlan:
    mode: str = "unified"            # unified | legacy
    upscale: bool = False
    kernels: List[str] = field(default_factory=lambda: ["K1", "K3"])
    dense: bool = False
    blocks: bool = True
    filters: List[str] = field(default_factory=list)
    weights_hint: Dict[str, float] = field(default_factory=dict)
    reasons: List[Dict[str, str]] = field(default_factory=list)
    degraded_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "upscale": bool(self.upscale),
            "kernels": list(self.kernels),
            "dense": bool(self.dense),
            "blocks": bool(self.blocks),
            "filters": list(self.filters),
            "weights_hint": {k: round(float(v), 4) for k, v in self.weights_hint.items()},
            "reasons": list(self.reasons),
            "degraded_reason": self.degraded_reason,
        }


RULES = {
    "R0": "短边不足 → 上采样到 S_std，保证关键点数量（P1 §3.1 的尺度归一化）",
    "R1": "保守默认：K1（谱聚类合并）+K3（半径自校正），不依赖任何条件项",
    "R2": "多区域迹象（eigengap≥3）→ 加 K2（对侧约束把近邻不同变换分开）",
    "R3": "匹配对/关键点过少 → 只保留 K3（密度计数在小样本下最稳）",
    "R4": "关键点尺度跨度大（σ 比≥2）→ 确保 K3 在场（半径自校正）",
    "R5": "高压缩（QF≤qf_low）→ 加 K4（RLHF 秩过滤+方向距离，压低低秩误匹配）",
    "R6": "平坦区占比高或匹配覆盖不足 → 启用 K5 稠密通道（稀疏通道原理性失明）",
    "R7": "低压缩（QF≥qf_high）→ 启用 K5 并提高其权重（压缩轻时稠密证据更可信）",
    "R8": "高压缩 → 稀疏证据降权 + RLHF 过滤（压缩越重，描述子越不可靠）",
}


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _reason(plan: RoutingPlan, rid: str, why: str = "") -> None:
    plan.reasons.append({"rule": rid, "why": why or RULES.get(rid, "")})


def plan(q: Optional[QualityPrior], stats: Dict[str, Any], cfg: Any) -> RoutingPlan:
    """输入条件项 Q + prepare 的真实统计量，输出本次取证计划。"""
    p = RoutingPlan()
    p.weights_hint = {"sparse": 1.0, "dense": 1.0, "block": 1.0}
    if not bool(_get(cfg, "craf.enabled", True)):
        p.mode = "legacy"
        p.reasons.append({"rule": "LEGACY", "why": "craf.enabled=false，走今日两通路"})
        return p

    stats = stats or {}
    if bool(stats.get("upscaled")):
        p.upscale = True
        _reason(p, "R0", "短边 %.0f < upscale_px，上采样因子 %.2f"
                % (float(stats.get("short_side", 0)), float(stats.get("upscale_factor", 1.0))))
    for why in stats.get("reasons", []) or []:
        p.reasons.append({"rule": "R0", "why": str(why)})

    _reason(p, "R1")

    q_ok = bool(getattr(q, "trusted", lambda _c=None: False)(cfg)) if q is not None else False
    qf = None if q is None else q.qf_est
    if q is not None and not q_ok:
        p.degraded_reason = "q_low_conf"
        p.reasons.append({
            "rule": "Q-GATE",
            "why": "Q 不可信（status=%s, confidence=%.2f），R2-R8 不生效，退回固定阈值"
                   % (q.status, float(q.confidence)),
        })
    else:
        qf = float(qf) if qf is not None else None

    models = list(p.kernels)

    # R3：证据过少 → 只留 K3
    n_pairs = int(stats.get("pair_count", 0) or 0)
    n_kp = int(stats.get("n_kp", 0) or 0)
    min_pairs = int(_get(cfg, "routing.min_pairs_density", 30))
    kp_min = int(_get(cfg, "routing.kp_min", 40))
    if n_pairs < min_pairs or n_kp < kp_min:
        models = ["K3"]
        why = []
        if n_pairs < min_pairs:
            why.append("pair_count=%d < %d" % (n_pairs, min_pairs))
        if n_kp < kp_min:
            why.append("n_kp=%d < %d" % (n_kp, kp_min))
        _reason(p, "R3", "；".join(why))
        p.weights_hint["sparse"] = 0.8
    else:
        # R2：多区域
        eig = stats.get("eigengap")
        if eig is not None and float(eig) >= 3.0 and "K2" not in models:
            models.append("K2")
            _reason(p, "R2", "eigengap=%.1f ≥ 3" % float(eig))
        # R4：尺度跨度
        sig = stats.get("sigma_ratio")
        if sig is not None and float(sig) >= 2.0 and "K3" not in models:
            models.append("K3")
            _reason(p, "R4", "关键点尺度 σ90/σ10=%.2f ≥ 2" % float(sig))

    # R6：平坦/失明（不依赖 Q，图像自身统计）
    flat = stats.get("flat_ratio")
    cov = stats.get("coverage")
    cov_min = float(_get(cfg, "routing.cov_min", 0.02))
    theta_f = float(_get(cfg, "routing.theta_f", 0.35))
    if (flat is not None and float(flat) >= theta_f) or (cov is not None and float(cov) < cov_min):
        p.dense = True
        _reason(p, "R6", "flat_ratio=%s / coverage=%s 触发稠密通道"
                % (_fmt(flat), _fmt(cov)))

    if q_ok and qf is not None:
        qf_high = float(_get(cfg, "routing.qf_high", 80))
        qf_low = float(_get(cfg, "routing.qf_low", 40))
        if qf >= qf_high:  # R7
            p.dense = True
            p.weights_hint["dense"] = float(p.weights_hint.get("dense", 1.0)) + 0.1
            _reason(p, "R7", "QF≈%.0f ≥ %.0f，稠密证据权重 +0.1" % (qf, qf_high))
        if qf <= qf_low:  # R5 + R8
            if "K4" not in models:
                models.append("K4")
            if "rlhf" not in p.filters:
                p.filters.append("rlhf")
            p.weights_hint["sparse"] = float(p.weights_hint.get("sparse", 1.0)) - 0.1
            _reason(p, "R5", "QF≈%.0f ≤ %.0f，启用 K4（RLHF+方向距离）" % (qf, qf_low))
            _reason(p, "R8", "高压缩下稀疏证据降权 0.1")

    # 消融开关（CRAF_DESIGN §7.2）：真实剔除内核 / 退回固定基线，而不是改阈值
    if bool(_get(cfg, "craf.disable_routing", False)):
        models = ["K1", "K3"]
        p.dense = False
        p.reasons.append({"rule": "ABLATION", "why": "craf.disable_routing=true：固定 K1+K3 基线"})
    drop = [str(k) for k in (_get(cfg, "craf.drop_kernels", []) or [])]
    if drop:
        models = [k for k in models if k not in drop]
        p.reasons.append({"rule": "ABLATION", "why": "craf.drop_kernels=%s" % ",".join(drop)})
    # 去重保序
    seen = set()
    p.kernels = [k for k in models if not (k in seen or seen.add(k))]
    p.blocks = bool(_get(cfg, "blocks.enabled", True))
    if p.dense and not bool(_get(cfg, "dense.enabled", False)):
        p.dense = False
        p.reasons.append({"rule": "K5-OFF", "why": "dense.enabled=false，稠密通道未接入主流程"})
    return p


def _fmt(v: Any) -> str:
    return "None" if v is None else "%.3f" % float(v)
