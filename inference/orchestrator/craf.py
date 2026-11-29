"""CRAF 三通道装配（docs/CRAF_DESIGN.md §5 流程的落地版）。

职责边界：本模块只做"跑哪几个通道 + 怎么合成仲裁输入 + 证据图谱"，
不实现任何算法（算法在内核/通道里）。这样：
- pipeline.py 只多一个分支（legacy 与 unified 互不污染）；
- 消融脚本可以单独调用 run_channels / arbitrate，不必走完整 pipeline。

三条通道：
- 稀疏：unified.analyze（K1..K4，同一份 SIFT 候选对）
- 稠密：K5-C（CHFM+PM）与 K5-D（MVSS×ResFCN，复用 channels/deep.py）在**通道内先 noisy-OR 并集**，
        再作为单一 dense 源参与跨源仲裁（理由：两者都是稠密软图，逐像素取"任一支持"即可，
        取平均会把一处漏检稀释掉）
- 块级：K6（DCT 双量化后验 + 编码史 Q）
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..arbiter.nsource import SourceEvidence, arbitrate_sources
from ..channels.generated.base import PredicateOut
from ..channels.traditional import unified
from ..dgcommon.types import (
    ArbiterResult,
    BlockEvidence,
    DeepEvidence,
    DenseEvidence,
    QualityPrior,
    SparseEvidence,
    TraditionalEvidence,
)
from .routing import plan as build_plan

__all__ = ["run_channels", "arbitrate", "build_graph", "evidence_graph_summary"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _run_blocks(bgr: np.ndarray, cfg: Any, timings: Dict[str, float]) -> Optional[BlockEvidence]:
    if not bool(_get(cfg, "blocks.enabled", True)):
        return None
    try:
        from ..channels.blocks import channel as block_channel

        t0 = time.perf_counter()
        ev = block_channel.analyze(bgr, cfg, timings=timings)
        timings["blocks_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        return ev if getattr(ev, "status", "failed") == "ok" else ev
    except Exception as exc:  # noqa: BLE001
        timings["blocks_ms"] = 0.0
        return BlockEvidence(status="failed", notes=["块级通道不可用: %s" % exc])


def _run_dense(
    bgr: np.ndarray, cfg: Any, q: Optional[QualityPrior], timings: Dict[str, float]
) -> Optional[DenseEvidence]:
    if not bool(_get(cfg, "dense.enabled", False)):
        return None
    try:
        from ..channels.dense import channel as dense_channel

        t0 = time.perf_counter()
        ev = dense_channel.analyze(bgr, cfg, q=q, timings=timings)
        timings["dense_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        return ev
    except Exception as exc:  # noqa: BLE001
        return DenseEvidence(status="failed", notes=["稠密通道不可用: %s" % exc])


def material_from_scene(scene: str) -> str:
    """场景 → 材料类型：票据/财务属于版式材料，其余按自然图像处理。"""
    return "document" if str(scene or "").lower() in ("financial", "ticket") else "natural"


def _run_generated(bgr: np.ndarray, cfg: Any, timings: Dict[str, float],
                   material: str = "any") -> List[Any]:
    """AIGC/整幅生成判据族：默认关闭（generated.enabled=false），开时只产证据、不改流程。"""
    if not bool(_get(cfg, "generated.enabled", False)):
        return []
    try:
        from ..channels.generated import analyze_all

        t0 = time.perf_counter()
        out = analyze_all(bgr, cfg, timings=timings, material=material)
        timings["generated_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        return out
    except Exception as exc:  # noqa: BLE001  判据族不可用不得影响主流程
        timings["generated_ms"] = 0.0
        return [PredicateOut.failed("generated", exc)]


def _generated_sources(
    preds: List[Any], cfg: Any, shape: Tuple[int, int], spatial_exists: bool
) -> List[SourceEvidence]:
    """判据输出 → SourceEvidence(kind="gen:<name>")。

    硬规则（docs/AIGC_PREDICATES.md §2）：
    - **未标定（无 calib 表）→ meta.fuse_weight=None**，仲裁里只上报、不进求和；
    - 已标定但配置 fuse_weight 为空 → 同样只上报（不擅自给权重）；
    - 全局判据（soft=None）只有在"完全没有空间源"且 `generated.global_as_full_image` 打开时，
      才铺成整幅均匀图参与融合，否则只上报分数。
    """
    from ..channels.generated import calib as gen_calib

    calib_dir = _get(cfg, "generated.calib_dir", "")
    allow_global = bool(_get(cfg, "generated.global_as_full_image", False))
    out: List[SourceEvidence] = []
    for p in preds:
        if p is None or getattr(p, "status", "failed") != "ok":
            continue
        name = str(p.name)
        key = "generated.predicates.%s.fuse_weight" % name
        weight = _get(cfg, key, None)
        p_val = None
        try:
            p_val = gen_calib.to_p(name, float(p.score_raw), calib_dir,
                                   str(getattr(p, "applicable_to", "any")))
        except Exception:  # noqa: BLE001  标定缺失不是错误
            p_val = None
        calibrated = p_val is not None
        fuse_w = float(weight) if (calibrated and weight not in (None, "", 0, 0.0)) else None

        soft = None
        if p.soft is not None:
            soft = np.clip(np.asarray(p.soft, dtype=np.float32), 0.0, 1.0)
        elif allow_global and not spatial_exists and p_val is not None:
            soft = np.full(shape, float(p_val), dtype=np.float32)   # 整幅模式：全图证据

        meta = {
            "predicate": name,
            "score_p": None if p_val is None else round(float(p_val), 6),
            "fuse_weight": None if fuse_w is None else round(float(fuse_w), 6),
            "calibrated": bool(calibrated),
            "applicable_to": str(getattr(p, "applicable_to", "any")),
            "report_only": fuse_w is None,
        }
        out.append(SourceEvidence(
            kind="gen:%s" % name,
            score=float(p_val if p_val is not None else p.score_raw),
            density=float(getattr(p, "density", 0.0)),
            soft=soft,
            mask=None,
            peak=float(np.max(soft)) if soft is not None and soft.size else 0.0,
            area_ratio=float((soft >= 0.5).mean()) if soft is not None and soft.size else float(
                getattr(p, "density", 0.0)),
            status="ok",
            meta=meta,
        ))
    return out


def run_channels(bgr: np.ndarray, cfg: Any, timings: Optional[Dict[str, float]] = None,
                 material: str = "any") -> Dict[str, Any]:
    """跑 K6(Q) → 稀疏 → （按计划）稠密 →（可选）生成判据族；返回中间证据，不含仲裁。"""
    tim: Dict[str, float] = timings if timings is not None else {}
    block = _run_blocks(bgr, cfg, tim)
    q = block.quality if block is not None and getattr(block, "quality", None) is not None else None
    if bool(_get(cfg, "craf.disable_q", False)):  # 消融：Q 不作为路由输入（块级证据仍保留）
        q = None
    sparse = unified.analyze(bgr, cfg, q=q, timings=tim)
    plan_dict = dict(sparse.plan or {})
    dense = None
    if bool(plan_dict.get("dense", False)):
        dense = _run_dense(bgr, cfg, q, tim)
    generated = _run_generated(bgr, cfg, tim, material)
    return {"q": q, "block": block, "sparse": sparse, "dense": dense, "plan": plan_dict,
            "generated": generated, "material": material}


def _dense_source(
    chfm: Optional[DenseEvidence],
    deep: Optional[DeepEvidence],
    shape: Tuple[int, int],
    cfg: Any,
) -> Optional[SourceEvidence]:
    """稠密源：K5-D(MVSS×ResFCN) 与 K5-C(CHFM) 同算子并集后作为单一源。"""
    h, w = shape
    parts: List[np.ndarray] = []
    notes: List[str] = []
    if deep is not None and deep.soft is not None and not getattr(deep, "degraded", False):
        arr = np.asarray(deep.soft, dtype=np.float32)
        if arr.shape == shape:
            parts.append(np.clip(arr, 0.0, 1.0))
            notes.append("mvss_resfcn")
    if chfm is not None and getattr(chfm, "status", "failed") == "ok" and chfm.soft is not None:
        arr = np.asarray(chfm.soft, dtype=np.float32)
        if arr.shape == shape:
            parts.append(np.clip(arr, 0.0, 1.0))
            notes.append("chfm")
    if not parts:
        return None
    if len(parts) == 1:
        fused = parts[0]
    else:
        p = np.ones(shape, dtype=np.float32)
        for arr in parts:
            p = p * (1.0 - arr)
        fused = np.clip(1.0 - p, 0.0, 1.0).astype(np.float32)
    from ..arbiter.score import compute_s1

    peak = float(fused.max()) if fused.size else 0.0
    cov = float((fused >= 0.5).mean()) if fused.size else 0.0
    words = "+".join(notes)
    return SourceEvidence(
        kind="dense",
        score=float(compute_s1(cov, peak, _get(cfg, "arbiter.s1", None))),
        density=cov,
        soft=fused,
        mask=fused >= float(_get(cfg, "deep.mask_threshold", 0.5)),
        peak=peak,
        area_ratio=cov,
        status="ok",
        meta={"variant": "fused" if len(parts) > 1 else (words or "dense")},
    )


def _sparse_source(sparse: Optional[SparseEvidence], shape: Tuple[int, int]) -> Optional[SourceEvidence]:
    if sparse is None or getattr(sparse, "status", "failed") != "ok" or sparse.mask is None:
        return None
    arr = np.asarray(sparse.mask)
    if arr.ndim == 3:
        arr = np.any(arr > 0, axis=2)
    soft = (arr > 0).astype(np.float32)
    if soft.shape != tuple(shape):
        return None
    stats = sparse.stats or {}
    return SourceEvidence(
        kind="sparse",
        score=float(sparse.score),
        density=float(stats.get("match_density", 0.0) or 0.0),
        soft=soft,
        mask=soft > 0,
        peak=float(soft.max()) if soft.size else 0.0,
        area_ratio=float(soft.mean()) if soft.size else 0.0,
        pair_count=int(sparse.pair_count),
        status="ok",
        meta={"kernels": list(sparse.selected), "keypoint_count": int(sparse.keypoint_count)},
    )


def _block_source(block: Optional[BlockEvidence], shape: Tuple[int, int]) -> Optional[SourceEvidence]:
    if block is None or getattr(block, "status", "failed") != "ok":
        return None
    soft = None if block.post is None else np.asarray(block.post, dtype=np.float32)
    if soft is not None and soft.shape != tuple(shape):
        soft = None
    if soft is None and block.mask is not None:
        m = np.asarray(block.mask)
        soft = (m > 0).astype(np.float32) if m.shape == tuple(shape) else None
    if soft is None:
        return None
    return SourceEvidence(
        kind="block",
        score=float(block.score),
        density=float(block.area_ratio),
        soft=np.clip(soft, 0.0, 1.0),
        mask=(soft >= float((block.params_used or {}).get("threshold", 0.8))),
        peak=float(block.peak),
        area_ratio=float(block.area_ratio),
        uniform_outside=float(block.uniform_outside),
        status="ok",
        meta={"quality": block.quality.to_dict() if block.quality is not None else None},
    )


def arbitrate(
    ev: Dict[str, Any],
    deep: Optional[DeepEvidence],
    cfg: Any,
    scene: str,
    shape: Tuple[int, int],
    timings: Optional[Dict[str, float]] = None,
) -> Tuple[ArbiterResult, TraditionalEvidence, Dict[str, Any]]:
    """三通道 → N 源仲裁；返回 (仲裁结果, legacy 兼容的传统证据, CRAF 附加块)。"""
    tim: Dict[str, float] = timings if timings is not None else {}
    t0 = time.perf_counter()
    sparse: Optional[SparseEvidence] = ev.get("sparse")
    sources: List[SourceEvidence] = []
    dense_src = _dense_source(ev.get("dense"), deep, shape, cfg)
    sparse_src = _sparse_source(sparse, shape)
    block_src = _block_source(ev.get("block"), shape)
    if bool(_get(cfg, "craf.force_two_source", False)):
        block_src = None  # 消融：不喂块级源 → 走既有 B03 两源路径
    for src in (dense_src, sparse_src, block_src):
        if src is not None:
            sources.append(src)
    gen_srcs = _generated_sources(ev.get("generated") or [], cfg, shape, bool(sources))
    sources.extend(gen_srcs)
    if not sources:
        raise ValueError("CRAF 三通道均无可用证据（生成判据也未启用）")
    q_for_arb = None if bool(_get(cfg, "craf.disable_dual_factor", False)) else ev.get("q")
    arb = arbitrate_sources(sources, cfg, image_shape=shape, scene=scene, q=q_for_arb)
    tim["arb_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
    trad = sparse.to_legacy([int(shape[0]), int(shape[1])]) if sparse is not None else TraditionalEvidence(
        status="unavailable", image_shape=[int(shape[0]), int(shape[1])],
        pixel_total=int(shape[0] * shape[1]),
    )
    if trad.pairs and not trad.pair_count:
        trad.pair_count = len(trad.pairs)
    extra = {
        "plan": dict(ev.get("plan") or {}),
        "quality": ev["q"].to_dict() if ev.get("q") is not None else None,
        "material": ev.get("material"),
        "sources": [s.kind for s in sources],
        "source_scores": {s.kind: round(float(s.score), 6) for s in sources},
        "generated": [dict(p.to_dict()) if hasattr(p, "to_dict") else {"name": getattr(p, "name", "?")}
                      for p in (ev.get("generated") or [])],
        "generated_report_only": [s.kind for s in gen_srcs if (s.meta or {}).get("report_only")],
        "sparse": sparse.to_dict() if sparse is not None else None,
        "dense": (ev.get("dense").to_dict() if ev.get("dense") is not None else None),
        "block": (ev.get("block").to_dict() if ev.get("block") is not None else None),
        "kernels": [r.to_dict() for r in (sparse.kernels if sparse is not None else [])],
        "evidence_graph": build_graph(arb, ev, sources),
    }
    return arb, trad, extra


def _node(nid: str, kind: str, label: str, value: Any, source: str = "") -> Dict[str, Any]:
    return {"id": nid, "kind": kind, "label": label, "value": value, "source": source}


def build_graph(arb: ArbiterResult, ev: Dict[str, Any], sources: List[SourceEvidence]) -> Dict[str, Any]:
    """证据图谱（字段与 B03 六件套 / A18 四视图一一映射，前端只加一个视图）。"""
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    q = ev.get("q")
    nodes.append(_node("q", "quality", "编码史",
                       {"qf": None if q is None else q.qf_est,
                        "double": None if q is None else q.double_compressed,
                        "confidence": None if q is None else round(float(q.confidence), 4)},
                       "K6"))
    plan = ev.get("plan") or {}
    nodes.append(_node("plan", "routing", "路由",
                       {"kernels": list(plan.get("kernels", [])),
                        "dense": bool(plan.get("dense", False)),
                        "upscale": bool(plan.get("upscale", False))}, "R0-R8"))
    for r in (ev.get("sparse").kernels if ev.get("sparse") is not None else []):
        nodes.append(_node(r.kernel_id.lower(), "kernel", "%s %s" % (r.kernel_id, "内核"),
                           {"status": r.status, "score": round(float(r.score), 4),
                            "clusters": len(r.clusters)}, r.kernel_id))
        edges.append({"from": "plan", "to": r.kernel_id.lower(), "why": "plan.kernels 命中"})
    if ev.get("dense") is not None:
        nodes.append(_node("k5", "kernel", "K5 稠密",
                           {"variant": ev["dense"].variant,
                            "score": round(float(ev["dense"].score), 4)}, "K5"))
        edges.append({"from": "plan", "to": "k5", "why": "plan.dense=true"})
    if ev.get("block") is not None:
        nodes.append(_node("k6", "kernel", "K6 块级",
                           {"score": round(float(ev["block"].score), 4),
                            "area_ratio": round(float(ev["block"].area_ratio), 4)}, "K6"))
        if q is not None:
            edges.append({"from": "q", "to": "plan", "why": "Q 调制路由与参数"})
    score_map = {s.kind: s for s in sources}
    for kind, label in (("dense", "稠密源"), ("sparse", "稀疏源"), ("block", "块级源")):
        src = score_map.get(kind)
        if src is not None:
            w = float((arb.extras or {}).get("weights", {}).get(kind, 1.0))
            nodes.append(_node(kind[0] if kind != "block" else "b", "evidence", label,
                               {"s": round(float(src.score), 4), "w": round(w, 4)}, kind))
            edges.append({"from": kind[0] if kind != "block" else "b", "to": "verdict",
                          "why": "w>=tau 直接并集" if w >= 0.5 else "w<tau 需锚定佐证"})
    nodes.append(_node("verdict", "verdict", "判定",
                       {"is_tampered": bool(arb.is_tampered), "verdict": arb.verdict,
                        "stage": arb.stage, "decision": arb.decision,
                        "confidence": round(float(arb.confidence), 1)}, "A4/A5"))
    return {"nodes": nodes, "edges": edges}


def evidence_graph_summary(graph: Dict[str, Any]) -> Dict[str, Any]:
    return {"node_count": len(graph.get("nodes", [])), "edge_count": len(graph.get("edges", []))}
