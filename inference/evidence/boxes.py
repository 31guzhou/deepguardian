"""证据边界框（B-E2，契约 4.5 / 方案 3.4）：纯 numpy 连通域 -> 归一化 boxes。

输入最终融合掩膜（bool 或 0/255），逐行游程并查集求四连通域；按
cfg evidence.box_min_area_ratio（默认 0.0005）过滤、evidence.box_max（默认 20）截断，
返回 [{x,y,w,h,score}]，坐标归一化到 0-1，score 取该连通域内 score_map（通常为
p_final）的均值；未提供 score_map 时取 1.0 并在函数 docstring 说明（不伪造外部数值）。

顶层只依赖 numpy / dgcommon / 本包，无 cv2/scipy。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np

from ..dgcommon.errors import DGError

__all__ = ["boxes_from_mask"]


def _cfg_get(cfg: Any, dotted: str, default: Any = None) -> Any:
    if cfg is None:
        return default
    getter = getattr(cfg, "get", None)
    if callable(getter):
        try:
            value = getter(dotted, default)
        except TypeError:
            value = getter(dotted)
        return default if value is None else value
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return default if node is None else node


def _fit_score_map(score_map: np.ndarray, height: int, width: int) -> np.ndarray:
    arr = np.asarray(score_map, dtype=np.float32)
    if arr.ndim != 2:
        arr = np.squeeze(arr)
    if arr.ndim != 2:
        raise DGError("internal_error", "score_map 需要二维数组，收到 shape=%s" % (arr.shape,))
    if arr.shape == (height, width):
        return arr
    ys = np.linspace(0, arr.shape[0] - 1, height).round().astype(np.int64)
    xs = np.linspace(0, arr.shape[1] - 1, width).round().astype(np.int64)
    return arr[np.ix_(ys, xs)]


def _components(mask: np.ndarray, score: Optional[np.ndarray]) -> List[Dict[str, Any]]:
    """纯 numpy 两遍扫描式连通域（逐行 True 游程 + 并查集，等价四连通）。

    比逐像素 BFS 更适合大图：每行用 np.diff 一次取出游程，仅对游程做并查集合并；
    全图掩膜也只产生 H 个游程，避免 4000 万像素的 Python 逐点循环。
    """
    height, width = mask.shape
    parent: List[int] = []
    runs: List[Dict[str, Any]] = []

    def find(index: int) -> int:
        root = index
        while parent[root] != root:
            root = parent[root]
        while parent[index] != root:
            parent[index], index = root, parent[index]
        return root

    # 两侧各补一列 False，diff==1 为游程起点、diff==-1 为终点（end 为开区间）
    transitions = np.diff(np.pad(mask.astype(np.int8), ((0, 0), (1, 1))), axis=1)
    previous: List[int] = []
    previous_spans: List[tuple] = []
    for y in range(height):
        current: List[int] = []
        current_spans: List[tuple] = []
        pointer = 0
        for x0, x1 in zip(np.flatnonzero(transitions[y] == 1).tolist(),
                          np.flatnonzero(transitions[y] == -1).tolist()):
            run_id = len(runs)
            runs.append({
                "x": int(x0), "y": int(y), "x1": int(x1),
                "area": int(x1 - x0),
                "score_sum": float(score[y, x0:x1].sum()) if score is not None else 0.0,
            })
            parent.append(run_id)
            while pointer < len(previous_spans) and previous_spans[pointer][1] <= x0:
                pointer += 1
            probe = pointer
            while probe < len(previous_spans) and previous_spans[probe][0] < x1:
                root_a, root_b = find(run_id), find(previous[probe])
                if root_a != root_b:
                    parent[root_b] = root_a
                probe += 1
            current.append(run_id)
            current_spans.append((x0, x1))
        previous, previous_spans = current, current_spans

    merged: Dict[int, Dict[str, Any]] = {}
    for run_id, run in enumerate(runs):
        root = find(run_id)
        item = merged.get(root)
        if item is None:
            merged[root] = {"x": run["x"], "y": run["y"], "x1": run["x1"], "y1": run["y"],
                            "area": run["area"], "score_sum": run["score_sum"]}
        else:
            item["x"] = min(item["x"], run["x"])
            item["y"] = min(item["y"], run["y"])
            item["x1"] = max(item["x1"], run["x1"])
            item["y1"] = max(item["y1"], run["y"])
            item["area"] += run["area"]
            item["score_sum"] += run["score_sum"]
    return [{
        "x": item["x"], "y": item["y"],
        "w": item["x1"] - item["x"], "h": item["y1"] - item["y"] + 1,
        "area": item["area"],
        "score": (item["score_sum"] / item["area"]) if score is not None else 1.0,
    } for item in merged.values()]


def boxes_from_mask(mask_bool: np.ndarray, cfg: Any,
                    score_map: Optional[np.ndarray] = None) -> List[Dict[str, Any]]:
    """mask -> 归一化 boxes（契约 4.5）。

    score = score_map（通常传 p_final）在该连通域内的均值；score_map=None 时记 1.0
    （仅表示“掩膜内均值”，不代表置信度，调用方应传 p_final 以得到真实分数）。
    """
    raw = np.asarray(mask_bool)
    if raw.ndim == 3:
        raw = raw.any(axis=2)
    if raw.ndim != 2:
        raw = np.squeeze(raw)
    if raw.ndim != 2:
        raise DGError("invalid_request", "boxes_from_mask 需要二维掩膜，收到 shape=%s" % (raw.shape,))
    mask = raw > 0
    height, width = mask.shape
    if height <= 0 or width <= 0:
        return []
    min_ratio = float(_cfg_get(cfg, "evidence.box_min_area_ratio", 0.0005))
    max_boxes = int(_cfg_get(cfg, "evidence.box_max", 20))
    if max_boxes <= 0:
        return []
    min_area = max(0, int(math.ceil(min_ratio * float(height * width))))
    score = _fit_score_map(score_map, height, width) if score_map is not None else None
    components = [c for c in _components(mask, score) if int(c["area"]) >= min_area]
    components.sort(key=lambda item: (-int(item["area"]), int(item["y"]), int(item["x"])))
    out: List[Dict[str, Any]] = []
    for item in components[:max_boxes]:
        x = min(1.0, max(0.0, float(item["x"]) / float(width)))
        y = min(1.0, max(0.0, float(item["y"]) / float(height)))
        w = min(1.0 - x, float(item["w"]) / float(width))
        h = min(1.0 - y, float(item["h"]) / float(height))
        score_value = float(item["score"])
        if not math.isfinite(score_value):
            score_value = 0.0
        out.append({
            "x": round(x, 6), "y": round(y, 6),
            "w": round(max(0.0, w), 6), "h": round(max(0.0, h), 6),
            "score": round(min(1.0, max(0.0, score_value)), 4),
        })
    return out
