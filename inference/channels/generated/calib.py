"""判据分归一化：把各判据自有尺度的 score_raw 映射到可比较的 p 值。

做法（自定，见 docs/AIGC_PREDICATES.md §3）：
- 每个判据在**自己的标定集**上算出 score_raw 的经验分布，落盘为 JSON（分位点 + 样本数）；
- 归一化 = 经验 CDF：p = 插入位置 / (n + 1)，所以 p 的含义是"该分高于标定集中多少比例的真样本"；
- 没有标定文件的判据返回 None，调用方必须把它当"只上报"，不得当证据；
- 标定文件与判据名绑定，并记录 applicable_to：换了适用范围必须重标。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

import numpy as np

__all__ = ["CalibTable", "load", "to_p", "save"]

_MAX_QUANTILES = 4096


class CalibTable:
    """一个判据的经验分布表（只存分位点，体积小且与样本量无关）。"""

    def __init__(self, name: str, sorted_scores: Sequence[float], applicable_to: str = "any",
                 meta: Optional[Dict[str, Any]] = None) -> None:
        arr = np.sort(np.asarray(list(sorted_scores), dtype=np.float64))
        if arr.size == 0:
            raise ValueError("标定表不能为空")
        if arr.size > _MAX_QUANTILES:  # 等距抽稀，保持单调
            idx = np.linspace(0, arr.size - 1, _MAX_QUANTILES).round().astype(np.int64)
            arr = arr[idx]
        self.name = name
        self.scores = arr
        self.applicable_to = applicable_to
        self.meta = dict(meta or {})
        self.n = int(self.meta.get("n_raw", arr.size))

    def p(self, score_raw: float) -> float:
        """经验 CDF：p = (#{s <= x} + 1) / (n + 1)，避免 0/1 端点。"""
        x = float(score_raw)
        idx = int(np.searchsorted(self.scores, x, side="right"))
        return float((idx + 1) / (self.scores.size + 1))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "applicable_to": self.applicable_to,
            "n": self.n,
            "n_quantiles": int(self.scores.size),
            "scores": [round(float(v), 6) for v in self.scores],
            "meta": self.meta,
        }


def load(name: str, calib_dir: Any) -> Optional[CalibTable]:
    """读 <calib_dir>/<name>.json；不存在返回 None（= 未标定）。"""
    if not calib_dir:
        return None
    path = Path(str(calib_dir)) / ("%s.json" % name)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return CalibTable(raw["name"], raw["scores"], raw.get("applicable_to", "any"), raw.get("meta"))
    except (ValueError, KeyError, TypeError):
        return None


def to_p(name: str, score_raw: float, calib_dir: Any, applicable_to: str = "any") -> Optional[float]:
    """归一化入口；适用范围不一致时拒绝归一（返回 None）。"""
    table = load(name, calib_dir)
    if table is None or table.applicable_to != applicable_to:
        return None
    return table.p(score_raw)


def save(table: CalibTable, calib_dir: Any) -> Path:
    path = Path(str(calib_dir))
    path.mkdir(parents=True, exist_ok=True)
    dst = path / ("%s.json" % table.name)
    dst.write_text(json.dumps(table.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    return dst