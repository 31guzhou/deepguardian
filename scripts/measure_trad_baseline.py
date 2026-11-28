import sys, os, csv, time, json
sys.path.insert(0, ".")
sys.path.insert(0, "scripts")
from inference.dgcommon.config import load_config
from inference.dgcommon import imaging
from inference.channels.traditional import analyze, status
from inference.metrics import pixel_prf
import numpy as np

cfg = load_config()
gt_dir = cfg.get("bench.gt_dir")
out = os.path.join(cfg.get("bench.out_dir"))
os.makedirs(out, exist_ok=True)
rows = []
print("traditional backend:", json.dumps(status(cfg), ensure_ascii=False)[:200])
for name in sorted(os.listdir(gt_dir)):
    if not name.lower().endswith(".jpg"):
        continue
    img_path = os.path.join(gt_dir, name)
    gt_path = os.path.join(gt_dir, name.rsplit(".", 1)[0] + "_gt.png")
    if not os.path.exists(gt_path):
        continue
    img = imaging.read_image(img_path)
    gt = imaging.read_image(gt_path)[:, :, 0]
    h, w = img.shape[:2]
    assert gt.shape == (h, w), "GT 形状不一致"
    t0 = time.perf_counter()
    ev = analyze(img, cfg, {})
    dt = (time.perf_counter() - t0) * 1000
    pred = (np.asarray(ev.trad_mask) > 0) if ev.trad_mask is not None else np.zeros((h, w), bool)
    m = pixel_prf(pred, gt > 0)
    rows.append({
        "image": name, "channel": "trad_only", "backend": "cv2",
        "status": ev.status, "tp": m["tp"], "fp": m["fp"], "fn": m["fn"],
        "precision": m["precision"], "recall": m["recall"], "f1": m["f1"], "iou": m["iou"],
        "pred_ratio": m["pred_ratio"], "gt_ratio": m["gt_ratio"],
        "keypoints": ev.keypoint_count, "pair_count": ev.pair_count,
        "cluster_count": ev.cluster_count, "area_ratio": round(ev.cluster_area_ratio, 6),
        "ms": round(dt, 1), "note": "参数未标定（初值），仅基线，不代表准确率",
    })
    print(name, "f1=", m["f1"], "iou=", m["iou"], "pairs=", ev.pair_count, "clusters=", ev.cluster_count, "area=", round(ev.cluster_area_ratio, 4), "ms=", round(dt, 1))

path = os.path.join(out, "trad_baseline_real_cv2.csv")
with open(path, "w", newline="", encoding="utf-8") as fh:
    wri = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    wri.writeheader(); wri.writerows(rows)
print("written", path, len(rows), "rows")
if rows:
    import statistics
    f1s = [r["f1"] for r in rows if r["f1"] is not None]
    print("macro_f1", round(statistics.mean(f1s), 6) if f1s else None, "n", len(f1s))