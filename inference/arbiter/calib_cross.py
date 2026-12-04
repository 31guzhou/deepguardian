"""跨模态标定：把各路自有尺度的分映射到可比较的 p。

与 `channels/generated/calib.py` 的关系：表结构、经验 CDF 抽稀、落盘格式全部复用同一份实现，
不另造一套；本模块只加**跨模态专属的三条门槛**，防止"手写一张表就当标定"：

1. 样本量 ≥ `crossmodal.min_calib_n`（默认 50），低于门槛拒绝建表；
2. 必须记录标定集指纹 `dataset_sha256`（没有指纹的表在读回时按"未标定"处理）；
3. 必须记录来源 `source` 与采集时间，表名与适用的模态绑定（applicable_to 不一致拒绝归一）。

因此**没有数据就不存在标定**：本模块不会生成任何默认表，`status()` 如实报告哪些源未标定。
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from ..channels.generated.calib import CalibTable, load as _load_table, save as _save_table

__all__ = ["NAMES", "fit", "save", "load", "to_p", "status", "calib_dir", "fingerprint"]

TZ = timezone(timedelta(hours=8))
NAMES = ("image_channel", "video_frames", "av_sync", "audio_dup", "text_dup", "face_forgery")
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


def fit(name: str, scores: Iterable[float], *, applicable_to: str, dataset_sha256: str,
        source: str, cfg: Any = None, synthetic: bool = False,
        collected_at: Optional[str] = None) -> CalibTable:
    """用真实/合成标定集的原始分建表；样本量或指纹不过门槛即拒绝（不写盘）。"""
    if name not in NAMES:
        raise ValueError("未知跨模态证据源: %s（可选 %s）" % (name, ",".join(NAMES)))
    values = [float(s) for s in scores]
    n_min = int(_get(cfg, "crossmodal.min_calib_n", 50))
    if len(values) < n_min:
        raise ValueError("%s 标定样本 %d < 门槛 %d，拒绝建表" % (name, len(values), n_min))
    if not dataset_sha256:
        raise ValueError("%s 缺少标定集指纹 dataset_sha256，拒绝建表（防手写表冒充标定）" % name)
    if not source:
        raise ValueError("%s 缺少标定集来源说明 source，拒绝建表" % name)
    table = CalibTable(name, values, applicable_to=applicable_to,
                       meta={"n_raw": len(values), "source": source, "dataset_sha256": dataset_sha256,
                             "synthetic": bool(synthetic),
                             "collected_at": collected_at or datetime.now(TZ).isoformat(timespec="seconds")})
    return table


def save(table: CalibTable, cfg: Any) -> Path:
    dst = calib_dir(cfg)
    if not dst:
        raise ValueError("未配置 crossmodal.calib_dir / generated.calib_dir，无法落标定表")
    return _save_table(table, dst)


def load(name: str, cfg: Any) -> Optional[CalibTable]:
    """读表；缺指纹/来源字段的表按"未标定"处理（返回 None），不做宽容解析。"""
    dst = calib_dir(cfg)
    if not dst:
        return None
    table = _load_table(name, dst)
    if table is None:
        return None
    if not all(str(table.meta.get(k) or "") for k in _REQUIRED_META):
        return None
    return table


def to_p(name: str, score_raw: float, cfg: Any, applicable_to: str = "any") -> Optional[float]:
    """归一化；未标定或适用范围不一致一律返回 None（调用方必须当"只上报"）。"""
    table = load(name, cfg)
    if table is None or table.applicable_to != applicable_to:
        return None
    return table.p(score_raw)


def status(cfg: Any) -> Dict[str, Any]:
    """逐源报告是否已标定（供能力表/报告展示，不暴露表内分位点）。"""
    items: Dict[str, Dict[str, Any]] = {}
    for name in NAMES:
        table = load(name, cfg)
        items[name] = {
            "calibrated": table is not None,
            "n": int(table.n) if table is not None else 0,
            "applicable_to": table.applicable_to if table is not None else None,
            "source": (table.meta.get("source") if table is not None else None),
        }
    return {"dir": calib_dir(cfg), "min_n": int(_get(cfg, "crossmodal.min_calib_n", 50)),
            "sources": items,
            "note": "无表即未标定；未标定的源在仲裁里只能 report_only"}
