"""L3 判据：文档版式一致性（整页替换 / 贴结论行 / 改金额）。

思路（自定，无 OCR、无模型）：真实单据是"同一次成像"产生的，所以**同一张图内**的
墨迹密度、笔画粗细、边缘锐度、表格线间距都服从同一分布；被粘贴/重绘的区域来自另一
次成像或另一套渲染，在这几项上会离群。做法：

1) 二值化取墨迹（暗像素），按 32×32 瓦片统计三个特征：
   - `ink`：墨迹密度；
   - `sharp`：墨迹邻域拉普拉斯能量 / 墨迹数（锐度，反映重采样与抗锯齿差异）；
   - `stroke`：距离变换在墨迹上的均值（笔画半宽）；
2) 对每个特征做**稳健标准化**（中位数 / MAD），得到瓦片离群度；
3) 综合离群度取分位（默认 90%）作为判据分；空间后验取综合离群度图。

边界：
- 只对**有版式的扫描/翻拍材料**成立；自然照片、纯色块图像直接 `skipped`；
- 整页替换若整张都来自另一次成像，瓦片会"整体一致地偏移"，此时 `ink/sharp` 的**绝对水平**
  也可能偏（本判据只看图内相对离群，故整页替换的检出依赖版式与表格线仍保持）；
- 需按材料类型标定（票据 vs 报告 vs 证件）；未标定前 report_only。
"""
from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from .base import PredicateOut, clip01
from .util import to_gray_f32

__all__ = ["analyze"]

APPLICABLE_TO = "document"
TILE = 32


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _robust_z(x: np.ndarray) -> np.ndarray:
    x = np.nan_to_num(np.asarray(x, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    med = float(np.median(x))
    mad = float(np.median(np.abs(x - med))) * 1.4826
    return (x - med) / max(mad, 1e-6)


def _detrend(zmap: np.ndarray, radius: int = 2) -> np.ndarray:
    """去掉瓦片场里的**低频趋势**，只留局部异常。

    用**比值**（log 差）而非减法：整页旋转/缩放/均匀压缩造成的差异是乘性的，取比值可消掉；
    粘贴区域来自另一次渲染，比值会显著偏离 1。
    """
    a = np.asarray(zmap, dtype=np.float64)
    r = max(1, int(radius))
    pad = np.pad(a, r, mode="edge")
    ii = np.pad(pad.cumsum(0).cumsum(1), ((1, 0), (1, 0)), mode="constant")
    k = 2 * r + 1
    h, w = a.shape
    y0 = np.arange(h)
    x0 = np.arange(w)
    s = ii[y0 + k][:, x0 + k] - ii[y0][:, x0 + k] - ii[y0 + k][:, x0] + ii[y0][:, x0]
    low = s / float(k * k)
    return np.abs(np.log((a + 1e-3) / (low + 1e-3)))


def _tile_features(gray8: np.ndarray, tile: int) -> dict:
    h, w = gray8.shape
    ny, nx = h // tile, w // tile
    if ny < 3 or nx < 3:
        raise ValueError("图像太小，无法按 %d px 分瓦片" % tile)
    ink = (gray8 < 128).astype(np.float32)
    lap = np.abs(cv2.Laplacian(gray8.astype(np.float32), cv2.CV_32F, ksize=3))
    ink_u8 = ink.astype(np.uint8)
    dist = cv2.distanceTransform(ink_u8, cv2.DIST_L2, 3)
    feats = {}
    for name, arr in (("ink", ink), ("lap_ink", lap * ink), ("stroke", dist * ink)):
        t = arr[: ny * tile, : nx * tile].reshape(ny, tile, nx, tile).transpose(0, 2, 1, 3)
        s = t.sum(axis=(2, 3))
        feats[name] = s
    dens = feats["ink"]
    sharp = feats["lap_ink"] / np.maximum(dens, 1e-6)
    stroke = feats["stroke"] / np.maximum(dens, 1e-6)
    return {"ink": dens, "sharp": sharp, "stroke": stroke}


def analyze(image_bgr: np.ndarray, cfg: Any = None) -> PredicateOut:
    gray = to_gray_f32(image_bgr)
    h, w = gray.shape
    tile = int(_get(cfg, "generated.predicates.layout.tile", TILE))
    if min(h, w) < max(96, tile * 3):
        return PredicateOut(name="layout", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="skipped", notes=["图像太小，不做版式判据"])
    gray8 = np.clip(gray, 0, 255).astype(np.uint8)
    ink_ratio = float((gray8 < 128).mean())
    if ink_ratio < 0.002:
        return PredicateOut(name="layout", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="skipped", notes=["几乎没有墨迹，判为自然图像/空白，不做版式判据"])

    feats = _tile_features(gray8, tile)
    valid = feats["ink"].reshape(-1) > (feats["ink"].mean() * 0.2)
    if int(valid.sum()) < 9:
        return PredicateOut(name="layout", score_raw=0.0, applicable_to=APPLICABLE_TO,
                            status="skipped", notes=["有效瓦片太少，不做版式判据"])

    z_list = []
    keys = []
    for name in ("sharp", "stroke"):
        flat = feats[name].reshape(-1)
        z = np.zeros_like(flat)
        z[valid] = np.abs(_robust_z(flat[valid]))
        z_list.append(z)
        keys.append(name)
    z = np.mean(z_list, axis=0)
    ny, nx = feats["ink"].shape
    z_local = _detrend(z.reshape(ny, nx), int(_get(cfg, "generated.predicates.layout.detrend_r", 2)))
    z_flat = z_local.reshape(-1)

    q = float(_get(cfg, "generated.predicates.layout.top_q", 0.90))
    high = float(np.quantile(z_flat[valid], q))
    k = float(_get(cfg, "generated.predicates.layout.z_k", 2.5))
    score = clip01((high - 1.0) / max(k - 1.0, 1e-6))

    zmap = np.clip(z_local / max(k, 1e-6), 0.0, 1.0).astype(np.float32)
    soft = np.repeat(np.repeat(zmap, tile, axis=0), tile, axis=1)
    soft = np.pad(soft, ((0, h - soft.shape[0]), (0, w - soft.shape[1])), mode="edge")

    return PredicateOut(
        name="layout",
        score_raw=score,
        score_p=None,
        soft=np.clip(soft, 0.0, 1.0).astype(np.float32),
        density=float((soft >= 0.5).mean()),
        applicable_to=APPLICABLE_TO,
        calibrated=False,
        meta={"tile": tile, "tiles": int(ny * nx), "valid_tiles": int(valid.sum()),
              "ink_ratio": round(ink_ratio, 6), "z_local_high": round(high, 4), "z_k": k,
              "features": keys},
        notes=["版式一致性：瓦片锐度/笔画宽的**局部**离群度（已去低频趋势）；无 OCR 无模型，未标定"],
    )