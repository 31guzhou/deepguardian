"""AIGC/整幅生成判据的公共契约。

边界（与 docs/AIGC_PREDICATES.md 一致）：
- 判据只产出**证据**（空间后验 soft + 标量分 score_raw），不产出结论（verdict）；
- 判据分与项目其它源的量纲不可比，必须经 `calib.to_p` 归一后才能进 `arbiter.nsource`；
- 未标定的判据 `score_p=None`，默认 `report_only`，不得参与融合（配置里 fuse_weight 为空即此意）；
- 判据不得 import `arbiter`/`orchestrator`，避免环形依赖；转换成 SourceEvidence 由 craf 完成。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

__all__ = ["PredicateOut", "clip01"]


def clip01(x: float) -> float:
    return float(min(1.0, max(0.0, float(x))))


@dataclass
class PredicateOut:
    """单个判据的一次输出。"""

    name: str                                   # 判据标识，如 "compress_history"
    score_raw: float                            # 本判据自有尺度 [0,1]，**不可**直接与别源比较
    score_p: Optional[float] = None             # 经验 CDF 归一后的 p 值；None = 未标定
    soft: Optional[np.ndarray] = None           # float32 HxW 空间后验；None = 全局判据
    density: float = 0.0                        # 空间覆盖度类统计量，均一化后进 SourceEvidence
    applicable_to: str = "any"                  # any | generated_image | document | face | video
    calibrated: bool = False
    status: str = "ok"                          # ok | failed | skipped
    meta: Dict[str, Any] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "name": self.name,
            "score_raw": round(float(self.score_raw), 6),
            "score_p": None if self.score_p is None else round(float(self.score_p), 6),
            "density": round(float(self.density), 6),
            "applicable_to": self.applicable_to,
            "calibrated": bool(self.calibrated),
            "status": self.status,
            "has_soft": self.soft is not None,
            "meta": self.meta,
            "notes": list(self.notes),
        }
        return d

    @classmethod
    def failed(cls, name: str, exc: BaseException, applicable_to: str = "any") -> "PredicateOut":
        return cls(
            name=name,
            score_raw=0.0,
            score_p=None,
            soft=None,
            density=0.0,
            applicable_to=applicable_to,
            calibrated=False,
            status="failed",
            notes=["判据执行失败：%s" % exc],
        )