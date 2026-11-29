"""CRAF 的 N 源证据级仲裁（docs/CRAF_DESIGN.md §3.5 / §5）。

三件事：
1. `fuse_n`：N 源 noisy-OR 的锚定扩展。**两源输入时与 B03 现行 fuse_masks 逐像素一致**
   （单测 test_nsource 锁定：dense 权重恒 1（可信源），sparse 权重 w 只在 w>=tau 时切换
   "直接并集 / 需锚定佐证"，因此 w 取任意值都退化为 fuse_masks 的两个分支）。
2. `arbitrate_sources`：两源且为 (dense, sparse) 时**直接委托既有 B03 路径**（runner.arbitrate），
   这样"向后兼容"不是靠重写一遍公式来保证，而是靠复用同一段代码；
   三源（dense+sparse+block）才走 N 源合成。
3. `removal_joint`：单区移除的跨源联合判据——六篇论文都只处理"成对相似"，
   移除类（无复制对、只改局部统计）是融合后才有能力补上的缺口。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ..dgcommon.types import (
    ArbiterResult,
    DeepEvidence,
    QualityPrior,
    TraditionalEvidence,
)
from .fusion import check_operator, fuse_masks
from .weight import adaptive_weight

__all__ = ["SourceEvidence", "fuse_n", "arbitrate_sources", "removal_joint"]


@dataclass
class SourceEvidence:
    kind: str                       # sparse | dense | block
    score: float = 0.0
    density: float = 0.0            # 密度类统计量（对数/覆盖度/连通面积）
    soft: Optional[np.ndarray] = None
    mask: Optional[np.ndarray] = None
    peak: float = 0.0
    area_ratio: float = 0.0
    pair_count: int = 0
    uniform_outside: float = 0.0
    weight_scene: float = 1.0       # 场景系数矩阵查表值（A23 §3.5，待标定）
    status: str = "ok"
    meta: Dict[str, Any] = field(default_factory=dict)


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _as_soft(src: SourceEvidence, shape: Tuple[int, int]) -> np.ndarray:
    if src.soft is not None:
        arr = np.clip(np.asarray(src.soft, dtype=np.float32), 0.0, 1.0)
        if arr.shape == shape:
            return arr
    if src.mask is not None:
        arr = np.asarray(src.mask)
        if arr.ndim == 3:
            arr = np.any(arr > 0, axis=2)
        arr = (arr > 0).astype(np.float32)
        if arr.shape == shape:
            return arr
    return np.zeros(shape, dtype=np.float32)


def fuse_n(
    softs: Sequence[np.ndarray],
    weights: Sequence[float],
    tau: float = 0.5,
    thr_prob: float = 0.5,
    operator: str = "noisy_or_2d",
) -> Tuple[np.ndarray, np.ndarray]:
    """N 源锚定 noisy-OR：可信源(w>=tau)直接并集，弱源(w<tau)需其它源的最大值佐证。"""
    op = check_operator(str(operator))
    if not softs:
        raise ValueError("fuse_n 至少需要一个源")
    shape = np.asarray(softs[0]).shape
    arrs = [np.clip(np.asarray(s, dtype=np.float32), 0.0, 1.0) for s in softs]
    for a in arrs:
        if a.shape != shape:
            raise ValueError("fuse_n 源尺寸不一致：%s vs %s" % (a.shape, shape))
    ws = [float(w) for w in weights]
    if len(ws) != len(arrs):
        raise ValueError("weights 数与源数不一致")
    if op == "noisy_or_union":
        ws = [max(float(tau), w) for w in ws]
    p = np.ones(shape, dtype=np.float32)
    for i, arr in enumerate(arrs):
        if ws[i] >= float(tau):
            p = p * (1.0 - arr)
        else:
            others = [arrs[j] for j in range(len(arrs)) if j != i]
            anchor = np.max(others, axis=0) if others else np.zeros(shape, dtype=np.float32)
            p = p * (1.0 - arr * anchor)
    p_final = np.clip(1.0 - p, 0.0, 1.0).astype(np.float32)
    return p_final, p_final >= float(thr_prob)


def removal_joint(
    block: Optional[SourceEvidence],
    sparse: Optional[SourceEvidence],
    dense: Optional[SourceEvidence],
    cfg: Any = None,
) -> bool:
    """单区移除联合判据（自定）：块级强且区外均匀，同时稀疏/稠密都弱 → 判移除类。"""
    if block is None or block.status != "ok":
        return False
    if not bool(_get(cfg, "arbiter.removal.enabled", True)):  # 消融：关掉联合判据
        return False
    theta_blk = float(_get(cfg, "arbiter.removal.theta_blk", 0.5))
    theta_low = float(_get(cfg, "arbiter.removal.theta_low", 0.5))
    a_min = float(_get(cfg, "arbiter.removal.area_min", 0.002))
    if float(block.peak) < theta_blk or float(block.area_ratio) < a_min:
        return False
    if float(block.uniform_outside) < 0.5:
        return False
    if sparse is not None and float(sparse.score) > theta_low:
        return False
    if dense is not None and float(dense.score) > theta_low:
        return False
    return True


def _two_source_b03(
    dense: SourceEvidence, sparse: SourceEvidence, cfg: Any, shape: Tuple[int, int]
) -> ArbiterResult:
    """两源旧口径：重建 DeepEvidence / TraditionalEvidence 后委托 B03 路径（逐位一致）。"""
    from .runner import arbitrate

    d = _as_soft(dense, shape)
    s = _as_soft(sparse, shape)
    deep = DeepEvidence(
        soft=d,
        peak=float(dense.peak),
        pixel_cov_deep=float(dense.area_ratio),
        max_score=float(dense.score),
        is_tampered=False,
        confidence=0.0,
        device="craf",
    )
    trad = TraditionalEvidence(
        pairs=[],
        clusters=[],
        pair_count=int(sparse.pair_count),
        cluster_area_ratio=float(sparse.area_ratio),
        match_density=float(sparse.density),
        trad_mask=np.where(s > 0, np.uint8(1), np.uint8(0)),
        status="ok" if sparse.status == "ok" else sparse.status,
        keypoint_count=int(sparse.meta.get("keypoint_count", 0) or 0),
        pixel_total=int(shape[0] * shape[1]),
        image_shape=[int(shape[0]), int(shape[1])],
    )
    return arbitrate(deep, trad, cfg, image_shape=shape)


def _attach_v2(res: ArbiterResult, sources: Sequence[SourceEvidence], cfg: Any) -> ArbiterResult:
    """S1–S3 旁路：只把 v2 可疑度写进 extras，裁决字段一动不动（默认关闭）。"""
    from .v2 import suspicion

    if not bool(_get(cfg, "fusion_v2.enabled", False)):
        return res
    p: Dict[str, float] = {}
    for s in sources:
        v = (s.meta or {}).get("score_p")
        if v is not None:
            p[str(s.kind)] = float(v)
    try:
        rep = suspicion(p, cfg)
    except Exception as exc:  # noqa: BLE001  上报失败不得影响主流程
        rep = {"error": "%s: %s" % (type(exc).__name__, exc)}
    res.extras = dict(res.extras or {})
    res.extras["fusion_v2"] = rep if rep is not None else {
        "skipped": "已标定 p 的源不足 2 个（未标定判据不得入融合）",
        "n_p": len(p), "p": {k: round(float(v), 6) for k, v in p.items()}}
    return res


def arbitrate_sources(
    sources: Sequence[SourceEvidence],
    cfg: Any,
    image_shape: Optional[Tuple[int, int]] = None,
    scene: str = "free",
    q: Optional[QualityPrior] = None,
) -> ArbiterResult:
    """N 源仲裁入口。两源 (dense, sparse) → B03 逐位一致；三源 → N 源合成。"""
    t0 = time.perf_counter()
    usable = [s for s in sources if s is not None and s.status == "ok"
              and (s.soft is not None or s.mask is not None or str(s.kind).startswith("gen:"))]
    if not usable:
        raise ValueError("没有任何可用证据源，无法仲裁")
    shape: Tuple[int, int]
    if image_shape is not None:
        shape = (int(image_shape[0]), int(image_shape[1]))
    else:
        spatial = [s for s in usable if s.soft is not None or s.mask is not None]
        if not spatial:
            raise ValueError("没有任何空间证据源（生成判据只能上报分数，不足以定位）")
        base = spatial[0].soft if spatial[0].soft is not None else spatial[0].mask
        arr = np.asarray(base)
        shape = (int(arr.shape[0]), int(arr.shape[1]))

    by_kind: Dict[str, SourceEvidence] = {}
    for s in usable:
        cur = by_kind.get(s.kind)
        if cur is None or float(s.score) > float(cur.score):
            by_kind[s.kind] = s
    dense = by_kind.get("dense")
    sparse = by_kind.get("sparse")
    block = by_kind.get("block")
    # 生成判据族（AIGC/整幅生成）：kind="gen:<name>"，权重由 craf 按标定表折算后写进 meta.fuse_weight；
    # 未标定 → fuse_weight 缺省/0 → 不参与求和（只上报），见 docs/AIGC_PREDICATES.md
    gen_sources = [s for s in usable if str(s.kind).startswith("gen:")]

    if dense is not None and sparse is not None and block is None and not gen_sources:
        res = _two_source_b03(dense, sparse, cfg, shape)
        res.extras = dict(res.extras or {})
        res.extras.update({"sources": ["dense", "sparse"], "mode": "b03_two_source",
                           "scene": scene})
        return _attach_v2(res, usable, cfg)

    tau = float(_get(cfg, "arbiter.tau_weight", 0.5))
    thr = float(_get(cfg, "arbiter.thr_prob", 0.5))
    op = str(_get(cfg, "arbiter.operator", "noisy_or_2d"))
    matrix = _get(cfg, "arbiter.matrix", {}) or {}
    scene_w = matrix.get(scene, {}) if isinstance(matrix, dict) else {}
    q_conf = float(getattr(q, "confidence", 1.0)) if q is not None else 1.0
    c_factor = min(1.0, max(0.7, 0.7 + 0.3 * q_conf))

    softs: List[np.ndarray] = []
    weights: List[float] = []
    kinds: List[str] = []
    ws: Dict[str, float] = {}
    for s in [dense, block, sparse]:
        if s is None:
            continue
        s_soft = _as_soft(s, shape)
        if s.kind == "dense":
            w = 1.0
        elif s.kind == "block":
            w = float(_get(cfg, "arbiter.block_weight", 0.4)) * float(
                scene_w.get("block", s.weight_scene)) * c_factor
        else:
            base = adaptive_weight(int(s.pair_count), cfg)
            w = float(base) * float(s.weight_scene) * c_factor
            w = min(float(_get(cfg, "arbiter.w_range", [0.15, 0.80])[1]), w)
        softs.append(s_soft)
        weights.append(w)
        kinds.append(s.kind)
        ws[s.kind] = w

    gen_report_only: List[str] = []
    for s in gen_sources:
        w_gen = float((s.meta or {}).get("fuse_weight") or 0.0) * c_factor
        if w_gen <= 0.0 or (s.soft is None and s.mask is None):
            # 未标定 / 配置未给权重 / 纯全局判据（无空间图）→ 只上报，不进求和
            gen_report_only.append(str(s.kind))
            continue
        softs.append(_as_soft(s, shape))
        weights.append(w_gen)
        kinds.append(s.kind)
        ws[s.kind] = w_gen

    if not softs:
        raise ValueError("没有可用的证据源（生成判据均未标定，且 dense/sparse/block 皆缺失）")

    p_final, final_mask = fuse_n(softs, weights, tau=tau, thr_prob=thr, operator=op)
    tampered_ratio = float(final_mask.mean()) if final_mask.size else 0.0

    s1 = float(dense.score) if dense is not None else 0.0
    s2 = float(sparse.score) if sparse is not None else 0.0
    peak = float(np.max(p_final)) if p_final.size else 0.0
    min_area = float(_get(cfg, "deep.min_area_ratio", 0.001))
    peak_thr = float(_get(cfg, "deep.peak_threshold", 0.5))
    is_tampered = bool(peak >= peak_thr and tampered_ratio >= min_area)
    confidence = round(100.0 * peak if is_tampered else 100.0 * (1.0 - peak), 1)
    removed = removal_joint(block, sparse, dense, cfg)
    need_review = bool(not is_tampered and tampered_ratio >= min_area * 0.5)
    if removed:
        is_tampered = True
        confidence = max(confidence, round(100.0 * float(block.peak), 1))
        need_review = False
    from .runner import verdict_of

    verdict = verdict_of(is_tampered, need_review, available=True)
    res = ArbiterResult(
        s1=s1, s2=s2, divergence=float(abs(s1 - s2)),
        w=float(ws.get("sparse", 0.15)),
        stage="conflict" if abs(s1 - s2) > float(
            _get(cfg, "arbiter.stage_thresholds", {}).get("conflict", 0.45)) else "consistent",
        branch="weighted_fusion", need_review=need_review,
        p_final=p_final, final_mask=final_mask,
        tampered_ratio=tampered_ratio, is_tampered=is_tampered,
        confidence=confidence, verdict=verdict,
        operator=op, decision="fusion",
        degraded=bool(dense is None or sparse is None),
        degraded_reason=("dense_unavailable" if dense is None
                         else ("sparse_unavailable" if sparse is None else None)),
        extras={
            "sources": list(kinds), "mode": "nsource",
            "gen_sources": [k for k in kinds if str(k).startswith("gen:")],
            "gen_report_only": list(gen_report_only),
            "weights": {k: round(float(v), 6) for k, v in ws.items()},
            "scene": scene, "scene_matrix_hit": bool(scene_w),
            "c_factor": round(float(c_factor), 4),
            "removal_joint": bool(removed),
            "block_score": round(float(block.score), 6) if block is not None else None,
            "s_block": round(float(block.score), 6) if block is not None else None,
            "uniform_outside": round(float(block.uniform_outside), 4) if block is not None else None,
            "tau_weight": tau, "thr_prob": thr,
        },
        timings={"arb_ms": round((time.perf_counter() - t0) * 1000.0, 3)},
    )
    return _attach_v2(res, usable, cfg)
