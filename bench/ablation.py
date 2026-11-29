# -*- coding: utf-8 -*-
"""消融矩阵执行器（docs/CRAF_DESIGN.md §7.2）。

原则：
- **"去掉某构件"必须是真实关闭模块**：通过 config 的真实开关（craf.drop_kernels /
  craf.disable_routing / craf.disable_q / craf.disable_dual_factor / arbiter.removal.enabled /
  craf.force_two_source / dense.enabled / blocks.enabled）重建分析器，绝不靠改阈值假装去掉；
- 依赖未落地或运行期异常时，该行写 value=nan + note 原因，绝不让整张表失败；
- 指标全部由本脚本计算，不得手写数字；latency_ms 是墙钟，复跑不保证逐位一致。

用法（DG 根目录）：
    python -m bench.ablation --set-dir var/synth/quickA --out bench/results/ablation_quickA.csv
    python -m bench.ablation --set-dir var/synth/cfgA --limit 20 --components K1,K2,K5

CSV 列固定：run_id,set_id,remove_component,metric,value,n,seed,note
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

DG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if DG_ROOT not in sys.path:
    sys.path.insert(0, DG_ROOT)

COMPONENTS: Tuple[str, ...] = (
    "K1", "K2", "K3", "K4", "K5", "K6", "Q", "routing",
    "dual_factor_weight", "removal_joint", "N_source",
)
CONDITIONS: Tuple[str, ...] = ("clean", "strong_compress", "multi_region", "removal")
METRICS: Tuple[str, ...] = (
    "pixel_P", "pixel_R", "pixel_F1", "image_F1", "region_IoU",
    "recall_copymove", "recall_splice", "recall_removal", "recall_generative", "latency_ms",
)
# 每个构件对应的**真实开关**（CRAF §7.2）
ABLATION_OVERRIDES: Dict[str, Dict[str, Any]] = {
    "K1": {"craf.drop_kernels": ["K1"]},
    "K2": {"craf.drop_kernels": ["K2"]},
    "K3": {"craf.drop_kernels": ["K3"]},
    "K4": {"craf.drop_kernels": ["K4"]},
    "K5": {"dense.enabled": False},
    "K6": {"blocks.enabled": False},
    "Q": {"craf.disable_q": True},
    "routing": {"craf.disable_routing": True},
    "dual_factor_weight": {"craf.disable_dual_factor": True},
    "removal_joint": {"arbiter.removal.enabled": False},
    "N_source": {"craf.force_two_source": True},
}
KIND_RECALL = {"copymove": "recall_copymove", "splice": "recall_splice",
               "removal": "recall_removal", "generative": "recall_generative"}


def _cfg_with(set_dir: Optional[str] = None, **overrides: Any) -> Any:
    from inference.dgcommon.config import load_config

    cfg = load_config(os.path.join(DG_ROOT, "config", "config.yaml"))
    base = {
        "craf.enabled": True,
        "blocks.enabled": True,
        "deep.enabled": False,        # 消融只测 CRAF 传统侧，避免 GPU 与 stub 干扰
        "emit_graph": True,
        "dense.enabled": True,        # 否则 K5 消融是空操作（默认关闭，矩阵里强制打开）
    }
    base.update(overrides)
    for key, value in base.items():
        cfg.with_override(key, value)
    return cfg


def condition_of(params: Dict[str, Any]) -> List[str]:
    """按 manifest 的 params 划分条件（CRAF §7.2）。一个样本可属多个条件。"""
    comp = params.get("compression") or {}
    reg = params.get("regions") or {}
    passes = int(comp.get("passes", 1) or 1)
    qf = comp.get("qf")
    qf = None if qf is None else int(qf)
    kind = str(params.get("kind") or "")
    kinds: List[str] = []
    # 移除类不进 clean：它虽单区域+轻压缩，但语义是"抹掉内容"，与粘贴类不是同一条件
    if kind == "removal":
        kinds.append("removal")
    elif passes == 1 and (qf is None or qf >= 60) and int(reg.get("count", 1) or 1) == 1:
        kinds.append("clean")
    if passes >= 2 or (qf is not None and qf <= 40):
        kinds.append("strong_compress")
    if int(reg.get("count", 1) or 1) >= 2:
        kinds.append("multi_region")
    return kinds


def _label8(mask: np.ndarray) -> Tuple[np.ndarray, int]:
    """8-连通域标号（纯 numpy BFS；评测图 ≤ 4K，够用）。"""
    h, w = int(mask.shape[0]), int(mask.shape[1])
    labels = np.zeros((h, w), dtype=np.int32)
    count = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if labels[y0, x0]:
            continue
        count += 1
        labels[y0, x0] = count
        stack = [(int(y0), int(x0))]
        while stack:
            y, x = stack.pop()
            for ny in (y - 1, y, y + 1):
                if ny < 0 or ny >= h:
                    continue
                for nx in (x - 1, x, x + 1):
                    if 0 <= nx < w and mask[ny, nx] and labels[ny, nx] == 0:
                        labels[ny, nx] = count
                        stack.append((ny, nx))
    return labels, count


def region_iou(pred: np.ndarray, gt: np.ndarray) -> float:
    """区域级 IoU：每个 GT 连通域取与之重叠最大的预测连通域的 IoU，再对 GT 域取均值。"""
    p = np.asarray(pred, dtype=bool)
    g = np.asarray(gt, dtype=bool)
    if not g.any():
        return float("nan")
    gl, gn = _label8(g)
    pl, pn = _label8(p)
    if gn == 0:
        return float("nan")
    ious: List[float] = []
    for gi in range(1, gn + 1):
        gm = gl == gi
        g_area = int(gm.sum())
        if g_area == 0:
            continue
        best = 0.0
        for pi in range(1, pn + 1):
            pm = pl == pi
            inter = int(np.count_nonzero(pm & gm))
            if inter == 0:
                continue
            union = int(g_area) + int(pm.sum()) - inter
            best = max(best, float(inter) / float(union))
        ious.append(best)
    return float(np.mean(ious)) if ious else 0.0


def _load_gt(path: str, shape: Tuple[int, int]) -> np.ndarray:
    import cv2

    gt = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if gt is None:
        raise FileNotFoundError(path)
    if gt.shape[:2] != tuple(shape):
        gt = cv2.resize(gt.astype(np.uint8), (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST)
    return gt > 0


def _ok_sources(ev: Dict[str, Any]) -> List[str]:
    """只有 status=ok 的源才算"参与仲裁"，避免把降级通道算成证据。"""
    out: List[str] = []
    for name, obj in (("dense", ev.get("dense")), ("sparse", ev.get("sparse")), ("block", ev.get("block"))):
        if obj is None:
            continue
        if getattr(obj, "status", "failed") == "ok" and (getattr(obj, "soft", None) is not None
                                                          or getattr(obj, "mask", None) is not None
                                                          or getattr(obj, "post", None) is not None):
            out.append(name)
    return out


def evaluate_image(image_path: str, gt_path: str, cfg: Any) -> Dict[str, Any]:
    """单图：跑 CRAF 三通道 → 仲裁 → 与 GT 比。返回 mask 指标 + 结论 + 耗时。"""
    import cv2

    from inference.orchestrator.craf import arbitrate, run_channels

    bgr = cv2.imread(image_path, cv2.IMREAD_COLOR)
    if bgr is None:
        raise FileNotFoundError(image_path)
    h, w = int(bgr.shape[0]), int(bgr.shape[1])
    gt = _load_gt(gt_path, (h, w))
    t0 = time.perf_counter()
    ev = run_channels(bgr, cfg, {})
    arb, _trad, _extra = arbitrate(ev, None, cfg, "free", (h, w), {})
    latency = (time.perf_counter() - t0) * 1000.0
    pred = np.asarray(arb.final_mask, dtype=bool) if arb.final_mask is not None else np.zeros((h, w), bool)
    tp = int(np.count_nonzero(pred & gt))
    fp = int(np.count_nonzero(pred & ~gt))
    fn = int(np.count_nonzero(~pred & gt))
    return {
        "tp": tp, "fp": fp, "fn": fn, "pred": pred, "gt": gt,
        "iou": region_iou(pred, gt), "is_tampered": bool(arb.is_tampered),
        "latency_ms": latency, "mode": str(((ev or {}).get("plan") or {}).get("mode", "unified")),
        "kernels": [str(r.kernel_id) for r in ((ev.get("sparse").kernels if ev.get("sparse") else []) or [])],
        "sparse_status": (getattr(ev.get("sparse"), "status", None) if ev.get("sparse") else None),
        "sources": _ok_sources(ev),
    }


def _aggregate(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    """一组图 → 指标字典（micro 像素指标 + 宏平均区域/召回）。"""
    tp = sum(r["tp"] for r in rows)
    fp = sum(r["fp"] for r in rows)
    fn = sum(r["fn"] for r in rows)
    p = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * p * rec / max(1e-9, p + rec)
    out: Dict[str, float] = {
        "pixel_P": p, "pixel_R": rec, "pixel_F1": f1,
        "region_IoU": float(np.nanmean([r["iou"] for r in rows])) if rows else float("nan"),
        "latency_ms": float(np.mean([r["latency_ms"] for r in rows])) if rows else float("nan"),
        "image_F1": float("nan"),  # 合成集不含真实图（负样本），image_F1 不可算 → nan + note
    }
    for kind, metric in KIND_RECALL.items():
        sub = [r for r in rows if r.get("kind") == kind]
        out[metric] = float(np.mean([1.0 if r["is_tampered"] else 0.0 for r in sub])) if sub else float("nan")
    return out


def _git_rev() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=DG_ROOT,
                              capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def run_matrix(
    set_dir: str,
    out_csv: str,
    cfg_path: Optional[str] = None,
    components: Optional[Sequence[str]] = None,
    seed: int = 42,
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    """跑构件 × 条件 × 指标矩阵，写 CSV（行级 nan 不吞异常）。"""
    manifest_path = os.path.join(set_dir, "manifest.json")
    with open(manifest_path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    items = list(manifest.get("items") or [])
    if limit:
        items = items[: int(limit)]
    set_id = str(manifest.get("set_id") or os.path.basename(set_dir))
    comps = list(components) if components else list(COMPONENTS)
    unknown = [c for c in comps if c not in ABLATION_OVERRIDES]
    if unknown:
        raise ValueError("未知构件 %s，可选 %s" % (unknown, list(COMPONENTS)))

    for it in items:
        it["_conditions"] = condition_of(it.get("params") or {})

    os.makedirs(os.path.dirname(os.path.abspath(out_csv)) or ".", exist_ok=True)
    rev = _git_rev()
    rows_out: List[Dict[str, Any]] = []
    summary: Dict[str, Any] = {"set_id": set_id, "n_items": len(items), "git_rev": rev,
                               "groups": [], "csv": out_csv}

    plan_components = [("__baseline__", {})] + [(c, ABLATION_OVERRIDES[c]) for c in comps]
    for comp, overrides in plan_components:
        for cond in CONDITIONS:
            subset = [it for it in items if cond in it["_conditions"]]
            run_id = "%s|%s|%s" % (set_id, cond, comp)
            if not subset:
                for metric in METRICS:
                    rows_out.append({"run_id": run_id, "set_id": set_id,
                                     "remove_component": comp, "metric": metric,
                                     "value": "nan", "n": 0, "seed": seed,
                                     "note": "该条件下无样本"})
                continue
            try:
                if cfg_path:
                    os.environ["DG_CONFIG"] = cfg_path
                cfg = _cfg_with(**overrides)
                per: List[Dict[str, Any]] = []
                for it in subset:
                    img_path = os.path.join(set_dir, it["image"])
                    gt_path = os.path.join(set_dir, it["gt"])
                    res = evaluate_image(img_path, gt_path, cfg)
                    res["kind"] = it.get("kind")
                    per.append(res)
                agg = _aggregate(per)
                note = "kernels=%s; sources=%s" % (
                    ",".join(per[0].get("kernels") or []) if per else "-",
                    ",".join(per[0].get("sources") or []) if per else "-")
                for metric in METRICS:
                    val = agg.get(metric, float("nan"))
                    rows_out.append({"run_id": run_id, "set_id": set_id,
                                     "remove_component": comp, "metric": metric,
                                     "value": ("nan" if val is None or (isinstance(val, float) and np.isnan(val))
                                               else round(float(val), 6)),
                                     "n": len(subset), "seed": seed, "note": note})
                summary["groups"].append({"component": comp, "condition": cond,
                                          "n": len(subset), "pixel_F1": round(float(agg["pixel_F1"]), 4)})
            except Exception as exc:  # noqa: BLE001 - 单组失败不炸整表
                for metric in METRICS:
                    rows_out.append({"run_id": run_id, "set_id": set_id,
                                     "remove_component": comp, "metric": metric,
                                     "value": "nan", "n": len(subset), "seed": seed,
                                     "note": "评测异常：%s: %s" % (type(exc).__name__, exc)})

    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["run_id", "set_id", "remove_component",
                                                "metric", "value", "n", "seed", "note"])
        writer.writeheader()
        writer.writerows(rows_out)
    summary["rows"] = len(rows_out)
    return summary


def _parse_components(raw: Optional[str]) -> Optional[List[str]]:
    if not raw:
        return None
    return [c.strip() for c in str(raw).split(",") if c.strip()]


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CRAF 消融矩阵（构件 × 条件 × 指标）")
    ap.add_argument("--set-dir", required=True, help="合成集目录（含 manifest.json）")
    ap.add_argument("--out", required=True, help="输出 CSV")
    ap.add_argument("--config", default=None, help="替代配置（默认 config/config.yaml）")
    ap.add_argument("--components", default=None, help="逗号分隔，默认全部构件")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--limit", type=int, default=None, help="只用前 N 个样本（快速验证）")
    args = ap.parse_args(argv)
    summary = run_matrix(args.set_dir, args.out, args.config,
                         _parse_components(args.components), args.seed, args.limit)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
