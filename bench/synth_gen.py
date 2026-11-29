# -*- coding: utf-8 -*-
"""可控合成集生成器（docs/CRAF_DESIGN.md §7.1 全表；bench/synth_gen.py）。

产物：{out_dir}/{set_id}/img/*.png、gt/*.png、manifest.json
- img 为 BGR uint8 PNG（已按 params.compression 做过 JPEG 有损压缩）；
- gt 为 uint8 0/255 掩膜（复制/拼接/重绘类 = 变换后目标区膨胀 2px；移除类 = 被移除区）；
- manifest 顶层 = {set_id, seed, created_at, n, dims, generator, items, notes}，
  每条 = {id, kind, image, gt, params, seed, sha256_img, sha256_gt}。
  items/notes 是规格未给键名的自定附加键（规格只写了"顶层 {...}"与"manifest 每条 {...}"）。

维度（§7.1 全表）：变换（平移/旋转 ±2/5/10/30°/缩放 0.8/1.0/1.25/翻转/组合）、
压缩 QF∈{20,40,60,80,95} 单次/二次/三次、面积（小<1%/中1-5%/大>5%）、
邻近（远>10%长边/近<5%/重叠）、区域数 1/2/3、第四类单区移除（裁剪+补全）、
第五类局部重绘/边界拼接。底图 = 三类程序化纹理库（平滑/纹理/含文字，256²~512²）
+ config.app.legacy_root 下既有 GT 图（存在才用，缺失不报错，各取 1 张）。

**确定性**：随机数只来自 np.random.default_rng(SeedSequence([seed, crc32(set_id), index]))，
同 (seed, set_id, dims) 两次运行每张 img/gt 字节一致、manifest 每条的 sha256 字段一致；
created_at 是真实生成时间，所以 manifest 文件本身不做字节级承诺。
**口径**：本脚本不写任何指标数字，只产数据与参数全量快照（params 里 *_source 标注自定/待标定）。

**§11.4 已知问题（必须遵守）**：底图必须有**空间变化的结构**（低频色场 + 中频纹理），
不能是平稳噪声。平稳噪声下复制区与任意块等距，任何局部方法都不可检，合成集就失去意义。
所以 _base_image 只生成"低频色场 × 中频纹理 × 稀疏边缘/文字"的底图，噪声只做小幅扰动。

用法（DG 根目录）：
    python -m bench.synth_gen --out var/synth --set cfgA --n 1 --seed 42
    python -m bench.synth_gen --out var/synth --set quickA --n 1 --seed 42 --quick
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import os
import sys
import time
import zlib

import numpy as np

__all__ = ["generate", "build_combos", "GENERATOR"]

GENERATOR = "synth_gen/1"
TEXTURE_TYPES = ("smooth", "texture", "text")
TRANSFORMS = ("translate", "rot2", "rot5", "rot10", "rot30",
              "scale0.8", "scale1.0", "scale1.25", "flip", "combo")
PROXIMITY = ("far", "near", "overlap")
AREA_TARGET = {"small": 0.0065, "medium": 0.03, "large": 0.08}
AREA_BOUNDS = {"small": (0.0, 0.01), "medium": (0.01, 0.05), "large": (0.05, 1.0)}
QF_VALUES = (20, 40, 60, 80, 95)
JPEG_PASSES = (1, 2, 3)
# 自定：快速档 12 个代表性组合（规格要求 --quick 只跑 12 个）
QUICK_TAGS = ("A:translate", "A:rot30", "B:20:1", "B:60:2", "B:95:3",
              "C:small", "C:large", "D:near", "D:overlap", "E:3", "F:40", "G:redraw:95")
DEFAULT_DIMS = ((512, 512), (384, 384), (256, 256))
_WORDS = ("CRAF", "DG", "FORENSIC", "2026", "copy", "move", "block",
          "dct", "sift", "jpeg", "image", "splice", "noise", "alpha")

_CV2 = None
_CV2_TRIED = False


def _cv2():
    """函数内 import cv2（缺 cv2 时相关维度降级，不炸生成）。"""
    global _CV2, _CV2_TRIED
    if not _CV2_TRIED:
        _CV2_TRIED = True
        try:
            import cv2  # noqa: F401

            _CV2 = cv2
        except Exception:  # noqa: BLE001
            _CV2 = None
    return _CV2


def _crc(text):
    return int(zlib.crc32(str(text).encode("utf-8")) & 0xFFFFFFFF)


def _rng(seed, set_id, index, salt=0):
    """唯一随机源：同 (seed,set_id,index,salt) 必得同一序列（跨进程稳定）。"""
    entropy = [int(seed), _crc(set_id), int(index), int(salt)]
    return np.random.default_rng(np.random.SeedSequence(entropy))


def _clip_u8(arr):
    return np.clip(arr, 0, 255).astype(np.uint8)


def _normalize_dims(dims):
    if dims is None:
        return [tuple(int(v) for v in pair) for pair in DEFAULT_DIMS]
    out = []
    for item in dims:
        if isinstance(item, int):
            out.append((int(item), int(item)))
        else:
            vals = list(item)
            if len(vals) == 1:
                out.append((int(vals[0]), int(vals[0])))
            elif len(vals) >= 2:
                out.append((int(vals[0]), int(vals[1])))
    if not out:
        raise ValueError("dims 不能为空（形如 [(512,512),(256,256)]）")
    return out


# ---------------------------------------------------------------------------
# 底图：低频色场 + 中频纹理（§11.4：绝不用平稳噪声当底图）
# ---------------------------------------------------------------------------
def _uv(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return xx / float(max(1, w - 1)), yy / float(max(1, h - 1))


def _low_field(u, v, rng):
    """低频色场：数个跨图周期的正弦 + 线性渐变（空间变化，非平稳）。"""
    f = (0.50 * np.sin(2 * np.pi * (1.1 * u + 0.7 * v) + float(rng.uniform(0, 2 * np.pi)))
         + 0.35 * np.sin(2 * np.pi * (0.6 * u - 1.2 * v) + float(rng.uniform(0, 2 * np.pi)))
         + 0.45 * (0.15 + 0.85 * u) - 0.20 * v)
    return f


def _mid_texture(u, v, w, h, rng):
    """中频纹理：周期 12~40px 的正弦格 + 幅度被低频场调制（仍非平稳）。"""
    px = float(rng.uniform(12.0, 22.0))
    py = float(rng.uniform(12.0, 22.0))
    p1 = float(rng.uniform(0, 2 * np.pi))
    p2 = float(rng.uniform(0, 2 * np.pi))
    tex = (0.55 * np.sin(2 * np.pi * (w / px) * u + p1)
           * np.cos(2 * np.pi * (h / py) * v + p2)
           + 0.30 * np.sin(2 * np.pi * (w / (2.0 * px)) * (u + v) + p2))
    mod = 0.55 + 0.45 * np.sin(2 * np.pi * (0.8 * u + 0.5 * v) + p1)
    return tex * mod


def _draw_rect(img, x, y, rw, rh, color, alpha=1.0):
    h, w = img.shape[:2]
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(w, int(x + rw)), min(h, int(y + rh))
    if x1 <= x0 or y1 <= y0:
        return
    if alpha >= 1.0:
        img[y0:y1, x0:x1] = color
    else:
        img[y0:y1, x0:x1] = (img[y0:y1, x0:x1].astype(np.float32) * (1 - alpha)
                            + np.asarray(color, np.float32) * alpha).astype(np.uint8)


def _draw_text(img, rng):
    """含文字类：cv2.putText；无 cv2 时用短线段阵列模拟笔画。"""
    h, w = img.shape[:2]
    cv2 = _cv2()
    words = [_WORDS[int(rng.integers(0, len(_WORDS)))] for _ in range(3)]
    if cv2 is not None:
        for k, word in enumerate(words):
            scale = float(rng.uniform(0.45, 1.1)) * max(0.6, min(w, h) / 384.0)
            thick = max(1, int(round(scale * 2)))
            x = int(rng.integers(4, max(5, w // 2)))
            y = int(rng.integers(max(20, h // 4), max(21, h - 8)))
            color = int(rng.integers(20, 90))
            cv2.putText(img, word, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale,
                        (color, color, color), thick, cv2.LINE_AA)
        return img
    # 无 cv2：画 3~4 行短横线（确定性"文字纹理"）
    for k in range(3):
        y = int(h * (0.25 + 0.2 * k))
        x = int(w * (0.10 + 0.05 * rng.uniform(0, 1)))
        length = int(w * (0.25 + 0.25 * rng.uniform(0, 1)))
        for j in range(4):
            _draw_rect(img, x + j * (length // 4), y, max(2, length // 6), 3, (45, 45, 45))
    return img


def _base_image(kind, w, h, rng):
    """确定性的结构化底图（BGR uint8）。三类：平滑 / 纹理 / 含文字。"""
    u, v = _uv(w, h)
    low = _low_field(u, v, rng)
    mid = _mid_texture(u, v, w, h, rng)
    shape = (h, w)
    if kind == "smooth":
        amp = 70.0
        base = 105.0 + amp * low + 10.0 * mid + rng.normal(0.0, 1.2, shape)
        rgb = np.stack([base * 0.97 + 6.0, base * 0.99 + 3.0, base + 1.0], axis=-1)
        return _clip_u8(rgb)
    elif kind == "texture":
        amp = 55.0
        # 细节层：SIFT 在 contrast=0.1 下需要**像素级**细节（低频场/中频正弦不够），
        # 但幅值不能大到破坏"复制区与原区逐像素一致"（否则 DLF 前提不成立）。σ=8 为折中（自定）。
        base = (100.0 + amp * low + 42.0 * mid + rng.normal(0.0, 2.5, shape)
                + rng.normal(0.0, 8.0, shape))
        rgb = np.stack([base * 0.92 + 10.0, base + 4.0, base * 1.02 - 4.0], axis=-1)
        # 稀疏边缘/块：给 SIFT 与块级方法可用的强结构（仍是空间局部，不是平稳噪声）
        img = _clip_u8(rgb)
        n_edge = int(rng.integers(4, 8))
        drawing = _clip_u8(rgb)
        for _ in range(n_edge):
            x = int(rng.integers(0, max(1, w - 2)))
            y = int(rng.integers(0, max(1, h - 2)))
            rw = int(rng.integers(6, max(7, w // 4)))
            rh = int(rng.integers(2, 5))
            shade = int(rng.integers(30, 110))
            _draw_rect(drawing, x, y, rw, rh, (shade, shade + 6, min(255, shade + 12)))
            _draw_rect(drawing, x, y, max(2, rw // 6), rh + 2, (250, 250, 245))
        return drawing
    else:  # text
        amp = 50.0
        # 同 texture：补像素级细节层，否则 contrast=0.1 下关键点过少（自定 σ=6）
        base = (120.0 + amp * low + 26.0 * mid + rng.normal(0.0, 2.0, shape)
                + rng.normal(0.0, 6.0, shape))
        rgb = np.stack([base * 0.95 + 8.0, base * 0.97 + 6.0, base * 0.94 + 14.0], axis=-1)
        return _draw_text(_clip_u8(rgb), rng)


def _read_bgr(path):
    cv2 = _cv2()
    if cv2 is not None:
        img = cv2.imread(path, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("无法读取底图：%s" % path)
        return img
    from PIL import Image

    rgb = np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)
    return rgb[:, :, ::-1].copy()


def _resize_bgr(img, w, h):
    cv2 = _cv2()
    if cv2 is not None:
        if img.shape[0] == h and img.shape[1] == w:
            return img.copy()
        return cv2.resize(img, (int(w), int(h)), interpolation=cv2.INTER_AREA)
    from PIL import Image

    return np.asarray(Image.fromarray(img[:, :, ::-1]).resize((int(w), int(h)), Image.BICUBIC),
                      dtype=np.uint8)[:, :, ::-1].copy()


def _legacy_pairs(cfg):
    """config.app.legacy_root 下既有 <stem>.jpg + <stem>_gt.png 对（存在才用，缺失返回 []）。"""
    try:
        if cfg is None:
            return []
        root = cfg.get("app.legacy_root")
    except Exception:  # noqa: BLE001
        return []
    if not root or not os.path.isdir(str(root)):
        return []
    pairs = []
    for dirpath, _dirnames, files in os.walk(str(root)):
        by_name = {name.lower(): name for name in files}
        for name in sorted(files):
            low = name.lower()
            if not low.endswith((".jpg", ".jpeg", ".png")) or low.endswith("_gt.png"):
                continue
            stem = os.path.splitext(name)[0]
            gt_name = by_name.get((stem + "_gt.png").lower())
            if gt_name:
                pairs.append((os.path.join(dirpath, name), os.path.join(dirpath, gt_name)))
    pairs.sort()
    return pairs


def _load_config(required=False):
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if root not in sys.path:
            sys.path.insert(0, root)
        from inference.dgcommon.config import load_config

        return load_config()
    except Exception:  # noqa: BLE001
        if required:
            raise
        return None


def _build_library(dims, seed, set_id):
    """底图库：三类程序化纹理 × 各尺寸 + legacy GT 底图（有则各 1 张）。"""
    lib = []
    for di, (w, h) in enumerate(dims):
        for ti, kind in enumerate(TEXTURE_TYPES):
            rng = _rng(seed, set_id, 9000 + di, 100 + ti)
            lib.append({"type": kind, "dims": (int(w), int(h)),
                        "image": _base_image(kind, int(w), int(h), rng),
                        "source": "procedural"})
    notes = []
    cfg = _load_config()
    pairs = _legacy_pairs(cfg)
    if not pairs:
        notes.append("legacy_root 下无 GT 底图（或配置不可读）：只用程序化纹理库（不报错）")
    w0, h0 = dims[0]
    for k, (img_path, _gt_path) in enumerate(pairs[:4]):
        try:
            image = _resize_bgr(_read_bgr(img_path), w0, h0)
        except Exception as exc:  # noqa: BLE001
            notes.append("legacy 底图不可读，跳过：%s（%s）" % (img_path, exc))
            continue
        lib.append({"type": "legacy", "dims": (int(w0), int(h0)), "image": image,
                    "source": os.path.basename(img_path)})
    return lib, notes


# ---------------------------------------------------------------------------
# 几何/掩膜助手
# ---------------------------------------------------------------------------
def _dilate(mask, radius=2):
    """numpy 圆形膨胀（cv2 可用时走 cv2，保持 2px 内切圆口径一致）。"""
    m = np.asarray(mask, dtype=bool)
    if radius <= 0:
        return m.copy()
    cv2 = _cv2()
    if cv2 is not None:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
        return cv2.dilate(m.astype(np.uint8), kernel) > 0
    out = m.copy()
    h, w = m.shape
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dy * dy + dx * dx > radius * radius:
                continue
            ys0, ys1 = max(0, dy), min(h, h + dy)
            xs0, xs1 = max(0, dx), min(w, w + dx)
            out[ys0:ys1, xs0:xs1] |= m[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return out


def _blur(mask_f, radius=1.0):
    cv2 = _cv2()
    if cv2 is None:
        return mask_f
    return cv2.GaussianBlur(np.asarray(mask_f, np.float32), (0, 0), float(radius))


def _affine(angle_deg, scale, flip):
    a = math.radians(float(angle_deg))
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]], np.float64)
    sc = np.diag([float(scale), float(scale)])
    fl = np.array([[-1.0, 0.0], [0.0, 1.0]]) if flip else np.eye(2)
    return rot @ sc @ fl


def _transform_spec(name, rng):
    """变换维度 → (angle, scale, flip)。"""
    if name == "translate":
        return 0.0, 1.0, False
    if name == "rot2":
        return float(rng.choice([-2.0, 2.0])), 1.0, False
    if name == "rot5":
        return float(rng.choice([-5.0, 5.0])), 1.0, False
    if name == "rot10":
        return float(rng.choice([-10.0, 10.0])), 1.0, False
    if name == "rot30":
        return float(rng.choice([-30.0, 30.0])), 1.0, False
    if name == "scale0.8":
        return 0.0, 0.8, False
    if name == "scale1.0":
        return 0.0, 1.0, False
    if name == "scale1.25":
        return 0.0, 1.25, False
    if name == "flip":
        return 0.0, 1.0, True
    # combo：旋转 + 缩放 + 翻转组合
    return (float(rng.choice([-10.0, -5.0, 5.0, 10.0])),
            float(rng.choice([0.8, 1.25])),
            bool(rng.integers(0, 2)))


def _dilated_rotated_area(sw, sh, angle_deg, dilate_px=2):
    """(sw×sh 矩形按 angle 旋转后膨胀 dilate_px) 的像素面积，用于面积口径反解块尺寸。"""
    cv2 = _cv2()
    if cv2 is None:
        return float(_dilate(np.ones((sh, sw), bool), dilate_px).sum())
    diag = int(math.ceil(math.hypot(sw, sh))) + 4
    canvas = np.zeros((diag, diag), np.float32)
    y0 = (diag - sh) // 2
    x0 = (diag - sw) // 2
    canvas[y0:y0 + sh, x0:x0 + sw] = 1.0
    if abs(float(angle_deg)) > 1e-9:
        M = cv2.getRotationMatrix2D((diag / 2.0, diag / 2.0), float(angle_deg), 1.0)
        canvas = cv2.warpAffine(canvas, M, (diag, diag), flags=cv2.INTER_LINEAR)
    return float(_dilate(canvas > 0.5, dilate_px).sum())


def _patch_size(target_px, aspect, dilate_px=2, angle_deg=0.0):
    """选源块尺寸，使"变换后目标区膨胀 2px"的面积 ≈ target_px（面积口径与 GT 一致）。"""
    aspect = float(min(1.8, max(0.55, aspect)))
    side0 = math.sqrt(float(target_px) / aspect)
    best = None
    for k in np.linspace(0.55, 1.45, 19):
        side = max(5.0, side0 * float(k))
        sw = max(4, int(round(side * aspect)))
        sh = max(4, int(round(side / aspect)))
        area = _dilated_rotated_area(sw, sh, angle_deg, dilate_px)
        err = abs(area - float(target_px))
        if best is None or err < best[0]:
            best = (err, sw, sh)
    return best[1], best[2]


def _warp_paste(canvas, patch, dst_center, angle, scale, flip, feather=1.0):
    """把源块按 (翻转→缩放→旋转) 贴回画布；返回 (新画布, GT 片段 bool, bbox)。"""
    cv2 = _cv2()
    h, w = canvas.shape[:2]
    ph, pw = patch.shape[:2]
    if cv2 is None:
        # 无 cv2：降级为平移贴回（等价于 transform=translate）
        x0 = int(round(dst_center[0] - pw / 2.0))
        y0 = int(round(dst_center[1] - ph / 2.0))
        x0 = int(min(max(0, x0), max(0, w - pw)))
        y0 = int(min(max(0, y0), max(0, h - ph)))
        out = canvas.copy()
        out[y0:y0 + ph, x0:x0 + pw] = patch
        gt = np.zeros((h, w), bool)
        gt[y0:y0 + ph, x0:x0 + pw] = True
        return out, gt, [x0, y0, int(pw), int(ph)]
    A = _affine(angle, scale, flip)
    t = np.asarray(dst_center, np.float64) - A @ np.array([pw / 2.0, ph / 2.0])
    M = np.hstack([A, t.reshape(2, 1)]).astype(np.float32)
    warped = cv2.warpAffine(patch, M, (w, h), flags=cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    valid = cv2.warpAffine(np.ones((ph, pw), np.float32), M, (w, h),
                           flags=cv2.INTER_LINEAR, borderValue=0.0) > 0.5
    if not valid.any():
        return canvas.copy(), np.zeros((h, w), bool), [0, 0, 0, 0]
    corners = np.array([[0, 0], [pw, 0], [pw, ph], [0, ph]], np.float64) @ A.T + t
    bx0 = max(0, int(math.floor(corners[:, 0].min())) - 1)
    by0 = max(0, int(math.floor(corners[:, 1].min())) - 1)
    bx1 = min(w, int(math.ceil(corners[:, 0].max())) + 1)
    by1 = min(h, int(math.ceil(corners[:, 1].max())) + 1)
    alpha = _blur(valid.astype(np.float32), feather) if feather > 0 else valid.astype(np.float32)
    alpha = np.clip(alpha, 0.0, 1.0)
    out = canvas.astype(np.float32)
    sub_out = out[by0:by1, bx0:bx1]
    sub_warp = warped[by0:by1, bx0:bx1].astype(np.float32)
    sub_valid = valid[by0:by1, bx0:bx1]
    sub_alpha = alpha[by0:by1, bx0:bx1][..., None]
    # 有效区外保持原图（避免黑边光晕）
    filled = np.where(sub_valid[..., None], sub_warp, sub_out)
    out[by0:by1, bx0:bx1] = sub_out * (1.0 - sub_alpha) + filled * sub_alpha
    gt = _dilate(valid, 2)
    return _clip_u8(out), gt, [bx0, by0, int(bx1 - bx0), int(by1 - by0)]


def _place_target(rng, w, h, rw, rh, others):
    """在安全边距内选目标中心，尽量与已有目标不重叠。"""
    mx = max(2.0, rw / 2.0 + 2.0)
    my = max(2.0, rh / 2.0 + 2.0)
    x0, x1 = mx, max(mx + 1, w - mx)
    y0, y1 = my, max(my + 1, h - my)
    best = None
    for _ in range(24):
        cx = float(rng.uniform(x0, x1))
        cy = float(rng.uniform(y0, y1))
        sep = min([math.hypot(cx - ox, cy - oy) for ox, oy in others], default=1e9)
        if best is None or sep > best[0]:
            best = (sep, cx, cy)
        if sep >= 1.05 * max(rw, rh) + 0.5 * min(rw, rh) or not others:
            break
    return int(round(best[1])), int(round(best[2]))


def _place_source(rng, w, h, sw, sh, dst_center, proximity, patch_diag, long_side):
    """按邻近维度放源块中心；返回 (src_center, displacement_px)。"""
    mx = max(1.0, sw / 2.0)
    my = max(1.0, sh / 2.0)
    if proximity == "far":
        lo, hi = 0.12 * long_side, 0.34 * long_side
    elif proximity == "near":
        lo, hi = max(2.0, 0.010 * long_side), max(3.0, 0.045 * long_side)
    else:  # overlap
        lo, hi = 0.15 * patch_diag, 0.55 * patch_diag
    best = None
    for _ in range(20):
        d = float(rng.uniform(lo, hi))
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        cx = dst_center[0] + d * math.cos(ang)
        cy = dst_center[1] + d * math.sin(ang)
        cx = int(round(min(max(mx, cx), max(mx, w - mx))))
        cy = int(round(min(max(my, cy), max(my, h - my))))
        actual = math.hypot(cx - dst_center[0], cy - dst_center[1])
        if best is None or abs(actual - min(max(d, lo), hi)) < abs(best[0] - min(max(d, lo), hi)):
            best = (actual, cx, cy)
        if proximity == "far" and actual >= lo:
            break
        if proximity == "near" and actual <= hi:
            break
        if proximity == "overlap" and actual <= hi:
            break
    return (int(best[1]), int(best[2])), float(best[0])


def _crop_patch(image, cx, cy, sw, sh):
    """以中心裁剪块，中心已保证块在界内（不足则平移中心）。"""
    h, w = image.shape[:2]
    sw = int(min(sw, w))
    sh = int(min(sh, h))
    x0 = int(min(max(0, cx - sw // 2), w - sw))
    y0 = int(min(max(0, cy - sh // 2), h - sh))
    return image[y0:y0 + sh, x0:x0 + sw].copy(), x0, y0


# ---------------------------------------------------------------------------
# 五种篡改
# ---------------------------------------------------------------------------
def _add_copy_region(image, foreign, dst_center, src_center, transformed_w, transformed_h,
                     angle, scale, flip, feather):
    """按"变换后尺寸"反推源块尺寸，取块后变换贴回。"""
    s = max(1e-3, float(scale))
    sw = max(4, int(round(transformed_w / s)))
    sh = max(4, int(round(transformed_h / s)))
    patch, _x0, _y0 = _crop_patch(foreign, src_center[0], src_center[1], sw, sh)
    out, gt, bbox = _warp_paste(image, patch, dst_center, angle, scale, flip, feather)
    return out, gt, bbox, (sw, sh)


def _remove_region(image, rect, rng):
    """第四类：单区裁剪 + 补全（cv2.inpaint；无 cv2 时邻域模糊填充）。"""
    x, y, rw, rh = [int(v) for v in rect]
    h, w = image.shape[:2]
    x = max(0, min(x, w - 2))
    y = max(0, min(y, h - 2))
    rw = max(2, min(rw, w - x))
    rh = max(2, min(rh, h - y))
    mask = np.zeros((h, w), np.uint8)
    mask[y:y + rh, x:x + rw] = 255
    cv2 = _cv2()
    if cv2 is not None:
        out = cv2.inpaint(image, mask, 3, cv2.INPAINT_TELEA)
        note = "cv2.inpaint(TELEA, r=3)"
    else:
        out = image.copy()
        pad = 6
        sy0 = max(0, y - (rh + pad))
        sy1 = max(0, sy0)
        patch = image[sy1:sy1 + rh, x:x + rw].copy()
        if patch.shape[:2] != (rh, rw):
            patch = image[y:y + rh, max(0, x - rw):max(0, x - rw) + rw].copy()
        if patch.shape[:2] != (rh, rw):
            patch = np.full((rh, rw, 3), int(image.mean()), np.uint8)
        out[y:y + rh, x:x + rw] = patch
        note = "无 cv2：邻域拷贝填充（降级）"
    gt = np.zeros((h, w), bool)
    gt[y:y + rh, x:x + rw] = True
    return out, gt, [x, y, rw, rh], note


def _redraw_region(image, rect, rng, foreign):
    """第五类 a：局部重绘（取异地/异图内容，缩放+模糊后羽化贴入）。"""
    x, y, rw, rh = [int(v) for v in rect]
    h, w = image.shape[:2]
    src_center = (int(rng.integers(0, w)), int(rng.integers(0, h)))
    sw = max(4, int(round(rw / 0.8)))
    sh = max(4, int(round(rh / 0.8)))
    patch, _x0, _y0 = _crop_patch(foreign, src_center[0], src_center[1], sw, sh)
    cv2 = _cv2()
    if cv2 is not None:
        patch = cv2.GaussianBlur(patch, (0, 0), 2.0)
    out, gt, bbox = _warp_paste(image, patch, (x + rw // 2, y + rh // 2), 0.0, 0.8, False, 2.0)
    # GT 用目标矩形（重绘区本身），而不是变换后的有效区
    gt = np.zeros((h, w), bool)
    gt[y:y + rh, x:x + rw] = True
    return out, gt, [x, y, rw, rh], "warp0.8+blur+feather"


def _boundary_splice(image, rect, rng, foreign):
    """第五类 b：边界拼接（目标块贴齐图像边界、无羽化硬边，制造边界不连续）。

    面积口径：只贴目标尺寸的块（不是整条边带），GT 面积才与 params.area 一致。
    """
    h, w = image.shape[:2]
    rw = max(8, min(int(rect[2]), w))
    rh = max(8, min(int(rect[3]), h))
    side = int(rng.integers(0, 4))
    if side == 0:
        x, y = 0, int(rect[1])
    elif side == 1:
        x, y = w - rw, int(rect[1])
    elif side == 2:
        x, y = int(rect[0]), 0
    else:
        x, y = int(rect[0]), h - rh
    y = max(0, min(y, h - rh))
    x = max(0, min(x, w - rw))
    rect = [x, y, rw, rh]
    x, y, rw, rh = [int(v) for v in rect]
    src_center = (int(rng.integers(0, max(1, foreign.shape[1]))),
                  int(rng.integers(0, max(1, foreign.shape[0]))))
    patch, _x0, _y0 = _crop_patch(foreign, src_center[0], src_center[1], rw, rh)
    out = image.copy()
    out[y:y + rh, x:x + rw] = _resize_bgr(patch, rw, rh)
    gt = np.zeros((h, w), bool)
    gt[y:y + rh, x:x + rw] = True
    return out, gt, [x, y, rw, rh], "hard_boundary"


# ---------------------------------------------------------------------------
# 组合表（§7.1 全表；quick 取固定 12 个代表）
# ---------------------------------------------------------------------------
def _combo(kind, transform, qf, passes, area, proximity, regions, method, tag):
    return {"kind": kind, "transform": transform, "qf": int(qf), "passes": int(passes),
            "area": area, "proximity": proximity, "regions": int(regions),
            "method": method, "tag": tag, "legacy_index": None}


def build_combos(quick=False):
    """返回维度组合表；quick=True 时只返回 12 个代表性组合（标签与 QUICK_TAGS 对齐）。"""
    combos = []
    # A. 变换维度：两类（复制/拼接）× 10 变换
    for kind in ("copymove", "splice"):
        for tr in TRANSFORMS:
            combos.append(_combo(kind, tr, 95, 1, "medium", "far", 1, "warp", "A:%s" % tr))
    # B. 压缩维度：QF × 单次/二次/三次
    for qf in QF_VALUES:
        for passes in JPEG_PASSES:
            kind = "copymove" if passes < 3 else "splice"
            combos.append(_combo(kind, "translate", qf, passes, "medium", "far", 1,
                                 "warp", "B:%d:%d" % (qf, passes)))
    # C. 面积维度
    for area in AREA_TARGET:
        combos.append(_combo("copymove", "translate", 95, 1, area, "far", 1, "warp", "C:%s" % area))
    # D. 邻近维度
    for prox in PROXIMITY:
        combos.append(_combo("copymove", "rot5", 95, 1, "medium", prox, 1, "warp", "D:%s" % prox))
    # E. 区域数维度
    for n in (1, 2, 3):
        combos.append(_combo("copymove", "rot10", 95, 1, "medium", "far", n, "warp", "E:%d" % n))
    # F. 第四类：单区移除（裁剪+补全）
    for qf in (40, 80, 95):
        combos.append(_combo("removal", "none", qf, 1, "medium", "n/a", 1,
                             "crop_inpaint", "F:%d" % qf))
    # G. 第五类：局部重绘 / 边界拼接
    for method in ("redraw", "boundary_splice"):
        for qf in (60, 95):
            combos.append(_combo("generative", "none", qf, 1, "medium", "n/a", 1,
                                 method, "G:%s:%d" % (method, qf)))
    if quick:
        by_tag = {c["tag"]: c for c in combos}
        picked = []
        for tag in QUICK_TAGS:
            if tag not in by_tag:
                raise ValueError("quick 组合标签缺失：%s" % tag)
            picked.append(dict(by_tag[tag]))
        return picked
    return combos


# ---------------------------------------------------------------------------
# 单图生成
# ---------------------------------------------------------------------------
def _compress(image, qf, passes):
    """JPEG 有损压缩 passes 遍（写盘前做；无 cv2 则跳过）。"""
    cv2 = _cv2()
    if cv2 is None:
        return image, {"qf": int(qf), "passes": int(passes), "jpeg": False,
                       "skipped": True, "note": "cv2 缺失：跳过压缩维度（保留原图）"}
    out = image
    params = [cv2.IMWRITE_JPEG_QUALITY, int(qf)]
    for _ in range(int(passes)):
        ok, buf = cv2.imencode(".jpg", out, params)
        if not ok:
            return image, {"qf": int(qf), "passes": int(passes), "jpeg": False,
                           "skipped": True, "note": "cv2.imencode 失败：跳过压缩维度"}
        out = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    return out, {"qf": int(qf), "passes": int(passes), "jpeg": True, "skipped": False, "note": ""}


def _make_entry(combo, dims, base, foreign, seed, set_id, index, rep):
    w, h = int(dims[0]), int(dims[1])
    rng = _rng(seed, set_id, index, 1000 + rep)
    image = base["image"].copy()
    gt = np.zeros((h, w), bool)
    regions = []
    actual_disp = 0.0
    is_geom = combo["kind"] in ("copymove", "splice")
    angle, scale, flip = _transform_spec(combo["transform"], rng) if is_geom else (0.0, 1.0, False)

    if is_geom:
        n = max(1, int(combo["regions"]))
        target_total = AREA_TARGET[combo["area"]] * w * h
        aspect = float(rng.uniform(0.85, 1.18))
        trans_w, trans_h = _patch_size(target_total / n, aspect, 2, angle)
        source_img = foreign if combo["kind"] == "splice" else base["image"]
        targets = []
        for _ in range(n):
            rw = int(round(trans_w * scale))
            rh = int(round(trans_h * scale))
            dst = _place_target(rng, w, h, max(4, rw), max(4, rh), targets)
            targets.append(dst)
            src, disp = _place_source(rng, w, h, trans_w, trans_h, dst, combo["proximity"],
                                      math.hypot(trans_w, trans_h), max(w, h))
            actual_disp = max(actual_disp, disp)
            image, g, bbox, _src_size = _add_copy_region(
                image, source_img, dst, src, trans_w, trans_h, angle, scale, flip, 1.5)
            gt |= g
            regions.append([int(v) for v in bbox])
    elif combo["kind"] == "removal":
        target_px = AREA_TARGET[combo["area"]] * w * h
        rw, rh = _patch_size(target_px, float(rng.uniform(0.8, 1.3)), 0)
        cx, cy = _place_target(rng, w, h, rw, rh, [])
        rect = [max(0, cx - rw // 2), max(0, cy - rh // 2), rw, rh]
        image, gt, bbox, note = _remove_region(image, rect, rng)
        combo = dict(combo, method_note=note)
        regions = [bbox]
    else:  # generative
        target_px = AREA_TARGET[combo["area"]] * w * h
        rw, rh = _patch_size(target_px, 1.0, 0)
        cx, cy = _place_target(rng, w, h, rw, rh, [])
        rect = [max(0, cx - rw // 2), max(0, cy - rh // 2), rw, rh]
        if combo["method"] == "redraw":
            image, gt, bbox, note = _redraw_region(image, rect, rng, foreign)
        else:
            image, gt, bbox, note = _boundary_splice(image, rect, rng, foreign)
        combo = dict(combo, method_note=note)
        regions = [bbox]

    area_ratio = float(gt.mean()) if gt.size else 0.0
    bucket = combo["area"]
    compressed, comp = _compress(image, combo["qf"], combo["passes"])
    params = {
        "kind": combo["kind"],
        "base": {"type": base["type"], "source": base["source"], "dims": [w, h]},
        "transform": {"type": combo["transform"],
                      "angle_deg": float(angle), "scale": float(scale), "flip": bool(flip),
                      "source": "P1/P5 攻击参数区间" if combo["transform"] != "none" else "n/a"},
        "compression": comp,
        "area": {"bucket": bucket,
                 "target_ratio": float(AREA_TARGET[bucket]),
                 "gt_ratio": round(area_ratio, 8)},
        "proximity": {"bucket": combo["proximity"],
                      "displacement_px": round(float(actual_disp), 3),
                      "long_side": int(max(w, h))},
        "regions": {"count": len(regions), "bboxes": regions},
        "method": combo["method"],
        "method_note": combo.get("method_note", ""),
    }
    return compressed, gt, params


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------
def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_png(path, arr):
    cv2 = _cv2()
    if cv2 is not None:
        if not cv2.imwrite(path, arr):
            raise ValueError("cv2.imwrite 失败：%s" % path)
        return
    from PIL import Image

    if arr.ndim == 3:
        Image.fromarray(arr[:, :, ::-1]).save(path, format="PNG")
    else:
        Image.fromarray(arr).save(path, format="PNG")


def generate(out_dir="var/synth", set_id="cfgA", n_per_combo=1, seed=42, dims=None,
             quick=False):
    """生成 CRAF §7.1 合成集；返回 {set_id,set_dir,manifest,n,elapsed_s,counts,notes,quick}。

    确定性：同 (seed,set_id,dims,quick) 两次运行，每张 img/gt 字节一致、
    manifest 每条的 sha256 字段一致（created_at 是真实时间，manifest 文件不做字节级承诺）。
    """
    t_all = time.perf_counter()
    set_id = str(set_id)
    n_per_combo = int(n_per_combo)
    if n_per_combo < 1:
        raise ValueError("n_per_combo 必须 >= 1")
    dims_list = _normalize_dims(dims)
    set_dir = os.path.join(os.path.abspath(out_dir), set_id)
    img_dir = os.path.join(set_dir, "img")
    gt_dir = os.path.join(set_dir, "gt")
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(gt_dir, exist_ok=True)

    library, notes = _build_library(dims_list, seed, set_id)
    combos = build_combos(quick=quick)
    items = []
    counts = {}
    for idx, combo in enumerate(combos):
        base = library[idx % len(library)]
        if combo["area"] == "small":
            # 小面积桶优先用最大底图（膨胀 2px 在小图上占面积比例过高）
            biggest = max(range(len(library)), key=lambda k: library[k]["dims"][0] * library[k]["dims"][1])
            base = library[biggest]
        kind = combo["kind"]
        counts[kind] = counts.get(kind, 0)
        for rep in range(n_per_combo):
            # 拼接类需要另一张不同纹理类型的底图
            other = library[(idx + 1) % len(library)]
            if other["type"] == base["type"] and len(library) > 1:
                for cand in library:
                    if cand["type"] != base["type"]:
                        other = cand
                        break
            image, gt, params = _make_entry(combo, base["dims"], base, other["image"],
                                            seed, set_id, idx, rep)
            entry_id = "%s-%04d-%02d" % (kind, idx, rep)
            image_rel = "img/%s.png" % entry_id
            gt_rel = "gt/%s.png" % entry_id
            image_path = os.path.join(set_dir, image_rel)
            gt_path = os.path.join(set_dir, gt_rel)
            _write_png(image_path, np.ascontiguousarray(image))
            _write_png(gt_path, np.ascontiguousarray((gt.astype(np.uint8) * 255)))
            params = dict(params)
            params["seed"] = int(_rng(seed, set_id, idx, 1000 + rep).integers(0, 2 ** 31 - 1))
            items.append({
                "id": entry_id,
                "kind": kind,
                "image": image_rel,
                "gt": gt_rel,
                "params": params,
                "seed": int(params["seed"]),
                "sha256_img": _sha256_file(image_path),
                "sha256_gt": _sha256_file(gt_path),
            })
            counts[kind] = counts.get(kind, 0) + 1

    if not items:
        notes.append("组合表为空，未生成任何图")
    manifest = {
        "set_id": set_id,
        "seed": int(seed),
        "created_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "n": len(items),
        "dims": [[int(w), int(h)] for (w, h) in dims_list],
        "generator": GENERATOR,
        "items": items,
        "notes": notes,
    }
    manifest_path = os.path.join(set_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
    elapsed = time.perf_counter() - t_all
    return {"set_id": set_id, "set_dir": set_dir, "manifest": manifest_path,
            "n": len(items), "elapsed_s": round(elapsed, 3), "counts": counts,
            "notes": notes, "quick": bool(quick)}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="CRAF §7.1 可控合成集生成器（synth_gen/1）")
    parser.add_argument("--out", default="var/synth", help="输出根目录（默认 var/synth）")
    parser.add_argument("--set", dest="set_id", default="cfgA", help="集合 id（输出到 <out>/<set>）")
    parser.add_argument("--n", type=int, default=1, help="每变量组合张数（默认 1）")
    parser.add_argument("--seed", type=int, default=42, help="随机种子（默认 42）")
    parser.add_argument("--dims", default=None,
                        help="底图尺寸，逗号分隔，如 512x512,384x384（默认 512/384/256）")
    parser.add_argument("--quick", action="store_true", help="只跑 12 个代表性组合")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    dims = None
    if args.dims:
        dims = []
        for part in args.dims.split(","):
            part = part.strip().lower()
            if not part:
                continue
            if "x" in part:
                w, h = part.split("x", 1)
                dims.append((int(w), int(h)))
            else:
                dims.append(int(part))
    try:
        result = generate(args.out, args.set_id, args.n, args.seed, dims, quick=args.quick)
    except ValueError as exc:
        print("参数/数据错误：%s" % exc)
        return 2
    print("已生成 %d 张（set=%s，quick=%s）→ %s"
          % (result["n"], result["set_id"], result["quick"], result["set_dir"]))
    print("manifest → %s" % result["manifest"])
    print("耗时 %.2fs；分布 %s" % (result["elapsed_s"], json.dumps(result["counts"], ensure_ascii=False)))
    for note in result["notes"]:
        print("note: %s" % note)
    print("确定性：同 (seed,set_id,dims) 两次运行每张 img/gt 的 sha256 一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
