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
               passes: int, area_key: str, seed: int, case_id: str,
               n_regions: int = 1) -> Dict[str, Any]:
    """粘贴/拼接样例。n_regions>=2 时在图中放多个独立区域（gt 为并集）。"""
    cv2 = _cv2()
    rng = _rng(seed, case_id, transform, qf, passes, area_key, n_regions)
    h, w = int(bgr.shape[0]), int(bgr.shape[1])
    total_ratio = AREA_BUCKETS[area_key]
    ratio = total_ratio / float(max(1, n_regions))   # 多区域时按总占比均分，避免占满整图
    side = max(16, int(round(math.sqrt(ratio * h * w))))
    ph = int(np.clip(side, 16, max(16, min(h, w) // 2)))
    gap = max(8, int(0.02 * min(h, w)))
    canvas = bgr.copy()
    gt = np.zeros((h, w), np.uint8)
    avoid: List[Tuple[int, int, int, int]] = []
    bboxes: List[List[int]] = []
    disps: List[float] = []
    for _ri in range(int(max(1, n_regions))):
        ph_i = int(np.clip(int(round(ph * rng.uniform(0.85, 1.15))), 16, max(16, min(h, w) // 2)))
        pw_i = int(np.clip(int(round(ph_i * rng.uniform(0.85, 1.15))), 16, max(16, min(h, w) // 2)))
        src: Optional[Tuple[int, int]] = None
        if kind == "splice":
            # 从 foreign 中取一块同尺寸内容
            fy = int(rng.integers(0, max(1, foreign.shape[0] - ph_i)))
            fx = int(rng.integers(0, max(1, foreign.shape[1] - pw_i)))
            patch = foreign[fy:fy + ph_i, fx:fx + pw_i].copy()
            if patch.shape[0] != ph_i or patch.shape[1] != pw_i:
                patch = cv2.resize(patch, (pw_i, ph_i), interpolation=cv2.INTER_LINEAR)
        else:
            src = _place(rng, h, w, ph_i, pw_i, avoid, gap)
            if src is None:
                raise RuntimeError("源区放置失败")
            patch = bgr[src[0]:src[0] + ph_i, src[1]:src[1] + pw_i].copy()
        tf, msk = _transform_patch(patch, transform)
        dst_avoid = avoid + ([(src[0], src[1], ph_i, pw_i)] if src else [])
        dst = _place(rng, h, w, ph_i, pw_i, dst_avoid, gap)
        if dst is None:
            raise RuntimeError("目标区放置失败")
        dy, dx = dst
        # 羽化 1px 后按掩膜贴回（gt 用未羽化的硬掩膜，膨胀 1px）
        region = canvas[dy:dy + ph_i, dx:dx + pw_i].astype(np.float32)
        a = msk[..., None]
        canvas[dy:dy + ph_i, dx:dx + pw_i] = np.clip(region * (1.0 - a) + tf.astype(np.float32) * a,
                                                     0, 255).astype(np.uint8)
        if src is not None:
            gt[src[0]:src[0] + ph_i, src[1]:src[1] + pw_i] = 255
        gt[dy:dy + ph_i, dx:dx + pw_i] = np.maximum(gt[dy:dy + ph_i, dx:dx + pw_i],
                                                    (msk > 0.5).astype(np.uint8) * 255)
        avoid.extend([(dy, dx, ph_i, pw_i)])
        if src is not None:
            avoid.append((src[0], src[1], ph_i, pw_i))
        bboxes.append([dx, dy, pw_i, ph_i])
        disps.append(float(np.hypot(dy - (src[0] if src else dy), dx - (src[1] if src else dx))))
    kernel = np.ones((3, 3), np.uint8)
    gt = cv2.dilate(gt, kernel, iterations=1)
    out = _compress(canvas, qf, passes)
    disp = float(np.mean(disps)) if disps else 0.0
    long_side = float(max(h, w))
    proximity = "far" if disp > 0.10 * long_side else ("near" if disp < 0.05 * long_side else "mid")
    params = {
        "kind": kind,
        "base": {"type": "real", "source": os.path.basename(getattr(bgr, "origin", "")) or "data_example"},
        "transform": {"type": transform, "source": "P1/P5 攻击参数区间"},
        "compression": {"qf": int(qf), "passes": int(passes), "jpeg": True, "skipped": False},
        "area": {"bucket": area_key, "target_ratio": total_ratio,
                 "gt_ratio": float(np.count_nonzero(gt)) / float(h * w)},
        "proximity": {"bucket": proximity, "displacement_px": round(disp, 2), "long_side": long_side},
        "regions": {"count": int(max(1, n_regions)), "bboxes": bboxes,
                    "displacements_px": [round(d, 2) for d in disps]},
    }
    return {"image_arr": out, "gt_arr": gt, "params": params}


def _make_removal_case(bgr: np.ndarray, variant: str, qf: int, passes: int, area_key: str,
                       seed: int, case_id: str) -> Dict[str, Any]:
    """移除类样例：抹掉一块内容再补背景，gt=被抹掉区域（CRAF 的 removal 条件用）。

    variant:
      inpaint  cv2.inpaint(TELEA) 从邻域补全（最常见的"消除物体"伪造）
      clone    用邻近背景块覆盖（移除后补背景；同时带自相似痕迹）
      diffuse  区域内高斯模糊（粗劣消除，K6 的 diffuse 项应报）
    """
    cv2 = _cv2()
    rng = _rng(seed, case_id, "removal", variant, qf, passes, area_key)
    h, w = int(bgr.shape[0]), int(bgr.shape[1])
    ratio = AREA_BUCKETS[area_key]
    side = max(16, int(round(math.sqrt(ratio * h * w))))
    ph = int(np.clip(side, 16, max(16, min(h, w) // 3)))
    pw = int(np.clip(int(round(ph * rng.uniform(0.85, 1.15))), 16, max(16, min(h, w) // 3)))
    pos = _place(rng, h, w, ph, pw, [], 0)
    if pos is None:
        raise RuntimeError("移除区放置失败")
    y, x = pos
    canvas = bgr.copy()
    region = canvas[y:y + ph, x:x + pw]
    if variant == "inpaint":
        fill = cv2.inpaint(region, np.full((ph, pw), 255, np.uint8), 7, cv2.INPAINT_TELEA)
    elif variant == "clone":
        oy = y + ph + 8 if y + ph + 8 + ph <= h else max(0, y - ph - 8)
        fill = canvas[oy:oy + ph, x:x + pw].copy()
        if fill.shape[0] != ph or fill.shape[1] != pw:
            raise RuntimeError("clone 取块越界")
        fill = cv2.GaussianBlur(fill, (0, 0), sigmaX=1.2, sigmaY=1.2)
    elif variant == "diffuse":
        fill = cv2.GaussianBlur(region, (0, 0), sigmaX=max(4.0, pw / 6.0),
                                sigmaY=max(4.0, ph / 6.0))
    else:
        raise ValueError("未知 removal variant: %s" % variant)
    canvas[y:y + ph, x:x + pw] = fill
    gt = np.zeros((h, w), np.uint8)
    gt[y:y + ph, x:x + pw] = 255
    gt = cv2.dilate(gt, np.ones((3, 3), np.uint8), iterations=1)
    out = _compress(canvas, qf, passes)
    params = {
        "kind": "removal",
        "base": {"type": "real", "source": os.path.basename(getattr(bgr, "origin", "")) or "data_example"},
        "transform": {"type": "none", "source": "无几何变换（移除类）"},
        "compression": {"qf": int(qf), "passes": int(passes), "jpeg": True, "skipped": False},
        "area": {"bucket": area_key, "target_ratio": ratio,
                 "gt_ratio": float(np.count_nonzero(gt)) / float(h * w)},
        "proximity": {"bucket": "n/a", "displacement_px": 0.0, "long_side": float(max(h, w))},
        "regions": {"count": 1, "bboxes": [[x, y, pw, ph]], "displacements_px": [0.0]},
        "removal": {"variant": variant, "fill": "telea" if variant == "inpaint" else variant},
    }
    return {"image_arr": out, "gt_arr": gt, "params": params}


def generate(out_dir: str = "var/evalset", set_id: str = "realA", seed: int = 42,
             limit: Optional[int] = 48,
             bases_paths: Optional[Sequence[str]] = None,
             max_side: int = 1200) -> Dict[str, Any]:
    """从 4 张真实底图生成评测集（几何变换 × QF/压缩次数 × 面积桶 × 拼接 × 多区域 × 移除）。"""
    cv2 = _cv2()
    from inference.dgcommon.config import load_config

    cfg = load_config(os.path.join(DG_ROOT, "config", "config.yaml"))
    if bases_paths:
        # 显式底图（大分辨率真实照片）：只做尺度归一，保证与 data_example 基线集可比而非同尺寸
        paths = [str(p) for p in bases_paths]
    else:
        root = str(cfg.get("app.legacy_root", ""))
        example = os.path.join(root, "data_example")
        paths = sorted(os.path.join(example, f) for f in os.listdir(example) if f.lower().endswith(".jpg"))
    if not paths:
        raise FileNotFoundError("找不到真实底图: %s" % (bases_paths or example))
    bases: List[np.ndarray] = []
    origins: List[str] = []
    for p in paths:
        img = cv2.imread(p, cv2.IMREAD_COLOR)
        if img is not None:
            if bases_paths:
                # 大图统一缩到 max_side 内（控制单图耗时），过小的图不动
                s = min(1.0, float(max_side) / float(max(img.shape[0], img.shape[1])))
                if s < 1.0:
                    img = cv2.resize(img, (int(round(img.shape[1] * s)), int(round(img.shape[0] * s))))
            else:
                img = cv2.resize(img, (max(320, img.shape[1]), max(320, img.shape[0])))
            bases.append(img)
            origins.append(os.path.basename(p))

    # (kind, transform/variant, qf, passes, area, n_regions)
    patterns = (
        ("copymove", "translate", 95, 1, "medium", 1),
        ("copymove", "translate", 60, 1, "medium", 1),
        ("copymove", "translate", 20, 1, "medium", 1),
        ("copymove", "rot10", 80, 1, "medium", 1),
        ("copymove", "rot30", 80, 2, "medium", 1),
        ("copymove", "scale125", 60, 1, "medium", 1),
        ("copymove", "flip", 80, 1, "medium", 1),
        ("copymove", "translate", 95, 1, "small", 1),
        ("copymove", "translate", 80, 1, "large", 1),
        ("splice", "translate", 60, 1, "medium", 1),
        ("splice", "rot5", 80, 1, "medium", 1),
        ("splice", "translate", 40, 2, "medium", 1),
        # 多区域（此前 multi_region 条件无样本）：2~3 个独立区域
        ("copymove", "translate", 80, 1, "medium", 2),
        ("copymove", "rot10", 60, 1, "medium", 2),
        ("copymove", "translate", 95, 1, "large", 3),
        ("splice", "translate", 80, 1, "medium", 2),
        ("splice", "rot5", 60, 1, "medium", 3),
        ("copymove", "translate", 40, 2, "medium", 2),
        # 移除类（此前 recall_removal 为 nan）：抹掉一块再补背景
        ("removal", "inpaint", 80, 1, "small", 1),
        ("removal", "inpaint", 95, 1, "medium", 1),
        ("removal", "inpaint", 60, 1, "medium", 1),
        ("removal", "clone", 80, 1, "medium", 1),
        ("removal", "diffuse", 80, 1, "large", 1),
        ("removal", "inpaint", 40, 2, "medium", 1),
        # 三次压缩（强压缩条件的上边界）
        ("copymove", "translate", 60, 3, "medium", 1),
        ("splice", "translate", 40, 3, "medium", 1),
    )
    combos: List[Tuple[str, str, int, int, str, int]] = list(patterns)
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
        for (kind, tf, qf, passes, area, n_regions) in combos:
            case_id = "%s-%s" % (kind, tf)
            try:
                if kind == "removal":
                    case = _make_removal_case(bgr, tf, qf, passes, area, seed,
                                              "%s-%d-%d" % (case_id, bi, idx))
                else:
                    case = _make_case(bgr, bases[(bi + 1) % len(bases)], kind, tf, qf, passes,
                                      area, seed, "%s-%d-%d" % (case_id, bi, idx),
                                      n_regions=n_regions)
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
    base_meta = [{"path": os.path.abspath(p).replace("\\", "/"),
                  "shape": [int(b.shape[0]), int(b.shape[1])], "sha256_8": _sha256(p)[:8]}
                 for p, b in zip(paths, bases)]
    manifest = {
        "set_id": set_id, "seed": int(seed),
        "created_at": "deterministic",  # 不写真实时间：让 manifest 内容本身可复现
        "n": len(items), "generator": "gen_eval_set/1",
        "bases": base_meta,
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
    ap.add_argument("--bases", default=None,
                    help="逗号分隔的真实底图路径（默认 data_example 的 4 张）")
    ap.add_argument("--max-side", type=int, default=1200, help="显式底图的最大边长（控制耗时）")
    return ap.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    bases = [p.strip() for p in str(args.bases).split(",") if p.strip()] if args.bases else None
    m = generate(args.out, args.set, args.seed, args.limit, bases_paths=bases, max_side=args.max_side)
    kinds: Dict[str, int] = {}
    for it in m["items"]:
        kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
    print("评测集 %s：%d 张 %s（out=%s）" % (m["set_id"], m["n"], kinds, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
