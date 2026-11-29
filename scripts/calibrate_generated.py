"""生成判据标定：用**真实样本**的分数分布算经验 CDF，产出 calib JSON。

产物：<calib_dir>/<predicate>.json（calib.CalibTable 格式），供 `calib.to_p` 把 raw 分映射成 p。
口径（重要）：
- **只用 label=0 的真实样本**标定：p 的含义是"该分高于多少比例的真样本"，据此才能定 FPR；
- `applicable_to` 必须与判据声明一致（不匹配会被 `to_p` 拒绝）；
- 自建集/公开集分开标定，**不得混**（分布不同，混了就等于没标定）。

用法：
    python scripts/calibrate_generated.py --manifest ... --calib-dir D:\\data\\calib\\synthetic \
        --applicable-to any --tag synthetic --provisional
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.channels.generated import analyze_all, calib  # noqa: E402
from inference.dgcommon.config import load_config  # noqa: E402

APPLICABLE = {
    "compress_history": "any",
    "spectral": "generated_image",
    "noise": "any",
    "layout": "document",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--calib-dir", required=True)
    ap.add_argument("--tag", default="")
    ap.add_argument("--provisional", action="store_true",
                    help="标记为临时标定（自建集/small-n），报告里不得当作正式标定")
    ap.add_argument("--min-n", type=int, default=40)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dedupe", action="store_true", default=True, help="按 sha256 去重（默认开）")
    ap.add_argument("--no-dedupe", dest="dedupe", action="store_false")
    args = ap.parse_args()

    cfg = load_config()
    cfg.with_override("generated.enabled", True)
    man = [r for r in csv.DictReader(open(args.manifest, encoding="utf-8")) if int(r["label"]) == 0]
    if args.limit:
        man = man[: args.limit]
    # 同一张真图在多个生成器目录里是硬链接副本（sha256 相同）：标定必须按 sha256 去重，
    # 否则重复样本会把经验 CDF 的尾部拉偏（同一张图算 N 次不等于 N 张不同图）
    if args.dedupe and man and "sha256" in man[0]:
        seen, uniq = set(), []
        for r in man:
            h = r.get("sha256") or ""
            if h and h in seen:
                continue
            seen.add(h)
            uniq.append(r)
        print("去重：%d -> %d（按 sha256）" % (len(man), len(uniq)))
        man = uniq
    print("标定样本（真实侧）%d 条；tag=%s provisional=%s" % (len(man), args.tag, args.provisional))

    scores = {}
    for row in man:
        img = cv2.imread(row["path"], cv2.IMREAD_COLOR)
        if img is None:
            continue
        for o in analyze_all(img, cfg):
            if o.status == "ok":
                scores.setdefault(o.name, []).append(float(o.score_raw))

    out_dir = Path(args.calib_dir)
    for name, vals in sorted(scores.items()):
        if len(vals) < args.min_n:
            print("跳过 %-18s 有效样本 %d < %d" % (name, len(vals), args.min_n))
            continue
        table = calib.CalibTable(
            name, vals, APPLICABLE.get(name, "any"),
            {"n_raw": len(vals), "tag": args.tag, "provisional": bool(args.provisional),
             "source_manifest": str(args.manifest), "note": "经验 CDF；p=高于该比例真样本"})
        p = calib.save(table, out_dir)
        print("写出 %-18s n=%d  q50=%.3f q90=%.3f  -> %s" % (
            name, len(vals), float(np.quantile(vals, 0.5)), float(np.quantile(vals, 0.9)), p))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())