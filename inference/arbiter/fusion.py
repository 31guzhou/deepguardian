"""A4：二维 noisy-OR 融合（B03 3.4.4）。

方案按原文两条性质补全的算子（X-04：不是原文闭式，单测锁性质）：
    w >= tau：p = 1 - (1 - deep) * (1 - trad)             # 校准并集
    w <  tau：p = 1 - (1 - deep) * (1 - trad * deep)      # 传统像素需深度佐证
p_final = clip(p, 0, 1)；final_mask = p_final >= thr_prob。

禁止加权平均算子：B03 3.4.4 已证明它在 w 跨 0.5 时静默关闭深度通道
（p_d >= tau/(1-w) >= 1.0 不可满足，软置信上限 254/255）。
"""
from __future__ import annotations

from typing import Any, Tuple, Union

import numpy as np

__all__ = [
    "OPERATORS",
    "FORBIDDEN_OPERATORS",
    "check_operator",
    "fuse_masks",
    "fuse_scores",
    "weighted_mean_disables_deep",
]

OPERATORS = ("noisy_or_2d", "noisy_or_union")
FORBIDDEN_OPERATORS = ("weighted_mean", "weighted_average", "linear_blend")


def check_operator(operator: str) -> str:
    name = str(operator)
    if name in FORBIDDEN_OPERATORS:
        raise ValueError(
            "算子 %s 被禁止：加权平均在 w 跨 0.5 时静默关闭深度通道（B03 3.4.4）" % name
        )
    if name not in OPERATORS:
        raise ValueError("未知算子 %s，可选 %s" % (name, ", ".join(OPERATORS)))
    return name


def weighted_mean_disables_deep(w: float, tau: float = 0.5) -> bool:
    """复现 B03 3.4.4 的退化结论：w >= tau 时加权平均对深度通道的权重不可满足。"""
    need = 1.0 / max(1e-9, (1.0 - float(w)))
    return float(tau) / (1.0 - float(w)) >= 1.0 if w < 1.0 else True


def fuse_masks(
    deep_soft: np.ndarray,
    trad_mask: Union[np.ndarray, None],
    w: float,
    tau_weight: float = 0.5,
    thr_prob: float = 0.50,
    operator: str = "noisy_or_2d",
) -> Tuple[np.ndarray, np.ndarray]:
    """融合软概率与二值/软掩膜；返回 (p_final float32, final_mask bool)。"""
    op = check_operator(operator)
    d = np.clip(np.asarray(deep_soft, dtype=np.float32), 0.0, 1.0)
    if trad_mask is None:
        t = np.zeros_like(d)
    else:
        t = np.clip(np.asarray(trad_mask, dtype=np.float32), 0.0, 1.0)
        if t.shape != d.shape:
            raise ValueError("trad_mask 尺寸 %s 与 deep_soft %s 不一致" % (t.shape, d.shape))
    if op == "noisy_or_union" or float(w) >= float(tau_weight):
        p = 1.0 - (1.0 - d) * (1.0 - t)
    else:
        p = 1.0 - (1.0 - d) * (1.0 - t * d)
    p = np.clip(p, 0.0, 1.0).astype(np.float32)
    return p, p >= float(thr_prob)


def fuse_scores(s1: float, s2: float, w: float, tau_weight: float = 0.5, operator: str = "noisy_or_2d") -> float:
    """证据分版本的融合（用于扫描脚本；像素级融合仍以 fuse_masks 为准）。"""
    op = check_operator(operator)
    d = min(1.0, max(0.0, float(s1)))
    t = min(1.0, max(0.0, float(s2)))
    if op == "noisy_or_union" or float(w) >= float(tau_weight):
        p = 1.0 - (1.0 - d) * (1.0 - t)
    else:
        p = 1.0 - (1.0 - d) * (1.0 - t * d)
    return float(min(1.0, max(0.0, p)))
