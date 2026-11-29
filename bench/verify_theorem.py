"""S5：定理的数值验证（不是"叙述"，是可执行的检查）。

验证三件事（对应 docs/FUSION_V2.md §1）：
1. **凸组合族的不可行域**：C(f)=Σw_i f_i（Σw=1, w≥0；含可加容量 Choquet、OWA）在
   f_k=0 时满足 C ≤ 1−Δ_k，其中 Δ_k = 1 − C(f_k=0, 其余=1) 是该通道的"预算边际"。
   于是 τ > 1−Δ_k ⇒ 判决恒假。加权平均下 Δ_k 就是 w_k。
2. **单位元二分**：凸组合族不存在 e 使 C(e,f)=f（缺失通道仍消耗预算）；
   概率和 t-conorm 与 log-odds 加法存在 e（缺失通道是单位元，前者 e=0、后者 e=0.5，
   因为 log-odds 空间里"零证据"是 logit(0.5)=0）。
3. 把结论落成表，供文档直接引用。

用法：python -m bench.verify_theorem [--n=2] [--json=out.json]
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from typing import Callable, Dict, List, Sequence, Tuple

import numpy as np

GRID: List[float] = [i / 20.0 for i in range(21)]     # 0.00..1.00，步长 0.05
AGG = Callable[[Sequence[float], Sequence[float]], float]


def weighted_mean(f: Sequence[float], w: Sequence[float]) -> float:
    return float(np.dot(np.asarray(f, float), np.asarray(w, float)))


def owa(f: Sequence[float], w: Sequence[float]) -> float:
    """OWA：权重按降序贴到次序统计量上（仍是凸组合，但权重不贴通道）。"""
    return float(np.dot(np.sort(np.asarray(f, float))[::-1], np.asarray(w, float)))


def choquet(f: Sequence[float], mu: Dict[frozenset, float]) -> float:
    """Choquet 积分（降序式，μ 为归一化单调容量：μ(∅)=0、μ(Θ)=1）。"""
    order = np.argsort(np.asarray(f, float))[::-1]
    fv = np.asarray(f, float)[order]
    n = len(fv)
    total = 0.0
    for k in range(n):
        nxt = float(fv[k + 1]) if k + 1 < n else 0.0
        a = frozenset(int(i) for i in order[: k + 1])
        total += (float(fv[k]) - nxt) * float(mu[a])
    return total


def prob_sum(f: Sequence[float], _w: Sequence[float] = ()) -> float:
    """概率和 t-conorm 的 n 元形式：1−Π(1−f)；f=0 是单位元。"""
    return float(1.0 - np.prod(1.0 - np.asarray(f, float)))


def log_odds_sum(f: Sequence[float], _w: Sequence[float] = ()) -> float:
    """log-odds 可加合成：logit(p)=Σ logit(f_i)；f=0.5 是单位元（零证据）。"""
    eps = 1e-12   # 留足 headroom：eps=1e-9 时 1−p 恰在容差边界上
    v = np.clip(np.asarray(f, float), eps, 1.0 - eps)
    s = float(np.sum(np.log(v / (1.0 - v))))
    return float(1.0 / (1.0 + math.exp(-s)))


def budget_marginal(agg: AGG, w: Sequence[float], n: int, k: int, absence: float) -> float:
    """Δ_k = 1 − C(其缺席元, 其余=1)：该通道缺席时另一路能拿到的最大证据。

    凸组合族没有"缺席元"，只能把缺席写成 0（这正是问题）；概率和写 0；
    log-odds 的零证据是 0.5（logit 空间的加法单位元），写成 0 会被当作强否证。
    """
    f = [1.0] * n
    f[k] = float(absence)
    return float(1.0 - agg(f, w))


def sup_with_channel_zero(agg: AGG, w: Sequence[float], n: int, k: int, absence: float) -> float:
    """该通道缺席时在网格上穷举其余通道，取 C 的上确界。"""
    best = -1.0
    for others in itertools.product(GRID, repeat=n - 1):
        cand = list(others[:k]) + [float(absence)] + list(others[k:])
        best = max(best, float(agg(cand, w)))
    return best


def exists_identity(agg: AGG, w: Sequence[float], n: int) -> bool:
    """两通道情形下判定"插入无证据 e 不改变另一路的证据"：C(e,f)=C(f,e)=f，对所有 f。"""
    assert n == 2, "单位元判定按两通道定义"
    for e in GRID:
        ok = True
        for f in GRID:
            if abs(agg([e, f], w) - f) > 1e-6 or abs(agg([f, e], w) - f) > 1e-6:
                ok = False
                break
        if ok:
            return True
    return False


def main(argv: List[str]) -> int:
    n = 2
    for arg in argv:
        if arg.startswith("--n="):
            n = int(arg.split("=", 1)[1])
    # 几何权重：n=2 → [0.667,0.333]；正是本项目 w∈[0.15,0.80] 的高权重区
    raw = np.asarray([2.0 ** (-i) for i in range(n)], float)
    ws = list(raw / raw.sum())

    add_mu: Dict[frozenset, float] = {frozenset(): 0.0}
    red_mu: Dict[frozenset, float] = {frozenset(): 0.0}
    for r in range(1, n + 1):
        for combo in itertools.combinations(range(n), r):
            s = frozenset(combo)
            add_mu[s] = float(sum(ws[i] for i in combo))   # 可加容量 ≡ 加权平均
            red_mu[s] = 0.75 if r == 1 else 1.0            # 超可加：通道冗余

    families: List[Tuple[str, AGG, Sequence[float], bool, float]] = [
        ("加权平均", weighted_mean, ws, True, 0.0),
        ("OWA(同权序)", owa, ws, True, 0.0),
        ("Choquet-可加容量", lambda f, _w: choquet(f, add_mu), ws, True, 0.0),
        ("Choquet-冗余容量", lambda f, _w: choquet(f, red_mu), ws, True, 0.0),
        ("概率和 t-conorm", prob_sum, (), False, 0.0),
        ("log-odds 加法", log_odds_sum, (), False, 0.5),
    ]

    rows = []
    for name, agg, w, convex, absence in families:
        deltas = [budget_marginal(agg, w, n, k, absence) for k in range(n)]
        has_e = exists_identity(agg, w, n)
        sups = [sup_with_channel_zero(agg, w, n, k, absence) for k in range(n)]
        for k in range(n):   # 定理的数值形式：上确界 ≤ 1−Δ_k
            assert sups[k] <= 1.0 - deltas[k] + 1e-9, "%s k=%d 违反上界" % (name, k)
        if convex:
            assert max(deltas) > 0.0, "%s 应有正预算边际" % name
            assert not has_e, "%s 不应存在单位元" % name
        else:
            assert max(deltas) <= 1e-9, "%s 预算边际应为 0" % name
            assert has_e, "%s 应存在单位元" % name
            assert max(sups) >= 1.0 - 1e-9, "%s 应能触到 1（全权重域可行）" % name
        rows.append({
            "family": name,
            "delta": [round(d, 6) for d in deltas],
            "sup_with_zero": [round(s, 6) for s in sups],
            "identity": has_e,
            "infeasible_at_tau_0.5": bool(max(deltas) > 0.5),
        })

    lines = [
        "| 聚合族 | Δ（预算边际） | 缺席时 sup C | 存在单位元 e | τ=0.5 有不可行域 |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append("| %s | %s | %s | %s | %s |" % (
            r["family"], ",".join("%.3f" % d for d in r["delta"]),
            ",".join("%.3f" % s for s in r["sup_with_zero"]),
            "是" if r["identity"] else "否",
            "是" if r["infeasible_at_tau_0.5"] else "否"))
    lines.append("")
    lines.append("结论：凸组合族（加权平均 / OWA / 任何归一化容量 Choquet）在单通道缺席时仍有正预算")
    lines.append("边际，故存在不可行域 {Δ_k > 1−τ}；概率和与 log-odds 有单位元（e=0 / e=0.5），")
    lines.append("缺席通道不消耗预算，故在全权重域可行。非可加容量能缩小不可行域，但代价是抬高单")
    lines.append("通道预算（重复计票），且仍无单位元。")

    md = "bench/results/theorem_check.md"
    for arg in argv:
        if arg.startswith("--md="):
            md = arg.split("=", 1)[1]
    import pathlib
    path = pathlib.Path(md)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for r in rows:   # 控制台只打 ASCII，避开 GBK 终端
        print("%-22s delta=%-14s sup=%-14s identity=%s  infeasible(tau=.5)=%s" % (
            r["family"], "/".join("%.3f" % d for d in r["delta"]),
            "/".join("%.3f" % s for s in r["sup_with_zero"]),
            r["identity"], r["infeasible_at_tau_0.5"]))
    print("written:", md)

    for arg in argv:
        if arg.startswith("--json="):
            with open(arg.split("=", 1)[1], "w", encoding="utf-8") as fh:
                json.dump({"n": n, "weights": ws, "grid_step": 0.05, "rows": rows},
                          fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))