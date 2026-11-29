"""K6 块级通道装配（P4，计算机工程与科学 2025, 47(10):1787-1798；CRAF §2.3 / §3.6 / §4.6）。

流程：
    blocks.* 配置 → Y 通道 → 15 低频 DCT 直方图
    → Q1 逐频率搜索（per_coef，自定）+ Q2 双量化周期代理（自定）
    → QualityPrior（qf/blockiness/confidence/status，quality.py 的 _build_prior 单一实现）
    → block_posterior（系数-直方图峰吻合度 + 局部块效应异常，自定）
    → diffuse.smooth（Perona-Malik，参数自定）在**块格**上扩散 → 块内复制回全图
    → peak / area_ratio / uniform_outside / score → BlockEvidence(含 quality)。

口径纪律（CRAF §4.6 / §10）：
- 论文原值：Y 通道、8×8 不重叠块、15 个 ZigZag 低频系数、QE∈[1,64]、后验阈值 0.8；
- 自定/待标定项逐条写进 params_used 的 *_source 键与 notes：q1_mode=per_coef、qf 映射、
  双量化判定、PDE 扩散参数、块后验的系数吻合度替换与局部块效应项、score 权重；
- 裁边预处理（P4 §3.2）不用于解码域网格估计（会破坏量化网格），仅 dct.crop_blocks_edge
  供复压缩模拟使用；params_used.crop_edge 记录配置原值。

降级：任何内部异常 → status="failed" + notes 原因，绝不抛出（CRAF §8）。
Q 安全阀：Q1 估不出 → status=failed（Q 不可用，路由退回固定阈值）；Q 低置信度时
BlockEvidence 仍为 ok（块级证据与固定阈值兼容），由 routing 的 q.trusted 门控 Q 调制。
"""
from __future__ import annotations

import time
from typing import Any, Dict, Optional, Tuple

import numpy as np

from ...dgcommon import quality as _quality
from ...dgcommon.types import BlockEvidence
from . import dct, diffuse

__all__ = ["analyze", "status"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return float(min(hi, max(lo, x)))


def status(cfg: Any = None) -> Dict[str, Any]:
    """通道就绪状态（/healthz 用）：不 import cv2、不加载任何模型。"""
    from importlib.util import find_spec

    try:
        cv2_available = find_spec("cv2") is not None
    except Exception:  # noqa: BLE001 - 健康检查不得因环境探测失败
        cv2_available = False
    return {
        "available": True,
        "channel": str(_get(cfg, "blocks.channel", "y") or "y"),
        "backend": "numpy",
        "cv2_available": bool(cv2_available),
        "enabled": bool(_get(cfg, "blocks.enabled", True)),
        "block": int(_get(cfg, "blocks.block", 8)),
        "n_coef": int(_get(cfg, "blocks.n_coef", 15)),
        "qe_min": int(_get(cfg, "blocks.qe_min", 1)),
        "qe_max": int(_get(cfg, "blocks.qe_max", 64)),
        "q1_mode": str(_get(cfg, "blocks.q1_mode", "per_coef") or "per_coef"),
        "threshold": float(_get(cfg, "blocks.threshold", 0.8)),
        "detail": "",
    }


def _finish(ev: BlockEvidence, timings: Optional[dict], t_all: float, tm: Dict[str, float]) -> BlockEvidence:
    ev.timings.update(tm)
    ev.timings["total_ms"] = round((time.perf_counter() - t_all) * 1000.0, 3)
    if timings is not None:
        timings["blocks_ms"] = ev.timings["total_ms"]
    return ev


def analyze(image_bgr: np.ndarray, cfg: Any, timings: Optional[dict] = None) -> BlockEvidence:
    """K6 块级通道入口：DCT 直方图 → Q1/Q2 → 块后验 → PDE 去噪 → BlockEvidence(含 QualityPrior)。"""
    t_all = time.perf_counter()
    tm: Dict[str, float] = {}
    ev = BlockEvidence(status="failed")
    stage = "init"
    try:
        arr = np.asarray(image_bgr)
        if arr.ndim < 2 or int(arr.shape[0]) < 1 or int(arr.shape[1]) < 1:
            raise ValueError("空图像")
        h, w = int(arr.shape[0]), int(arr.shape[1])
        block = int(_get(cfg, "blocks.block", 8))
        n = int(_get(cfg, "blocks.n_coef", 15))
        qe_min = int(_get(cfg, "blocks.qe_min", 1))
        qe_max = int(_get(cfg, "blocks.qe_max", 64))
        crop_edge = bool(_get(cfg, "blocks.crop_edge", True))
        q1_mode = str(_get(cfg, "blocks.q1_mode", "per_coef") or "per_coef")
        threshold = float(_get(cfg, "blocks.threshold", 0.8))
        dm = dict(_get(cfg, "blocks.diffuse", {}) or {})
        k_diff = float(dm.get("k", 0.1))
        dt = float(dm.get("dt", 0.2))
        iters = int(dm.get("iters", 5))
        if block != 8:
            raise ValueError("P4 只定义 8×8 块（blocks.block=%d）" % block)
        if h < block or w < block:
            raise ValueError("图像 %dx%d 小于一个 %d×%d 块" % (h, w, block, block))

        params: Dict[str, Any] = {
            "channel": str(_get(cfg, "blocks.channel", "y") or "y"),
            "channel_source": "论文原值（P4 p.1790 §3.1）",
            "block": block,
            "n_coef": n,
            "crop_edge": crop_edge,
            "crop_edge_used": False,
            "crop_edge_source": "论文原值（P4 p.1791 §3.2）；自定：裁边会破坏解码域量化网格，"
                                "网格估计不裁边，仅 dct.crop_blocks_edge 供复压缩模拟",
            "qe_min": qe_min,
            "qe_max": qe_max,
            "qe_source": "论文原值（P4 p.1791 §3.2，QE∈[1,64]）",
            "q1_mode": q1_mode,
            "q1_mode_source": "自定（P4 式(4) 与伪码矛盾；CRAF §4.6 取 15 频率独立一维搜索）",
            "threshold": threshold,
            "threshold_source": "论文原值（P4 p.1792 §3.4，P≥阈值判篡改）",
            "diffuse": {"k": k_diff, "dt": dt, "iters": iters},
            "diffuse_source": "自定（P4 未给 PDE 参数：Perona-Malik 4 邻域，CRAF §4.6）",
            "diffuse_space": "block_grid（自定：块格上扩散后块内复制回全图；P4 的检测结果图本身是块级分辨率）",
        }

        # 1) DCT 直方图 + Q1/Q2（Q 估计与 quality.estimate_dct_prior 共用同一实现）
        stage = "dct"
        t0 = time.perf_counter()
        h2 = dct.low_freq_hist(arr, n_coef=n, cfg=cfg)
        tm["dct_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)

        stage = "q1"
        t0 = time.perf_counter()
        q1, conf = dct.estimate_q1(h2, cfg)
        q2, dq_prom = dct.estimate_q2(h2, q1, cfg)
        tm["q1_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)

        t0 = time.perf_counter()
        prior = _quality._build_prior(
            image_bgr=arr, q1=q1, confidence=conf, cfg=cfg,
            q2=q2, dq_prom=dq_prom, timings=tm,
        )
        tm["prior_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        ev.quality = prior
        params["q1"] = [round(float(v), 3) for v in prior.q1]
        params["q2"] = [round(float(v), 3) for v in (q2 or [])]
        params["q2_source"] = "自定：双量化周期代理（末次网格单位；P4 未给无 Q2/h0 时的判定）"
        params["dq_prominence"] = round(float(dq_prom), 4)
        params["qf_est"] = prior.qf_est
        params["q_confidence"] = round(float(prior.confidence), 4)
        params["q_status"] = prior.status
        ev.params_used = params

        if not prior.q1:
            ev.status = "failed"
            ev.notes.append("Q1 未能从低频 DCT 直方图估出，块后验不可计算 → status=failed，"
                            "路由退回固定阈值（CRAF §8）")
            return _finish(ev, timings, t_all, tm)

        # 2) 块后验（系数-直方图峰吻合度 + 局部块效应异常，自定）
        stage = "post"
        t0 = time.perf_counter()
        post = dct.block_posterior(arr, prior.q1, q2, cfg)
        tm["post_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)

        # 3) 块格上做 Perona-Malik 扩散，再块内复制回全图
        stage = "diffuse"
        t0 = time.perf_counter()
        grid = post[::block, ::block]
        grid = diffuse.smooth(grid, k=k_diff, dt=dt, iters=iters)
        post_full = dct.tile_blocks(grid, h, w, block)
        tm["diffuse_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)

        # 4) 统计量与统一证据分
        stage = "stats"
        mask = post_full >= threshold
        area_ratio = float(mask.mean()) if mask.size else 0.0
        peak = float(post_full.max()) if post_full.size else 0.0
        if mask.any() and (~mask).any():
            outside = post_full[~mask]
            uniform_outside = _clip(1.0 - float(np.var(outside)) / 0.25)
        else:
            # 掩膜覆盖全图/无区域：区外不存在（或只有一块），按"均匀"处理并注明
            uniform_outside = 1.0
            ev.notes.append("掩膜覆盖全图或为空，区外后验均匀度按 1.0 处理（自定口径）")
        mean_post = float(post_full.mean()) if post_full.size else 0.0
        score = _clip(0.5 * mean_post + 0.5 * area_ratio)
        params["score_weights"] = {"mean_post": 0.5, "area_ratio": 0.5}
        params["score_weights_source"] = ("自定：本通道契约给定 0.5/0.5；CRAF §4.7 的 0.6/0.4 "
                                          "是通道源 s1 权重，不在此复用")

        ev.post = np.ascontiguousarray(post_full, dtype=np.float32)
        ev.mask = np.ascontiguousarray(mask, dtype=bool)
        ev.peak = float(peak)
        ev.area_ratio = float(area_ratio)
        ev.uniform_outside = float(uniform_outside)
        ev.score = float(score)
        ev.status = "ok"
        ev.notes.append(
            "K6 块级：Y/8×8 DCT，15 个 ZigZag 低频系数；Q1=%s（per_coef 自定）；Q2=%s"
            "（双量化周期代理 自定，prominence=%.3f）；threshold=%.2f；"
            "块后验=系数-直方图峰吻合度 + 局部块效应异常（自定）；PDE 扩散 k=%.2f Δt=%.2f %d 次"
            "（自定，块格上扩散）→ 可疑块占比 %.3f"
            % ([round(float(v), 1) for v in prior.q1], [round(float(v), 1) for v in (q2 or [])],
               float(dq_prom), threshold, k_diff, dt, iters, area_ratio)
        )
        if prior.status != "ok":
            ev.notes.append("Q 状态=%s（confidence=%.3f，qf=%s）：Q 不可用于调制，"
                            "块级证据仍按固定阈值产出（routing 的 q.trusted 门控）"
                            % (prior.status, float(prior.confidence), prior.qf_est))
        if prior.double_compressed:
            ev.notes.append("双量化判定 double_compressed=True（自定代理，见 QualityPrior.notes）")
        return _finish(ev, timings, t_all, tm)
    except Exception as exc:  # noqa: BLE001 - CRAF §8：通道异常只能降级，不得中断 pipeline
        ev.status = "failed"
        ev.notes.append("块级通道异常（stage=%s）：%s: %s" % (stage, type(exc).__name__, exc))
        return _finish(ev, timings, t_all, tm)
