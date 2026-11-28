"""合成金标准生成器（方案 3.5.3 / 7.3）：三级结构对齐 B03 4.5，不引用其数值。

- ideal  ：高纹理硬拷贝，无压缩（quality=100/subsampling=0，最接近"无后处理"）；
- jpeg   ：真实照片感底图（低频渐变 + 轻微模糊），JPEG 压缩（quality=85，4:2:0）；
- feather：低分辨率底图（内部降采样后放大）+ 羽化边缘 + 小篡改区。
每级 >=10 张，固定 numpy seed；同参数两次运行所有文件 sha256 完全一致。

输出 <out>/synthetic_set/<level>/<id>.jpg + <id>_gt.png + <out>/synthetic_set/manifest.json
（manifest 每条：level,id,h,w,patch_bbox,seed）。--evaluate 复用 eval_channels 三通道流程，
无 cv2/torch 时标"待核查"，不写假指标。

顶层只 import 标准库 / numpy / PIL；inference 通道在 eval_channels 函数内延迟 import。
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

_HERE = os.path.dirname(os.path.abspath(__file__))
_DG_ROOT = os.path.dirname(_HERE)
if _DG_ROOT not in sys.path:
    sys.path.insert(0, _DG_ROOT)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:  # 包内导入（python -m unittest / import bench.synthetic）
    from . import eval_channels as ec
except ImportError:  # 直接 python bench/synthetic.py
    import eval_channels as ec

LEVELS = ("ideal", "jpeg", "feather")
DEFAULT_SIZES = {"ideal": (320, 240), "jpeg": (320, 240), "feather": (160, 120)}
DEFAULT_LIMIT = 10
SEED_BASE = 20260101
# 固定 JPEG 参数（确定性前提之一）；ideal 用 quality=100/subsampling=0 表示"无压缩"
JPEG_PARAMS = {
    "ideal": {"quality": 100, "subsampling": 0},
    "jpeg": {"quality": 85, "subsampling": 2},
    "feather": {"quality": 95, "subsampling": 0},
}
PATCH_FRAC = {"ideal": (0.30, 0.42), "jpeg": (0.24, 0.34), "feather": (0.12, 0.18)}

SYNTHETIC_COLUMNS = ("level", "image", "tp", "fp", "fn", "precision", "recall", "f1", "iou", "backend", "note")


def _blur_float(arr, radius):
    u8 = np.clip(arr, 0, 255).astype(np.uint8)
    return np.asarray(Image.fromarray(u8).filter(ImageFilter.GaussianBlur(float(radius))), dtype=np.float32)


def _base_texture(level, width, height, rng):
    """numpy 纹理底图（渐变 + 正弦 + 噪声），RGB uint8 HxWx3。"""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    if level == "ideal":
        wave = (
            60.0 * np.sin(xx / 1.7) * np.cos(yy / 1.9)
            + 45.0 * np.sin((xx + yy) / 2.3)
            + 35.0 * np.cos(xx / 3.1 - yy / 2.7)
        )
        tex = 128.0 + wave + rng.normal(0.0, 18.0, (height, width))
    elif level == "jpeg":
        wave = 45.0 * np.sin(xx / 19.0 + 1.7 * np.sin(yy / 27.0)) + 40.0 * np.cos(yy / 23.0)
        tex = 96.0 + 70.0 * (xx / max(1, width)) + wave + rng.normal(0.0, 5.0, (height, width))
        tex = _blur_float(tex, 1.4)
    else:  # feather：真正低分辨率——内部小图放大后再做羽化拷贝
        small_w, small_h = max(8, width // 2), max(8, height // 2)
        sy, sx = np.mgrid[0:small_h, 0:small_w].astype(np.float32)
        small = 110.0 + 40.0 * np.sin(sx / 7.0) + 30.0 * np.cos(sy / 9.0) + rng.normal(0.0, 8.0, (small_h, small_w))
        small_u8 = np.clip(small, 0, 255).astype(np.uint8)
        tex = np.asarray(Image.fromarray(small_u8).resize((width, height), Image.BILINEAR), dtype=np.float32)
    rgb = np.stack([tex * 0.98 + 4.0, tex * 0.96 + 10.0, tex * 0.94 + 16.0], axis=-1)
    return np.clip(rgb, 0, 255).astype(np.uint8)


def _feather_alpha(height, width):
    """矩形 alpha：边缘按 30% 宽度线性衰减 + 一次高斯平滑（PIL 确定性）。"""
    mask = np.ones((height, width), dtype=np.float32)
    edge = max(2, int(round(min(height, width) * 0.30)))
    edge = min(edge, max(1, (min(height, width) + 1) // 2))
    ramp = np.linspace(0.0, 1.0, edge, dtype=np.float32)
    mask[:edge, :] *= ramp[:, None]
    mask[-edge:, :] *= ramp[::-1][:, None]
    mask[:, :edge] *= ramp[None, :]
    mask[:, -edge:] *= ramp[::-1][None, :]
    blurred = Image.fromarray((mask * 255.0).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=1.0))
    return np.asarray(blurred, dtype=np.float32) / 255.0


def _copy_move(level, base, rng):
    """从底图复制一块矩形到另一象限（ideal/jpeg 硬拷贝，feather 羽化混合）；返回 bbox=[x,y,w,h]。"""
    height, width = base.shape[:2]
    low, high = PATCH_FRAC[level]
    qw, qh = max(4, width // 2), max(4, height // 2)
    patch_w = int(round(width * rng.uniform(low, high)))
    patch_h = int(round(height * rng.uniform(low, high)))
    patch_w = max(2, min(patch_w, qw))
    patch_h = max(2, min(patch_h, qh))

    def place(quadrant):
        qy, qx = divmod(int(quadrant), 2)
        room_x = qw - patch_w
        room_y = qh - patch_h
        offset_x = int(rng.integers(0, room_x + 1)) if room_x > 0 else 0
        offset_y = int(rng.integers(0, room_y + 1)) if room_y > 0 else 0
        return qx * qw + min(offset_x, room_x), qy * qh + min(offset_y, room_y)

    quadrant = int(rng.integers(0, 4))
    src_x, src_y = place(quadrant)
    dst_x, dst_y = place((quadrant + 1) % 4)
    patch = base[src_y : src_y + patch_h, src_x : src_x + patch_w].astype(np.float32)

    if level == "feather":
        alpha = _feather_alpha(patch_h, patch_w)
        canvas = base.astype(np.float32)
        background = canvas[dst_y : dst_y + patch_h, dst_x : dst_x + patch_w]
        canvas[dst_y : dst_y + patch_h, dst_x : dst_x + patch_w] = np.clip(
            background * (1.0 - alpha[..., None]) + patch * alpha[..., None], 0, 255
        )
        image = canvas.astype(np.uint8)
    else:
        image = base.copy()
        image[dst_y : dst_y + patch_h, dst_x : dst_x + patch_w] = patch.astype(np.uint8)
    return image, [int(dst_x), int(dst_y), int(patch_w), int(patch_h)]


def synth_image(level, idx, size=None, seed=None):
    """生成一张合成图：返回 (rgb uint8 HxWx3, gt uint8 HxW 0/255, bbox, seed)。"""
    if level not in LEVELS:
        raise ValueError("未知合成级别 %s，可选 %s" % (level, ", ".join(LEVELS)))
    width, height = size if size is not None else DEFAULT_SIZES[level]
    width, height = int(width), int(height)
    if width < 8 or height < 8:
        raise ValueError("合成图尺寸过小：%dx%d（需 >=8）" % (width, height))
    resolved_seed = int(seed if seed is not None else SEED_BASE + LEVELS.index(level) * 1000 + int(idx))
    rng = np.random.default_rng(resolved_seed)
    base = _base_texture(level, width, height, rng)
    image, bbox = _copy_move(level, base, rng)
    gt = np.zeros((height, width), dtype=np.uint8)
    dst_x, dst_y, patch_w, patch_h = bbox
    gt[dst_y : dst_y + patch_h, dst_x : dst_x + patch_w] = 255
    return image, gt, bbox, resolved_seed


def _write_entry(set_dir, level, idx, image, gt, bbox, seed):
    level_dir = os.path.join(set_dir, level)
    os.makedirs(level_dir, exist_ok=True)
    image_id = "%04d" % int(idx)
    image_path = os.path.join(level_dir, image_id + ".jpg")
    gt_path = os.path.join(level_dir, image_id + "_gt.png")
    Image.fromarray(image).save(image_path, format="JPEG", **JPEG_PARAMS[level])
    Image.fromarray(gt).save(gt_path, format="PNG")
    height, width = image.shape[:2]
    return {
        "level": level,
        "id": image_id,
        "h": int(height),
        "w": int(width),
        "patch_bbox": [int(value) for value in bbox],
        "seed": int(seed),
    }


def generate_set(out_dir, limit=DEFAULT_LIMIT, sizes=None, seed_base=SEED_BASE):
    """生成三级合成集（每级 limit 张）并写 manifest；返回条目列表。"""
    limit = int(limit)
    if limit < 1:
        raise ValueError("--limit 必须 >= 1（每级张数）")
    set_dir = os.path.join(os.path.abspath(out_dir), "synthetic_set")
    os.makedirs(set_dir, exist_ok=True)
    use_sizes = dict(sizes or DEFAULT_SIZES)
    entries = []
    for level in LEVELS:
        for idx in range(limit):
            seed = int(seed_base) + LEVELS.index(level) * 1000 + idx
            image, gt, bbox, seed = synth_image(level, idx, use_sizes.get(level), seed)
            entries.append(_write_entry(set_dir, level, idx, image, gt, bbox, seed))
    with open(os.path.join(set_dir, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(entries, fh, ensure_ascii=False, indent=2)
    return entries


def list_set(out_dir):
    """读回合成集条目（优先 manifest，缺失时按目录约定重建）。"""
    set_dir = os.path.join(os.path.abspath(out_dir), "synthetic_set")
    manifest_path = os.path.join(set_dir, "manifest.json")
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            return list(json.load(fh))
    entries = []
    for level in LEVELS:
        level_dir = os.path.join(set_dir, level)
        if not os.path.isdir(level_dir):
            continue
        for name in sorted(os.listdir(level_dir)):
            if not name.lower().endswith(".jpg"):
                continue
            image_id = name.rsplit(".", 1)[0]
            gt_path = os.path.join(level_dir, image_id + "_gt.png")
            if os.path.exists(gt_path):
                entries.append({"level": level, "id": image_id})
    return entries


def entry_paths(out_dir, entry):
    level_dir = os.path.join(os.path.abspath(out_dir), "synthetic_set", entry["level"])
    return (
        os.path.join(level_dir, entry["id"] + ".jpg"),
        os.path.join(level_dir, entry["id"] + "_gt.png"),
    )


def write_synthetic_csv(out_dir, rows):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "synthetic.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(SYNTHETIC_COLUMNS)
        for row in rows:
            writer.writerow([ec.fmt_cell(row.get(key)) for key in SYNTHETIC_COLUMNS])
    return path


def evaluate_set(cfg, out_dir, limit=0):
    """复用 eval_channels 三通道流程评估合成集；无依赖时写表头 + 1 行 note=待核查。"""
    entries = list_set(out_dir)
    if limit:
        entries = entries[: int(limit)]
    resolved, reason = ec.resolve_backend(cfg, "auto")
    pending_reason = ec.PENDING_DEP_NOTE
    if resolved is None:
        rows = [{key: "" for key in SYNTHETIC_COLUMNS}]
        rows[0]["backend"] = "unavailable"
        rows[0]["note"] = "待核查"
        csv_path = write_synthetic_csv(out_dir, rows)
        print(pending_reason)
        print("已写出待核查占位：%s（仅表头 + 1 行，无指标数值）" % csv_path)
        return {"status": "待核查", "rows": 1, "csv": csv_path, "images": len(entries), "reason": pending_reason}
    if not entries:
        return {"status": "待核查", "rows": 0, "images": 0, "reason": "待核查：合成集为空，请先不带 --evaluate 生成"}

    channel = ec.deep_channel(cfg, resolved)
    rows = []
    for entry in entries:
        image_path, gt_path = entry_paths(out_dir, entry)
        info = ec.evaluate_image(cfg, resolved, image_path, gt_path, channel=channel)
        for channel_name, metrics in info["metrics"].items():
            if metrics is None:
                continue
            rows.append(
                {
                    "level": entry["level"],
                    "image": entry["id"] + ".jpg",
                    "tp": metrics["tp"],
                    "fp": metrics["fp"],
                    "fn": metrics["fn"],
                    "precision": metrics["precision"],
                    "recall": metrics["recall"],
                    "f1": metrics["f1"],
                    "iou": metrics["iou"],
                    "backend": "torch+cv2",
                    "note": "channel=%s" % channel_name,
                }
            )
    csv_path = write_synthetic_csv(out_dir, rows)
    return {"status": "ok", "rows": len(rows), "csv": csv_path, "images": len(entries), "reason": ""}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="三级合成金标准生成器（方案 3.5.3 / 7.3）")
    parser.add_argument("--config", default=None, help="配置文件（默认 DG/config/config.yaml）")
    parser.add_argument("--out", default=None, help="输出目录（默认 cfg bench.out_dir）")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="每级生成张数（默认 10，共 3 级）")
    parser.add_argument("--evaluate", action="store_true", help="生成后复用三通道流程评估（无依赖则待核查）")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    cfg = None
    out_dir = args.out
    if out_dir is None or args.evaluate:
        try:
            cfg = ec.load_bench_config(args.config)
        except Exception as exc:  # noqa: BLE001
            print("配置加载失败：%s" % exc)
            return 2
        out_dir = out_dir or cfg.get("bench.out_dir")
    out_dir = os.path.abspath(out_dir)
    try:
        entries = generate_set(out_dir, args.limit)
    except ValueError as exc:
        print("参数/数据错误：%s" % exc)
        return 2
    set_dir = os.path.join(out_dir, "synthetic_set")
    print("已生成 %d 张合成图 → %s" % (len(entries), set_dir))
    for level in LEVELS:
        count = sum(1 for entry in entries if entry["level"] == level)
        width, height = DEFAULT_SIZES[level]
        print("  %-8s %2d 张（%dx%d）" % (level, count, width, height))
    print("manifest → %s" % os.path.join(set_dir, "manifest.json"))
    print("确定性：同参数重复运行 sha256 完全一致（固定 numpy seed + 固定 JPEG 参数）")
    if args.evaluate:
        try:
            result = evaluate_set(cfg, out_dir, args.limit)
        except ValueError as exc:
            print("数据错误：%s" % exc)
            return 2
        if result["status"] != "ok":
            return 0
        print("合成集评估：%d 行（三通道长表，channel 见 note）→ %s" % (result["rows"], result["csv"]))
        print("提示：合成金标准只覆盖构造场景，不能替代真实分布评测。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
