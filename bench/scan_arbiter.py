"""B-M2 网格扫描：2 算子族 × 21 权重 × 10 阈值 = 420 组（方案 3.5.3 / 7.3）。

设计要点（方案 7.3「证据只算一次」）：
- 每图证据（soft / trad_mask / pair_count / peak / area_ratio）只算一次，落到
  <out>/cache/<stem>/{soft.npy,trad_mask.npy,meta.json}；第二次运行默认复用，
  --rebuild 强制重算。
- 每组只做 fuse_masks + 逐图像素指标，输出 <out>/scan.json。
- 无 torch/cv2 且缓存不完整时 status="待核查"、rows=[]，不写假数，退出码 0。

顶层只 import 标准库 / numpy；bench.eval_channels 顶层同样只依赖 numpy/PIL。
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_DG_ROOT = os.path.dirname(_HERE)
if _DG_ROOT not in sys.path:
    sys.path.insert(0, _DG_ROOT)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:  # 包内导入（python -m unittest / import bench.scan_arbiter）
    from . import eval_channels as ec
except ImportError:  # 直接 python bench/scan_arbiter.py
    import eval_channels as ec

OPERATORS = ("noisy_or_2d", "noisy_or_union")

WEIGHT_START, WEIGHT_STEP, WEIGHT_COUNT = 0.15, 0.0325, 21
THRESHOLD_START, THRESHOLD_STEP, THRESHOLD_COUNT = 0.30, 0.05, 10

# 0.15 .. 0.80（21 档，步长 0.0325）；0.30 .. 0.75（10 档，步长 0.05）
WEIGHTS = tuple(round(WEIGHT_START + i * WEIGHT_STEP, 6) for i in range(WEIGHT_COUNT))
THRESHOLDS = tuple(round(THRESHOLD_START + k * THRESHOLD_STEP, 6) for k in range(THRESHOLD_COUNT))

PENDING_NOTE = "待核查：缺少 torch/cv2，无真实证据可扫描（未生成伪造指标）"


def grid_combos(operator_count=2):
    """网格组合数 = 算子族 × 21 权重 × 10 阈值（默认 2×21×10=420）。"""
    return int(operator_count) * len(WEIGHTS) * len(THRESHOLDS)


def parse_operators(text=None):
    """解析 --operators（逗号分隔）；校验算子名并禁止加权平均算子。"""
    from inference.arbiter.fusion import check_operator

    raw = [piece.strip() for piece in str(text or "").split(",") if piece.strip()]
    if not raw:
        raw = list(OPERATORS)
    chosen = []
    for name in raw:
        check_operator(name)
        if name not in chosen:
            chosen.append(name)
    return chosen


def cache_dir(out_dir, stem=None):
    base = os.path.join(out_dir, "cache")
    return base if stem is None else os.path.join(base, stem)


def cache_files(out_dir, stem):
    directory = cache_dir(out_dir, stem)
    return {
        "dir": directory,
        "soft": os.path.join(directory, "soft.npy"),
        "trad": os.path.join(directory, "trad_mask.npy"),
        "meta": os.path.join(directory, "meta.json"),
    }


def load_cached(out_dir, stem):
    """复用证据缓存；不完整/损坏返回 None（回退重算或标待核查）。"""
    files = cache_files(out_dir, stem)
    if not all(os.path.exists(files[key]) for key in ("soft", "trad", "meta")):
        return None
    try:
        with open(files["meta"], encoding="utf-8") as fh:
            meta = json.load(fh)
        soft = np.load(files["soft"])
        trad = np.load(files["trad"])
    except Exception:  # noqa: BLE001 - 缓存不可用等价于没有
        return None
    if soft.ndim != 2 or trad.ndim != 2 or soft.shape != trad.shape:
        return None
    return {
        "soft": soft.astype(np.float32, copy=False),
        "trad_mask": (trad > 0).astype(np.uint8),
        "pair_count": int(meta.get("pair_count", 0)),
        "peak": float(meta.get("peak", 0.0)),
        "area_ratio": float(meta.get("area_ratio", 0.0)),
        "shape": (int(soft.shape[0]), int(soft.shape[1])),
    }


def save_cached(out_dir, stem, soft, trad_mask, pair_count, peak, area_ratio):
    files = cache_files(out_dir, stem)
    os.makedirs(files["dir"], exist_ok=True)
    np.save(files["soft"], np.asarray(soft, dtype=np.float32))
    np.save(files["trad"], np.asarray(trad_mask, dtype=np.uint8))
    with open(files["meta"], "w", encoding="utf-8") as fh:
        json.dump(
            {"pair_count": int(pair_count), "peak": float(peak), "area_ratio": float(area_ratio)},
            fh,
            ensure_ascii=False,
            indent=2,
        )


def trad_binary(trad_ev):
    """传统簇掩膜 → 0/1 uint8；调色板索引 > 0 视为簇内像素（同 arbiter.trad_soft）。"""
    mask = np.asarray(trad_ev.trad_mask)
    if mask.ndim == 3:
        mask = np.any(mask > 0, axis=2)
    return (mask > 0).astype(np.uint8)


def collect_evidence(cfg, out_dir, pairs, rebuild=False, backend="torch"):
    """逐图取证据：优先复用缓存，否则真实算一次并落盘。"""
    items = []
    channel = None
    for image_path, gt_path in pairs:
        stem = os.path.splitext(os.path.basename(image_path))[0]
        cached = None if rebuild else load_cached(out_dir, stem)
        if cached is not None:
            gt_bool = ec.load_gt_mask(gt_path, cached["shape"])
            items.append(
                {
                    "image": os.path.basename(image_path),
                    "soft": cached["soft"],
                    "trad_mask": cached["trad_mask"],
                    "gt": gt_bool,
                    "pair_count": cached["pair_count"],
                    "peak": cached["peak"],
                    "area_ratio": cached["area_ratio"],
                }
            )
            continue
        info = ec.evaluate_image(cfg, backend, image_path, gt_path, channel=channel)
        channel = channel or None
        soft = np.asarray(info["deep"].soft, dtype=np.float32)
        trad_mask = trad_binary(info["trad"])
        if soft.shape != trad_mask.shape:
            raise ValueError(
                "soft %s 与 trad_mask %s 尺寸不一致：%s（禁止静默 resize）"
                % (soft.shape, trad_mask.shape, image_path)
            )
        pair_count = int(info["trad"].pair_count)
        peak = float(info["deep"].peak)
        area_ratio = float(info["trad"].cluster_area_ratio)
        save_cached(out_dir, stem, soft, trad_mask, pair_count, peak, area_ratio)
        items.append(
            {
                "image": os.path.basename(image_path),
                "soft": soft,
                "trad_mask": trad_mask,
                "gt": info["gt"],
                "pair_count": pair_count,
                "peak": peak,
                "area_ratio": area_ratio,
            }
        )
    return items


def scan_rows(cfg, items, operators):
    """420 组网格：每组只做 fuse_masks + 逐图像素指标（micro/macro）。"""
    from inference.arbiter.fusion import fuse_masks
    from inference.metrics.pixel import aggregate_pixel, pixel_prf

    tau_weight = float(cfg.get("arbiter.tau_weight", 0.5))
    rows = []
    for operator in operators:
        for weight in WEIGHTS:
            for threshold in THRESHOLDS:
                per_image = []
                for item in items:
                    _, final_mask = fuse_masks(
                        item["soft"],
                        item["trad_mask"],
                        weight,
                        tau_weight=tau_weight,
                        thr_prob=threshold,
                        operator=operator,
                    )
                    per_image.append(pixel_prf(final_mask, item["gt"]))
                aggregate = aggregate_pixel(per_image)
                rows.append(
                    {
                        "operator": operator,
                        "w": weight,
                        "threshold": threshold,
                        "micro_f1": aggregate["micro"]["f1"] if aggregate["micro"] else None,
                        "macro_f1": aggregate["macro"]["f1"],
                        "micro_iou": aggregate["micro"]["iou"] if aggregate["micro"] else None,
                        "macro_iou": aggregate["macro"]["iou"],
                    }
                )
    return rows


def stage_summary(cfg, items):
    """按图仲裁一次，输出按 stage/branch 分组的统计（A-M1；无证据时上层写 null）。"""
    from inference.arbiter import arbitrate
    from inference.dgcommon.types import DeepEvidence, TraditionalEvidence
    from inference.metrics.pixel import arbiter_stage_report

    results = []
    for item in items:
        shape = (int(item["soft"].shape[0]), int(item["soft"].shape[1]))
        trad = TraditionalEvidence(
            pair_count=int(item["pair_count"]),
            cluster_count=1 if item["trad_mask"].any() else 0,
            cluster_area_ratio=float(item["area_ratio"]),
            trad_mask=item["trad_mask"],
            status="ok",
            pixel_total=int(shape[0] * shape[1]),
            image_shape=[shape[0], shape[1]],
        )
        deep = DeepEvidence(soft=item["soft"], peak=float(item["peak"]))
        results.append(arbitrate(deep, trad, cfg, image_shape=shape).to_dict())
    return arbiter_stage_report(results)


def top_rows(rows, count=5):
    """按 micro_f1 降序取前 N（仅用于打印，不作为调参结论）。"""
    ranked = [row for row in rows if row.get("micro_f1") is not None]
    ranked.sort(key=lambda row: float(row["micro_f1"]), reverse=True)
    return ranked[: int(count)]


def write_scan_json(out_dir, payload):
    path = os.path.join(out_dir, "scan.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return path


def write_pending(out_dir, cfg, operators, images, reason):
    """无真实证据：status=待核查、rows=[]，退出码由 main 返回 0。"""
    os.makedirs(out_dir, exist_ok=True)
    payload = {
        "status": "待核查",
        "operator_count": len(operators),
        "weight_count": len(WEIGHTS),
        "threshold_count": len(THRESHOLDS),
        "combos": len(operators) * len(WEIGHTS) * len(THRESHOLDS),
        "images": list(images),
        "rows": [],
        "stage_summary": None,
        "environment": ec.env_record(cfg, "unavailable", "待核查", reason=reason),
        "note": reason,
    }
    path = write_scan_json(out_dir, payload)
    print(reason)
    print("已写出 %s（status=待核查，rows=[]，无指标数值）" % path)
    return {"status": "待核查", "reason": reason, "rows": 0, "combos": payload["combos"], "json": path}


def run(cfg, out_dir=None, limit=0, operators_text=None, rebuild=False):
    out_dir = os.path.abspath(out_dir or cfg.get("bench.out_dir"))
    os.makedirs(out_dir, exist_ok=True)
    operators = parse_operators(operators_text)
    gt_dir = cfg.get("bench.gt_dir")
    pairs = ec.discover_pairs(gt_dir, limit)
    for image_path, gt_path in pairs:
        ec.assert_gt_shape(image_path, gt_path)  # 数据完整性先于依赖检查
    images = [os.path.basename(image_path) for image_path, _ in pairs]
    if not pairs:
        return write_pending(out_dir, cfg, operators, images, "待核查：未找到 GT 数据（bench.gt_dir=%s）" % gt_dir)

    resolved, dep_reason = ec.resolve_backend(cfg, "auto")
    cached_count = 0
    if not rebuild:
        for image_path, _ in pairs:
            stem = os.path.splitext(os.path.basename(image_path))[0]
            if load_cached(out_dir, stem) is not None:
                cached_count += 1
    if resolved is None and cached_count < len(pairs):
        return write_pending(
            out_dir,
            cfg,
            operators,
            images,
            "%s；证据缓存不完整（%d/%d），不写假数" % (PENDING_NOTE, cached_count, len(pairs)),
        )

    backend = resolved or "torch"
    items = collect_evidence(cfg, out_dir, pairs, rebuild=rebuild, backend=backend)
    rows = scan_rows(cfg, items, operators)
    backend_label = "torch+cv2" if resolved else "cache"
    note = "证据只算一次（<out>/cache 复用）；网格扫描用于找 F1 平台，不是调参结论；默认 0.50 只是初值"
    payload = {
        "status": "ok",
        "operator_count": len(operators),
        "weight_count": len(WEIGHTS),
        "threshold_count": len(THRESHOLDS),
        "combos": len(operators) * len(WEIGHTS) * len(THRESHOLDS),
        "images": images,
        "rows": rows,
        "stage_summary": stage_summary(cfg, items),
        "environment": ec.env_record(cfg, backend_label, "ok", reason=note if not resolved else ""),
        "note": note,
    }
    path = write_scan_json(out_dir, payload)
    return {"status": "ok", "rows": len(rows), "combos": payload["combos"], "json": path, "top": top_rows(rows)}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="B-M2 仲裁网格扫描：2 算子族 × 21 权重 × 10 阈值（方案 3.5.3 / 7.3）")
    parser.add_argument("--config", default=None, help="配置文件（默认 DG/config/config.yaml）")
    parser.add_argument("--out", default=None, help="输出目录（默认 cfg bench.out_dir）")
    parser.add_argument("--limit", type=int, default=0, help="最多扫描图数，0=全部")
    parser.add_argument(
        "--operators",
        default=",".join(OPERATORS),
        help="算子族，逗号分隔（默认两族：%s）" % ",".join(OPERATORS),
    )
    parser.add_argument("--rebuild", action="store_true", help="强制重算证据缓存")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        cfg = ec.load_bench_config(args.config)
    except Exception as exc:  # noqa: BLE001
        print("配置加载失败：%s" % exc)
        return 2
    try:
        result = run(cfg, args.out, args.limit, args.operators, args.rebuild)
    except ValueError as exc:
        print("参数/数据错误：%s" % exc)
        return 2
    if result["status"] != "ok":
        return 0
    print("扫描完成：%d 组 → %s" % (result["combos"], result["json"]))
    print("top5（按 micro_f1，仅打印，不是调参结论）：")
    for row in result["top"]:
        print(
            "  %-14s w=%.4f thr=%.2f micro_f1=%s macro_f1=%s"
            % (row["operator"], row["w"], row["threshold"], ec.fmt_cell(row["micro_f1"]), ec.fmt_cell(row["macro_f1"]))
        )
    print("提示：扫描只给阈值敏感性平台，工作点选择须人工确认；默认 0.50 只是初值（方案 7.3）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
