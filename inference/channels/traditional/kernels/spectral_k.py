"""K1 谱聚类内核（P1《倾向稀疏度过滤与可变簇谱聚类》，JVCI 2026）。

**不重写算法**：直接复用既有的 tendency(TS 过滤) / spectral(可变簇谱聚类) / ransac / zncc，
把它们按 CRAF 内核契约（KernelContext → KernelResult）装配起来。
不可替代能力：**把"同一篡改区的多个仿射假设"合并成一个连通区**（VCS 簇合并），
所以它主要负责区域完整性（IoU / Region Recall）——去掉它，同一区会被拆成多个小簇。
"""
from __future__ import annotations

import time
from typing import Any, Dict, List

import numpy as np

from ....dgcommon.types import Cluster, KernelResult
from .. import spectral, tendency
from ..evidence import render_mask
from .base import KernelContext, register
from .locate import locate

__all__ = ["SpectralKernel"]


class SpectralKernel:
    kernel_id = "K1"

    def available(self, ctx: KernelContext) -> bool:
        return len(ctx.pairs) >= 3

    def params(self, ctx: KernelContext) -> Dict[str, Any]:
        g = ctx.get
        return {
            "r_ratio": float(g("traditional.r_ratio", 0.5)),
            "s_std": float(g("traditional.s_std", 3000)),
            "contrast_threshold": float(g("traditional.contrast_threshold", 0.1)),
            "gray_levels": int(g("traditional.gray_levels", 13)),
            "layer_overlap": int(g("traditional.layer_overlap", 10)),
            "layer_step": int(g("traditional.layer_step", 30)),
            "g2nn_k": int(g("traditional.g2nn_k", 10)),
            "neighbors": int(g("traditional.tendency.neighbors", 12)),
            "tendency_k": int(g("traditional.tendency.k", 500)),
            "t_res": float(g("traditional.tendency.t_res", 5.0)),
            "rho": float(g("traditional.tendency.rho", 0.05)),
            "alpha": int(g("traditional.spectral.alpha", 5)),
            "sigma": float(g("traditional.spectral.sigma", 0.2)),
            "merge_t_t": float(g("traditional.spectral.merge.t_t", 2.0)),
            "zncc_window": int(g("traditional.zncc.window", 5)),
            "zncc_threshold": float(g("traditional.zncc.threshold", 0.55)),
            "sigma_factor": float(g("traditional.zncc.sigma_factor", 20)),
            "_status": "均为论文原值（P1 p.4-p.7）；merge_t_t 量纲待核查，沿用现值",
        }

    def run(self, ctx: KernelContext) -> KernelResult:
        t0 = time.perf_counter()
        cfg = ctx.cfg
        shape = ctx.shape
        h, w = shape
        params = self.params(ctx)
        r_ratio = float(params["r_ratio"])
        notes: List[str] = []
        pairs = [p for p in ctx.pairs if float(p.ratio) <= r_ratio]
        if len(pairs) < 3:
            return KernelResult(
                kernel_id=self.kernel_id, status="ok",
                pairs=list(pairs), clusters=[], mask=np.zeros(shape, dtype=bool),
                score=0.0, params_used=params, fallback=True,
                notes=["ratio<=%.2f 的对仅 %d 个（<3），K1 不出簇" % (r_ratio, len(pairs))],
                timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)},
            )
        # T3 倾向稀疏度过滤（P1 §3.4，Φ=0.05）
        pairs, tstats = tendency.filter_pairs(pairs, cfg)
        notes.extend(str(n) for n in tstats.get("notes", []))
        if len(pairs) < 3:
            return KernelResult(
                kernel_id=self.kernel_id, status="ok",
                pairs=list(pairs), clusters=[], mask=np.zeros(shape, dtype=bool),
                score=0.0, params_used=params, fallback=True,
                notes=notes + ["TS 过滤后仅 %d 对（<3），K1 不出簇" % len(pairs)],
                timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)},
            )
        # T4 可变簇谱聚类（P1 §3.5）
        clusters, cstats = spectral.cluster(pairs, cfg)
        notes.extend(str(n) for n in cstats.get("notes", []))
        # T5 RANSAC + 双向 ZNCC（P1 §3.6-3.7）
        masks = locate(clusters, pairs, ctx.gray, shape, cfg, notes)
        live = [c for c in clusters if not c.dropped]
        for c in live:
            c.kernel_id = self.kernel_id
        if masks:
            bool_mask = np.zeros(shape, dtype=bool)
            for m in masks.values():
                if np.asarray(m).shape == shape:
                    bool_mask |= np.asarray(m).astype(bool)
        else:
            bool_mask = np.zeros(shape, dtype=bool)
        area = float(bool_mask.mean()) if bool_mask.size else 0.0
        from ....arbiter.score import compute_s2

        score = compute_s2(len(pairs), area, max(1, h * w), float(ctx.get("arbiter.m_sat", 60.0)),
                           ctx.get("arbiter.s2", None))
        return KernelResult(
            kernel_id=self.kernel_id, status="ok",
            pairs=list(pairs), clusters=live, mask=bool_mask,
            score=float(score), params_used=params,
            fallback=bool(cstats.get("fallback", False)),
            notes=notes,
            timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)},
        )


register(SpectralKernel())
