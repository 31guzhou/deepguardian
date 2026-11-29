"""S2：Archimedean copula 融合（noisy-OR 是"独立"这个特例）。

**口径必须写清楚**：在**生存函数**上取 copula。令 A=1−d、B=1−t（"该路没有报警"的概率），
并集支 S = C(A,B)、p = 1−S。θ=1（独立 copula C(u,v)=uv）时 p = 1−(1−d)(1−t)，
与既有 noisy-OR 逐位一致（单测锁定）。

为什么必须先说清"方向"：
- 任何正相依 copula 都满足 C(u,v) ≥ uv（PQD），所以 S 变大、**p 变小**。
  含义不是"削弱检测"，而是"两路是冗余的、并集的增量没有独立假设给的那么多"——
  noisy-OR 在正相关下会**重复计票**，这正是实测 ρ 高时必须修的东西；
- 相关发生在哪个尾部决定用哪个族：
  · `gumbel`：上尾相关 λ_U=2−2^{1/θ}，编码"两路都对同一处不报警"（干净区同向沉默），
    折扣集中在高 A/B 区；
  · `clayton`：下尾相关 λ_L=2^{−1/θ}，编码"两路在同一处同时报警"（真篡改处的共现），
    折扣集中在低 A/B 区。
  两者都给折扣，但折扣落点不同；**本模块两个都实现，由 bench 用数据选**，不预设。
  （上一版把"同时报警"讲成 Gumbel 的效果，是错的：Gumbel 的尾部质量在另一头。）

θ 与相关性的关系（Archimedean 族，Kendall τ_K）：
- Gumbel：τ_K = 1 − 1/θ ⇒ θ = 1/(1−τ_K)；
- Clayton：τ_K = θ/(θ+2) ⇒ θ = 2τ_K/(1−τ_K)。
Spearman 不能直接当 τ_K 用（两种秩相关的换算见 kendall_from_spearman）。
"""
from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

import numpy as np

__all__ = [
    "FAMILIES",
    "clayton",
    "fuse_soft",
    "fuse_scores",
    "gumbel",
    "kendall_from_spearman",
    "spearman_from_kendall",
    "theta_from_kendall",
    "theta_from_spearman",
    "upper_tail",
    "lower_tail",
]

_EPS = 1e-12
FAMILIES = ("gumbel", "clayton")


def theta_from_kendall(tau_k: float, family: str = "gumbel") -> float:
    """由 Kendall τ_K 反解族参数；τ_K≤0 退回独立（θ=1 / θ→0）。"""
    tau = float(tau_k)
    fam = str(family).lower()
    if fam not in FAMILIES:
        raise ValueError("未知 copula 族 %s，可选 %s" % (family, ", ".join(FAMILIES)))
    if tau <= 0.0:
        return 1.0 if fam == "gumbel" else 1e-6
    if tau >= 0.999:
        return 1e6 if fam == "gumbel" else 1e6
    return float(1.0 / (1.0 - tau)) if fam == "gumbel" else float(2.0 * tau / (1.0 - tau))


def kendall_from_spearman(rho_s: float) -> float:
    """Gaussian copula 近似 τ_K=(2/π)·arcsin ρ_S；别把 ρ_S 直接当 τ_K。"""
    r = float(min(0.999, max(-0.999, rho_s)))
    return float(2.0 / math.pi * math.asin(r))


def spearman_from_kendall(tau_k: float) -> float:
    t = float(min(0.999, max(-0.999, tau_k)))
    return float(math.sin(math.pi * t / 2.0))


def theta_from_spearman(rho_s: float, family: str = "gumbel") -> float:
    return theta_from_kendall(kendall_from_spearman(rho_s), family)


def upper_tail(theta: float) -> float:
    """Gumbel 上尾依赖系数 λ_U = 2 − 2^{1/θ}（λ_U→1 当 θ→∞）。"""
    return float(2.0 - 2.0 ** (1.0 / max(1.0, float(theta))))


def lower_tail(theta: float) -> float:
    """Clayton 下尾依赖系数 λ_L = 2^{−1/θ}（θ→0 时 λ_L→0）。"""
    th = max(1e-12, float(theta))
    return float(2.0 ** (-1.0 / th))


def _couple(u: Any, v: Any, theta: float, family: str) -> np.ndarray:
    a = np.clip(np.asarray(u, dtype=np.float64), _EPS, 1.0)
    b = np.clip(np.asarray(v, dtype=np.float64), _EPS, 1.0)
    fam = str(family).lower()
    if fam == "gumbel":
        th = max(1.0, float(theta))
        if th == 1.0:
            return a * b
        s = np.power(-np.log(a), th) + np.power(-np.log(b), th)
        return np.exp(-np.power(s, 1.0 / th))
    if fam == "clayton":
        th = float(theta)
        if th <= 1e-9:
            return a * b
        return np.power(np.power(a, -th) + np.power(b, -th) - 1.0, -1.0 / th)
    raise ValueError("未知 copula 族 %s" % family)


def gumbel(u: Any, v: Any, theta: float = 1.0) -> np.ndarray:
    """Gumbel copula：C(u,v)=exp(−((−ln u)^θ+(−ln v)^θ)^{1/θ})；θ=1 退化为 uv。"""
    return _couple(u, v, theta, "gumbel")


def clayton(u: Any, v: Any, theta: float = 0.0) -> np.ndarray:
    """Clayton copula：C(u,v)=(u^{−θ}+v^{−θ}−1)^{−1/θ}；θ→0 退化为 uv。"""
    return _couple(u, v, theta, "clayton")


def fuse_soft(
    deep: Any,
    trad: Any,
    w: float,
    tau_weight: float = 0.5,
    thr_prob: float = 0.50,
    tau_kendall: float = 0.0,
    family: str = "gumbel",
    w_mode: str = "gate",
) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    """与 fuse_masks 同口径的两支融合，并集支换成生存 copula。

    τ_K=0 时与 `fusion.fuse_masks(..., operator="noisy_or_2d")` 逐位一致。
    `w_mode="ramp"` 用连续权重替换硬分支（既有算子在 w=τ 处有幅度可达 1.0 的断层，
    见 docs/FUSION_V2.md §3）；ramp 只在 w≥τ 与 gate 一致，**不是** parity 路径。
    """
    theta = theta_from_kendall(tau_kendall, family)
    d = np.clip(np.asarray(deep, dtype=np.float32), 0.0, 1.0)
    t = np.clip(np.asarray(trad, dtype=np.float32), 0.0, 1.0)
    if d.shape != t.shape:
        raise ValueError("deep %s 与 trad %s 尺寸不一致" % (d.shape, t.shape))
    mode = str(w_mode).lower()
    if mode not in ("gate", "ramp"):
        raise ValueError("未知 w_mode %s，可选 gate, ramp" % w_mode)
    if mode == "gate":
        anchored = float(w) < float(tau_weight)
        # 生存函数口径：并集支 S=C(1−d,1−t)；佐证支 S=C(1−d,1−t·d)。θ=1 即既有两支。
        v = 1.0 - t * d if anchored else 1.0 - t
    else:
        # 连续闸门：r(w)=min(1,w/τ)，w=0 只信深度、w≥τ 为并集，τ 处无断层
        anchored = False
        r = min(1.0, float(w) / max(1e-9, float(tau_weight)))
        v = 1.0 - t * r
    p = 1.0 - _couple(1.0 - d, v, theta, family)
    p = np.clip(p, 0.0, 1.0).astype(np.float32)
    info = {
        "family": str(family).lower(),
        "w_mode": mode,
        "theta": round(float(theta), 6),
        "tau_kendall": round(float(tau_kendall), 6),
        "tail": round(upper_tail(theta) if str(family).lower() == "gumbel"
                      else lower_tail(theta), 6),
        "branch": "anchored" if anchored else "union",
    }
    return p, p >= float(thr_prob), info


def fuse_scores(s1: float, s2: float, w: float, tau_weight: float = 0.5,
                tau_kendall: float = 0.0, family: str = "gumbel",
                w_mode: str = "gate") -> float:
    """标量版（评测/扫描用），语义同 fuse_soft。"""
    d = np.asarray([[float(s1)]], dtype=np.float32)
    t = np.asarray([[float(s2)]], dtype=np.float32)
    p, _mask, _info = fuse_soft(d, t, w, tau_weight=tau_weight,
                                tau_kendall=tau_kendall, family=family, w_mode=w_mode)
    return float(p[0, 0])