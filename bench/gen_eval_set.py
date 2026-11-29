# -*- coding: utf-8 -*-
"""用真实底图生成**可验证**的评测集（bench/synth_gen.py 的程序化底图对 SIFT 太弱，见 RESULTS 备注）。

与 synth_gen 的区别（也是它存在的理由）：
- 底图全部来自 D:/all/2-DG/ImageTampering/ImageTampering/data_example 的 4 张真实图（有无 GT 都可），
  保证 SIFT 在 contrast=0.1 下有足够关键点；
- 粘贴是**整数平移**（必选）或"整块 warpAffine（旋转/缩放/翻转）"，GT 由**实际粘贴掩膜**生成，
  所以 GT 与图像内容严格一致，可直接用像素指标评测；
- manifest 结构与 synth_gen 兼容（items[].image/gt/params/kind/sha256_*），可被 bench/ablation.py 直接消费。

确定性：所有随机数来自 np.random.default_rng(hash(seed, case_id))，同参数两次运行每张图 sha256 一致。

用法（DG 根目录）：
    python -m bench.gen_eval_set --out var/evalset --set realA --seed 42 [--limit 48]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

DG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if DG_ROOT not in sys.path:
    sys.path.insert(0, DG_ROOT)

TRANSFORMS = ("translate", "rot2", "rot5", "rot10", "rot30", "scale08", "scale125", "flip")
QF_LIST = (20, 40, 60, 80, 95)
AREA_BUCKETS = {"small": 0.0065, "medium": 0.03, "large": 0.08}


def _cv2():
    import cv2

    return cv2


def _rng(*parts: Any) -> np.random.Generator:
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    seed = int.from_bytes(hashlib.sha256(raw).digest()[:8], "little")
    return np.random.default_rng(seed)


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_png(path: str, arr: np.ndarray) -> None:
    cv2 = _cv2()
    ok, buf = cv2.imencode(".png", arr)
    if not ok:
        raise RuntimeError("PNG 编码失败: %s" % path)
    with open(path, "wb") as fh:
        fh.write(buf.tobytes())


def _compress(bgr: np.ndarray, qf: int, passes: int) -> np.ndarray:
    cv2 = _cv2()
    if passes <= 0:
        return bgr
    cur = bgr
    for _ in range(int(passes)):
        ok, buf = cv2.imencode(".jpg", cur, [int(cv2.IMWRITE_JPEG_QUALITY), int(qf)])
        cur = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    return cur


def _transform_patch(patch: np.ndarray, name: str) -> Tuple[np.ndarray, np.ndarray]:
    """返回 (变换后块, float32 掩膜 0-1)。translate 为恒等；其余用 warpAffine（边缘外为 0）。"""
    cv2 = _cv2()
    ph, pw = patch.shape[:2]
    ones = np.ones((ph, pw), np.float32)
    if name == "translate":
        return patch, ones
    angle, scale = 0.0, 1.0
    if name.startswith("rot"):
        angle = float(name[3:])
    elif name == "scale08":
        scale = 0.8
    elif name == "scale125":
        scale = 1.25
    elif name == "flip":
        return patch[:, ::-1].copy(), ones
    m = cv2.getRotationMatrix2D((pw / 2.0, ph / 2.0), angle, scale)
    out = cv2.warpAffine(patch, m, (pw, ph), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    msk = cv2.warpAffine(ones, m, (pw, ph), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return out, np.clip(msk, 0.0, 1.0)


def _place(rng: np.random.Generator, h: int, w: int, ph: int, pw: int,
           avoid: List[Tuple[int, int, int, int]], min_gap: int) -> Optional[Tuple[int, int]]:
    """随机放置一个 ph×pw 的矩形（整数左上角），与 avoid 至少 min_gap 像素不重叠。"""
    for _ in range(200):
        y = int(rng.integers(0, max(1, h - ph)))
        x = int(rng.integers(0, max(1, w - pw)))
        ok = True
        for ay, ax, ah, aw in avoid:
            if not (y + ph + min_gap <= ay or ay + ah + min_gap <= y
                    or x + pw + min_gap <= ax or ax + aw + min_gap <= x):
                ok = False
                break
        if ok and (y + ph <= h) and (x + pw <= w):
            return y, x
    return None


def _make_case(bgr: np.ndarray, foreign: np.ndarray, kind: str, transform: str, qf: int,
               passes: int, area_key: str, seed: int, case_id: str) -> Dict[str, Any]:
    cv2 = _cv2()
    rng = _rng(seed, case_id, transform, qf, passes, area_key)
    h, w = int(bgr.shape[0]), int(bgr.shape[1])
    ratio = AREA_BUCKETS[area_key]
    side = max(16, int(round(math.sqrt(ratio * h * w))))
    ph = int(np.clip(side, 16, max(16, min(h, w) // 2)))
    pw = int(np.clip(int(round(ph * rng.uniform(0.85, 1.15))), 16, max(16, min(h, w) // 2)))
    src = _place(rng, h, w, ph, pw, [], 0)
    if src is None:
        raise RuntimeError("源区放置失败")
    sy, sx = src
    dst = _place(rng, h, w, ph, pw, [(sy, sx, ph, pw)], max(8, int(0.02 * min(h, w))))
    if dst is None:
        raise RuntimeError("目标区放置失败")
    dy, dx = dst
    canvas = bgr.copy()
    if kind == "splice":
        patch_src = foreign
        # 从 foreign 中取一块同尺寸内容
        fy = int(rng.integers(0, max(1, foreign.shape[0] - ph)))
        fx = int(rng.integers(0, max(1, foreign.shape[1] - pw)))
        patch = patch_src[fy:fy + ph, fx:fx + pw].copy()
        if patch.shape[0] != ph or patch.shape[1] != pw:
            patch = cv2.resize(patch, (pw, ph), interpolation=cv2.INTER_LINEAR)
    else:
        patch = bgr[sy:sy + ph, sx:sx + pw].copy()
    tf, msk = _transform_patch(patch, transform)
    # 羽化 1px 后按掩膜贴回（gt 用未羽化的硬掩膜，膨胀 2px）
    region = canvas[dy:dy + ph, dx:dx + pw].astype(np.float32)
    a = msk[..., None]
    canvas[dy:dy + ph, dx:dx + pw] = np.clip(region * (1.0 - a) + tf.astype(np.float32) * a,
                                             0, 255).astype(np.uint8)
    gt = np.zeros((h, w), np.uint8)
    if kind == "copymove":
        gt[sy:sy + ph, sx:sx + pw] = 255
    gt[dy:dy + ph, dx:dx + pw] = np.maximum(gt[dy:dy + ph, dx:dx + pw],
                                            (msk > 0.5).astype(np.uint8) * 255)
    kernel = np.ones((3, 3), np.uint8)
    gt = cv2.dilate(gt, kernel, iterations=1)
    out = _compress(canvas, qf, passes)
    disp = float(np.hypot(dy - sy, dx - sx))
    long_side = float(max(h, w))
    proximity = "far" if disp > 0.10 * long_side else ("near" if disp < 0.05 * long_side else "mid")
    params = {
        "kind": kind,
        "base": {"type": "real", "source": os.path.basename(getattr(bgr, "origin", "")) or "data_example"},
        "transform": {"type": transform, "source": "P1/P5 攻击参数区间"},
        "compression": {"qf": int(qf), "passes": int(passes), "jpeg": True, "skipped": False},
        "area": {"bucket": area_key, "target_ratio": ratio,
                 "gt_ratio": float(np.count_nonzero(gt)) / float(h * w)},
        "proximity": {"bucket": proximity, "displacement_px": round(disp, 2), "long_side": long_side},
        "regions": {"count": 1, "bboxes": [[dx, dy, pw, ph]]},
    }
    return {"image_arr": out, "gt_arr": gt, "params": params}


def generate(out_dir: str = "var/evalset", set_id: str = "realA", seed: int = 42,
             limit: Optional[int] = 48) -> Dict[str, Any]:
    """从 4 张真实底图生成评测集（平移/旋转/缩放/翻转 × QF × 面积桶 × 拼接）。"""
    cv2 = _cv2()
    from inference.dgcommon.config import load_config

    cfg = load_config(os.path.join(DG_ROOT, "config", "config.yaml"))
    root = str(cfg.get("app.legacy_root", ""))
    example = os.path.join(root, "data_example")
    paths = sorted(os.path.join(example, f) for f in os.listdir(example) if f.lower().endswith(".jpg"))
    if not paths:
        raise FileNotFoundError("找不到真实底图目录: %s" % example)
    bases: List[np.ndarray] = []
    origins: List[str] = []
    for p in paths:
        img = cv2.imread(p, cv2.IMREAD_COLOR)
        if img is not None:
            img = cv2.resize(img, (max(320, img.shape[1]), max(320, img.shape[0])))
            bases.append(img)
            origins.append(os.path.basename(p))

    combos: List[Tuple[str, str, int, int, str]] = []
    patterns = (
        ("copymove", "translate", 95, 1, "medium"),
        ("copymove", "translate", 60, 1, "medium"),
        ("copymove", "translate", 20, 1, "medium"),
        ("copymove", "rot10", 80, 1, "medium"),
        ("copymove", "rot30", 80, 2, "medium"),
        ("copymove", "scale125", 60, 1, "medium"),
        ("copymove", "flip", 80, 1, "medium"),
        ("copymove", "translate", 95, 1, "small"),
        ("copymove", "translate", 80, 1, "large"),
        ("splice", "translate", 60, 1, "medium"),
        ("splice", "rot5", 80, 1, "medium"),
        ("splice", "translate", 40, 2, "medium"),
    )
    for kind, tf, qf, passes, area in patterns:
        combos.append((kind, tf, qf, passes, area))
    if limit:
        combos = combos[: int(limit)]

    img_dir = os.path.join(out_dir, set_id, "img")
    gt_dir = os.path.join(out_dir, set_id, "gt")
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(gt_dir, exist_ok=True)
    items: List[Dict[str, Any]] = []
    notes: List[str] = []
    idx = 0
    for bi, bgr in enumerate(bases):
        for (kind, tf, qf, passes, area) in combos:
            case_id = "%s-%s" % (kind, tf)
            try:
                case = _make_case(bgr, bases[(bi + 1) % len(bases)], kind, tf, qf, passes,
                                  area, seed, "%s-%d-%d" % (case_id, bi, idx))
            except Exception as exc:  # noqa: BLE001
                notes.append("跳过 %s#%d：%s" % (case_id, bi, exc))
                continue
            name = "%s-%02d-%02d" % (case_id, bi, idx)
            img_path = os.path.join(img_dir, name + ".png")
            gt_path = os.path.join(gt_dir, name + ".png")
            _write_png(img_path, case["image_arr"])
            _write_png(gt_path, case["gt_arr"])
            params = dict(case["params"])
            params["base"]["source"] = origins[bi]
            items.append({
                "id": name, "kind": kind,
                "image": os.path.relpath(img_path, os.path.join(out_dir, set_id)).replace("\\", "/"),
                "gt": os.path.relpath(gt_path, os.path.join(out_dir, set_id)).replace("\\", "/"),
                "params": params, "seed": seed,
                "sha256_img": _sha256(img_path), "sha256_gt": _sha256(gt_path),
            })
            idx += 1
    manifest = {
        "set_id": set_id, "seed": int(seed),
        "created_at": "deterministic",  # 不写真实时间：让 manifest 内容本身可复现
        "n": len(items), "generator": "gen_eval_set/1",
        "dims": {"bases": len(bases), "patterns": [list(c) for c in combos]},
        "items": items, "notes": notes,
    }
    with open(os.path.join(out_dir, set_id, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    return manifest


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="真实底图评测集生成器")
    ap.add_argument("--out", default="var/evalset")
    ap.add_argument("--set", default="realA")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--limit", type=int, default=48)
    return ap.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    m = generate(args.out, args.set, args.seed, args.limit)
    kinds: Dict[str, int] = {}
    for it in m["items"]:
        kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
    print("评测集 %s：%d 张 %s（out=%s）" % (m["set_id"], m["n"], kinds, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
