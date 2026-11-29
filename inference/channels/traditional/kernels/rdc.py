"""K4 区域密度中心聚类内核（P2《区域密度中心聚类_图像复制移动伪造检测》，JVCI 2024）。

流程（论文顺序）：RLHF 秩过滤（式(6)）→ 方格设置（式(9)）→ 区域密度中心（式(11)）
→ 方向距离（式(8)）→ 可疑区 ROI（式(14)，Q=20）→ RANSAC（式(13)）→ ZNCC（式(16)）。
不可替代能力：**匹配前范数过滤（RLHF）** 与 **邻近区按方向可分**，
所以它主要负责"低秩误匹配"与"近邻不同变换"两类精度问题。

自定项（论文未给，必须标注）：
- 方向距离偏置 Z：原文只写"正整数"→ Z = 短边 × filters.direction.z_ratio(0.05)；
- 式(6) 上界原文写作 19n/10（>总对数，判定排版错误）→ 取 [0.1n, 0.9n]；
- 方格中心位置取格中心，方向桶取格内多数方向（原文未给细节）。
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ....dgcommon.types import Cluster, KernelResult, MatchPair
from ..filters import angle_of, direction_distance, rlhf_filter, z_of_shape
from .base import KernelContext, register
from .density import grid_counts
from .locate import locate

__all__ = ["RDCKernel"]


def _dir_of(pair: MatchPair) -> float:
    return angle_of((float(pair.dst_xy[0]) - float(pair.src_xy[0]),
                     float(pair.dst_xy[1]) - float(pair.src_xy[1])))


def _pos_of(pair: MatchPair) -> Tuple[float, float]:
    """MP 点坐标：取匹配对中点（源端与目标端的中间，位移无关的稳定量）。"""
    return ((float(pair.src_xy[0]) + float(pair.dst_xy[0])) / 2.0,
            (float(pair.src_xy[1]) + float(pair.dst_xy[1])) / 2.0)


class RDCKernel:
    kernel_id = "K4"

    def available(self, ctx: KernelContext) -> bool:
        return len(ctx.pairs) >= 4

    def params(self, ctx: KernelContext) -> Dict[str, Any]:
        g = ctx.get
        return {
            "norm": int(g("kernels.rdc.norm", 3000)),
            "contrast": float(g("kernels.rdc.contrast", 0.1)),
            "layers": int(g("kernels.rdc.layers", 13)),
            "ta": int(g("kernels.rdc.ta", 20)),
            "tb": int(g("kernels.rdc.tb", 30)),
            "r_ratio": float(g("kernels.rdc.r_ratio", 0.4)),
            "rlhf_lo": float(g("filters.rlhf.lo", 0.1)),
            "rlhf_hi": float(g("filters.rlhf.hi", 0.9)),
            "t_step": float(g("kernels.rdc.t_step", 100)),
            "t_m": int(g("kernels.rdc.t_m", 4)),
            "max_centers": int(g("kernels.rdc.max_centers", 60)),
            "r_div": float(g("kernels.rdc.r_div", 10.0)),
            "t_p": float(g("kernels.rdc.t_p", 10.0)),
            "q_roi": float(g("kernels.rdc.q_roi", 20.0)),
            "t_zncc": float(g("kernels.rdc.t_zncc", 0.6)),
            "direction_bins": int(g("filters.direction.bins", 4)),
            "z_ratio": float(g("filters.direction.z_ratio", 0.05)),
            "_status": "除 rlhf_hi 与 Z（自定修正）外均为论文原值（P2 p.3-p.5）",
            "_scale_note": "尺度归一化由 CRAF prepare 统一完成（s_std=3000），K4 不重复缩放",
        }

    def run(self, ctx: KernelContext) -> KernelResult:
        t0 = time.perf_counter()
        cfg = ctx.cfg
        shape = ctx.shape
        h, w = shape
        params = self.params(ctx)
        notes: List[str] = []
        notes.append("尺度归一化：由 prepare 统一完成（P2 式(1) 的 3000/max 语义已在上游生效）")
        pairs = [p for p in ctx.pairs if float(p.ratio) <= float(params["r_ratio"])]
        notes.append("G2NN ratio<=%.2f：%d/%d 对" % (params["r_ratio"], len(pairs), len(ctx.pairs)))
        if len(pairs) < 4:
            return KernelResult(kernel_id=self.kernel_id, status="ok", pairs=list(pairs),
                                clusters=[], mask=np.zeros(shape, dtype=bool), score=0.0,
                                params_used=params, fallback=True,
                                notes=notes + ["对不足，K4 不出簇"],
                                timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)})
        # 式(6) RLHF 秩过滤
        before = len(pairs)
        pairs = rlhf_filter(pairs, cfg)
        notes.append("RLHF 保留秩 [%s, %s]：%d -> %d 对（式(6)，上界为自定修正）"
                     % (params["rlhf_lo"], params["rlhf_hi"], before, len(pairs)))
        if len(pairs) < 4:
            return KernelResult(kernel_id=self.kernel_id, status="ok", pairs=list(pairs),
                                clusters=[], mask=np.zeros(shape, dtype=bool), score=0.0,
                                params_used=params, fallback=True,
                                notes=notes + ["RLHF 后不足 4 对"],
                                timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)})
        clusters = self._cluster(pairs, shape, params, notes)
        # 式(13) RANSAC + 式(16) ZNCC 收敛
        masks = locate(clusters, pairs, ctx.gray, shape, cfg, notes)
        live = [c for c in clusters if not c.dropped]
        for c in live:
            c.kernel_id = self.kernel_id
        bool_mask = np.zeros(shape, dtype=bool)
        for m in masks.values():
            if np.asarray(m).shape == shape:
                bool_mask |= np.asarray(m).astype(bool)
        area = float(bool_mask.mean()) if bool_mask.size else 0.0
        from ....arbiter.score import compute_s2

        score = compute_s2(len(pairs), area, max(1, h * w),
                           float(ctx.get("arbiter.m_sat", 60.0)), ctx.get("arbiter.s2", None))
        return KernelResult(kernel_id=self.kernel_id, status="ok", pairs=list(pairs),
                            clusters=live, mask=bool_mask, score=float(score),
                            params_used=params, notes=notes,
                            timings={"kernel_ms": round((time.perf_counter() - t0) * 1000.0, 3)})

    def _cluster(self, pairs: List[MatchPair], shape: Tuple[int, int],
                 params: Dict[str, Any], notes: List[str]) -> List[Cluster]:
        """式(9) 方格设置 → 区域密度中心（式(11)）→ 方向距离（式(8)）分配。"""
        t_step = float(params["t_step"])
        t_m = int(params["t_m"])
        bins = int(params["direction_bins"])
        z = z_of_shape(shape, float(params["z_ratio"]))
        pos = np.array([_pos_of(p) for p in pairs], dtype=np.float64)
        ang = np.array([_dir_of(p) for p in pairs], dtype=np.float64)
        cells = grid_counts(pos, t_step)
        if not cells:
            return []
        # 局部极大的格作为候选中心：按点数降序贪心，中心间距 ≥ r（式(11)）
        r = float(max(shape[0], shape[1])) / max(1.0, float(params["r_div"]))
        cand = sorted(((int(c), k) for k, c in cells.items()), key=lambda t: (-t[0], t[1]))
        centers: List[Tuple[float, float]] = []
        for cnt, (gx, gy) in cand:
            if cnt < t_m:
                break
            cxy = ((gx + 0.5) * t_step, (gy + 0.5) * t_step)
            if any(np.hypot(cxy[0] - px, cxy[1] - py) < r for px, py in centers):
                continue
            centers.append(cxy)
            if len(centers) >= int(params["max_centers"]):
                break
        if not centers:
            return []
        # 每个中心的多数方向桶，供式(8) 的方向距离
        cbins = []
        for cxy in centers:
            d = np.hypot(pos[:, 0] - cxy[0], pos[:, 1] - cxy[1])
            near = np.where(d <= r)[0]
            if near.size == 0:
                cbins.append(0)
                continue
            vals = [int(np.floor(a / (np.pi / bins))) for a in ang[near]]
            cbins.append(int(np.bincount(np.array(vals, dtype=np.int64)).argmax()))
        # 方向距离（式(8)）：位置距离 + Z·[方向桶不同]
        assign = []
        for i in range(len(pairs)):
            best_j, best_d = -1, np.inf
            for j, cxy in enumerate(centers):
                dd = float(np.hypot(pos[i, 0] - cxy[0], pos[i, 1] - cxy[1]))
                b = int(np.floor(ang[i] / (np.pi / bins)))
                if b != cbins[j]:
                    dd += z
                if dd < best_d:
                    best_j, best_d = j, dd
            if best_j >= 0 and best_d <= r + z:
                assign.append((best_j, i))
        if not assign:
            return []
        groups: Dict[int, List[int]] = {}
        for j, i in assign:
            groups.setdefault(j, []).append(int(pairs[i].pair_id))
        out: List[Cluster] = []
        min_pairs = int(params["t_m"])
        for j in sorted(groups):
            ids = groups[j]
            if len(ids) < min_pairs:
                continue
            out.append(Cluster(cluster_id=len(out), pair_ids=ids))
        notes.append("区域密度中心：%d 个候选中心（式(9)(11)），%d 个簇过 T_m=%d"
                     % (len(centers), len(out), min_pairs))
        return out


register(RDCKernel())
