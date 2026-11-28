"""传统通道 A 线入口：T1-T6 六环节串接（方案 3.2 / 契约 4.3）。

对外接口：
    analyze(image_bgr, cfg, timings=None) -> TraditionalEvidence   # 永不向上抛异常
    analyze_stub(image_bgr, cfg) -> TraditionalEvidence            # 确定性联调后端
    status(cfg=None) -> dict                                       # {"backend": ...}
    backend_kind(cfg=None) -> "cv2" | "stub" | "unavailable"

后端规则（契约第 9 节）：
- traditional.backend = auto | cv2 | stub。auto：cv2 可用走 cv2；否则 allow_stub=true 走 stub；
  否则不可用 → analyze 返回 status="failed"（notes 写原因），不抛异常。
- stub 输出必须确定性，notes 含 "stub_backend=true, 非真实推理（待核查）"。

timings 六键固定：sift / match / tendency / spectral / ransac / zncc（毫秒）；
传入 timings dict 时会在返回前把六键写回该 dict（保留调用方已有键）。
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ...dgcommon.types import Cluster, MatchPair, TraditionalEvidence
from . import evidence, g2nn, ransac, sift, spectral, tendency, zncc

__all__ = [
    "TIMING_KEYS",
    "STUB_NOTE",
    "analyze",
    "analyze_stub",
    "backend_kind",
    "status",
    "have_cv2",
]

TIMING_KEYS: Tuple[str, ...] = ("sift", "match", "tendency", "spectral", "ransac", "zncc")
STUB_NOTE = "stub_backend=true, 非真实推理（待核查）"
_CV2_STATE: Optional[bool] = None


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def have_cv2() -> bool:
    """cv2 可用性（延迟探测并缓存；模块顶层不 import cv2）。"""
    global _CV2_STATE
    if _CV2_STATE is None:
        _CV2_STATE = ransac.have_cv2()
    return bool(_CV2_STATE)


def backend_kind(cfg: Any = None) -> str:
    """解析传统通道后端：'cv2' / 'stub' / 'unavailable'。"""
    raw = str(_get(cfg, "traditional.backend", "auto")).strip().lower()
    if raw == "cv2":
        return "cv2" if have_cv2() else "unavailable"
    if raw == "stub":
        return "stub"
    if raw == "auto":
        if have_cv2():
            return "cv2"
        return "stub" if bool(_get(cfg, "traditional.allow_stub", False)) else "unavailable"
    return "unavailable"


def status(cfg: Any = None) -> dict:
    """传统通道就绪状态（供 /healthz 与 capabilities 汇总）。"""
    kind = backend_kind(cfg)
    raw = str(_get(cfg, "traditional.backend", "auto"))
    detail = {
        "cv2": "cv2 可用，SIFT/RANSAC/ZNCC 走真实实现",
        "stub": "无 cv2：stub 确定性联调后端（待核查，非真实推理）",
        "unavailable": "无 cv2 且未开启 allow_stub，传统通道不可用",
    }[kind]
    return {
        "backend": kind,
        "available": kind in ("cv2", "stub"),
        "backend_setting": raw,
        "cv2": have_cv2(),
        "allow_stub": bool(_get(cfg, "traditional.allow_stub", False)),
        "enabled": bool(_get(cfg, "traditional.enabled", True)),
        "timing_keys": list(TIMING_KEYS),
        "detail": detail,
    }


def _zero_timings() -> Dict[str, float]:
    return {key: 0.0 for key in TIMING_KEYS}


def _finalize(ev: TraditionalEvidence, tim: Dict[str, float], timings: Optional[dict]) -> TraditionalEvidence:
    """写回六键 timings（毫秒，保留 3 位）；同步调用方传入的 dict。"""
    ev.timings = {key: float(round(float(tim.get(key, 0.0)), 3)) for key in TIMING_KEYS}
    if isinstance(timings, dict):
        timings.update(ev.timings)
    return ev


def _bbox_from_points(points: np.ndarray, shape: Tuple[int, int]) -> List[int]:
    h, w = int(shape[0]), int(shape[1])
    xs = np.asarray(points)[:, 0]
    ys = np.asarray(points)[:, 1]
    x0 = int(max(0, np.floor(xs.min())))
    y0 = int(max(0, np.floor(ys.min())))
    x1 = int(min(w - 1, np.ceil(xs.max())))
    y1 = int(min(h - 1, np.ceil(ys.max())))
    return [x0, y0, max(1, x1 - x0 + 1), max(1, y1 - y0 + 1)]


def _fail(ev: TraditionalEvidence, note: str) -> TraditionalEvidence:
    ev.status = "failed"
    ev.notes.append(note)
    return ev


def analyze(image_bgr: np.ndarray, cfg: Any, timings: Optional[dict] = None) -> TraditionalEvidence:
    """T1-T6 全流程（任何异常都转 status="failed"，不向上抛，契约 4.3）。"""
    tim = _zero_timings()
    ev = TraditionalEvidence(status="failed")
    stage = "init"
    try:
        img = np.asarray(image_bgr) if image_bgr is not None else None
        if img is None or img.ndim < 2:
            return _finalize(_fail(ev, "输入图像非法（None 或维数 < 2）"), tim, timings)
        h, w = int(img.shape[0]), int(img.shape[1])
        if h < 2 or w < 2:
            return _finalize(_fail(ev, "输入图像过小（H=%d, W=%d）" % (h, w)), tim, timings)
        ev.pixel_total = h * w
        ev.image_shape = [h, w]
        ev.trend_mode = str(_get(cfg, "traditional.tendency.mode", "affine_hypothesis"))

        if not bool(_get(cfg, "traditional.enabled", True)):
            return _finalize(_fail(ev, "traditional.enabled=false，传统通道被配置关闭"), tim, timings)

        kind = backend_kind(cfg)
        if kind == "stub":
            stub_ev = analyze_stub(img, cfg)
            return _finalize(stub_ev, _zero_timings(), timings)
        if kind == "unavailable":
            return _finalize(
                _fail(ev, "传统通道不可用：无 cv2 且未开启 allow_stub（backend=%s）"
                      % str(_get(cfg, "traditional.backend", "auto"))),
                tim,
                timings,
            )

        # ---------------- T1：SIFT 关键点（方案 3.2.2） ----------------
        stage = "sift"
        t0 = time.perf_counter()
        kps, scale = sift.extract(img, cfg)  # 需 cv2；坐标已回投原图
        tim["sift"] = (time.perf_counter() - t0) * 1000.0
        ev.keypoint_count = len(kps)
        if abs(float(scale) - 1.0) > 1e-9:
            ev.notes.append("T1 工作分辨率缩放 scale=%.4f，关键点坐标已回投原图" % float(scale))
        min_kp = int(_get(cfg, "traditional.min_keypoints", 10))
        if len(kps) < min_kp:
            ev.insufficient_keypoints = True
            ev.status = "insufficient"
            ev.notes.append("关键点 %d < min_keypoints=%d，传统通道 insufficient（方案 3.2.2 异常项）"
                            % (len(kps), min_kp))
            return _finalize(ev, tim, timings)

        # ---------------- T2：层内匹配 + G2NN（方案 3.2.3） ----------------
        stage = "match"
        t0 = time.perf_counter()
        k = int(_get(cfg, "traditional.g2nn_k", 10))
        raw_pairs: List[MatchPair] = []
        pid = 0
        for layer, idxs in sorted(g2nn.group_by_layer(kps).items()):
            subset = [kps[i] for i in idxs]
            desc, _ = sift.descriptor_matrix(subset)
            for i, j, dist, ratio in g2nn.knn_pairs(desc, k=k, cfg=cfg):
                ki, kj = subset[int(i)], subset[int(j)]
                raw_pairs.append(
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
                pid += 1
        max_pairs = int(_get(cfg, "traditional.max_pairs", 20000))
        ev.pair_count_raw = len(raw_pairs)  # T2 原始匹配对数（截断前）
        raw_pairs, truncated = g2nn.truncate_pairs(raw_pairs, max_pairs)
        ev.truncated_pairs = bool(truncated)
        if truncated:
            ev.notes.append("匹配对超过 max_pairs=%d，已按 dist 升序截断（truncated=true）" % max_pairs)
        tim["match"] = (time.perf_counter() - t0) * 1000.0

        # ---------------- T3：倾向向量 + 稀疏度过滤（方案 3.2.4） ----------------
        stage = "tendency"
        t0 = time.perf_counter()
        pairs, tstats = tendency.filter_pairs(raw_pairs, cfg)
        tim["tendency"] = (time.perf_counter() - t0) * 1000.0
        ev.notes.extend(str(n) for n in tstats.get("notes", []))

        # ---------------- T4：谱聚类（方案 3.2.5） ----------------
        stage = "spectral"
        t0 = time.perf_counter()
        clusters, cstats = spectral.cluster(pairs, cfg)
        tim["spectral"] = (time.perf_counter() - t0) * 1000.0
        ev.fallback = bool(cstats.get("fallback", False))
        ev.truncated_clusters = bool(cstats.get("truncated", False))
        ev.notes.extend(str(n) for n in cstats.get("notes", []))

        # ---------------- T5：RANSAC 仿射 + 双向 ZNCC（方案 3.2.6） ----------------
        stage = "ransac"
        t0 = time.perf_counter()
        pair_by_id = {int(p.pair_id): p for p in pairs}
        masks: Dict[int, np.ndarray] = {}
        ransac_notes: List[str] = []
        for cl in clusters:
            member = [pair_by_id[i] for i in cl.pair_ids if i in pair_by_id]
            res = ransac.estimate(cl, member, cfg)
            cl.affine = res["affine"]
            cl.inlier_count = len(res["inliers"])
            inlier_ids = {int(i) for i in res["inliers"]}
            for p in member:
                p.inlier = int(p.pair_id) in inlier_ids
            note = str(res.get("note", ""))
            if note and note not in ransac_notes:
                ransac_notes.append(note)
            min_in = int(_get(cfg, "traditional.ransac.min_inliers", 3))
            if cl.inlier_count < min_in and not cl.fallback:
                cl.dropped = True  # 内点 < 3 丢弃（方案 3.2.6 异常项）
        ev.notes.extend(ransac_notes)
        tim["ransac"] = (time.perf_counter() - t0) * 1000.0

        stage = "zncc"
        t0 = time.perf_counter()
        gray = sift.to_gray(img)
        for cl in clusters:
            if cl.dropped:
                continue
            member = [pair_by_id[i] for i in cl.pair_ids if i in pair_by_id]
            usable = member if cl.fallback else [p for p in member if p.inlier]
            if not usable:
                usable = member
            zres = zncc.score_cluster(gray, usable, cl.affine, cfg)
            masks[int(cl.cluster_id)] = zres["mask"]
            cl.mask_area = int(zres["area"])
            cl.area_ratio = float(zres["area"]) / float(h * w)
            cl.zncc_side = zres["side"]
            cl.zncc_peak = float(zres["peak"])
            if zres["note"] and zres["note"] not in ev.notes:
                ev.notes.append(str(zres["note"]))
            pts = np.array([p.src_xy for p in member] + [p.dst_xy for p in member], dtype=np.float64)
            cl.bbox = _bbox_from_points(pts, (h, w)) if pts.size else None
            for p in member:
                p.zncc = float(zres["peak"])
                p.zncc_side = zres["side"]
        tim["zncc"] = (time.perf_counter() - t0) * 1000.0

        # ---------------- T6：六项证据汇总（方案 3.2.7） ----------------
        stage = "evidence"
        live = [cl for cl in clusters if not cl.dropped]
        ev.trad_mask = evidence.render_mask(live, (h, w), masks)
        m_sat = float(_get(cfg, "arbiter.m_sat", 60.0))
        summary = evidence.summarize(live, pairs, ev.trad_mask, (h, w), m_sat)
        ev.cluster_area_ratio = float(summary["cluster_area_ratio"])
        ev.pair_count = int(summary["pair_count"])
        ev.cluster_count = int(summary["cluster_count"])
        ev.match_density = float(summary["match_density"])
        ev.pairs = list(pairs)      # T3 过滤后匹配对（含 inlier/zncc 标注）
        ev.clusters = list(clusters)  # 含被丢弃簇（dropped=true），便于复核
        ev.status = "ok"
        ev.notes.append(
            "T6：pair_count=%d、cluster_count=%d、cluster_area_ratio=%.6f、match_density=%.6f"
            % (ev.pair_count, ev.cluster_count, ev.cluster_area_ratio, ev.match_density)
        )
        return _finalize(ev, tim, timings)
    except Exception as exc:  # 铁律 1：传统通道异常不得向上抛（契约 4.3）
        ev.notes.append("传统通道异常（stage=%s）：%s: %s" % (stage, type(exc).__name__, exc))
        return _finalize(_fail(ev, "传统通道异常已捕获，降级为 failed（待核查）"), tim, timings)


def _stub_span(n: int) -> Tuple[int, int]:
    """stub 矩形边界：H/W 的 35%-65%，并对极小图做至少 1px 保护。"""
    n = int(n)
    a = int(round(0.35 * n))
    b = int(round(0.65 * n))
    a = max(0, min(a, max(0, n - 1)))
    b = max(a + 1, min(b, n))
    return a, b


def analyze_stub(image_bgr: np.ndarray, cfg: Any = None) -> TraditionalEvidence:
    """确定性 stub（契约第 9 节）：固定矩形 + 18 合成对 + 1 簇；timings 全 0。"""
    ev = TraditionalEvidence(status="failed")
    img = np.asarray(image_bgr) if image_bgr is not None else None
    if img is None or img.ndim < 2:
        ev.notes.append("stub 输入图像非法（None 或维数 < 2）")
        return ev
    h, w = int(img.shape[0]), int(img.shape[1])
    if h < 2 or w < 2:
        ev.notes.append("stub 输入图像过小（H=%d, W=%d）" % (h, w))
        return ev
    y0, y1 = _stub_span(h)
    x0, x1 = _stub_span(w)
    rect = np.zeros((h, w), dtype=np.uint8)
    rect[y0:y1, x0:x1] = 1
    pixel_total = h * w
    area = int(np.count_nonzero(rect))
    corners = [(x0, y0), (x1 - 1, y0), (x0, y1 - 1), (x1 - 1, y1 - 1)]
    pairs: List[MatchPair] = []
    for i in range(18):
        cx, cy = corners[i % 4]
        jx = float(((i * 7) % 11) - 5) * 0.5  # -2.5 .. 2.5 px 确定性抖动
        jy = float(((i * 13) % 17) - 8) * 0.5
        src = (cx + jx, cy + jy)
        dst = (src[0] + 6.0, src[1] - 4.0)
        pairs.append(
            MatchPair(
                pair_id=i,
                layer=i % 13,
                src_xy=src,
                dst_xy=dst,
                dist=float(round(10.0 + 0.5 * i, 3)),
                ratio=0.4,
                tendency_bits=[],
                n_hits=0,
                sparsity_count=0,
                cluster_id=0,
                inlier=True,
                zncc=None,
                zncc_side=None,
            )
        )
    bbox = [x0, y0, max(1, x1 - x0), max(1, y1 - y0)]
    zc = Cluster(
        cluster_id=0,
        pair_ids=[p.pair_id for p in pairs],
        affine=[1.0, 0.0, 6.0, 0.0, 1.0, -4.0],
        bbox=bbox,
        mask_area=area,
        area_ratio=float(area) / float(pixel_total),
        zncc_side=None,
        merged_from=[],
        fallback=False,
        dropped=False,
        inlier_count=len(pairs),
        zncc_peak=None,
    )
    ev.pairs = pairs
    ev.clusters = [zc]
    ev.pair_count = len(pairs)
    ev.pair_count_raw = len(pairs)
    ev.cluster_count = 1
    ev.cluster_area_ratio = float(area) / float(pixel_total)
    m_sat = float(_get(cfg, "arbiter.m_sat", 60.0))
    per_mpx = float(len(pairs)) / (float(pixel_total) / 1e6)
    ev.match_density = float(min(1.0, max(0.0, per_mpx / m_sat))) if m_sat > 0 else 0.0
    ev.trad_mask = rect
    ev.status = "ok"
    ev.fallback = False
    ev.keypoint_count = len(pairs)  # 合成值（stub 无真实 SIFT）
    ev.pixel_total = pixel_total
    ev.image_shape = [h, w]
    ev.trend_mode = str(_get(cfg, "traditional.tendency.mode", "affine_hypothesis"))
    ev.timings = _zero_timings()
    ev.notes = [
        STUB_NOTE,
        "合成矩形区域：H/W 的 35%%-65%%（y=[%d,%d), x=[%d,%d)），18 个合成匹配对、1 个簇，"
        "timings 全 0；keypoint_count 为合成值" % (y0, y1, x0, x1),
    ]
    return ev
