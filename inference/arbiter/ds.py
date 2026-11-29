"""S3：Dempster–Shafer 证据合成（冲突系数 K 取代手调的 0.20/0.45 分歧阈值）。

两源 BPA（辨识框架 Θ={T, ¬T}，只用单元素焦元 + 全集）：
    m({T}) = α·p,   m({¬T}) = α·(1−p),   m(Θ) = 1−α
α 为可靠性折扣（α=1 表示判据完全可信；S1 里用 Gini α=2·AUC−1 估）。

冲突质量 **K = m₁(T)m₂(¬T) + m₁(¬T)m₂(T)**，含义是"两路互相否定的质量"，
落在 [0,1] 且有定义——不再是手调常数：
    K < 0.20 一致 / 0.20–0.45 加权分歧 / > 0.45 冲突（阈值沿用既有 stage_thresholds）。
消解规则：
- `dempster`：K→1 时病态（分母 1−K→0），只用来说明"为什么需要别的规则"；
- `pcr5`：把冲突按焦元质量比分配回 {T}/{¬T}，质量严格守恒，K→1 也不发散；
- `yager`：冲突全进 Θ，判决变保守（对照用）。

输出 pignistic 概率 BetP(T)=m(T)+m(Θ)/2 ∈ [0,1]，与既有 p 字段同口径。
"""
from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np

__all__ = [
    "bpa",
    "conflict",
    "dempster",
    "fuse",
    "pcr5",
    "pignistic",
    "stage_from_k",
    "yager",
]

_EPS = 1e-12


def bpa(p: Any, alpha: float = 1.0) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """返回 (m_T, m_F, m_Theta)；p 与 α 可为标量或同形数组。"""
    pv = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    a = np.clip(np.asarray(alpha, dtype=np.float64), 0.0, 1.0)
    return a * pv, a * (1.0 - pv), 1.0 - a


def conflict(m1: Any, m2: Any) -> np.ndarray:
    """K = m₁(T)m₂(F) + m₁(F)m₂(T)。m* 为 bpa() 的三元组。"""
    t1, f1, _ = m1
    t2, f2, _ = m2
    return np.clip(t1 * f2 + f1 * t2, 0.0, 1.0)


def _rule(m1: Any, m2: Any, kind: str) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    t1, f1, u1 = m1
    t2, f2, u2 = m2
    k = conflict(m1, m2)
    if kind == "yager":
        t = t1 * t2 + t1 * u2 + u1 * t2
        f = f1 * f2 + f1 * u2 + u1 * f2
        u = u1 * u2 + k
        return t, f, u
    if kind == "dempster":
        den = 1.0 - k
        safe = den > _EPS
        d_safe = np.where(safe, den, 1.0)
        # K→1 时 Dempster 无定义（除零），在退化点上等价于 Yager：冲突全进 Θ
        t = np.where(safe, (t1 * t2 + t1 * u2 + u1 * t2) / d_safe, t1 * t2 + t1 * u2 + u1 * t2)
        f = np.where(safe, (f1 * f2 + f1 * u2 + u1 * f2) / d_safe, f1 * f2 + f1 * u2 + u1 * f2)
        u = np.where(safe, (u1 * u2) / d_safe, u1 * u2 + k)
        return t, f, u
    if kind == "pcr5":
        t = t1 * t2 + t1 * u2 + u1 * t2
        f = f1 * f2 + f1 * u2 + u1 * f2
        # 冲突按质量比分回单元素焦元（分母为 0 的项自然为 0）
        d_t1 = np.where(t1 + f2 > _EPS, t1 * t1 * f2 / np.maximum(t1 + f2, _EPS), 0.0)
        d_t2 = np.where(t2 + f1 > _EPS, t2 * t2 * f1 / np.maximum(t2 + f1, _EPS), 0.0)
        d_f1 = np.where(f1 + t2 > _EPS, f1 * f1 * t2 / np.maximum(f1 + t2, _EPS), 0.0)
        d_f2 = np.where(f2 + t1 > _EPS, f2 * f2 * t1 / np.maximum(f2 + t1, _EPS), 0.0)
        t = t + d_t1 + d_t2
        f = f + d_f1 + d_f2
        return t, f, u1 * u2
    raise ValueError("未知规则 %s，可选 dempster, pcr5, yager" % kind)


def dempster(m1: Any, m2: Any):
    return _rule(m1, m2, "dempster")


def pcr5(m1: Any, m2: Any):
    return _rule(m1, m2, "pcr5")


def yager(m1: Any, m2: Any):
    return _rule(m1, m2, "yager")


def pignistic(m: Tuple[np.ndarray, np.ndarray, np.ndarray]) -> np.ndarray:
    t, _f, u = m
    return np.clip(t + 0.5 * u, 0.0, 1.0)


def stage_from_k(k: float, consistent: float = 0.20, conflict_thr: float = 0.45) -> str:
    """K 的三段分级；字符串与 stage.py 一致，前端映射不用改。"""
    kv = float(k)
    if kv < float(consistent):
        return "consistent"
    if kv <= float(conflict_thr):
        return "weighted_disagreement"
    return "conflict"


def fuse(
    p1: float,
    p2: float,
    alpha1: float = 1.0,
    alpha2: float = 1.0,
    rule: str = "pcr5",
    consistent: float = 0.20,
    conflict_thr: float = 0.45,
) -> Dict[str, Any]:
    """两源标量合成：返回 p、冲突 K、三段 stage 与质量分布（全部可写出报告）。"""
    m1 = bpa(float(p1), float(alpha1))
    m2 = bpa(float(p2), float(alpha2))
    k = float(conflict(m1, m2))
    t, f, u = _rule(m1, m2, str(rule).lower())
    total = float(t + f + u)
    if abs(total - 1.0) > 1e-9:      # 质量守恒红线：任何规则都不许漏质量
        raise ValueError("规则 %s 质量不守恒：Σm=%.12f" % (rule, total))
    return {
        "rule": str(rule),
        "p": round(float(pignistic((t, f, u))), 6),
        "K": round(k, 6),
        "stage": stage_from_k(k, consistent, conflict_thr),
        "m_T": round(float(t), 6),
        "m_F": round(float(f), 6),
        "m_Theta": round(float(u), 6),
        "alpha": [round(float(alpha1), 6), round(float(alpha2), 6)],
    }