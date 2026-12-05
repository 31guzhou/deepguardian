"""Feature flags（v2.1 P4-2）：默认关、按租户稳定分流、可一键关。

配置（环境变量，启动时解析一次；改配置需重启）：

    DG_FLAGS='{"async_default": {"on": true, "percent": 10}}'

语义照 GitLab：默认关；`on=true` 且不给 `percent` 视为全量；同一租户稳定命中同一桶。
未登记的 flag 一律忽略（防拼写错误把功能误开）。flag 不是长期配置——长期开关走 config.yaml。
"""
from __future__ import annotations

import hashlib
import json
import os
import threading

__all__ = ["KNOWN", "enabled", "snapshot", "reset_cache"]

# 登记表；与 docs/FLAGS.md 保持一致（测试会校验）
KNOWN = {"async_default", "event_consumer"}

_LOCK = threading.Lock()
_CACHE = {"raw": None, "parsed": None}


def _parse(raw):
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def snapshot():
    """当前解析后的 flag 配置（只读副本）；非法 JSON 返回空 dict。"""
    raw = os.environ.get("DG_FLAGS", "")
    with _LOCK:
        if _CACHE["raw"] != raw:
            _CACHE["raw"] = raw
            _CACHE["parsed"] = _parse(raw)
        return dict(_CACHE["parsed"])


def reset_cache():
    with _LOCK:
        _CACHE["raw"] = None
        _CACHE["parsed"] = None


def _bucket(name, tenant_id):
    key = "%s:%s" % (name, tenant_id or "anonymous")
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) % 100


def enabled(name, tenant_id=None, default=False):
    """该租户是否命中 flag；未登记/未配置返回 default；显式 on=false 一律关。"""
    if name not in KNOWN:
        return bool(default)
    entry = snapshot().get(name)
    if not isinstance(entry, dict):
        return bool(default)
    if not entry.get("on"):
        return False
    try:
        percent = int(entry.get("percent", 100))
    except (TypeError, ValueError):
        percent = 100
    percent = max(0, min(100, percent))
    if percent >= 100:
        return True
    if percent <= 0:
        return False
    return _bucket(name, tenant_id) < percent