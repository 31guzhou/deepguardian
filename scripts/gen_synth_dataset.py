"""自建合成集生成器（确定性、带 GT）。

覆盖本项目真正关心的业务形态（公开集 GenImage 覆盖不到）：
    doc_real   真实扫描件式（白底 + 表格线 + 印章 + 拍摄噪声 + 一次 JPEG）         label=0
    doc_whole  整幅生成文档（无成像噪声、无编码网格、版式略不自洽）                label=1
    doc_local  局部重绘（擦除一块后重写）                                          label=1 + GT 掩膜
    doc_swap   整页/结论行替换（同一版式换掉一行或整块）                            label=1 + GT 掩膜
    gan_grid   GAN 上采样棋盘伪影                                                 label=1
    photo_like 真实感照片式（低频结构 + 相机噪声 + JPEG）                          label=0

用法：
    python scripts/gen_synth_dataset.py --out D:\\data\\generated\\synthetic --per-class 40 --seed 20261129

口径（写进 docs/AIGC_PREDICATES.md §7）：本集是**管线与方向验证**，不替代真实分布；
任何对外指标必须同时给公开集（GenImage）与业务材料两组，本集只作消融与鲁棒性对照。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

H, W = 512, 512


def _rng(seed: int, idx: int) -> np.random.Generator:
    return np.random.default_rng((seed * 1000003 + idx * 7919) % (2 ** 63))


def _draw_doc(rng: np.random.Generator, fake: bool) -> tuple[np.ndarray, list[dict]]:
    """画一张票据式文档；返回 BGR 图与各元素包围盒（供 GT 用）。"""
    img = np.full((H, W, 3), 246, dtype=np.uint8)
    boxes = []
    ink = (30, 30, 35) if fake else (35, 32, 30)

    # 标题块
    cv2.putText(img, "INVOICE / REPORT", (36, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.9, ink, 2, cv2.LINE_AA)
    boxes.append({"name": "title", "bbox": [36, 34, 330, 60]})

    # 表格框与横线
    top = 80
    rows = 5 if fake else 6
    cv2.rectangle(img, (32, top), (W - 32, top + rows * 46), ink, 2)
    for r in range(1, rows):
        y = top + r * 46
        cv2.line(img, (32, y), (W - 32, y), ink, 1)
    cv2.line(img, (300, top), (300, top + rows * 46), ink, 1)
    boxes.append({"name": "table", "bbox": [32, top, W - 32, top + rows * 46]})

    # 单元格数字（"金额"行是关键行）
    for r in range(rows):
        y = top + r * 46 + 30
        amt = float(rng.integers(1000, 9000)) / 10.0
        txt = "%.2f" % amt
        cv2.putText(img, "Item %d" % (r + 1), (44, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, ink, 1, cv2.LINE_AA)
        cv2.putText(img, txt, (320, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, ink, 1, cv2.LINE_AA)
        if r == rows - 1:
            boxes.append({"name": "amount", "bbox": [312, top + r * 46 + 8, 430, top + (r + 1) * 46 - 4]})

    # 印章（圆形 + 弧线）
    cy, cx = H - 110, W - 120
    cv2.circle(img, (cx, cy), 52, (40, 40, 190), 3, cv2.LINE_AA)
    cv2.ellipse(img, (cx, cy), (52, 40), 0, 0, 360, (40, 40, 190), 1, cv2.LINE_AA)
    cv2.putText(img, "SEAL", (cx - 30, cy + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (40, 40, 190), 2, cv2.LINE_AA)
    boxes.append({"name": "seal", "bbox": [cx - 52, cy - 52, cx + 52, cy + 52]})
    return img, boxes


def _camera_ise(img: np.ndarray, rng: np.random.Generator, q: int) -> np.ndarray:
    """真实成像侧：轻微几何抖动 + 传感器噪声 + 一次 JPEG。"""
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), float(rng.normal(0, 0.35)), 1.0 + float(rng.normal(0, 0.004)))
    out = cv2.warpAffine(img, m, (w, h), borderValue=(246, 246, 246))
    noise = rng.normal(0, 3.2, (h, w, 1)).astype(np.float32)
    out = np.clip(out.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", out, [int(cv2.IMWRITE_JPEG_QUALITY), q])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR) if ok else out


def _generated_ise(img: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """生成侧：无拍摄噪声、无 JPEG 网格（PNG 语义），并轻微模糊掉抗锯齿痕迹。"""
    out = cv2.GaussianBlur(img, (3, 3), 0.8)
    return out


def make_one(kind: str, seed: int, idx: int) -> tuple[np.ndarray, int, str, np.ndarray | None]:
    rng = _rng(seed, idx)
    if kind == "photo_like":
        base = rng.random((H, W)).astype(np.float32)
        smooth = cv2.GaussianBlur(base, (0, 0), 9)
        g = np.clip(smooth * 190 + 30 + rng.normal(0, 6, base.shape), 0, 255).astype(np.uint8)
        img = np.repeat(g[..., None], 3, axis=2)
        return _camera_ise(img, rng, 88), 0, "photo_like", None

    if kind == "gan_grid":
        # 真实 GAN 的上采样棋盘伪影以 period=2 为主（转置卷积 stride 2），偶有 4
        yy, xx = np.mgrid[0:H, 0:W]
        period = 2 if rng.random() < 0.75 else 4
        amp = float(rng.uniform(35, 65))
        cb = (((yy // period) + (xx // period)) % 2).astype(np.float32)
        base = np.clip(70 + amp * cb + 8 * np.sin(xx / 17.0), 0, 255)
        img = np.repeat(base.astype(np.uint8)[..., None], 3, axis=2)
        return img, 1, "gan_grid", None

    fake = kind != "doc_real"
    doc, boxes = _draw_doc(rng, fake)
    if kind == "doc_real":
        # 一半平板扫描（不旋转，锐利 + JPEG），一半手机翻拍（微旋转 + 轻微失焦 + JPEG）
        if rng.random() < 0.5:
            ok, buf = cv2.imencode(".jpg", doc, [int(cv2.IMWRITE_JPEG_QUALITY), int(rng.integers(80, 92))])
            return cv2.imdecode(buf, cv2.IMREAD_COLOR), 0, "doc_real", None
        blurred = cv2.GaussianBlur(doc, (3, 3), float(rng.uniform(0.4, 0.9)))
        return _camera_ise(blurred, rng, int(rng.integers(75, 88))), 0, "doc_real", None

    if kind == "doc_whole":
        return _generated_ise(doc, rng), 1, "doc_whole", np.zeros((H, W), np.uint8) + 255

    gt = np.zeros((H, W), np.uint8)
    out = doc.copy()
    if kind == "doc_local":
        b = next(x for x in boxes if x["name"] == "amount")["bbox"]
        out[b[1]:b[3], b[0]:b[2]] = 246                     # 擦除后重写
        cv2.putText(out, "1,128.00", (b[0] + 2, b[3] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (30, 30, 35), 1, cv2.LINE_AA)
        gt[b[1]:b[3], b[0]:b[2]] = 255
    elif kind == "doc_swap":
        b = next(x for x in boxes if x["name"] == "table")["bbox"]
        row_h = 46
        y0 = b[1] + row_h * 2
        out[y0:y0 + row_h, b[0] + 2:b[2] - 2] = 246         # 整行替换
        cv2.putText(out, "Item 3   PASS", (b[0] + 12, y0 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (30, 30, 35), 1, cv2.LINE_AA)
        gt[y0:y0 + row_h, b[0] + 2:b[2] - 2] = 255
    else:
        raise ValueError("未知类别 %s" % kind)
    # 粘贴区域来自"另一次成像/另一套渲染"：只在该区域内换锐度，模拟真实的锐度不连续
    ys, xs = np.nonzero(gt)
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
    patch = cv2.GaussianBlur(out[y0:y1, x0:x1], (3, 3), float(rng.uniform(0.8, 1.4)))
    out[y0:y1, x0:x1] = patch
    return _generated_ise(out, rng), 1, kind, gt


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for buf in iter(lambda: fh.read(1 << 20), b""):
            h.update(buf)
    return h.hexdigest()


KINDS = ["doc_real", "doc_whole", "doc_local", "doc_swap", "gan_grid", "photo_like"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=r"D:\data\generated\synthetic")
    ap.add_argument("--per-class", type=int, default=40)
    ap.add_argument("--seed", type=int, default=20261129)
    args = ap.parse_args()

    out = Path(args.out)
    rows = []
    for kind in KINDS:
        d = out / kind
        d.mkdir(parents=True, exist_ok=True)
        for i in range(args.per_class):
            img, label, gen, gt = make_one(kind, args.seed, hash((kind, i)) % 100000)
            name = "%s_%04d.png" % (kind, i)
            p = d / name
            cv2.imwrite(str(p), img)
            gt_path = ""
            if gt is not None:
                gp = d / ("%s_gt.png" % Path(name).stem)
                cv2.imwrite(str(gp), gt)
                gt_path = str(gp)
            rows.append({
                "path": str(p), "label": label, "generator": gen, "source": "synthetic",
                "sha256": sha256_of(p), "seed": args.seed, "gt_path": gt_path, "purpose": "eval",
            })
    man_dir = Path(r"D:\data\manifests")
    man_dir.mkdir(parents=True, exist_ok=True)
    man = man_dir / ("synthetic_%d.csv" % args.seed)
    with open(man, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    summary = {"out": str(out), "seed": args.seed, "per_class": args.per_class,
               "total": len(rows), "kinds": KINDS, "manifest": str(man)}
    (man_dir / ("synthetic_%d.json" % args.seed)).write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())