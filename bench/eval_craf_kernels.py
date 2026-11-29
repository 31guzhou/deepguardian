# -*- coding: utf-8 -*-
"""CRAF 内核级 4 图评测（data_example，读 config.app.legacy_root）。

用途：确认六个内核在真实图上跑通、出掩膜、可复现；**4 图无统计效力**，不作准确率结论，
也不与旧 trad_only 记录比较（参数族与尺度归一化已变，见 docs/CRAF_DESIGN.md §11.2）。

用法（DG 根目录）：python bench/eval_craf_kernels.py
输出：var/real_eval_out.json + 终端 F1 表
"""
import glob, json, os, sys, time
import numpy as np
import cv2
sys.path.insert(0, "D:/DG")
from inference.dgcommon.config import load_config
from inference.channels.traditional import unified

ROOT = "D:/all/2-DG/ImageTampering/ImageTampering/data_example"

def prf(pred, gt):
    pred = np.asarray(pred, bool)
    tp = int((pred & gt).sum()); fp = int((pred & ~gt).sum()); fn = int((~pred & gt).sum())
    p = tp / max(1, tp + fp); r = tp / max(1, tp + fn)
    return (p, r, 2 * p * r / max(1e-9, p + r))

class Plan:
    def __init__(self, kernels): self.kernels = list(kernels); self.mode="unified"

def main():
    cfg = load_config()
    for k, v in {"traditional.s_std": 3000, "dense.enabled": True,
                 "traditional.tendency.k": 300}.items():
        cfg.with_override(k, v)
    imgs = sorted(glob.glob(os.path.join(ROOT, "*.jpg")))
    rows = []
    for path in imgs:
        base = os.path.splitext(path)[0]
        gt_path = base + "_gt.png"
        if not os.path.exists(gt_path):
            continue
        bgr = cv2.imread(path, cv2.IMREAD_COLOR)
        gt = cv2.imread(gt_path, cv2.IMREAD_GRAYSCALE) > 0
        if gt.shape[:2] != bgr.shape[:2]:
            gt = cv2.resize(gt.astype(np.uint8), (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        t0 = time.perf_counter()
        ctx, tim = unified.prepare(bgr, cfg, None)
        t_prep = (time.perf_counter() - t0) * 1000
        row = {"case": os.path.basename(path)[:32], "hw": list(gt.shape), "gt_ratio": round(float(gt.mean()), 4),
               "n_kp": len(ctx.keypoints), "n_pairs": len(ctx.pairs), "prep_ms": round(t_prep, 1)}
        for name, kernels in (("K1", ["K1"]), ("K2", ["K2"]), ("K3", ["K3"]), ("K4", ["K4"]),
                              ("K1+K3", ["K1", "K3"]), ("all4", ["K1","K2","K3","K4"])):
            t = time.perf_counter()
            results = unified.run_all(ctx, Plan(kernels), cfg)
            _, _, mask, score, _ = unified.fuse_kernels(results, ctx, cfg)
            pred = (np.asarray(mask) > 0) if mask is not None else np.zeros(gt.shape, bool)
            p, r, f = prf(pred, gt)
            row[name] = {"P": round(p,3), "R": round(r,3), "F1": round(f,3),
                         "ms": round((time.perf_counter()-t)*1000, 1),
                         "st": [x.status for x in results]}
        from inference.channels.dense import channel as dc
        t = time.perf_counter()
        dev = dc.analyze(bgr, cfg, None, None)
        pred5 = dev.mask if dev.mask is not None else np.zeros(gt.shape, bool)
        p, r, f = prf(pred5, gt)
        row["K5"] = {"status": dev.status, "P": round(p,3), "R": round(r,3), "F1": round(f,3),
                     "ms": round((time.perf_counter()-t)*1000, 1)}
        rows.append(row)
    out_json = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "var", "real_eval_out.json")
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=1)
    ks = ["K1", "K2", "K3", "K4", "K1+K3", "all4", "K5"]
    print("case".ljust(24) + "".join(k.ljust(9) for k in ks) + "prep_ms  kp/pairs")
    for r in rows:
        print(r["case"].ljust(24) + "".join(("%.3f" % r[k]["F1"]).ljust(9) for k in ks)
              + str(r["prep_ms"]).ljust(9) + "%d/%d" % (r["n_kp"], r["n_pairs"]))

if __name__ == "__main__":
    main()