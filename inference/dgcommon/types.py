"""DG 共享数据结构（跨通道 / 仲裁 / 证据 / API 的唯一定义）。

约束：
- 本模块只依赖 numpy，可在没有 torch / cv2 / flask 的环境下 import。
- 所有 dataclass 的 to_dict() 返回 JSON 可序列化对象，字段名与
  _技术梳理/41_B线与A线代码补齐技术方案.md 3.1.1、3.2.1、3.3 节一致。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

__all__ = [
    "Keypoint",
    "MatchPair",
    "Cluster",
    "DeepEvidence",
    "TraditionalEvidence",
    "ArbiterResult",
    "QualityPrior",
    "KernelResult",
    "SparseEvidence",
    "DenseEvidence",
    "BlockEvidence",
    "STAGES",
    "BRANCHES",
    "VERDICTS",
    "STAGE_ZH",
]

STAGES = ("consistent", "weighted_disagreement", "conflict", "insufficient_traditional", "insufficient_deep")
BRANCHES = ("weighted_fusion", "fusion_need_review", "conflict_prior", "deep_only", "trad_only")
VERDICTS = ("real", "fake", "suspicious", "undetermined")

STAGE_ZH = {
    "consistent": "一致",
    "weighted_disagreement": "加权分歧",
    "conflict": "冲突",
    "insufficient_traditional": "传统通道不可用",
    "insufficient_deep": "深度通道不可用",
}


def _xy(xy: Sequence[float]) -> List[float]:
    return [round(float(xy[0]), 3), round(float(xy[1]), 3)]


@dataclass
class Keypoint:
    """SIFT 关键点（T1 产物）。坐标已是原图坐标系。"""

    x: float
    y: float
    size: float
    angle: float
    layer: int
    index: int = -1
    descriptor: Optional[np.ndarray] = None
    # P1 式(2) 的重叠分层下，一个关键点可同时属于相邻两层（只增字段，legacy 保持空）
    layers: List[int] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x": round(float(self.x), 3),
            "y": round(float(self.y), 3),
            "size": round(float(self.size), 3),
            "angle": round(float(self.angle), 3),
            "layer": int(self.layer),
            "layers": [int(v) for v in (self.layers or [self.layer])],
            "index": int(self.index),
        }


@dataclass
class MatchPair:
    """匹配对（T2 生成、T3 过滤、T4 入簇、T5 定权、仲裁 A1 消费）。

    坐标为原图坐标系；dist 为描述子欧氏距离；ratio 为 G2NN 最近邻/次近邻比值。
    """

    pair_id: int
    layer: int
    src_xy: Sequence[float]
    dst_xy: Sequence[float]
    dist: float
    ratio: float
    tendency_bits: List[int] = field(default_factory=list)
    n_hits: int = 0
    sparsity_count: int = 0
    cluster_id: Optional[int] = None
    inlier: bool = False
    zncc: Optional[float] = None
    zncc_side: Optional[str] = None
    # E01 ξ=20 可疑区半径用：两端关键点尺度（无 cv2/SIFT 时为 None）
    src_scale: Optional[float] = None
    dst_scale: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pair_id": int(self.pair_id),
            "layer": int(self.layer),
            "src_xy": _xy(self.src_xy),
            "dst_xy": _xy(self.dst_xy),
            "dist": round(float(self.dist), 4),
            "ratio": round(float(self.ratio), 4),
            "tendency_bits": [int(b) for b in self.tendency_bits],
            "n_hits": int(self.n_hits),
            "sparsity_count": int(self.sparsity_count),
            "cluster_id": None if self.cluster_id is None else int(self.cluster_id),
            "inlier": bool(self.inlier),
            "zncc": None if self.zncc is None else round(float(self.zncc), 4),
            "zncc_side": self.zncc_side,
            "src_scale": None if self.src_scale is None else round(float(self.src_scale), 3),
            "dst_scale": None if self.dst_scale is None else round(float(self.dst_scale), 3),
        }


@dataclass
class Cluster:
    """可变簇（T4）经 RANSAC/ZNCC 定权（T5）后的结构。

    bbox 语义：[x, y, w, h]，整数像素，左上原点（与 evidence.boxes 一致，便于前端复用）。
    affine 语义：[a, b, tx, c, d, ty]，对应 cv2.estimateAffinePartial2D 的 2x3 矩阵展平。
    """

    cluster_id: int
    pair_ids: List[int] = field(default_factory=list)
    affine: Optional[List[float]] = None
    bbox: Optional[List[int]] = None
    mask_area: int = 0
    area_ratio: float = 0.0
    zncc_side: Optional[str] = None
    merged_from: List[int] = field(default_factory=list)
    fallback: bool = False
    dropped: bool = False
    inlier_count: int = 0
    zncc_peak: Optional[float] = None
    # CRAF：簇的真实 bool 掩膜（原图坐标）；legacy 路径不填，to_dict 不暴露
    mask: Optional[np.ndarray] = None
    # CRAF：产生该簇的内核 id（融合后溯源）；legacy 路径为 None
    kernel_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cluster_id": int(self.cluster_id),
            "pair_ids": [int(p) for p in self.pair_ids],
            "affine": None if self.affine is None else [round(float(v), 6) for v in self.affine],
            "bbox": None if self.bbox is None else [int(v) for v in self.bbox],
            "mask_area": int(self.mask_area),
            "area_ratio": round(float(self.area_ratio), 6),
            "zncc_side": self.zncc_side,
            "merged_from": [int(m) for m in self.merged_from],
            "fallback": bool(self.fallback),
            "dropped": bool(self.dropped),
            "inlier_count": int(self.inlier_count),
            "zncc_peak": None if self.zncc_peak is None else round(float(self.zncc_peak), 4),
            "kernel_id": self.kernel_id,
        }


@dataclass
class DeepEvidence:
    """深度通道输出契约（3.1.1 节）。soft 为 0-1 的 float32[H][W]。"""

    soft: Optional[np.ndarray] = None
    deep_mask: Optional[np.ndarray] = None
    peak: float = 0.0
    pixel_cov_deep: float = 0.0
    max_score: float = 0.0
    is_tampered: bool = False
    confidence: float = 0.0
    device: str = "unknown"
    degraded: bool = False
    degraded_reason: Optional[str] = None
    aspect_preserved: bool = False
    color_converted: bool = False
    fusion_enabled: bool = True
    timings: Dict[str, float] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    images: Dict[str, np.ndarray] = field(default_factory=dict)
    model_ver: Dict[str, str] = field(default_factory=dict)
    shape: Optional[List[int]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "peak": round(float(self.peak), 6),
            "pixel_cov_deep": round(float(self.pixel_cov_deep), 6),
            "max_score": round(float(self.max_score), 6),
            "is_tampered": bool(self.is_tampered),
            "confidence": round(float(self.confidence), 1),
            "device": self.device,
            "degraded": bool(self.degraded),
            "degraded_reason": self.degraded_reason,
            "aspect_preserved": bool(self.aspect_preserved),
            "color_converted": bool(self.color_converted),
            "fusion_enabled": bool(self.fusion_enabled),
            "timings": {k: round(float(v), 3) for k, v in self.timings.items()},
            "notes": list(self.notes),
            "model_ver": dict(self.model_ver),
            "shape": list(self.shape) if self.shape else None,
        }


@dataclass
class TraditionalEvidence:
    """传统通道输出（T6 六项证据 + 仲裁所需派生量）。"""

    pairs: List[MatchPair] = field(default_factory=list)
    clusters: List[Cluster] = field(default_factory=list)
    pair_count: int = 0
    cluster_count: int = 0
    cluster_area_ratio: float = 0.0
    match_density: float = 0.0
    trad_mask: Optional[np.ndarray] = None
    status: str = "ok"
    fallback: bool = False
    insufficient_keypoints: bool = False
    truncated_pairs: bool = False
    truncated_clusters: bool = False
    trend_mode: str = "affine_hypothesis"
    timings: Dict[str, float] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    keypoint_count: int = 0
    pair_count_raw: int = 0
    pixel_total: int = 0
    image_shape: Optional[List[int]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pair_count": int(self.pair_count),
            "pair_count_raw": int(self.pair_count_raw),
            "cluster_count": int(self.cluster_count),
            "cluster_area_ratio": round(float(self.cluster_area_ratio), 6),
            "match_density": round(float(self.match_density), 6),
            "status": self.status,
            "fallback": bool(self.fallback),
            "insufficient_keypoints": bool(self.insufficient_keypoints),
            "truncated_pairs": bool(self.truncated_pairs),
            "truncated_clusters": bool(self.truncated_clusters),
            "trend_mode": self.trend_mode,
            "keypoint_count": int(self.keypoint_count),
            "timings": {k: round(float(v), 3) for k, v in self.timings.items()},
            "notes": list(self.notes),
            "pixel_total": int(self.pixel_total),
            "image_shape": list(self.image_shape) if self.image_shape else None,
        }


@dataclass
class ArbiterResult:
    """仲裁层输出（A1-A5）。p_final 为 float32[H][W]，final_mask 为 bool[H][W]。"""

    s1: float = 0.0
    s2: float = 0.0
    divergence: float = 0.0
    w: float = 0.15
    stage: str = "consistent"
    branch: str = "weighted_fusion"
    need_review: bool = False
    p_final: Optional[np.ndarray] = None
    final_mask: Optional[np.ndarray] = None
    tampered_ratio: float = 0.0
    is_tampered: bool = False
    confidence: float = 0.0
    verdict: str = "real"
    rationale: List[Dict[str, Any]] = field(default_factory=list)
    degraded: bool = False
    degraded_reason: Optional[str] = None
    operator: str = "noisy_or_2d"
    decision: str = "fusion"
    timings: Dict[str, float] = field(default_factory=dict)
    extras: Dict[str, Any] = field(default_factory=dict)

    def metrics(self) -> Dict[str, Any]:
        return {
            "calibrated": False,
            "s1": round(float(self.s1), 6),
            "s2": round(float(self.s2), 6),
            "divergence": round(float(self.divergence), 6),
            "w": round(float(self.w), 6),
            "stage": self.stage,
            "branch": self.branch,
            "need_review": bool(self.need_review),
            "tampered_ratio": round(float(self.tampered_ratio), 6),
            "is_tampered": bool(self.is_tampered),
            "confidence": round(float(self.confidence), 1),
            "operator": self.operator,
            "degraded": bool(self.degraded),
            "degraded_reason": self.degraded_reason,
        }

    def to_dict(self) -> Dict[str, Any]:
        d = self.metrics()
        d["decision"] = self.decision
        d["rationale"] = list(self.rationale)
        d["timings"] = {k: round(float(v), 3) for k, v in self.timings.items()}
        d["extras"] = dict(self.extras)
        return d


@dataclass
class QualityPrior:
    """条件项 Q：整图编码史先验（CRAF §2.1）。

    q1 为 15 个低频量化步长估计（空表示未估出）；confidence 是安全阀：
    低于 quality.min_confidence 时路由必须退回固定阈值，不得用不可信 Q 调制参数。
    """

    q1: List[float] = field(default_factory=list)
    qf_est: Optional[float] = None
    double_compressed: Optional[bool] = None
    blockiness: float = 0.0
    confidence: float = 0.0
    status: str = "ok"
    timings: Dict[str, float] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    def trusted(self, cfg: Any = None) -> bool:
        """Q 是否可用于调制参数（status=ok 且置信度达标）。"""
        min_conf = 0.5
        if cfg is not None and hasattr(cfg, "get"):
            min_conf = float(cfg.get("quality.min_confidence", 0.5))
        return self.status == "ok" and float(self.confidence) >= float(min_conf) and bool(self.q1)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "q1": [round(float(v), 4) for v in self.q1],
            "qf_est": None if self.qf_est is None else round(float(self.qf_est), 2),
            "double_compressed": self.double_compressed,
            "blockiness": round(float(self.blockiness), 6),
            "confidence": round(float(self.confidence), 4),
            "status": self.status,
            "timings": {k: round(float(v), 3) for k, v in self.timings.items()},
            "notes": list(self.notes),
        }


@dataclass
class KernelResult:
    """稀疏内核统一输出（CRAF §2.2）。四个内核必须同形，mask 为原图坐标 bool[H][W]。"""

    kernel_id: str
    status: str = "ok"
    pairs: List[MatchPair] = field(default_factory=list)
    clusters: List[Cluster] = field(default_factory=list)
    mask: Optional[np.ndarray] = None
    score: float = 0.0
    params_used: Dict[str, Any] = field(default_factory=dict)
    fallback: bool = False
    notes: List[str] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kernel_id": self.kernel_id,
            "status": self.status,
            "pair_count": len(self.pairs),
            "cluster_count": len(self.clusters),
            "clusters": [c.to_dict() for c in self.clusters],
            "score": round(float(self.score), 6),
            "params_used": dict(self.params_used),
            "fallback": bool(self.fallback),
            "notes": list(self.notes),
            "timings": {k: round(float(v), 3) for k, v in self.timings.items()},
        }


@dataclass
class DenseEvidence:
    """稠密通道（K5-C CHFM+PM 或 K5-D MVSS×ResFCN）统一输出（CRAF §2.3）。"""

    soft: Optional[np.ndarray] = None
    mask: Optional[np.ndarray] = None
    peak: float = 0.0
    pixel_cov: float = 0.0
    score: float = 0.0
    variant: str = "chfm"
    status: str = "ok"
    offset_field: Optional[np.ndarray] = None
    params_used: Dict[str, Any] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "variant": self.variant,
            "status": self.status,
            "peak": round(float(self.peak), 4),
            "pixel_cov": round(float(self.pixel_cov), 6),
            "score": round(float(self.score), 6),
            "params_used": dict(self.params_used),
            "notes": list(self.notes),
            "timings": {k: round(float(v), 3) for k, v in self.timings.items()},
        }


@dataclass
class BlockEvidence:
    """块级通道（K6，P4）输出：块后验 + 编码史 Q（CRAF §2.3）。"""

    post: Optional[np.ndarray] = None
    mask: Optional[np.ndarray] = None
    peak: float = 0.0
    area_ratio: float = 0.0
    uniform_outside: float = 0.0
    score: float = 0.0
    quality: Optional[QualityPrior] = None
    status: str = "ok"
    params_used: Dict[str, Any] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "peak": round(float(self.peak), 4),
            "area_ratio": round(float(self.area_ratio), 6),
            "uniform_outside": round(float(self.uniform_outside), 4),
            "score": round(float(self.score), 6),
            "quality": self.quality.to_dict() if self.quality is not None else None,
            "params_used": dict(self.params_used),
            "notes": list(self.notes),
            "timings": {k: round(float(v), 3) for k, v in self.timings.items()},
        }


@dataclass
class SparseEvidence:
    """稀疏通道统一输出（替代 TraditionalEvidence 的位置，旧类保留给 legacy 路径）。

    kernels 记录本次实际运行的内核（含 params_used 快照），selected 为参与融合的内核 id。
    """

    plan: Dict[str, Any] = field(default_factory=dict)
    kernels: List[KernelResult] = field(default_factory=list)
    selected: List[str] = field(default_factory=list)
    pairs: List[MatchPair] = field(default_factory=list)
    clusters: List[Cluster] = field(default_factory=list)
    mask: Optional[np.ndarray] = None
    score: float = 0.0
    keypoint_count: int = 0
    pair_count: int = 0
    status: str = "ok"
    stats: Dict[str, Any] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)

    def to_legacy(self, shape: Optional[List[int]] = None) -> TraditionalEvidence:
        """转成既有 TraditionalEvidence（legacy 路径与前端字段继续可用）。"""
        area_ratio = 0.0
        if self.mask is not None:
            area_ratio = float(np.asarray(self.mask).mean())
        pixel_total = 0
        if shape:
            pixel_total = int(shape[0]) * int(shape[1])
        elif self.mask is not None:
            pixel_total = int(np.asarray(self.mask).size)
        pairs = sorted(self.pairs, key=lambda p: int(p.pair_id))
        return TraditionalEvidence(
            pairs=pairs,
            clusters=list(self.clusters),
            pair_count=len(pairs),
            pair_count_raw=int(self.stats.get("pair_count_raw", len(pairs))),
            cluster_count=len(self.clusters),
            cluster_area_ratio=area_ratio,
            match_density=float(self.stats.get("match_density", 0.0)),
            trad_mask=self.mask,
            status=self.status,
            fallback=any(k.fallback for k in self.kernels),
            keypoint_count=int(self.keypoint_count),
            pixel_total=pixel_total,
            image_shape=list(shape) if shape else None,
            timings=dict(self.timings),
            notes=list(self.notes),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "plan": dict(self.plan),
            "kernels": [k.to_dict() for k in self.kernels],
            "selected": list(self.selected),
            "pair_count": int(self.pair_count),
            "cluster_count": len(self.clusters),
            "clusters": [c.to_dict() for c in self.clusters],
            "score": round(float(self.score), 6),
            "keypoint_count": int(self.keypoint_count),
            "status": self.status,
            "stats": dict(self.stats),
            "notes": list(self.notes),
            "timings": {k: round(float(v), 3) for k, v in self.timings.items()},
        }
