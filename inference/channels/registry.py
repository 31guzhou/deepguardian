"""通道注册表（契约 4.2，方案 2.1 / 4.3）：汇总 deep / traditional 就绪状态。

用途：/healthz 与 /v1/agent/capabilities 的 channels 段。设计约束：
- 本模块 import 永不失败：traditional 尚未安装/import 出错时只返回 unavailable；
- status() 不加载真实模型（deep 走轻量 probe），避免健康检查触发 588MB 权重加载；
- deep 通道的 backend ∈ torch | stub | unavailable，traditional 同理（cv2 | stub | unavailable）。
"""
from __future__ import annotations

from typing import Any, Dict

from ..dgcommon.config import load_config

__all__ = ["status"]


def _cfg_or_none(cfg: Any) -> Any:
    if cfg is not None:
        return cfg
    try:
        return load_config()
    except Exception:  # noqa: BLE001 - 健康检查不得因缺配置失败
        return None


def _deep_status(cfg: Any) -> Dict[str, Any]:
    fallback = {"available": False, "device": "cpu", "warmup_ms": 0.0, "model_ver": {},
                "backend": "unavailable", "detail": "deep 通道 import 失败"}
    try:
        from . import deep
    except Exception as exc:  # noqa: BLE001
        fallback["detail"] = "deep 通道 import 失败: %s" % exc
        return fallback
    try:
        info = deep.probe(cfg) if hasattr(deep, "probe") else deep.health()
        if not isinstance(info, dict):
            return fallback
        merged = dict(fallback)
        merged.update(info)
        return merged
    except Exception as exc:  # noqa: BLE001
        fallback["detail"] = "deep 通道状态异常: %s" % exc
        return fallback


def _traditional_status(cfg: Any) -> Dict[str, Any]:
    fallback = {"backend": "unavailable", "available": False, "detail": "traditional 通道未就绪"}
    try:
        from . import traditional  # 由 A 线任务交付；缺失时 ImportError 被下面的 except 捕获
    except Exception as exc:  # noqa: BLE001
        fallback["detail"] = "traditional 通道未安装/import 失败: %s" % exc
        return fallback
    try:
        getter = getattr(traditional, "status", None)
        if callable(getter):
            info = getter(cfg) if cfg is not None else getter()
            if isinstance(info, dict):
                merged = dict(fallback)
                merged.update(info)
                merged.setdefault("available", merged.get("backend") in ("cv2", "stub"))
                merged.setdefault("detail", "")
                return merged
        fallback["detail"] = "traditional.status 缺失或返回非 dict"
        return fallback
    except Exception as exc:  # noqa: BLE001
        fallback["detail"] = "traditional.status 异常: %s" % exc
        return fallback


def status(cfg: Any = None) -> Dict[str, Any]:
    """返回 {"deep": {...}, "traditional": {...}, "any_available": bool}（契约 4.2）。"""
    resolved = _cfg_or_none(cfg)
    deep_info = _deep_status(resolved)
    trad_info = _traditional_status(resolved)
    return {
        "deep": deep_info,
        "traditional": trad_info,
        "any_available": bool(deep_info.get("available") or trad_info.get("available")),
    }
