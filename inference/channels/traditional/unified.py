"""CRAF 统一前置 + 内核调度（docs/CRAF_DESIGN.md §3.3）。

一次 SIFT + P1 式(2) 重叠分层 + 层内 G2NN(最宽 ratio)，产出 KernelContext，
四个稀疏内核共用同一份候选对，各自只做"按自己的 ratio 过滤 + 自己的聚类"。
这样"六篇论文共用一种技术"不是叙事说法，而是代码里真的只有一套前置。

analyze() 是 unified 通道入口；legacy 通道仍走 traditional.analyze()，两者互不影响。
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ...dgcommon.types import Cluster, Keypoint, MatchPair, QualityPrior, SparseEvidence
from . import g2nn, sift
from .evidence import render_mask
from .kernels.base import KernelContext, run_kernel

__all__ = ["prepare", "analyze", "run_all", "prepare_stats", "fuse_kernels"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


class _RatioShim:
    """把"本次匹配用的最宽 ratio"塞进既有 g2nn.knn_pairs 的配置读取面。

    g2nn.knn_pairs 只认 traditional.r_ratio 一个键；CRAF 各内核 ratio 不同
    （K1 0.5 / K2 0.37 / K3 0.6 / K4 0.4），前置只按最宽的那个取候选，
    各内核随后按自己的 ratio 自滤。**不改 g2nn 的公共签名**。
    """

    def __init__(self, cfg: Any, ratio: float) -> None:
        self._cfg = cfg
        self._ratio = float(ratio)

    def get(self, key: str, default: Any = None) -> Any:
        if key == "traditional.r_ratio":
            return self._ratio
        return self._cfg.get(key, default) if hasattr(self._cfg, "get") else default


def _loosest_ratio(cfg: Any) -> float:
    vals = [
        float(_get(cfg, "traditional.r_ratio", 0.5)),
        float(_get(cfg, "kernels.mpdbscan.r_ratio", 0.37)),
        float(_get(cfg, "kernels.prior_dbscan.r_ratio", 0.6)),
        float(_get(cfg, "kernels.rdc.r_ratio", 0.4)),
    ]
    return float(max(vals))


def _match(kps: Sequence[Keypoint], cfg: Any) -> Tuple[List[MatchPair], Dict[str, Any]]:
    """P1 式(2) 多归属分层 + 层内 G2NN(最宽 ratio)，去重后按 dist 升序编号。"""
    t0 = time.perf_counter()
    k = int(_get(cfg, "traditional.g2nn_k", 10))
    k = max(2, k)
    shim = _RatioShim(cfg, _loosest_ratio(cfg))
    groups: Dict[int, List[int]] = {}
    for i, kp in enumerate(kps):
        if getattr(kp, "descriptor", None) is None:
            continue
        for layer in (kp.layers or [int(kp.layer)]):
            groups.setdefault(int(layer), []).append(i)
    best: Dict[Tuple[int, int], Tuple[int, int, float, float, int]] = {}
    for layer in sorted(groups):
        idxs = groups[layer]
        if len(idxs) < 2:
            continue
        subset = [kps[i] for i in idxs]
        desc, kept = sift.descriptor_matrix(subset)
        if desc.size == 0:
            continue
        for a, b, dist, ratio in g2nn.knn_pairs(desc, k=k, cfg=shim):
            gi = idxs[int(kept[int(a)])]
            gj = idxs[int(kept[int(b)])]
            if gi == gj:
                continue
            key = (gi, gj) if gi < gj else (gj, gi)
            cur = best.get(key)
            if cur is None or float(dist) < cur[2]:
                best[key] = (gi, gj, float(dist), float(ratio), int(layer))
    ordered = sorted(best.values(), key=lambda t: (t[2], t[0], t[1]))
    pairs: List[MatchPair] = []
    for pid, (gi, gj, dist, ratio, layer) in enumerate(ordered):
        ki, kj = kps[gi], kps[gj]
        pairs.append(
            MatchPair(
                pair_id=pid,
                layer=int(layer),
                src_xy=(float(ki.x), float(ki.y)),
                dst_xy=(float(kj.x), float(kj.y)),
                dist=float(dist),
                ratio=float(ratio),
                src_scale=float(getattr(ki, "size", 0.0)) or None,
                dst_scale=float(getattr(kj, "size", 0.0)) or None,
            )
        )
    raw = len(pairs)
    max_pairs = int(_get(cfg, "traditional.max_pairs", 20000))
    pairs, truncated = g2nn.truncate_pairs(pairs, max_pairs)
    stats = {
        "pair_count_raw": raw,
        "truncated_pairs": bool(truncated),
        "r_ratio_max": float(shim.get("traditional.r_ratio")),
        "match_ms": round((time.perf_counter() - t0) * 1000.0, 3),
    }
    return pairs, stats


def _flat_ratio(gray: np.ndarray) -> Optional[float]:
    """平坦区占比：8x8 块内平均梯度幅值 < 6（灰阶）的块比例（R6 用）。"""
    g = np.asarray(gray)
    if g.ndim != 2 or g.shape[0] < 16 or g.shape[1] < 16:
        return None
    gx = np.abs(np.diff(g.astype(np.int16), axis=1))
    h8 = (min(g.shape[0], gx.shape[0]) // 8) * 8
    w8 = (min(g.shape[1], gx.shape[1]) // 8) * 8
    if h8 < 8 or w8 < 8:
        return None
    blk = gx[:h8, :w8].reshape(h8 // 8, 8, w8 // 8, 8).mean(axis=(1, 3))
    return float(np.mean(blk < 6.0))


def _eigengap(pairs: Sequence[MatchPair], cfg: Any) -> Optional[int]:
    """谱聚类的自适应簇数（P1 §3.5 的 eigengap）；对 >600 对不做（代价太高）。"""
    n = len(pairs)
    if n < 4 or n > 600:
        return None
    try:
        from . import spectral

        sigma = float(_get(cfg, "traditional.spectral.sigma", 0.2))
        alpha = int(_get(cfg, "traditional.spectral.alpha", 5))
        S = spectral.similarity(pairs, sigma)
        vals, _ = spectral.embedding(spectral.laplacian_sym(S), alpha)
        return int(spectral._eigengap_k(vals, alpha, n))
    except Exception:  # noqa: BLE001
        return None


def _coverage(kps: Sequence[Keypoint], pairs: Sequence[MatchPair]) -> float:
    """匹配覆盖度：被任一对命中的关键点占全部关键点的比例。"""
    if not kps:
        return 0.0
    seen = set()
    xs = np.array([kp.x for kp in kps], dtype=np.float64)
    ys = np.array([kp.y for kp in kps], dtype=np.float64)
    for p in pairs:
        for xy in (p.src_xy, p.dst_xy):
            d = np.abs(xs - float(xy[0])) + np.abs(ys - float(xy[1]))
            idx = int(np.argmin(d))
            if d[idx] <= 1e-6:
                seen.add(idx)
    return float(len(seen)) / float(len(kps))


def prepare_stats(
    gray: np.ndarray,
    kps: Sequence[Keypoint],
    pairs: Sequence[MatchPair],
    cfg: Any,
    upscale: float,
) -> Dict[str, Any]:
    """prepare 回填的真实统计量（routing 二次规划的唯一输入）。"""
    h, w = int(gray.shape[0]), int(gray.shape[1])
    sizes = np.array([float(getattr(kp, "size", 0.0)) for kp in kps], dtype=np.float64)
    sigma_ratio = None
    if sizes.size >= 4 and float(np.percentile(sizes, 10)) > 0:
        sigma_ratio = float(np.percentile(sizes, 90)) / float(np.percentile(sizes, 10))
    norms = np.array(
        [float(np.hypot(p.dst_xy[0] - p.src_xy[0], p.dst_xy[1] - p.src_xy[1])) for p in pairs],
        dtype=np.float64,
    )
    norm_iqr = None
    if norms.size >= 4:
        med = float(np.median(norms))
        norm_iqr = float(np.percentile(norms, 75) - np.percentile(norms, 25)) / max(1.0, med)
    return {
        "n_kp": int(len(kps)),
        "pair_count": int(len(pairs)),
        "coverage": _coverage(kps, pairs),
        "rho": float(len(pairs)) / max(1, len(kps)),
        "sigma_ratio": sigma_ratio,
        "norm_iqr_ratio": norm_iqr,
        "flat_ratio": _flat_ratio(gray),
        "eigengap": _eigengap(pairs, cfg),
        "short_side": int(min(h, w)),
        "upscaled": bool(upscale > 1.0),
        "upscale_factor": float(upscale),
        "reasons": [],
    }


def prepare(
    image_bgr: np.ndarray, cfg: Any, q: Optional[QualityPrior] = None
) -> Tuple[KernelContext, Dict[str, float]]:
    """R0 上采样 → SIFT（P1 重叠分层）→ 层内 G2NN → KernelContext（坐标为原图）。"""
    tim: Dict[str, float] = {}
    arr = np.asarray(image_bgr)
    if arr.ndim < 2 or int(arr.shape[0]) < 2 or int(arr.shape[1]) < 2:
        raise ValueError("输入图像非法（维数 < 2 或尺寸过小）")
    h, w = int(arr.shape[0]), int(arr.shape[1])
    # R0 尺度归一化（P1 §3.1）由 sift.extract 统一完成：长边归一到 S_std（双向、带上采样像素预算），
    # 关键点坐标已回投原图，这里不再重复缩放。
    t0 = time.perf_counter()
    kps, scale = sift.extract(arr, cfg, layer_style="paper")
    tim["sift_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
    up = float(scale) if scale and scale > 1.0 else 1.0
    if abs(float(scale) - 1.0) > 1e-9:
        tim["scale_factor"] = round(float(scale), 4)
    orig_gray = sift.to_gray(arr)
    pairs, mstats = _match(kps, cfg)
    tim["match_ms"] = float(mstats.pop("match_ms", 0.0))
    t0 = time.perf_counter()
    stats = prepare_stats(orig_gray, kps, pairs, cfg, up)
    stats.update({k: v for k, v in mstats.items() if k != "match_ms"})
    tim["stats_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
    ctx = KernelContext(
        pairs=pairs,
        keypoints=list(kps),
        gray=orig_gray,
        image_shape=(h, w),
        work_scale=float(scale) if scale else 1.0,
        q=q,
        cfg=cfg,
        stats=stats,
        timings=dict(tim),
    )
    return ctx, tim


def run_all(ctx: KernelContext, plan: Any, cfg: Any) -> List[Any]:
    """按 plan.kernels 顺序跑稀疏内核；单个内核失败不影响其它（CRAF §8）。

    降级（CRAF §8 路由退化）：计划里的内核未落地/不可用时剔除；若一个都不剩，
    退回"第一个可用内核"，保证 CRAF 通道不会因为某个内核缺失而整体失效。
    """
    from .kernels.base import has as _has

    planned = [str(k) for k in (getattr(plan, "kernels", []) or [])]
    usable = [k for k in planned if _has(k)]
    if not usable:
        usable = [k for k in ("K1", "K3", "K2", "K4") if _has(k)][:1]
        if usable:
            ctx.stats.setdefault("reasons", []).append(
                "计划内核 %s 均不可用，降级为 %s" % (",".join(planned) or "-", usable[0]))
    results = []
    for kid in usable:
        res = run_kernel(str(kid), ctx)
        results.append(res)
        if res.status != "ok":
            ctx.stats.setdefault("kernel_failures", []).append(
                {"kernel_id": str(kid), "status": res.status, "notes": list(res.notes)}
            )
    return results


def fuse_kernels(
    results: Sequence[Any], ctx: KernelContext, cfg: Any
) -> Tuple[List[MatchPair], List[Cluster], Optional[np.ndarray], float, Dict[str, Any]]:
    """多内核并集融合：对/簇/掩膜取并集，簇带 kernel_id 溯源，输出调色板掩膜。"""
    h, w = ctx.shape
    pairs_by_id: Dict[int, MatchPair] = {}
    clusters: List[Cluster] = []
    masks: Dict[int, np.ndarray] = {}
    for res in results:
        if getattr(res, "status", "failed") != "ok":
            continue
        for p in res.pairs:
            pairs_by_id.setdefault(int(p.pair_id), p)
        for cl in res.clusters:
            if getattr(cl, "dropped", False):
                continue
            new_id = len(clusters)
            cl.cluster_id = int(new_id)
            cl.kernel_id = str(res.kernel_id)
            clusters.append(cl)
            m = getattr(cl, "mask", None)
            if m is not None and np.asarray(m).shape == (h, w):
                masks[new_id] = np.asarray(m).astype(bool)
    shape = (h, w)
    trad_mask = render_mask(clusters, shape, masks) if (h > 0 and w > 0) else None
    area_ratio = float(np.count_nonzero(trad_mask)) / float(max(1, h * w)) if trad_mask is not None else 0.0
    pairs = sorted(pairs_by_id.values(), key=lambda p: int(p.pair_id))
    score = _score_s(pairs, area_ratio, h * w, cfg)
    return pairs, clusters, trad_mask, score, {
        "cluster_count": len(clusters),
        "pair_count": len(pairs),
        "area_ratio": area_ratio,
    }


def _score_s(pairs: Sequence[MatchPair], area_ratio: float, pixel_total: int, cfg: Any) -> float:
    from ...arbiter.score import compute_s2

    return compute_s2(len(pairs), area_ratio, pixel_total, float(_get(cfg, "arbiter.m_sat", 60.0)),
                      _get(cfg, "arbiter.s2", None))


def analyze(
    image_bgr: np.ndarray,
    cfg: Any,
    q: Optional[QualityPrior] = None,
    timings: Optional[dict] = None,
) -> SparseEvidence:
    """unified 稀疏通道：prepare → routing → 内核 → 融合。异常一律转 status=failed。"""
    from ...orchestrator.routing import plan as build_plan

    t_all = time.perf_counter()
    ev = SparseEvidence(status="failed")
    stage = "init"
    try:
        if not bool(_get(cfg, "traditional.enabled", True)):
            ev.notes.append("traditional.enabled=false，稀疏通道被配置关闭")
            return ev
        stage = "prepare"
        ctx, tim = prepare(image_bgr, cfg, q)
        ev.timings.update(tim)
        ev.keypoint_count = int(len(ctx.keypoints))
        ev.stats = dict(ctx.stats)
        min_kp = int(_get(cfg, "traditional.min_keypoints", 10))
        if len(ctx.keypoints) < min_kp:
            ev.status = "insufficient_keypoints"
            ev.notes.append("关键点 %d < min_keypoints=%d（稀疏通道不足）"
                            % (len(ctx.keypoints), min_kp))
            return _finish(ev, ctx, timings, t_all)
        stage = "route"
        plan = build_plan(q, ctx.stats, cfg)
        ev.plan = plan.to_dict()
        if plan.mode == "legacy":
            ev.status = "failed"
            ev.notes.append("plan.mode=legacy，请由 pipeline 走 legacy 两通路")
            return _finish(ev, ctx, timings, t_all)
        stage = "kernels"
        results = run_all(ctx, plan, cfg)
        # 降级（CRAF §8）：计划内核全部 skipped/failed 时，试其它已注册内核，别让通道整体失效
        if not [r for r in results if getattr(r, "status", "") == "ok"]:
            planned = {str(r.kernel_id) for r in results}
            for kid in ("K1", "K4", "K3", "K2"):
                from .kernels.base import has as _has

                if kid in planned or not _has(kid):
                    continue
                alt = run_kernel(kid, ctx)
                results.append(alt)
                ev.notes.append("计划内核均无输出，降级尝试 %s（status=%s）" % (kid, alt.status))
                if alt.status == "ok":
                    break
        ev.kernels = list(results)
        ev.selected = [str(r.kernel_id) for r in results if getattr(r, "status", "") == "ok"]
        for r in results:
            if getattr(r, "status", "") != "ok":
                ev.notes.append("内核 %s 降级：%s" % (r.kernel_id, "；".join(r.notes) or r.status))
        if not ev.selected:
            ev.status = "failed"
            ev.notes.append("全部稀疏内核不可用，稀疏通道失败")
            return _finish(ev, ctx, timings, t_all)
        stage = "fuse"
        pairs, clusters, mask, score, fstats = fuse_kernels(results, ctx, cfg)
        ev.pairs = pairs
        ev.clusters = clusters
        ev.mask = mask
        ev.score = float(score)
        ev.pair_count = int(len(pairs))
        ev.stats.update(fstats)
        ev.status = "ok"
        ev.notes.append("CRAF 稀疏通道：plan=%s，内核=%s，pair=%d，簇=%d"
                        % (",".join(ev.selected), plan.mode, len(pairs), len(clusters)))
        return _finish(ev, ctx, timings, t_all)
    except Exception as exc:  # noqa: BLE001
        ev.status = "failed"
        ev.notes.append("稀疏通道异常（stage=%s）：%s: %s" % (stage, type(exc).__name__, exc))
        return _finish(ev, None, timings, t_all)


def _finish(ev: SparseEvidence, ctx: Optional[KernelContext], timings: Optional[dict], t0: float):
    ev.timings["total_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
    if timings is not None:
        timings["craf_ms"] = ev.timings["total_ms"]
    if ctx is not None:
        for r in ev.kernels:
            ev.timings["%s_ms" % r.kernel_id] = round(float(r.timings.get("kernel_ms", 0.0)), 3)
    return ev
