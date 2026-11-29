"""K5-C 稠密通道装配（P6，现代计算机 2023, 29(14):27-32；docs/CRAF_DESIGN.md §2.3、§3.3、§4.5）。

流程（CRAF §3.3）：
    dense.* 配置 → BGR 转灰度 → 缩放到工作图（长边 = max(dense.work_size)，保持纵横比）
    → CHFM 块特征（16 维，自定 (n,m) 清单）→ PatchMatch 偏移场 → 偏移中值滤波
    → DLF 残差 → **取反成"一致度"软证据（高=可疑）** → 二值/距离/面积/膨胀后处理
    → 最近邻上采样回原图
    → DenseEvidence(soft, mask, peak, pixel_cov, score, offset_field, params_used, timings)。

口径纪律（CRAF §4.5 / §6.1 / §10）：
- dense.chfm.pairs（S16 清单）、dense.pm.iters / metric、dense.post.morph 为**自定**，逐项写入
  params_used 与 notes 的"自定"标记，不得写成论文值；
- dense.chfm.stride 为待标定；work_size / patch / exclude_below / DLF 参数 / 后处理阈值取论文原值。

降级：任何内部异常 → status="failed" + notes 原因，绝不抛出（CRAF §8）。
安全阀：原图短边 > 4000 或像素 > 2e7 时只对 512 长边工作图跑，soft/mask 最近邻上采样，
notes 标 downsampled 并说明只在工作图上分析。
"""
from __future__ import annotations

import time
from typing import Any, Dict, Optional, Tuple

import numpy as np

from ...dgcommon.imaging import resize as _resize
from ...dgcommon.types import DenseEvidence
from . import chfm, dlf, patchmatch

__all__ = ["analyze", "status"]

# 安全阀（CRAF §8：PatchMatch 超时/内存）
_MAX_SHORT_SIDE = 4000
_MAX_PIXELS = 2.0e7


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _resolve_pairs(cfg: Any) -> Tuple[str, Tuple[Tuple[int, int], ...]]:
    """解析 dense.chfm.pairs：s16（默认）/ low8（消融用，前 8 对）/ 显式 [(n,m), ...]。"""
    raw = _get(cfg, "dense.chfm.pairs", "s16")
    if isinstance(raw, str):
        key = raw.strip().lower()
        if key in ("s16", "default", "chfm"):
            return "s16", chfm.CHFM_PAIRS
        if key in ("low8", "low_8"):
            # 自定：CRAF §8 的"仅低频 8 对"消融档，取 S16 前 8 项
            return "low8", chfm.CHFM_PAIRS[:8]
        raise ValueError("未知 dense.chfm.pairs=%r（可选 s16 | low8 | 显式 (n,m) 列表）" % raw)
    pairs = tuple((int(p[0]), int(p[1])) for p in raw)
    if not pairs:
        raise ValueError("dense.chfm.pairs 不能为空")
    return "custom", pairs


def _gray(image: np.ndarray) -> np.ndarray:
    """BGR uint8 → 灰度 uint8（B=0.114, G=0.587, R=0.299，与 cv2 BGR2GRAY 同权重）。"""
    img = np.asarray(image)
    if img.ndim == 2:
        return np.clip(img, 0, 255).astype(np.uint8)
    if img.ndim != 3 or img.shape[2] < 3:
        raise ValueError("image_bgr 必须为 HxWx3 BGR 或 HxW 灰度")
    b = img[..., 0].astype(np.float64)
    g = img[..., 1].astype(np.float64)
    r = img[..., 2].astype(np.float64)
    return np.clip(0.114 * b + 0.587 * g + 0.299 * r, 0, 255).astype(np.uint8)


def _nearest_up(soft: np.ndarray, mask: np.ndarray, h: int, w: int) -> Tuple[np.ndarray, np.ndarray]:
    """块格 → 原图的最近邻上采样（P6 未给插值方式；边缘填充由覆盖全图隐式完成）。"""
    gh, gw = int(soft.shape[0]), int(soft.shape[1])
    ry = np.minimum((np.arange(h, dtype=np.int64) * gh) // max(1, h), gh - 1)
    rx = np.minimum((np.arange(w, dtype=np.int64) * gw) // max(1, w), gw - 1)
    return soft[np.ix_(ry, rx)], mask[np.ix_(ry, rx)]


def _offsets_to_work(off: np.ndarray, h: int, w: int) -> np.ndarray:
    """块格偏移场 → 工作图像素分辨率的 int32 offset_field（调试用；单位=像素）。"""
    gh, gw = int(off.shape[0]), int(off.shape[1])
    ry = np.minimum((np.arange(h, dtype=np.int64) * gh) // max(1, h), gh - 1)
    rx = np.minimum((np.arange(w, dtype=np.int64) * gw) // max(1, w), gw - 1)
    return off[np.ix_(ry, rx)].astype(np.int32)


def status(cfg: Any = None) -> Dict[str, Any]:
    """通道就绪状态（/healthz 用）：不 import cv2、不加载任何模型。"""
    from importlib.util import find_spec

    try:
        cv2_available = find_spec("cv2") is not None
    except Exception:  # noqa: BLE001 - 健康检查不得因环境探测失败
        cv2_available = False
    return {
        "available": True,
        "variant": str(_get(cfg, "dense.variant", "chfm") or "chfm"),
        "backend": "numpy",
        "cv2_available": bool(cv2_available),
        "enabled": bool(_get(cfg, "dense.enabled", False)),
        "work_size": list(_get(cfg, "dense.work_size", [384, 512]) or [384, 512]),
        "detail": "",
    }


def analyze(
    image_bgr: np.ndarray,
    cfg: Any,
    q: Any = None,
    timings: Optional[dict] = None,
) -> DenseEvidence:
    """K5-C 稠密通道入口：CHFM + PatchMatch + DLF → DenseEvidence；异常一律 status=failed。"""
    t_all = time.perf_counter()
    tm: Dict[str, float] = {}
    variant = str(_get(cfg, "dense.variant", "chfm") or "chfm")
    ev = DenseEvidence(variant=variant, status="failed")
    stage = "init"
    try:
        if variant != "chfm":
            # K5-D（MVSS×ResFCN）由 channels/deep.py 提供，本模块只实现 P6 的 chfm 变体
            ev.notes.append("variant=%s 不由本通道实现（K5-D 复用 channels/deep.py）" % variant)
            return _finish(ev, timings, t_all, tm)
        arr = np.asarray(image_bgr)
        if arr.ndim < 2 or int(arr.shape[0]) < 1 or int(arr.shape[1]) < 1:
            raise ValueError("空图像")
        h, w = int(arr.shape[0]), int(arr.shape[1])

        patch = int(_get(cfg, "dense.chfm.patch", 16))
        stride = max(1, int(_get(cfg, "dense.chfm.stride", 8)))
        pm_iters = int(_get(cfg, "dense.pm.iters", 5))
        # P6 的"排除 <8 的偏移量"与"半径 6 的邻域"都是**像素**阈值，本实现按块格工作，
        # 需除以 stride 换算：exclude<8px → 1 块；DLF 半径 6px → 1 块但拟合至少要 2 块（下限保护）。
        exclude_below = max(1, int(round(float(_get(cfg, "dense.pm.exclude_below", 8)) / float(stride))))
        pm_seed = int(_get(cfg, "dense.pm.seed", 42))
        dlf_radius = max(2, int(round(float(_get(cfg, "dense.dlf.radius", 6)) / float(stride))))
        dlf_thr = float(_get(cfg, "dense.dlf.thr", 300.0))
        median_radius = int(_get(cfg, "dense.post.median_radius", 4))
        min_dist = float(_get(cfg, "dense.post.min_dist", 50))
        min_area = int(_get(cfg, "dense.post.min_area", 600))
        morph = dict(_get(cfg, "dense.post.morph", {}) or {})
        work_size = list(_get(cfg, "dense.work_size", [384, 512]) or [384, 512])
        long_side = max(1, int(work_size[0]), int(work_size[1]))

        # 工作图：长边限制为 work_size 长边（P6 p.4 实验设定 384×512 → 本实现取 512）。
        # 只缩不放：放大到 512 的线性重采样会破坏"复制块与原块逐像素一致"这一前提（DLF 残差会整片爆表），
        # 小图直接按原分辨率跑，代价是块数少（CRAF §8 的降级方向，而不是伪造证据）。
        scale = min(1.0, float(long_side) / float(max(h, w)))
        wh = max(1, int(round(h * scale)))
        ww = max(1, int(round(w * scale)))
        if wh < patch or ww < patch:
            raise ValueError("工作图 %dx%d 短于块尺寸 %d（原图 %dx%d 过于扁长）"
                             % (wh, ww, patch, h, w))
        downsampled = bool(min(h, w) > _MAX_SHORT_SIDE or h * w > _MAX_PIXELS)

        pair_name, pairs = _resolve_pairs(cfg)
        params: Dict[str, Any] = {
            "variant": variant,
            "work_size": [wh, ww],
            "work_long_side": long_side,
            "work_scale": round(scale, 6),
            "downsampled": downsampled,
            "chfm_pairs": pair_name,
            "chfm_pair_list": [list(p) for p in pairs],
            "chfm_pairs_source": "自定（CRAF §6.1；P6 只给16对未列清单）",
            "chfm_patch": patch,
            "chfm_stride": stride,
            "chfm_stride_source": "待标定（P6 未给）",
            "chfm_norm": str(_get(cfg, "dense.chfm.norm", "minmax") or "minmax"),
            "pm_iters": pm_iters,
            "pm_iters_source": "自定（P6 未给）",
            "pm_exclude_below": exclude_below,
            "pm_exclude_below_source": "P6 原值 8px ÷ stride 换算为块格（自定换算口径）",
            "dlf_radius_source": "P6 原值 6px ÷ stride 换算、下限 2 块（自定换算口径）",
            "pm_search": str(_get(cfg, "dense.pm.search", "halving") or "halving"),
            "pm_metric": str(_get(cfg, "dense.pm.metric", "l1") or "l1"),
            "pm_metric_source": "自定（P6 未给）",
            "pm_seed": pm_seed,
            "dlf_radius": dlf_radius,
            "dlf_thr": dlf_thr,
            "post_median_radius": median_radius,
            "post_min_dist": min_dist,
            "post_min_area": min_area,
            "post_morph": {"k": int(morph.get("k", 3)), "dilate": int(morph.get("dilate", 1))},
            "post_morph_source": "自定（P6 未给）",
            "q_used": False,
        }
        ev.params_used = params

        # 1) 工作图缩放 + CHFM 块特征
        stage = "chfm"
        t0 = time.perf_counter()
        work_bgr = _resize(arr, (ww, wh))
        gray = _gray(work_bgr)
        filters = chfm.build_filters(pairs, patch)
        feat, _pos = chfm.chfm_features(gray, filters, stride)
        ny = (wh - patch) // stride + 1
        nx = (ww - patch) // stride + 1
        tm["chfm_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)

        # 2) PatchMatch 偏移场（块格单位）→ 乘 stride 还原像素位移
        stage = "patchmatch"
        t0 = time.perf_counter()
        off_grid = patchmatch.offsets(feat, (ny, nx), iters=pm_iters,
                                     exclude_below=exclude_below, seed=pm_seed)
        off_px = off_grid.astype(np.float32) * float(stride)
        tm["pm_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)

        # 3) 偏移中值滤波（P6 后处理(1)）+ DLF 残差（式(14)）
        stage = "dlf"
        t0 = time.perf_counter()
        off_med = dlf.median_offsets(off_px, median_radius)
        soft_res = dlf.consistency(off_med, radius=dlf_radius, thr=dlf_thr)
        # P6 语义（p.30）：拼接区是偏移场**能被仿射拟合解释**的区域，即**低** DLF 残差区；
        # 而 DenseEvidence.soft 的约定是"高=可疑"，所以这里取 1-残差。
        # dlf.consistency 保留纯残差语义（便于单测/调试与复现论文式(14)）。
        soft = np.clip(1.0 - soft_res, 0.0, 1.0).astype(np.float32)
        tm["dlf_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)

        # 4) 后处理 + 上采样回原图
        stage = "post"
        t0 = time.perf_counter()
        soft_pp, mask_pp = dlf.postprocess(soft, cfg, off=off_med)
        soft_full, mask_full = _nearest_up(soft_pp, mask_pp, h, w)
        offset_field = _offsets_to_work(off_med, wh, ww)
        tm["post_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)

        # 5) 统一证据分（CRAF §4.7 s_D = 0.6×像素覆盖 + 0.4×峰值）
        from ...arbiter.score import compute_s1

        ev.soft = np.ascontiguousarray(soft_full, dtype=np.float32)
        ev.mask = np.ascontiguousarray(mask_full, dtype=bool)
        ev.offset_field = offset_field
        ev.peak = float(ev.soft.max()) if ev.soft.size else 0.0
        ev.pixel_cov = float(np.count_nonzero(ev.soft >= 0.5)) / float(max(1, ev.soft.size))
        s1_weights = _get(cfg, "arbiter.s1", None)
        ev.score = float(compute_s1(ev.pixel_cov, ev.peak, s1_weights if isinstance(s1_weights, dict) else None))
        params["score_weights"] = dict(s1_weights) if isinstance(s1_weights, dict) else {"pixel": 0.6, "peak": 0.4}
        ev.status = "ok"
        ev.notes.append(
            "K5-C：CHFM %s（%d 对，自定清单）patch=%d stride=%d → PatchMatch(L1, iters=%d, 自定)"
            " → DLF(radius=%d, thr=%g) → 后处理；块格 %dx%d"
            % (pair_name, len(pairs), patch, stride, pm_iters, dlf_radius, dlf_thr, ny, nx))
        if q is not None:
            ev.notes.append("条件项 Q 已接收但未使用：P6 无 Q 调制，稠密通道按固定参数运行")
        if downsampled:
            ev.notes.append("原图 %dx%d 超过安全阀（短边>%d 或像素>%.0e）：仅在 512 长边工作图上"
                            "分析，soft/mask 最近邻上采样（downsampled）"
                            % (h, w, _MAX_SHORT_SIDE, _MAX_PIXELS))
        if min_dist < 1:
            ev.notes.append("偏移距离阈值 min_dist<1，等效于不作自匹配门控")
        return _finish(ev, timings, t_all, tm)
    except Exception as exc:  # noqa: BLE001 - CRAF §8：通道异常只能降级，不得中断 pipeline
        ev.status = "failed"
        ev.notes.append("稠密通道异常（stage=%s）：%s: %s" % (stage, type(exc).__name__, exc))
        return _finish(ev, timings, t_all, tm)


def _finish(ev: DenseEvidence, timings: Optional[dict], t_all: float, tm: Dict[str, float]) -> DenseEvidence:
    ev.timings.update(tm)
    ev.timings["total_ms"] = round((time.perf_counter() - t_all) * 1000.0, 3)
    if timings is not None:
        timings["dense_ms"] = ev.timings["total_ms"]
    return ev
