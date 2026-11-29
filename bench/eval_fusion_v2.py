"""S1–S3 的 A/B：同一批证据上比 9 种合成规则（金融单据集）。

协议（避免自评自夸）：
- **calib 分片**（模板 0-5，120 张）只用于拟合：每个源的零分布 CDF、可靠度权重、
  以及稀疏↔块级的 Kendall τ；**eval 分片**（模板 6-11，120 张）不参与任何拟合；
- 每个源先归一到**证据 p 值**：p = P_严样本(score ≥ x) = 1 − 经验CDF(score)。
  注意 `channels.generated.calib.to_p` 返回的是**分位（CDF）**，方向相反——直接拿它
  进 p 值组合会把证据说反，所以这里显式取 1−p（H0 下两者都均匀，差别只在方向）；
- 所有算子输出"可疑度" score∈[0,1]（=1−联合 p），越高越可疑，才能跨算子比 AUC；
- 阈值：calib 分片 clean 的 95 分位（业务先定误报再谈召回）；AUC 与阈值无关。

用法：python -m bench.eval_fusion_v2 --manifest D:\\data\\manifests\\fin_docs_240.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.arbiter.combine import cauchy, fisher  # noqa: E402
from inference.arbiter.copula import theta_from_kendall  # noqa: E402
from inference.arbiter.copula import _couple  # noqa: E402
from inference.arbiter.ds import bpa, conflict, pcr5, dempster, pignistic  # noqa: E402
from inference.channels.generated import calib as gen_calib  # noqa: E402
from inference.dgcommon.config import load_config  # noqa: E402
from inference.orchestrator import craf  # noqa: E402

SOURCES = ("sparse", "block", "compress_history", "layout", "noise")
SPATIAL = ("sparse", "block")
OPERATORS = ("noisy_or", "gumbel", "clayton", "ds_pcr5", "ds_dempster", "fisher",
             "noisy_or_all", "cauchy_all", "fisher_all", "cauchy_top3")


def _auc(scores: np.ndarray, labels: np.ndarray) -> float:
    pos, neg = scores[labels == 1], scores[labels == 0]
    if pos.size == 0 or neg.size == 0:
        return float("nan")
    allv = np.concatenate([pos, neg])
    order = np.argsort(allv, kind="mergesort")
    ranks = np.empty(order.size, dtype=np.float64)
    ranks[order] = np.arange(1, order.size + 1)
    return float((ranks[:pos.size].sum() - pos.size * (pos.size + 1) / 2.0) / (pos.size * neg.size))


def _kendall(x: Sequence[float], y: Sequence[float]) -> float:
    """tau-b；样本量百级，O(n²) 足够，且不引入 scipy。"""
    a, b = np.asarray(x, float), np.asarray(y, float)
    n = a.size
    if n < 3:
        return float("nan")
    dx = np.sign(a[:, None] - a[None, :])
    dy = np.sign(b[:, None] - b[None, :])
    prod = dx * dy
    conc = float(np.sum(np.triu(prod, 1) > 0))
    disc = float(np.sum(np.triu(prod, 1) < 0))
    tx = float(np.sum(np.triu(dx == 0, 1)))
    ty = float(np.sum(np.triu(dy == 0, 1)))
    n0 = n * (n - 1) / 2.0
    den = math.sqrt((n0 - tx) * (n0 - ty))
    return float((conc - disc) / den) if den > 0 else float("nan")


def _spearman(x: Sequence[float], y: Sequence[float]) -> float:
    rx = np.argsort(np.argsort(np.asarray(x, float))).astype(float)
    ry = np.argsort(np.argsort(np.asarray(y, float))).astype(float)
    if rx.size < 3 or np.std(rx) == 0 or np.std(ry) == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def collect(rows: List[Dict[str, str]], cfg: Any, material: str) -> List[Dict[str, Any]]:
    import cv2

    out: List[Dict[str, Any]] = []
    for i, r in enumerate(rows):
        bgr = cv2.imread(r["path"], cv2.IMREAD_COLOR)
        rec: Dict[str, Any] = {"path": r["path"], "label": int(r["label"]), "split": r["split"],
                               "class": r["generator"], "degrade": r["degrade"],
                               "template": r["template"], "raw": {}, "score": {}, "p": {}}
        if bgr is None:
            rec["error"] = "imread_failed"
            out.append(rec)
            continue
        try:
            ev = craf.run_channels(bgr, cfg, timings={}, material=material)
            sp = ev.get("sparse")
            if sp is not None and sp.status == "ok":
                rec["score"]["sparse"] = float(sp.score)
                rec["raw"]["pairs"] = int(sp.pair_count)
            bk = ev.get("block")
            if bk is not None and bk.status == "ok":
                rec["score"]["block"] = float(bk.score)
            for p in (ev.get("generated") or []):
                if getattr(p, "status", "") == "ok" and p.name in SOURCES:
                    rec["score"][p.name] = float(p.score_raw)
                    rec["raw"]["applicable_%s" % p.name] = getattr(p, "applicable_to", "")
        except Exception as exc:  # noqa: BLE001  单图失败不得中断评测
            rec["error"] = "%s: %s" % (type(exc).__name__, exc)
        out.append(rec)
        if (i + 1) % 20 == 0:
            print("  %d/%d" % (i + 1, len(rows)), flush=True)
    return out


def build_tables(recs: List[Dict[str, Any]], calib_dir: Path) -> List[str]:
    """零分布 CDF 只用 calib 分片的 clean 拟合（eval 分片一张都不碰）。"""
    calib_clean = [r for r in recs if r["split"] == "calib" and r["label"] == 0]
    calib_dir.mkdir(parents=True, exist_ok=True)
    tables: Dict[str, gen_calib.CalibTable] = {}
    for src in SOURCES:
        vals = [r["score"][src] for r in calib_clean if src in r["score"]]
        if len(vals) < 10:
            continue
        tbl = gen_calib.CalibTable(src, vals, applicable_to="document",
                                   meta={"n_raw": len(vals),
                                         "direction": "larger_is_more_suspicious"})
        gen_calib.save(tbl, calib_dir)
        tables[src] = tbl

    # 证据 p 值 = 1 − 分位；缺源记 NaN
    for r in recs:
        for src, tbl in tables.items():
            r["p"][src] = (1.0 - tbl.p(r["score"][src])) if src in r["score"] else float("nan")
    return sorted(tables)


def load_long(path: Path) -> List[Dict[str, Any]]:
    """--reuse：只重跑"极性/权重/算子"这一段（通道不重跑），用于改协议后秒级复算。"""
    recs: List[Dict[str, Any]] = []
    for row in csv.DictReader(open(path, encoding="utf-8")):
        rec = {"path": row["path"], "split": row["split"], "label": int(row["label"]),
               "class": row["class"], "degrade": row.get("degrade", ""),
               "template": row.get("template", ""), "raw": {}, "score": {}, "p": {}}
        for s in SOURCES:
            v = row.get("p_" + s, "")
            rec["p"][s] = float("nan") if v in ("", "nan") else float(v)
        recs.append(rec)
    return recs


def fit_polarity(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """在 calib 分片上定每个源的**极性**与**可靠度**，然后把 p 翻到"小=可疑"。

    极性：p 值源的 AUC 应 < 0.5（假样本 p 更小）。实测 > 0.5 说明该源在合成集上
    方向反了（本项目：sparse/block/noise 三个反、layout/compress_history 两个正），
    翻转是 calib 分片上的**有监督校准**，eval 分片不参与。
    可靠度 α = max(0.05, |2·AUC−1|)：方向对但没区分度的源自动降权，不靠手填。
    """
    calib = [r for r in recs if r["split"] == "calib"]
    polarity: Dict[str, float] = {}
    weights: Dict[str, float] = {}
    diag: Dict[str, Any] = {}
    for src in SOURCES:
        vals, labs = [], []
        for r in calib:
            v = r["p"].get(src, float("nan"))
            if not math.isnan(v):
                vals.append(v)
                labs.append(r["label"])
        if len(vals) < 10:
            continue
        a = _auc(np.asarray(vals, float), np.asarray(labs, int))
        polarity[src] = -1.0 if a > 0.5 else 1.0
        weights[src] = float(min(1.0, max(0.05, abs(2.0 * a - 1.0))))
        diag[src] = {"auc_p": round(a, 4), "polarity": int(polarity[src]),
                      "alpha": round(weights[src], 4)}
    for r in recs:
        r["p_raw"] = dict(r["p"])      # 落盘用原始 p（极性是拟合产物，别写回数据表）
        for src, pol in polarity.items():
            v = r["p"].get(src, float("nan"))
            # 统一到 6 位：落盘精度与算子输入精度必须一致，否则"平局"会在两处不同地打破
            r["p"][src] = round(v if pol > 0 else (1.0 - v), 6)
    pairs = [(r["p"].get("sparse", float("nan")), r["p"].get("block", float("nan"))) for r in calib]
    pairs = [(a, b) for a, b in pairs if not (math.isnan(a) or math.isnan(b))]
    tau = _kendall([a for a, _ in pairs], [b for _, b in pairs]) if len(pairs) >= 3 else float("nan")
    rho = _spearman([a for a, _ in pairs], [b for _, b in pairs]) if len(pairs) >= 3 else float("nan")
    return {"weights": weights, "polarity": polarity, "sources": diag,
            "tau_kendall": 0.0 if math.isnan(tau) else tau,
            "spearman": 0.0 if math.isnan(rho) else rho,
            "n_pairs_tau": len(pairs), "n_calib": len(calib)}


def _score_all(p: Dict[str, float], w: Dict[str, float], tau: float) -> Dict[str, float]:
    """把一个样本的各源 p 值变成各算子的可疑度（1−联合 p）。"""
    out: Dict[str, float] = {}
    two = [p.get(s, float("nan")) for s in SPATIAL]
    ok2 = not any(math.isnan(v) for v in two)
    theta_g = theta_from_kendall(max(0.0, tau), "gumbel")
    theta_c = theta_from_kendall(max(0.0, tau), "clayton")
    if ok2:
        a, b = two
        out["noisy_or"] = 1.0 - float(np.prod(two))
        out["gumbel"] = 1.0 - float(_couple(a, b, theta_g, "gumbel"))
        out["clayton"] = 1.0 - float(_couple(a, b, theta_c, "clayton"))
        q1, q2 = 1.0 - a, 1.0 - b
        m1, m2 = bpa(q1, w.get("sparse", 0.5)), bpa(q2, w.get("block", 0.5))
        out["ds_pcr5"] = float(pignistic(pcr5(m1, m2)))
        out["ds_dempster"] = float(pignistic(dempster(m1, m2)))
        out["fisher"] = 1.0 - fisher(two)
    allp = {s: v for s, v in p.items() if not math.isnan(v)}
    if allp:
        out["noisy_or_all"] = float(1.0 - np.prod(list(allp.values())))
        ww = {s: w.get(s, 0.05) for s in allp}
        out["cauchy_all"] = 1.0 - cauchy(list(allp.values()), list(ww.values()))
        out["fisher_all"] = 1.0 - fisher(list(allp.values()))
        # top-k：按 calib 的 α 取前 3 —— 30 张 clean 的尾部 p 只会取到 1/31，
        # 五源一起乘会把所有样本压到同一个地板值，等于把区分度抹平（见文档 §6.4）
        top = sorted(allp, key=lambda s: -float(w.get(s, 0.05)))[:3]
        out["cauchy_top3"] = 1.0 - cauchy([allp[s] for s in top], [w.get(s, 0.05) for s in top])
    # 与落盘同精度：1e-12 级别的浮点差会在平局上改变排序，制造假的 AUC 差异
    return {k: round(float(v), 6) for k, v in out.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=r"D:\data\manifests\fin_docs_240.csv")
    ap.add_argument("--out-dir", default="bench/results")
    ap.add_argument("--calib-dir", default=r"D:\data\calib\fin_docs")
    ap.add_argument("--material", default="document")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--reuse", default="", help="从既有长表复算（通道不重跑）")
    ap.add_argument("--out-long", default="", help="把含 p 的长表写到该路径（供复算）")
    args = ap.parse_args()

    if args.reuse:
        recs = load_long(Path(args.reuse))
        errs: List[Dict[str, Any]] = []
        print("复算：读入 %d 条（通道未重跑）" % len(recs), flush=True)
    else:
        rows = list(csv.DictReader(open(args.manifest, encoding="utf-8")))
        if args.limit:
            rows = rows[: args.limit]
        cfg = load_config()
        cfg.with_override("generated.enabled", True)
        cfg.with_override("generated.calib_dir", args.calib_dir)
        cfg.with_override("dense.enabled", False)
        print("清单 %d 张；开始跑通道（material=%s）..." % (len(rows), args.material), flush=True)
        recs = collect(rows, cfg, args.material)
        errs = [r for r in recs if r.get("error")]
        print("通道完成：失败 %d 张" % len(errs), flush=True)
        build_tables(recs, Path(args.calib_dir))

    fit = fit_polarity(recs)
    print("拟合(calib)：n=%d  tau_K=%.4f  rho_S=%.4f" % (
        fit["n_calib"], fit["tau_kendall"], fit["spearman"]), flush=True)
    for src, d in fit["sources"].items():
        print("  %-18s AUC(p)=%.3f 极性=%+d α=%.3f" % (src, d["auc_p"], d["polarity"], d["alpha"]),
              flush=True)

    for r in recs:
        r["agg"] = _score_all(r.get("p", {}), fit["weights"], fit["tau_kendall"])

    calib_clean = [r for r in recs if r["split"] == "calib" and r["label"] == 0]
    eval_fake = [r for r in recs if r["split"] == "eval" and r["label"] == 1]
    eval_clean = [r for r in recs if r["split"] == "eval" and r["label"] == 0]
    eval_all = eval_clean + eval_fake

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    long_path = Path(args.out_long) if args.out_long else (out / "fusion_v2_eval.csv")
    keys = ["path", "split", "label", "class", "degrade", "template"] + \
           ["p_" + s for s in SOURCES]
    with long_path.open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(keys + list(OPERATORS))
        for r in recs:
            src_p = r.get("p_raw") or r.get("p", {})
            pvals = [round(src_p.get(s, float("nan")), 6) for s in SOURCES]
            aggs = [round(r["agg"].get(o, float("nan")), 6) for o in OPERATORS]
            wr.writerow([r["path"], r["split"], r["label"], r["class"], r["degrade"],
                         r["template"]] + pvals + aggs)

    lines = ["| 算子 | 源数 | AUC | TPR@FPR5 | 实测FPR | 局部改额 | 整行复制 | 整页重排 |",
             "|---|---|---|---|---|---|---|---|"]
    summary: Dict[str, Any] = {"fit": {k: fit[k] for k in ("tau_kendall", "spearman", "weights",
                                                           "sources", "n_calib")},
                               "errors": len(errs), "operators": {}}
    for op in OPERATORS:
        sc = np.asarray([r["agg"].get(op, float("nan")) for r in eval_all], float)
        y = np.asarray([r["label"] for r in eval_all], int)
        if np.all(np.isnan(sc)):
            continue
        base = np.asarray([r["agg"].get(op, float("nan")) for r in calib_clean], float)
        base = base[~np.isnan(base)]
        thr = float(np.quantile(base, 0.95)) if base.size else float("nan")
        tpr = float(np.mean(sc[y == 1] >= thr))
        fpr = float(np.mean(sc[y == 0] >= thr))
        auc = _auc(np.nan_to_num(sc, nan=-1.0), y)
        cls = {}
        for c in ("doc_local", "doc_copy_row", "doc_whole"):
            m = np.asarray([r["class"] == c for r in eval_all]) & (y == 1)
            cls[c] = round(float(np.mean(sc[m] >= thr)), 3) if m.any() else float("nan")
        nsrc = {"noisy_or": 2, "gumbel": 2, "clayton": 2, "ds_pcr5": 2, "ds_dempster": 2,
                "fisher": 2, "cauchy_top3": 3}.get(op, 5)
        summary["operators"][op] = {"auc": round(auc, 4), "tpr_at_fpr5": round(tpr, 4),
                                    "fpr": round(fpr, 4), "threshold": round(thr, 4),
                                    "per_class_tpr": cls}
        lines.append("| %s | %d | %.4f | %.3f | %.3f | %.3f | %.3f | %.3f |" % (
            op, nsrc, auc, tpr, fpr, cls["doc_local"], cls["doc_copy_row"], cls["doc_whole"]))

    (out / "fusion_v2_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "fusion_v2_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))
    print("written:", long_path, "|", out / "fusion_v2_summary.md")
    for r in errs[:3]:
        print("ERR", r["path"], r.get("error"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())