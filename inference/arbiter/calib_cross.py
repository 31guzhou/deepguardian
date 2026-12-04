"""跨模态标定：把各路自有尺度的分映射到可比较的概率 p。

两种表，同一套门槛：
- **Platt 表**（真实标定用，`fit_platt`）：在"真/假"两类样本上做 1 维逻辑回归，
  p = sigmoid(a*s + b)，含义是 **P(篡改 | 分数)**，可跨源加权（噪声或合并）；
- **经验分位表**（`fit`，兼容 AIGC 判据 / 单测）：p = 该分高于标定集中多少比例的样本（rank 语义），
  只能当单源排序证据。两种表都在 meta 里写明 kind，调用方按 kind 解释。

与 `channels/generated/calib.py` 的关系：经验分位表复用它的数据结构与落盘格式；
Platt 表是本模块新增（AIGC 判据只做 rank，不需要概率）。

三条门槛（缺一即拒绝建表；读写都查，防手写表冒充标定）：
1. 样本量 ≥ `crossmodal.min_calib_n`（Platt 表按类各自查）；
2. 必须记录标定集指纹 `dataset_sha256`（没有指纹的表在读回时按"未标定"处理）；
3. 必须记录来源 `source` 与采集时间；表名与适用模态绑定（applicable_to 不一致拒绝归一）。
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

import numpy as np

from ..channels.generated.calib import CalibTable, load as _load_table, save as _save_table

__all__ = ["NAMES", "PlattTable", "fit", "fit_platt", "save", "load", "to_p", "status",
           "calib_dir", "fingerprint"]

TZ = timezone(timedelta(hours=8))
NAMES = ("image_channel", "video_frames", "face_vit", "av_sync", "audio_dup", "audio_ssl",
         "video_temporal", "text_dup")
_REQUIRED_META = ("dataset_sha256", "source")


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def calib_dir(cfg: Any) -> str:
    """跨模态标定表目录；未配置时退回 generated 的标定目录（不同名表不会互相覆盖）。"""
    return str(_get(cfg, "crossmodal.calib_dir", "") or _get(cfg, "generated.calib_dir", "") or "")


def fingerprint(payload: Any) -> str:
    """标定集指纹：对样本标识序列做 sha256（不存样本本体，只存指纹）。"""
    if isinstance(payload, (bytes, bytearray)):
        raw = bytes(payload)
    else:
        raw = json.dumps(list(payload), ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class PlattTable:
    """1 维逻辑回归：p(篡改) = sigmoid(a*s + b)。"""

    kind = "platt"

    def __init__(self, name: str, a: float, b: float, applicable_to: str = "any",
                 meta: Optional[Dict[str, Any]] = None) -> None:
        self.name = name
        self.a = float(a)
        self.b = float(b)
        self.applicable_to = applicable_to
        self.meta = dict(meta or {})
        self.n = int(self.meta.get("n_raw", 0))

    def p(self, score_raw: float) -> float:
        return float(1.0 / (1.0 + math.exp(-(self.a * float(score_raw) + self.b))))

    def to_dict(self) -> Dict[str, Any]:
        return {"kind": "platt", "name": self.name, "a": round(self.a, 6), "b": round(self.b, 6),
                "applicable_to": self.applicable_to, "n": self.n,
                "meta": self.meta}


def _now() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def _check(name: str, applicable_to: str, dataset_sha256: str, source: str) -> None:
    if name not in NAMES:
        raise ValueError("未知跨模态证据源: %s（可选 %s）" % (name, ",".join(NAMES)))
    if not dataset_sha256:
        raise ValueError("%s 缺少标定集指纹 dataset_sha256，拒绝建表（防手写表冒充标定）" % name)
    if not source:
        raise ValueError("%s 缺少标定集来源说明 source，拒绝建表" % name)


def fit(name: str, scores: Iterable[float], *, applicable_to: str, dataset_sha256: str,
        source: str, cfg: Any = None, synthetic: bool = False,
        collected_at: Optional[str] = None) -> CalibTable:
    """经验分位表（rank 语义；AIGC 判据/单测用）。"""
    if name not in NAMES:
        raise ValueError("未知跨模态证据源: %s（可选 %s）" % (name, ",".join(NAMES)))
    values = [float(s) for s in scores]
    n_min = int(_get(cfg, "crossmodal.min_calib_n", 50))
    if len(values) < n_min:
        raise ValueError("%s 标定样本 %d < 门槛 %d，拒绝建表" % (name, len(values), n_min))
    _check(name, applicable_to, dataset_sha256, source)
    return CalibTable(name, values, applicable_to=applicable_to,
                      meta={"kind": "ecdf", "n_raw": len(values), "source": source,
                            "dataset_sha256": dataset_sha256, "synthetic": bool(synthetic),
                            "collected_at": collected_at or _now()})


def fit_platt(name: str, real_scores: Sequence[float], fake_scores: Sequence[float], *,
              applicable_to: str, dataset_sha256: str, source: str, cfg: Any = None,
              synthetic: bool = False, max_iters: int = 500) -> PlattTable:
    """在真/假两类样本上拟合 p(篡改|分数)；类别按样本数加权到等权，避免假样本压倒。"""
    real = [float(s) for s in real_scores]
    fake = [float(s) for s in fake_scores]
    n_min = int(_get(cfg, "crossmodal.min_calib_n", 50))
    if len(real) < n_min or len(fake) < n_min:
        raise ValueError("%s 标定样本不足：real=%d fake=%d（门槛各 %d）"
                         % (name, len(real), len(fake), n_min))
    _check(name, applicable_to, dataset_sha256, source)
    xs = np.concatenate([np.asarray(real, dtype=np.float64), np.asarray(fake, dtype=np.float64)])
    ys = np.concatenate([np.zeros(len(real)), np.ones(len(fake))])
    w = np.concatenate([np.full(len(real), 0.5 / max(1, len(real)),
                                dtype=np.float64), np.full(len(fake), 0.5 / max(1, len(fake)))])
    a, b = 4.0, -2.0
    for _ in range(max_iters):
        p = 1.0 / (1.0 + np.exp(-(a * xs + b)))
        grad_a = float(np.sum(w * (p - ys) * xs))
        grad_b = float(np.sum(w * (p - ys)))
        a -= 0.5 * grad_a
        b -= 0.5 * grad_b
    return PlattTable(name, a, b, applicable_to=applicable_to,
                      meta={"kind": "platt", "n_raw": len(xs), "n_real": len(real), "n_fake": len(fake),
                            "source": source, "dataset_sha256": dataset_sha256,
                            "synthetic": bool(synthetic), "collected_at": _now()})


def _legacy_path(dst: str, name: str) -> Path:
    return Path(dst) / ("%s.json" % name)


def save(table: Any, cfg: Any) -> Path:
    dst = calib_dir(cfg)
    if not dst:
        raise ValueError("未配置 crossmodal.calib_dir / generated.calib_dir，无法落标定表")
    if isinstance(table, PlattTable):
        path = _legacy_path(dst, table.name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(table.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
        return path
    return _save_table(table, dst)


def load(name: str, cfg: Any) -> Optional[Any]:
    """读表（Platt 或经验分位）；缺指纹/来源的表按"未标定"处理（返回 None）。"""
    dst = calib_dir(cfg)
    if not dst:
        return None
    path = _legacy_path(dst, name)
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return None
        if raw.get("kind") == "platt":
            table = PlattTable(raw.get("name", name), raw.get("a", 0.0), raw.get("b", 0.0),
                               raw.get("applicable_to", "any"), raw.get("meta"))
            if all(str(table.meta.get(k) or "") for k in _REQUIRED_META):
                return table
            return None
        # 无 kind 字段的老表 = 经验分位表
        legacy = _load_table(name, dst)
        if legacy is None or not all(str(legacy.meta.get(k) or "") for k in _REQUIRED_META):
            return None
        return legacy
    legacy = _load_table(name, dst)
    if legacy is None:
        return None
    if not all(str(legacy.meta.get(k) or "") for k in _REQUIRED_META):
        return None
    return legacy


def to_p(name: str, score_raw: float, cfg: Any, applicable_to: str = "any") -> Optional[float]:
    """归一化；未标定或适用范围不一致一律返回 None（调用方必须当"只上报"）。"""
    table = load(name, cfg)
    if table is None or table.applicable_to != applicable_to:
        return None
    return table.p(score_raw)


def kind_of(table: Any) -> str:
    if isinstance(table, PlattTable):
        return "platt"
    return str(table.meta.get("kind") or "ecdf") if table is not None else "none"


def status(cfg: Any) -> Dict[str, Any]:
    """逐源报告是否已标定（供能力表/报告展示，不暴露表内系数/分位点）。"""
    items: Dict[str, Dict[str, Any]] = {}
    for name in NAMES:
        table = load(name, cfg)
        items[name] = {
            "calibrated": table is not None,
            "kind": kind_of(table),
            "n": int(table.n) if table is not None else 0,
            "applicable_to": table.applicable_to if table is not None else None,
            "source": (table.meta.get("source") if table is not None else None),
        }
    return {"dir": calib_dir(cfg), "min_n": int(_get(cfg, "crossmodal.min_calib_n", 50)),
            "sources": items,
            "note": "无表即未标定；未标定的源在仲裁里只能 report_only。Platt 表给的是 P(篡改|分)，"
                    "经验分位表只给 rank 语义，融合前优先用 Platt"}
