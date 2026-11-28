"""评测指标封装（7.2 节口径）。

不改动 common/utils.py 的 calculate_img_score / calculate_pixel_f1（现行资产），
本模块新增独立封装：
- pixel_prf：单图像素级混淆矩阵与 P/R/F1/IoU/MCC，GT 全空时 f1=None；
- aggregate_pixel：micro（累加 TP/FP/FN）与 macro（逐图 F1 均值，跳过全空）两套；
- image_prf：图像级 P/R/F1/acc；
- sweep_threshold：阈值扫描；
- arbiter_stage_report：按 stage/branch 分组统计。
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence

import numpy as np

__all__ = [
    "pixel_prf",
    "aggregate_pixel",
    "image_prf",
    "sweep_threshold",
    "arbiter_stage_report",
    "assert_counts_consistent",
]


def _to_bool(arr: Any) -> np.ndarray:
    a = np.asarray(arr)
    if a.ndim == 3:
        a = np.any(a > 0, axis=2)
    return a.astype(bool)


def _div(a: float, b: float) -> Optional[float]:
    if b == 0:
        return None
    return float(a) / float(b)


def pixel_prf(pred: Any, gt: Any) -> Dict[str, Any]:
    """单图像素级指标。pred/gt 任意形状一致的数组，非零视为正类。"""
    p = _to_bool(pred)
    g = _to_bool(gt)
    if p.shape != g.shape:
        raise ValueError("pred 与 gt 形状不一致: %s vs %s" % (p.shape, g.shape))
    tp = int(np.logical_and(p, g).sum())
    fp = int(np.logical_and(p, ~g).sum())
    fn = int(np.logical_and(~p, g).sum())
    tn = int(np.logical_and(~p, ~g).sum())
    total = int(p.size)
    gt_empty = int(g.sum()) == 0
    precision = _div(tp, tp + fp)
    recall = _div(tp, tp + fn)
    if gt_empty:
        f1 = None
        iou = None
        mcc = None
    else:
        f1 = _div(2 * tp, 2 * tp + fp + fn)
        iou = _div(tp, tp + fp + fn)
        denom = math.sqrt(float((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)))
        mcc = _div(tp * tn - fp * fn, denom) if denom else None
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "n_pixels": total,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "iou": iou,
        "mcc": mcc,
        "pred_ratio": round(float(p.sum()) / total, 6) if total else 0.0,
        "gt_ratio": round(float(g.sum()) / total, 6) if total else 0.0,
        "empty_gt": gt_empty,
    }


def aggregate_pixel(rows: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """micro + macro 两套。macro 跳过 f1=None 的图并计 n_empty_gt。"""
    rows = [r for r in rows if r is not None]
    if not rows:
        return {"n": 0, "micro": None, "macro": None, "n_empty_gt": 0}
    tp = sum(int(r["tp"]) for r in rows)
    fp = sum(int(r["fp"]) for r in rows)
    fn = sum(int(r["fn"]) for r in rows)
    tn = sum(int(r["tn"]) for r in rows)
    micro = {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": _div(tp, tp + fp),
        "recall": _div(tp, tp + fn),
        "f1": _div(2 * tp, 2 * tp + fp + fn),
        "iou": _div(tp, tp + fp + fn),
    }
    valid = [r for r in rows if r.get("f1") is not None]
    macro = {
        "n": len(valid),
        "f1": float(np.mean([r["f1"] for r in valid])) if valid else None,
        "iou": float(np.mean([r["iou"] for r in valid if r.get("iou") is not None])) if valid else None,
        "precision": float(np.mean([r["precision"] for r in valid if r.get("precision") is not None])) if valid else None,
        "recall": float(np.mean([r["recall"] for r in valid if r.get("recall") is not None])) if valid else None,
    }
    return {
        "n": len(rows),
        "n_empty_gt": len(rows) - len(valid),
        "micro": micro,
        "macro": macro,
    }


def image_prf(pairs: Sequence[Sequence[Any]]) -> Dict[str, Any]:
    """图像级 P/R/F1/acc。pairs 为 [(pred_is_fake, gt_is_fake)]。"""
    tp = fp = fn = tn = 0
    for pred, gt in pairs:
        p, g = bool(pred), bool(gt)
        if p and g:
            tp += 1
        elif p and not g:
            fp += 1
        elif (not p) and g:
            fn += 1
        else:
            tn += 1
    n = tp + fp + fn + tn
    return {
        "n": n,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": _div(tp, tp + fp),
        "recall": _div(tp, tp + fn),
        "f1": _div(2 * tp, 2 * tp + fp + fn),
        "accuracy": _div(tp + tn, n),
    }


def sweep_threshold(soft_list: Sequence[Any], gt_list: Sequence[Any], grid: Sequence[float]) -> List[Dict[str, Any]]:
    """在阈值网格上扫描 pixel F1/IoU（工作点选择用）。"""
    out: List[Dict[str, Any]] = []
    for thr in grid:
        rows = [
            pixel_prf(np.asarray(soft) >= float(thr), gt)
            for soft, gt in zip(soft_list, gt_list)
        ]
        agg = aggregate_pixel(rows)
        out.append(
            {
                "threshold": float(thr),
                "micro_f1": None if agg["micro"] is None else agg["micro"]["f1"],
                "macro_f1": agg["macro"]["f1"],
                "micro_iou": None if agg["micro"] is None else agg["micro"]["iou"],
                "macro_iou": agg["macro"]["iou"],
                "n_empty_gt": agg["n_empty_gt"],
            }
        )
    return out


def arbiter_stage_report(results: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """按 stage/branch 分组统计仲裁输出（results 为 ArbiterResult.to_dict() 列表）。"""
    by_stage: Dict[str, Dict[str, Any]] = {}
    by_branch: Dict[str, Dict[str, Any]] = {}
    for r in results:
        stage = str(r.get("stage", "unknown"))
        branch = str(r.get("branch", "unknown"))
        for bucket, key in ((by_stage, stage), (by_branch, branch)):
            item = bucket.setdefault(key, {"n": 0, "w": [], "s1": [], "s2": [], "decision": {}})
            item["n"] += 1
            item["w"].append(float(r.get("w", 0.0)))
            item["s1"].append(float(r.get("s1", 0.0)))
            item["s2"].append(float(r.get("s2", 0.0)))
            dec = str(r.get("decision", "fusion"))
            item["decision"][dec] = item["decision"].get(dec, 0) + 1

    def _finish(bucket: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        out = {}
        for key, item in bucket.items():
            out[key] = {
                "n": item["n"],
                "avg_w": round(float(np.mean(item["w"])), 6) if item["w"] else None,
                "avg_s1": round(float(np.mean(item["s1"])), 6) if item["s1"] else None,
                "avg_s2": round(float(np.mean(item["s2"])), 6) if item["s2"] else None,
                "decision": dict(item["decision"]),
            }
        return out

    return {"total": len(results), "by_stage": _finish(by_stage), "by_branch": _finish(by_branch)}


def assert_counts_consistent(row: Dict[str, Any]) -> bool:
    """结构性断言：tp+fp+fn <= 像素总数（7.2 节第 1 条）。"""
    return int(row["tp"]) + int(row["fp"]) + int(row["fn"]) <= int(row["n_pixels"])
