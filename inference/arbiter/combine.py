"""S1：证据 p 值合成（Cauchy 组合 / Fisher 对照）。

为什么不沿用加权平均的证据分：
- noisy-OR 隐含"两路条件独立"，而实测两路中等相关（Spearman 0.59/0.475）；
- 凸组合在单通道归零时被权重上限锁死（docs/FUSION_V2.md 定理 1）。

p 值合成不依赖相关结构：
- **Cauchy 组合**（Liu & Xie, 2020）：T = Σ w_i·tan((0.5-p_i)π)，p = 0.5 − arctan(T)/π。
  任意相依下渐近有效；有效性条件是权重归一化 Σw_i = 1（本模块强制归一）。
- **Fisher 组合**（−2Σ ln p_i ~ χ²(2k)）：独立假设下精确，用来量化"相关性代价"。

输入 p 必须来自 **label=0（真样本）** 拟合的经验 CDF（`channels.generated.calib.to_p`），
否则不是零分布 p 值，任何组合方法都失效。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

__all__ = [
    "EPS_P",
    "alpha_from_auc",
    "cauchy",
    "chi2_sf_even",
    "clip_p",
    "combine",
    "fisher",
    "normalize_weights",
]

EPS_P = 1e-9   # p 的截断；tan 在 p→0/1 处发散，截断后 |T| ≤ 3.2e8，仍在 float64 内


def clip_p(p: Any) -> np.ndarray:
    """把 p 截到 (EPS_P, 1-EPS_P)，保证 tan/ln 有界。"""
    return np.clip(np.asarray(p, dtype=np.float64), EPS_P, 1.0 - EPS_P)


def normalize_weights(names: Sequence[str], weights: Optional[Mapping[str, float]] = None) -> np.ndarray:
    """按 names 顺序取权重并归一化到 Σ=1（Cauchy 有效性的前提）。"""
    if weights is None:
        return np.full(len(names), 1.0 / max(1, len(names)), dtype=np.float64)
    raw = np.asarray([float(weights.get(name, 1.0)) for name in names], dtype=np.float64)
    if float(np.sum(raw)) <= 0:
        return np.full(len(names), 1.0 / max(1, len(names)), dtype=np.float64)
    return raw / float(np.sum(raw))


def cauchy(p: Any, weights: Optional[Sequence[float]] = None) -> float:
    """Cauchy 组合：对任意相依结构渐近保持名义显著性水平。"""
    arr = clip_p(p).ravel()
    if arr.size == 0:
        raise ValueError("cauchy 至少需要一个 p 值")
    w = None if weights is None else np.asarray(weights, dtype=np.float64).ravel()
    if w is None:
        w = np.full(arr.size, 1.0 / arr.size)
    if w.size != arr.size:
        raise ValueError("p 与权重个数不一致")
    if float(np.sum(w)) <= 0:
        raise ValueError("权重必须为正")
    w = w / float(np.sum(w))          # Σw=1 是有效性条件，不归一就没有校准意义
    t = float(np.sum(w * np.tan((0.5 - arr) * math.pi)))
    return float(0.5 - math.atan(t) / math.pi)


def chi2_sf_even(x: float, k: int) -> float:
    """χ²(2k) 的上尾（偶数自由度闭式，避免引入 scipy）。"""
    x = float(x)
    if x <= 0.0:
        return 1.0
    h = 0.5 * x
    term = 1.0
    total = 1.0
    for j in range(1, int(k)):
        term *= h / j
        total += term
    return float(math.exp(-h) * total)


def fisher(p: Any) -> float:
    """Fisher 组合（独立假设下精确）。有权重时不做"伪 Fisher"——那没有零分布。"""
    arr = clip_p(p).ravel()
    if arr.size == 0:
        raise ValueError("fisher 至少需要一个 p 值")
    stat = float(-2.0 * np.sum(np.log(arr)))
    return chi2_sf_even(stat, int(arr.size))


def alpha_from_auc(auc: float, floor: float = 0.05) -> float:
    """可靠度折扣 α = max(floor, 2·AUC−1)（Gini 系数；AUC=0.5 → α=floor）。"""
    return float(min(1.0, max(float(floor), 2.0 * float(auc) - 1.0)))


def combine(
    p_values: Mapping[str, float],
    weights: Optional[Mapping[str, float]] = None,
    method: str = "cauchy",
) -> Dict[str, Any]:
    """把 {源名: p} 合成一个 p；名字排序固定以保证同输入同输出。"""
    name = str(method).lower()
    if name not in ("cauchy", "fisher"):
        raise ValueError("未知合成方法 %s，可选 cauchy, fisher" % method)
    names: List[str] = sorted(p_values.keys())
    if not names:
        raise ValueError("没有任何 p 值可合成")
    arr = np.asarray([clip_p(float(p_values[k])) for k in names], dtype=np.float64)
    w = normalize_weights(names, weights)
    if name == "cauchy":
        p_all = cauchy(arr, w)
        terms = w * np.tan((0.5 - arr) * math.pi)
    else:
        if weights is not None:
            raise ValueError("fisher 不接受权重：加权 Fisher 没有已知零分布")
        p_all = fisher(arr)
        terms = -2.0 * np.log(arr) / arr.size    # 每源对统计量的贡献（未加权，仅解释用）
    return {
        "method": name,
        "p": float(p_all),
        "n": len(names),
        "names": names,
        "weights": {k: round(float(v), 6) for k, v in zip(names, w)},
        "contributions": {k: round(float(v), 6) for k, v in zip(names, terms)},
    }