# -*- coding: utf-8 -*-
"""阈值敏感性扫描（OFAT：一次只动一个轴），用于把"待标定"换成"有据可依的初值区间"。

**这不是标定**：标定要用有正负样本的公开集做 ROC/PR 定点（当前 evalset 全是篡改样本，
无负样本，image_F1 不可算）。本脚本只回答"阈值往哪边挪、指标怎么变、平台区在哪"。

口径：
- 只动一个参数、其余取 config/config.yaml 原值（OFAT），一次跑完所有样本再按条件分组聚合，
  避免消融矩阵那样"每条件重跑一遍"的浪费；
- 参数来源保持可追溯：AXES 的候选值就是配置注释里标的"待标定"区间，扫完把平台区写进
  bench/RESULTS.md 与 docs/CRAF_DESIGN.md §11，**阈值本身仍标"待标定"**直到公开集定点。

用法（DG 根目录）：
    python -m bench.sensitivity --set-dir var/evalset/realB --out bench/results/sensitivity_realB.csv

CSV 列固定：axis,axis_value,condition,metric,value,n,note
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

DG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if DG_ROOT not in sys.path:
    sys.path.insert(0, DG_ROOT)

from bench.ablation import CONDITIONS, _aggregate, _cfg_with, condition_of, evaluate_image

# 候选值 = 配置里标"待标定"的区间（见 config/config.yaml 注释与 docs/CRAF_PROGRESS.md B3/B4）
AXES: Dict[str, Tuple[Any, ...]] = {
    "routing.min_pairs_density": (8, 12, 20, 30),
    # Q 信任门限：实集 Q 置信度约 0.6，0.3~0.5 不会翻转 status → 必须扫到门限以上才看得出效果
    "quality.min_confidence": (0.3, 0.5, 0.7, 0.9),
    # 块级权重只在跨过 arbiter.tau_weight(0.5) 时改变融合分支（w<τ 锚定 vs w>=τ 直接并集），
    # 所以 0.3/0.4/0.5 全在锚定侧、结果必然相同；要扫到 0.8 才跨分支
    "arbiter.block_weight": (0.3, 0.5, 0.8),
}
SCAN_METRICS: Tuple[str, ...] = (
    "pixel_P", "pixel_R", "pixel_F1", "region_IoU", "recall_removal", "latency_ms",
)
ALL_CONDITION = "__all__"


def planes(axes: Optional[Dict[str, Sequence[Any]]] = None) -> List[Tuple[str, Any, Dict[str, Any]]]:
    """(axis, axis_value, overrides) 列表：第一项是基线（axis=__baseline__, value=None）。"""
    src = dict(AXES if axes is None else axes)
    out: List[Tuple[str, Any, Dict[str, Any]]] = [("__baseline__", None, {})]
    for axis, values in src.items():
        for v in values:
            out.append((axis, v, {axis: v}))
    return out


def run_scan(set_dir: str, out_csv: str, axes: Optional[Dict[str, Sequence[Any]]] = None,
             limit: Optional[int] = None, seed: int = 42) -> Dict[str, Any]:
    """扫一遍轴 → 每条件聚合 → 写 CSV。单轴异常只写 nan 行，不炸整表。"""
    with open(os.path.join(set_dir, "manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    items = list(manifest.get("items") or [])
    if limit:
        items = items[: int(limit)]
    for it in items:
        it["_conditions"] = condition_of(it.get("params") or {})
    set_id = str(manifest.get("set_id") or os.path.basename(set_dir))

    rows: List[Dict[str, Any]] = []
    summary: List[Dict[str, Any]] = []
    for axis, axis_value, overrides in planes(axes):
        try:
            cfg = _cfg_with(**overrides)
            per: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
            for it in items:
                res = evaluate_image(os.path.join(set_dir, it["image"]),
                                     os.path.join(set_dir, it["gt"]), cfg)
                res["kind"] = it.get("kind")
                per.append((it, res))
        except Exception as exc:  # noqa: BLE001 - 单轴失败不炸整表
            for cond in (ALL_CONDITION,) + tuple(CONDITIONS):
                for metric in SCAN_METRICS:
                    rows.append({"axis": axis, "axis_value": axis_value, "condition": cond,
                                 "metric": metric, "value": "nan", "n": len(items),
                                 "note": "异常：%s: %s" % (type(exc).__name__, exc)})
            continue
        groups = [(ALL_CONDITION, [r for _it, r in per])]
        for cond in CONDITIONS:
            groups.append((cond, [r for it, r in per if cond in it["_conditions"]]))
        for cond, subset in groups:
            if not subset:
                for metric in SCAN_METRICS:
                    rows.append({"axis": axis, "axis_value": axis_value, "condition": cond,
                                 "metric": metric, "value": "nan", "n": 0, "note": "该条件下无样本"})
                continue
            agg = _aggregate(subset)
            note = "kernels=%s" % ",".join(subset[0].get("kernels") or [])
            f1 = float(agg.get("pixel_F1", float("nan")))
            for metric in SCAN_METRICS:
                val = agg.get(metric, float("nan"))
                rows.append({"axis": axis, "axis_value": axis_value, "condition": cond,
                             "metric": metric,
                             "value": ("nan" if val is None or (isinstance(val, float) and np.isnan(val))
                                       else round(float(val), 6)),
                             "n": len(subset), "note": note})
            summary.append({"axis": axis, "axis_value": axis_value, "condition": cond,
                            "n": len(subset), "pixel_F1": None if np.isnan(f1) else round(f1, 4)})

    os.makedirs(os.path.dirname(os.path.abspath(out_csv)) or ".", exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["axis", "axis_value", "condition",
                                                "metric", "value", "n", "note"])
        writer.writeheader()
        writer.writerows(rows)
    return {"set_id": set_id, "n_items": len(items), "rows": len(rows),
            "csv": out_csv, "summary": summary}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="阈值敏感性 OFAT 扫描")
    ap.add_argument("--set-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)
    out = run_scan(args.set_dir, args.out, limit=args.limit, seed=args.seed)
    print(json.dumps({"set_id": out["set_id"], "n_items": out["n_items"],
                      "rows": out["rows"], "csv": out["csv"]}, ensure_ascii=False))
    for row in out["summary"]:
        if row["condition"] in (ALL_CONDITION, "removal", "multi_region") and row["pixel_F1"] is not None:
            print("%-28s %-6s %-13s n=%3d F1=%.4f" % (row["axis"], row["axis_value"],
                                                      row["condition"], row["n"], row["pixel_F1"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
