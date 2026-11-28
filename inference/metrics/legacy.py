"""现行两个指标函数的只读桥接（不重写、不替换）。

方案 1.1/4.11 要求沿用原仓库 common/utils.py 的：
    calculate_img_score(pd, gt)  -> (acc, sen, spe, f1, tp, tn, fp, fn)
    calculate_pixel_f1(pd, gt)   -> (f1, precision, recall)
本模块只在原仓库根 sys.path 前置后 import，不复制、不改写；新增评测口径仍在
inference/metrics/pixel.py（方案 3.5 的 pixel_prf/aggregate_pixel）。
"""
from __future__ import annotations

import importlib
import sys
from typing import Any, Callable, Dict, List

from ..assets.legacy import legacy_root
from ..dgcommon.errors import DGError

__all__ = ["legacy_utils", "calculate_img_score", "calculate_pixel_f1", "status", "FUNCTIONS"]

FUNCTIONS: List[str] = ["calculate_img_score", "calculate_pixel_f1"]
_MODULE: Any = None


def legacy_utils(cfg: Any = None):
    """按需 import 原仓库 common.utils；缺 cv2 等依赖时抛 detector_unavailable。"""
    global _MODULE
    if _MODULE is not None:
        return _MODULE
    if cfg is None:
        try:
            from ..dgcommon.config import load_config

            cfg = load_config()
        except Exception as exc:  # noqa: BLE001
            raise DGError("detector_unavailable", "配置不可用，无法定位现行资产: %s" % exc)
    root = str(legacy_root(cfg))
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        _MODULE = importlib.import_module("common.utils")
    except Exception as exc:  # noqa: BLE001
        raise DGError(
            "detector_unavailable",
            "现行指标函数不可用（依赖缺失或原仓库路径错误）: %s" % exc,
            details={"legacy_root": root},
        )
    return _MODULE


def calculate_img_score(pd: Any, gt: Any, cfg: Any = None):
    """原仓库 common/utils.py:36-46，语义不变（acc/sen/spe/f1 + 混淆矩阵）。"""
    fn: Callable[..., Any] = getattr(legacy_utils(cfg), "calculate_img_score")
    return fn(pd, gt)


def calculate_pixel_f1(pd: Any, gt: Any, cfg: Any = None):
    """原仓库 common/utils.py:49-60，语义不变（含"全空判 F1=1.0"的原行为，未修正）。"""
    fn: Callable[..., Any] = getattr(legacy_utils(cfg), "calculate_pixel_f1")
    return fn(pd, gt)


def status(cfg: Any = None) -> Dict[str, Any]:
    """桥接可用性（不抛异常），供 /healthz 或文档核对。"""
    try:
        mod = legacy_utils(cfg)
        return {
            "available": True,
            "module": getattr(mod, "__file__", "common.utils"),
            "functions": list(FUNCTIONS),
            "note": "原仓库只读调用，未重写；原函数已知问题（命名误导/全空判 1.0）保持不变",
        }
    except DGError as exc:
        return {"available": False, "module": "common.utils", "functions": list(FUNCTIONS),
                "note": "待核查：%s" % exc.detail}
