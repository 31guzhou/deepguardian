"""B-M1 评测脚本：深度单路 / 传统单路 / 融合三通道像素指标（方案 3.5.3、7.2）。

约束（契约 4.14 / 方案 7.2）：
- GT 与图必须同尺寸：不等直接报错退出，禁止静默 resize（7.2 第 2 条）；
- 无 cv2/torch 且未 --backend stub 时打印"待核查：缺少 torch/cv2，无法真实复算"，
  只写 CSV 表头 + 一行 note=待核查，退出码 0，不伪造 CSV 数值；
- CSV 固定 16 列 = 7.2 第 7 条 14 列 + backend/note 两列附加列；
- micro（累加 TP/FP/FN）与 macro（逐图 F1 均值，跳过全空 GT）都输出（7.2 第 6 条）。

顶层只 import 标准库 / numpy / PIL；inference 通道与指标在函数内延迟 import，
保证无 cv2/torch 的环境也能 import 本模块（单元测试与 --backend stub 依赖这一点）。
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import platform
import subprocess
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_DG_ROOT = os.path.dirname(_HERE)
if _DG_ROOT not in sys.path:
    sys.path.insert(0, _DG_ROOT)

CHANNELS = ("deep_only", "trad_only", "fused")

# 方案 7.2 第 7 条 14 列 + backend/note 附加列
CSV_COLUMNS = (
    "image",
    "channel",
    "tp",
    "fp",
    "fn",
    "precision",
    "recall",
    "f1",
    "iou",
    "pred_ratio",
    "gt_ratio",
    "peak",
    "pair_count",
    "fallback",
    "backend",
    "note",
)

PENDING_DEP_NOTE = "待核查：缺少 torch/cv2，无法真实复算"
STUB_NOTE = "stub 非真实推理（待核查）"


def csv_columns():
    """固定 16 列，顺序不可变（方案 7.2 第 7 条 + 附加列）。"""
    return CSV_COLUMNS


def fmt_cell(value):
    """CSV 单元格：None → 空串；浮点固定 6 位；bool → 0/1。"""
    if value is None:
        return ""
    if isinstance(value, (bool, np.bool_)):
        return "1" if value else "0"
    if isinstance(value, (float, np.floating)):
        return "%.6f" % float(value)
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    return str(value)


def image_hw(path):
    """读图尺寸，返回 (H, W)；只读文件头，不解码整图。"""
    from PIL import Image

    with Image.open(path) as im:
        width, height = im.size
    return int(height), int(width)


def assert_gt_shape(image_path, gt_path):
    """断言 GT 与图同尺寸；不等抛 ValueError（方案 7.2 第 2 条）。返回 (H, W)。"""
    image_shape = image_hw(image_path)
    gt_shape = image_hw(gt_path)
    if image_shape != gt_shape:
        raise ValueError(
            "GT 尺寸 %s 与原图 %s 不一致：%s / %s（禁止静默 resize）"
            % (gt_shape, image_shape, gt_path, image_path)
        )
    return image_shape


def load_gt_mask(gt_path, shape):
    """读 GT 为 bool[H][W]；尺寸不符抛 ValueError，绝不 resize。"""
    from PIL import Image

    with Image.open(gt_path) as im:
        arr = np.array(im.convert("L"), dtype=np.uint8) > 0
    if tuple(arr.shape) != tuple(shape):
        raise ValueError(
            "GT 尺寸 %s 与原图 (H,W)=%s 不一致：%s（禁止静默 resize）"
            % (tuple(arr.shape), tuple(shape), gt_path)
        )
    return arr


def discover_pairs(gt_dir, limit=0):
    """bench.gt_dir 下同名 jpg + "_gt.png"；返回 [(image_path, gt_path)]。"""
    if not gt_dir or not os.path.isdir(gt_dir):
        return []
    pairs = []
    for name in sorted(os.listdir(gt_dir)):
        low = name.lower()
        if not low.endswith((".jpg", ".jpeg")):
            continue
        stem = name.rsplit(".", 1)[0]
        gt_path = os.path.join(gt_dir, stem + "_gt.png")
        if not os.path.exists(gt_path):
            continue
        pairs.append((os.path.join(gt_dir, name), gt_path))
        if limit and len(pairs) >= int(limit):
            break
    return pairs


def have_cv2():
    try:
        return importlib.util.find_spec("cv2") is not None
    except (ImportError, ValueError):
        return False


def have_torch():
    try:
        return importlib.util.find_spec("torch") is not None
    except (ImportError, ValueError):
        return False


def resolve_backend(cfg, requested="auto"):
    """解析真实后端。返回 (resolved, reason)：resolved ∈ {"torch","stub",None}。

    auto：deep 需 torch、传统需 cv2，两者缺一即 None（三通道无法同时真实复算）。
    stub：显式联调后端，不走真实推理（结果标待核查）。
    """
    requested = str(requested or "auto").strip().lower()
    if requested == "stub":
        return "stub", ""
    if not have_torch():
        return None, "torch 未安装"
    if not have_cv2():
        return None, "cv2 未安装"
    from inference.channels import deep as deep_mod
    from inference.channels import traditional as trad_mod

    deep_info = deep_mod.probe(cfg)
    trad_info = trad_mod.status(cfg)
    if deep_info.get("backend") != "torch":
        return None, "deep 通道后端=%s（%s）" % (deep_info.get("backend"), deep_info.get("detail"))
    if trad_info.get("backend") != "cv2":
        return None, "传统通道后端=%s（%s）" % (trad_info.get("backend"), trad_info.get("detail"))
    return "torch", ""


def _torch_version():
    try:
        from importlib.metadata import version

        return version("torch")
    except Exception:  # noqa: BLE001 - 未安装/元数据缺失都视为无
        return None


def _git_commit():
    try:
        proc = subprocess.run(
            ["git", "-C", _DG_ROOT, "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return proc.stdout.strip() or None
    except Exception:  # noqa: BLE001 - 非 git 环境不致命
        return None


def env_record(cfg, backend, status, model_ver=None, device=None, reason=""):
    """环境记录（方案 7.2 第 8 条）：model_ver/device/torch/python/legacy_root。"""
    return {
        "model_ver": dict(model_ver or {}),
        "device": device or ("cpu" if backend == "stub" else "unavailable"),
        "torch": _torch_version(),
        "python": platform.python_version(),
        "legacy_root": None if cfg is None else cfg.get("app.legacy_root"),
        "backend": backend,
        "cv2": have_cv2(),
        "git_commit": _git_commit(),
        "status": status,
        "note": reason,
    }


def apply_stub_overrides(cfg):
    """把两个通道切到 stub（仅联调，结果必须标待核查）。"""
    return (
        cfg.with_override("deep.backend", "stub")
        .with_override("deep.allow_stub", True)
        .with_override("traditional.backend", "stub")
        .with_override("traditional.allow_stub", True)
    )


def build_evidence(cfg, backend, image_bgr, channel=None):
    """算一次深度 + 传统证据并仲裁；返回 (DeepEvidence, TraditionalEvidence, ArbiterResult)。"""
    from inference.arbiter.runner import arbitrate
    from inference.channels import deep as deep_mod
    from inference.channels import traditional as trad_mod

    if backend == "stub":
        apply_stub_overrides(cfg)
        channel = channel or deep_mod.build_channel(cfg)
        deep_ev = channel.infer(image_bgr)
        trad_ev = trad_mod.analyze_stub(image_bgr, cfg)
    else:
        channel = channel or deep_mod.get_channel(cfg)
        deep_ev = channel.infer(image_bgr)
        trad_ev = trad_mod.analyze(image_bgr, cfg)
    arb = arbitrate(deep_ev, trad_ev, cfg, image_shape=tuple(image_bgr.shape[:2]))
    return deep_ev, trad_ev, arb


def deep_channel(cfg, backend):
    """构建一次深度通道（stub 或真实单例），供逐图复用。"""
    from inference.channels import deep as deep_mod

    if backend == "stub":
        apply_stub_overrides(cfg)
        return deep_mod.build_channel(cfg)
    return deep_mod.get_channel(cfg)


def channel_masks(cfg, deep_ev, trad_ev, arb):
    """三通道二值 mask：deep_only=soft>=mask_threshold；trad_only=mask>0；fused=final_mask。"""
    masks = {}
    threshold = float(cfg.get("deep.mask_threshold", 0.50))
    if deep_ev is not None and deep_ev.soft is not None:
        masks["deep_only"] = np.asarray(deep_ev.soft) >= threshold
    if trad_ev is not None and trad_ev.trad_mask is not None:
        mask = np.asarray(trad_ev.trad_mask)
        masks["trad_only"] = np.any(mask > 0, axis=2) if mask.ndim == 3 else (mask > 0)
    if arb is not None and arb.final_mask is not None:
        masks["fused"] = np.asarray(arb.final_mask).astype(bool)
    return masks


def channel_metrics(cfg, gt_bool, deep_ev, trad_ev, arb):
    """三通道 pixel_prf；缺通道或尺寸不符记 None（不静默 resize）。"""
    from inference.metrics.pixel import pixel_prf

    masks = channel_masks(cfg, deep_ev, trad_ev, arb)
    metrics = {}
    for channel in CHANNELS:
        mask = masks.get(channel)
        if mask is None or tuple(mask.shape) != tuple(gt_bool.shape):
            metrics[channel] = None
        else:
            metrics[channel] = pixel_prf(mask, gt_bool)
    return metrics


def _empty_metrics():
    return {
        "tp": "",
        "fp": "",
        "fn": "",
        "precision": "",
        "recall": "",
        "f1": "",
        "iou": "",
        "pred_ratio": "",
        "gt_ratio": "",
        "peak": "",
        "pair_count": "",
        "fallback": "",
    }


def rows_from_metrics(image_name, metrics, deep_ev, trad_ev, backend, note=""):
    """把三通道指标转成固定 16 列行。peak/pair_count/fallback 来自同一次证据。"""
    peak = None if deep_ev is None else float(deep_ev.peak)
    pair_count = None if trad_ev is None else int(trad_ev.pair_count)
    fallback = None if trad_ev is None else int(bool(trad_ev.fallback))
    rows = []
    for channel in CHANNELS:
        item = metrics.get(channel)
        row = {"image": image_name, "channel": channel, "backend": backend, "note": note}
        if item is None:
            row.update(_empty_metrics())
            row["note"] = note or "channel_unavailable"
        else:
            row.update(
                tp=item["tp"],
                fp=item["fp"],
                fn=item["fn"],
                precision=item["precision"],
                recall=item["recall"],
                f1=item["f1"],
                iou=item["iou"],
                pred_ratio=item["pred_ratio"],
                gt_ratio=item["gt_ratio"],
                peak=peak,
                pair_count=pair_count,
                fallback=fallback,
            )
        rows.append(row)
    return rows


def evaluate_image(cfg, backend, image_path, gt_path, channel=None):
    """读图 → GT 形状断言 → 证据 → 三通道指标。返回 dict（含 gt bool 图）。"""
    from inference.dgcommon.imaging import decode_file

    assert_gt_shape(image_path, gt_path)
    image_bgr, _ = decode_file(image_path)
    gt_bool = load_gt_mask(gt_path, image_bgr.shape[:2])
    deep_ev, trad_ev, arb = build_evidence(cfg, backend, image_bgr, channel=channel)
    metrics = channel_metrics(cfg, gt_bool, deep_ev, trad_ev, arb)
    return {
        "image": os.path.basename(image_path),
        "gt": gt_bool,
        "metrics": metrics,
        "deep": deep_ev,
        "trad": trad_ev,
        "arb": arb,
    }


def pending_row(note):
    row = {key: "" for key in CSV_COLUMNS}
    row["backend"] = "unavailable"
    row["note"] = note
    return row


def write_result(out_dir, rows, env):
    """写 <out>/channels.csv（逐图行）与 <out>/env.json（环境记录）。"""
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, "channels.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_COLUMNS)
        for row in rows:
            writer.writerow([fmt_cell(row.get(key)) for key in CSV_COLUMNS])
    env_path = os.path.join(out_dir, "env.json")
    with open(env_path, "w", encoding="utf-8") as fh:
        json.dump(env, fh, ensure_ascii=False, indent=2)
    return csv_path, env_path


def write_pending(out_dir, cfg, reason):
    """无真实依赖/无数据：只写表头 + 一行 note=待核查，退出码由 main 返回 0。"""
    rows = [pending_row("待核查")]
    env = env_record(cfg, "unavailable", "待核查", reason=reason)
    csv_path, env_path = write_result(out_dir, rows, env)
    print(reason)
    print("已写出待核查占位：%s（仅表头 + 1 行，无指标数值）" % csv_path)
    return {"status": "待核查", "reason": reason, "rows": 1, "csv": csv_path, "env": env_path}


def evaluate(cfg, out_dir=None, limit=0, backend="auto"):
    """三通道评测主流程。返回 status dict；status="待核查" 时不写任何指标数值。"""
    out_dir = os.path.abspath(out_dir or cfg.get("bench.out_dir"))
    gt_dir = cfg.get("bench.gt_dir")
    pairs = discover_pairs(gt_dir, limit)
    for image_path, gt_path in pairs:
        assert_gt_shape(image_path, gt_path)  # 数据完整性先于依赖检查
    resolved, reason = resolve_backend(cfg, backend)
    if not pairs:
        return write_pending(out_dir, cfg, "待核查：未找到 GT 数据（bench.gt_dir=%s）" % gt_dir)
    if resolved is None:
        return write_pending(out_dir, cfg, PENDING_DEP_NOTE)

    from inference.metrics.pixel import aggregate_pixel

    backend_label = "stub" if resolved == "stub" else "torch+cv2"
    note = STUB_NOTE if resolved == "stub" else ""
    channel = deep_channel(cfg, resolved)
    rows = []
    metrics_by_channel = {key: [] for key in CHANNELS}
    images = []
    for image_path, gt_path in pairs:
        info = evaluate_image(cfg, resolved, image_path, gt_path, channel=channel)
        images.append(info["image"])
        for key, item in info["metrics"].items():
            if item is not None:
                metrics_by_channel[key].append(item)
        if info["trad"] is not None and info["trad"].status != "ok" and not note:
            note = "trad_status=%s" % info["trad"].status
        rows.extend(
            rows_from_metrics(info["image"], info["metrics"], info["deep"], info["trad"], backend_label, note)
        )

    summary = {
        key: {"n": len(items), "micro": aggregate_pixel(items)["micro"], "macro": aggregate_pixel(items)["macro"]}
        for key, items in metrics_by_channel.items()
    }
    model_ver = getattr(channel, "model_ver", {}) or {}
    device = getattr(channel, "device", None)
    env = env_record(cfg, backend_label, "ok", model_ver=model_ver, device=device)
    env["summary"] = summary
    csv_path, env_path = write_result(out_dir, rows, env)
    return {
        "status": "ok",
        "rows": len(rows),
        "csv": csv_path,
        "env": env_path,
        "images": images,
        "summary": summary,
        "backend": backend_label,
    }


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="B-M1 三通道像素指标评测（方案 3.5.3 / 7.2）")
    parser.add_argument("--config", default=None, help="配置文件（默认 DG/config/config.yaml）")
    parser.add_argument("--out", default=None, help="输出目录（默认 cfg bench.out_dir）")
    parser.add_argument("--limit", type=int, default=0, help="最多评测图数，0=全部")
    parser.add_argument(
        "--backend", choices=("auto", "stub"), default="auto", help="auto=真实依赖；stub=联调（结果标待核查）"
    )
    return parser.parse_args(argv)


def load_bench_config(path=None):
    from inference.dgcommon.config import load_config

    return load_config(path)


def _show(value):
    return "n/a" if value is None else "%.6f" % float(value)


def main(argv=None):
    args = parse_args(argv)
    try:
        cfg = load_bench_config(args.config)
    except Exception as exc:  # noqa: BLE001 - 配置缺失给明确退出码
        print("配置加载失败：%s" % exc)
        return 2
    try:
        result = evaluate(cfg, args.out, args.limit, args.backend)
    except ValueError as exc:
        print("数据错误：%s" % exc)
        return 2
    if result["status"] != "ok":
        return 0
    print("CSV  → %s" % result["csv"])
    print("env  → %s" % result["env"])
    for channel in CHANNELS:
        summary = result["summary"][channel]
        micro, macro = summary["micro"], summary["macro"]
        print(
            "%-10s micro: f1=%s iou=%s | macro: f1=%s iou=%s (n=%d)"
            % (
                channel,
                _show(micro["f1"]), _show(micro["iou"]),
                _show(macro["f1"]), _show(macro["iou"]),
                summary["n"],
            )
        )
    print("提示：本集仅 %d 图，无统计效力，只能作基线（方案 7.2 第 9 条）；对外 F1 必须来自扩展集。" % len(result["images"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
