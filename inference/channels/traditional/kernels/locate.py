"""簇级定位统一收口（T5：RANSAC 仿射 + 双向 ZNCC + bbox）——K1/K4 共用。

为什么单独一个文件：K1（P1）与 K4（P2）的差别只在"怎么得到簇"，一旦得到簇，
"定仿射 → 定权重 → 出掩膜"的收敛过程完全相同；把这段收敛放在一处，
才保证 CRAF 内部各内核输出同形、可被统一仲裁消费。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from ....dgcommon.types import Cluster, MatchPair
from .. import ransac, zncc

__all__ = ["locate", "bbox_from_points"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def bbox_from_points(points: np.ndarray, shape: Sequence[int]) -> Optional[List[int]]:
    """点集 → [x, y, w, h]（整数像素，裁剪到图像内）。"""
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    if pts.size == 0:
        return None
    h, w = int(shape[0]), int(shape[1])
    x0 = int(np.floor(pts[:, 0].min()))
    y0 = int(np.floor(pts[:, 1].min()))
    x1 = int(np.ceil(pts[:, 0].max()))
    y1 = int(np.ceil(pts[:, 1].max()))
    x0, y0 = max(0, min(w - 1, x0)), max(0, min(h - 1, y0))
    x1, y1 = max(x0 + 1, min(w, x1)), max(y0 + 1, min(h, y1))
    return [x0, y0, int(x1 - x0), int(y1 - y0)]


def locate(
    clusters: List[Cluster],
    pairs: Sequence[MatchPair],
    gray: np.ndarray,
    shape: Sequence[int],
    cfg: Any,
    notes: Optional[List[str]] = None,
) -> Dict[int, np.ndarray]:
    """RANSAC 定仿射 + ZNCC 定权；原地写 cluster 字段；返回 {cluster_id: bool 掩膜}。"""
    notes = notes if notes is not None else []
    h, w = int(shape[0]), int(shape[1])
    pair_by_id = {int(p.pair_id): p for p in pairs}
    min_in = int(_get(cfg, "traditional.ransac.min_inliers", 3))
    masks: Dict[int, np.ndarray] = {}
    for cl in clusters:
        member = [pair_by_id[i] for i in cl.pair_ids if i in pair_by_id]
        if not member:
            cl.dropped = True
            continue
        res = ransac.estimate(cl, member, cfg)
        cl.affine = res["affine"]
        cl.inlier_count = len(res["inliers"])
        inlier_ids = {int(i) for i in res["inliers"]}
        for p in member:
            p.inlier = int(p.pair_id) in inlier_ids
        note = str(res.get("note", ""))
        if note and note not in notes:
            notes.append(note)
        if cl.inlier_count < min_in and not cl.fallback:
            cl.dropped = True
    for cl in clusters:
        if cl.dropped:
            continue
        member = [pair_by_id[i] for i in cl.pair_ids if i in pair_by_id]
        usable = member if cl.fallback else [p for p in member if p.inlier]
        if not usable:
            usable = member
        zres = zncc.score_cluster(gray, usable, cl.affine, cfg)
        cl.mask = np.asarray(zres["mask"]).astype(bool)
        cl.mask_area = int(zres["area"])
        cl.area_ratio = float(zres["area"]) / float(max(1, h * w))
        cl.zncc_side = zres["side"]
        cl.zncc_peak = float(zres["peak"])
        if zres["note"] and zres["note"] not in notes:
            notes.append(str(zres["note"]))
        pts = np.array([p.src_xy for p in member] + [p.dst_xy for p in member], dtype=np.float64)
        cl.bbox = bbox_from_points(pts, (h, w)) if pts.size else None
        for p in member:
            p.zncc = float(zres["peak"])
            p.zncc_side = zres["side"]
        masks[int(cl.cluster_id)] = cl.mask
    return masks
