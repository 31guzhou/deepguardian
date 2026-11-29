"""S4：裁决空间的穷举与反例搜索（"可判定"要能被执行，不是嘴上说）。

做四件事：
1. 在 (s1, s2, w, pair_count, area) 网格上穷举既有 A3 三段裁决，把每种输入的判决
   写进 CSV——这就是决策表，任一反例可定位到格子；
2. 同批格子跑五种算子，验封闭性（p∈[0,1]）与同输入同输出；
3. 用 D-S 冲突 K（α=1、两源）算三段分级，与既有 |s1−s2| 三段分级比一致率——
   "手调阈值 vs 有定义的冲突量"的量化差距；
4. 找单点反例：同一格子上不同算子判决相反；并量化 w=τ 处断层幅度（既有单测只验了
   d≈1 的一个点，实测可达 0.81）。

用法：python -m bench.enumerate_dak [--out-dir bench/results] [--png]
"""
from __future__ import annotations

import csv
import itertools
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from inference.arbiter.copula import fuse_scores as copula_scores
from inference.arbiter.ds import bpa, conflict, stage_from_k
from inference.arbiter.fusion import fuse_scores as noisy_scores
from inference.arbiter.stage import decide_stage
from inference.dgcommon.types import TraditionalEvidence

TAU = 0.5
CFG: Dict[str, Any] = {
    "arbiter.stage_thresholds": {"consistent": 0.20, "conflict": 0.45},
    "arbiter.conflict": {"min_pairs": 10, "a_small": 0.10},
}


def _trad(pairs: int, area: float) -> TraditionalEvidence:
    return TraditionalEvidence(status="ok", pair_count=int(pairs),
                               cluster_area_ratio=float(area),
                               pixel_total=1000000, image_shape=[1000, 1000])


def _row(s1: float, s2: float, w: float, pairs: int, area: float) -> Dict[str, Any]:
    info = decide_stage(float(s1), float(s2), _trad(pairs, area), CFG)
    p_noisy = noisy_scores(s1, s2, w, tau_weight=TAU)
    p_gum = copula_scores(s1, s2, w, tau_weight=TAU, tau_kendall=0.315, family="gumbel")
    p_cla = copula_scores(s1, s2, w, tau_weight=TAU, tau_kendall=0.315, family="clayton")
    p_ramp = copula_scores(s1, s2, w, tau_weight=TAU, tau_kendall=0.315, family="gumbel",
                           w_mode="ramp")
    k = float(conflict(bpa(s1, 1.0), bpa(s2, 1.0)))
    return {
        "s1": round(float(s1), 4), "s2": round(float(s2), 4), "w": float(w),
        "pairs": int(pairs), "area": round(float(area), 4),
        "divergence": round(abs(float(s1) - float(s2)), 4),
        "stage": info["stage"], "branch": info["branch"], "decision": info["decision"],
        "need_review": int(bool(info["need_review"])),
        "K": round(k, 4), "stage_K": stage_from_k(k),
        "p_noisy": round(float(p_noisy), 6), "p_gumbel": round(float(p_gum), 6),
        "p_clayton": round(float(p_cla), 6), "p_ramp": round(float(p_ramp), 6),
    }


def _jump_at_tau(d: float, t: float) -> float:
    """既有算子在 w=τ 两侧的断层幅度：理论值 t(1−d)²。"""
    lo = noisy_scores(d, t, TAU - 1e-3, tau_weight=TAU)
    hi = noisy_scores(d, t, TAU + 1e-3, tau_weight=TAU)
    return abs(hi - lo)


def _png(rows: List[Dict[str, Any]], path: Path, w: float, pairs: int, area: float) -> None:
    from PIL import Image, ImageDraw, ImageFont

    cell, pad, top = 18, 40, 62
    n = 21
    wpx = cell * n + pad * 2
    img = Image.new("RGB", (wpx, cell * n + pad + top + 18), "white")
    dr = ImageDraw.Draw(img)
    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 11)
    small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 10)
    color = {"consistent": (46, 160, 67), "weighted_disagreement": (245, 165, 36),
             "conflict": (215, 58, 73), "insufficient_traditional": (160, 160, 160)}
    zh = {"consistent": "一致", "weighted_disagreement": "加权分歧",
          "conflict": "冲突", "insufficient_traditional": "传统不可用"}
    idx = {(round(r["s1"], 2), round(r["s2"], 2)): r for r in rows
           if abs(r["w"] - w) < 1e-9 and r["pairs"] == pairs and abs(r["area"] - area) < 1e-9}
    for i, s1 in enumerate(np.arange(21) / 20.0):
        for j, s2 in enumerate(np.arange(21) / 20.0):
            r = idx.get((round(float(s1), 2), round(float(s2), 2)))
            if r is None:
                continue
            x, y = pad + j * cell, top + (n - 1 - i) * cell
            dr.rectangle([x, y, x + cell - 1, y + cell - 1], fill=color.get(r["stage"], (0, 0, 0)))
    dr.text((pad, 6), "DAK 决策图  w=%.2f pairs=%d area=%.2f" % (w, pairs, area),
            fill="black", font=font)
    xoff = pad
    for name, col in color.items():
        if not any(r["stage"] == name for r in rows):
            continue
        dr.rectangle([xoff, 30, xoff + 10, 40], fill=col)
        dr.text((xoff + 13, 29), zh[name], fill="black", font=small)
        xoff += 92
    dr.text((pad, top + n * cell + 4), "s2 →（0→1）", fill="black", font=small)
    dr.text((2, top + n * cell // 2 - 6), "s1", fill="black", font=small)
    dr.text((2, top - 12), "1", fill="black", font=small)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def main(argv: List[str]) -> int:
    out = Path("bench/results")
    want_png = True
    for arg in argv:
        if arg.startswith("--out-dir="):
            out = Path(arg.split("=", 1)[1])
        if arg == "--no-png":
            want_png = False
    grid = np.arange(21) / 20.0   # 用整除网格：k/20 的 double 与 CSV 里 round(x,4) 逐位一致，
    # 否则 linspace 会给出 0.30000000000000004，回读后恰在 |Δs|=0.20 阈值上翻面
    ws = (0.15, 0.30, 0.50, 0.80)
    pairs_list = (0, 5, 10, 30, 100)
    areas = (0.0, 0.02, 0.10, 0.20)

    rows: List[Dict[str, Any]] = []
    for s1, s2, w, pr, ar in itertools.product(grid, grid, ws, pairs_list, areas):
        rows.append(_row(float(s1), float(s2), float(w), int(pr), float(ar)))

    # 封闭性 + 确定性
    for r in rows:
        for key in ("p_noisy", "p_gumbel", "p_clayton", "p_ramp"):
            assert 0.0 <= r[key] <= 1.0, "%s 越界：%s" % (key, r)
    probe = rows[::37]
    for r in probe:
        again = _row(r["s1"], r["s2"], r["w"], r["pairs"], r["area"])
        assert again == r, "同输入不同输出：%s" % r

    # 三段分级：手调 |Δs| vs D-S 冲突 K
    same = sum(1 for r in rows if r["stage"] == r["stage_K"])
    agree = same / float(len(rows))
    # 单点反例：算子判决相反
    contra = [r for r in rows if (r["p_noisy"] >= 0.5) != (r["p_gumbel"] >= 0.5)]
    # 断层幅度
    jumps = [_jump_at_tau(float(s1), float(s2)) for s1 in grid[::4] for s2 in grid[::4]]

    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "dak_cells.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    if want_png:
        _png(rows, out / "dak_map.png", 0.80, 30, 0.10)

    summary = {
        "cells": len(rows),
        "stage_agreement_with_K": round(agree, 4),
        "operator_contradictions": len(contra),
        "jump_at_tau_max": round(max(jumps), 4),
        "jump_at_tau_min": round(min(jumps), 4),
        "stage_counts": {s: sum(1 for r in rows if r["stage"] == s) for s in
                         ("consistent", "weighted_disagreement", "conflict", "insufficient_traditional")},
    }
    print("cells=%(cells)d  stage_agree=%(stage_agreement_with_K).4f  "
          "contradictions=%(operator_contradictions)d  jump@tau=[%(jump_at_tau_min).3f,"
          "%(jump_at_tau_max).3f]" % summary)
    print("stage_counts:", summary["stage_counts"])
    print("written:", csv_path)
    if contra:
        print("first contradiction:", contra[0])
    import json
    (out / "dak_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))