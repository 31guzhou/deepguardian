"""生成判据评测：AUC / F1@0.5 / FPR@5% / 分组 AUC（跨生成器）。

输入：清单 CSV（列 path,label,generator,...，label 1=生成 0=真实）
输出：长表 CSV（判据 × 指标）+ 控制台表格

用法：
    python scripts/eval_generated.py --manifest D:\\data\\manifests\\synthetic_20261129.csv \
        --out D:\\data\\generated\\results_synthetic.csv

口径：AUC 用 Mann-Whitney；FPR@5% 的阈值取**真实样本分数的 95 分位**（业务先定误报再谈召回）；
未标定判据的 score_raw 只在这里做**诊断**，不得当作概率。
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.channels.generated import analyze_all, status  # noqa: E402
from inference.dgcommon.config import load_config  # noqa: E402


def auc(scores: np.ndarray, labels: np.ndarray) -> float:
    pos = scores[labels == 1]
    neg = scores[labels == 0]
    if pos.size == 0 or neg.size == 0:
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    ranks = np.empty(order.size, dtype=np.float64)
    ranks[order] = np.arange(1, order.size + 1)
    rp = ranks[: pos.size].sum()
    return float((rp - pos.size * (pos.size + 1) / 2.0) / (pos.size * neg.size))


def f1_at(scores: np.ndarray, labels: np.ndarray, thr: float) -> float:
    pred = scores >= thr
    tp = int(np.sum(pred & (labels == 1)))
    fp = int(np.sum(pred & (labels == 0)))
    fn = int(np.sum((~pred) & (labels == 1)))
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    return float(2 * prec * rec / max(1e-9, prec + rec))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--fpr", type=float, default=0.05)
    ap.add_argument("--material", default="any", choices=["any", "natural", "document"],
                    help="材料类型门控：不匹配的判据记 skipped，不计入 AUC")
    args = ap.parse_args()

    cfg = load_config()
    cfg.with_override("generated.enabled", True)
    man = list(csv.DictReader(open(args.manifest, encoding="utf-8")))
    if args.limit:
        man = man[: args.limit]
    print("清单 %d 条；material=%s；判据 %s" % (len(man), args.material, list(status(cfg)["predicates"])))

    per = defaultdict(list)
    per_gen = defaultdict(lambda: defaultdict(list))
    per_gen_label = defaultdict(list)
    labels = []
    skipped = defaultdict(int)
    for row in man:
        img = cv2.imread(row["path"], cv2.IMREAD_COLOR)
        if img is None:
            print("跳过不可读：%s" % row["path"])
            continue
        lab = int(row["label"])
        labels.append(lab)
        gen = row.get("generator", "?")
        per_gen_label[gen].append(lab)
        got = {o.name: o for o in analyze_all(img, cfg, material=args.material)}
        for name, o in got.items():
            if o.status == "ok":
                per[name].append(o.score_raw)
            else:
                per[name].append(float("nan"))
                skipped[name] += 1
            per_gen[gen][name].append(o.score_raw if o.status == "ok" else float("nan"))
    y = np.asarray(labels, dtype=int)
    rows = []
    print("\n%-18s %6s %6s %8s %8s %8s %6s" % ("判据", "n", "AUC", "F1@0.5", "F1@FPR5", "thr@FPR5", "skip"))
    for name, vals in per.items():
        s = np.asarray(vals, dtype=float)
        ok = ~np.isnan(s)
        if ok.sum() < 4 or len(set(y[ok].tolist())) < 2:
            print("%-18s 有效样本不足" % name)
            continue
        a = auc(s[ok], y[ok])
        neg = s[ok & (y == 0)]
        thr = float(np.quantile(neg, 1.0 - args.fpr)) if neg.size else 0.5
        print("%-18s %6d %6.3f %8.3f %8.3f %8.3f %6d" % (
            name, int(ok.sum()), a, f1_at(s[ok], y[ok], 0.5), f1_at(s[ok], y[ok], thr), thr, skipped[name]))
        rows.append({"predicate": name, "n": int(ok.sum()), "auc": round(a, 6),
                     "f1_at_05": round(f1_at(s[ok], y[ok], 0.5), 6),
                     "f1_at_fpr": round(f1_at(s[ok], y[ok], thr), 6),
                     "thr_fpr": round(thr, 6), "fpr": args.fpr, "skipped": skipped[name]})

    print("\n分组 AUC（**每个伪造类别 vs 真实池**；池化 AUC 会被类别间异质掩盖，只看这张表）：")
    real_pool = {name: np.asarray([s for s, l in zip(per[name], labels) if l == 0], dtype=float)
                 for name in per}
    print("%-12s %6s " % ("fake_class", "n") + "  ".join("%-10s" % n for n in per))
    gen_rows = []
    for gen, d in sorted(per_gen.items()):
        yg = np.asarray(per_gen_label[gen], dtype=int)
        if not np.any(yg == 1):
            continue
        cells = []
        for name in per:
            s = np.asarray(d[name], dtype=float)
            fake = s[yg == 1]
            fake = fake[~np.isnan(fake)]
            rp = real_pool[name][~np.isnan(real_pool[name])]
            if fake.size >= 4 and rp.size >= 4:
                a = auc(np.concatenate([fake, rp]),
                        np.concatenate([np.ones(fake.size, int), np.zeros(rp.size, int)]))
                cells.append("%.3f" % a)
                gen_rows.append({"fake_class": gen, "predicate": name, "n_fake": int(fake.size),
                                 "n_real": int(rp.size), "auc": round(float(a), 6)})
            else:
                cells.append("n/a")
        print("%-12s %6d " % (gen, int(np.sum(yg == 1))) + "  ".join("%-10s" % c for c in cells))

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        gen_out = out.with_name(out.stem + "_by_generator.csv")
        if gen_rows:
            with open(gen_out, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(gen_rows[0].keys()))
                w.writeheader()
                w.writerows(gen_rows)
            print("已写 %s / %s" % (out, gen_out))
        else:
            print("已写 %s" % out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())