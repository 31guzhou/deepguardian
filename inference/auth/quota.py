"""配额与限流（CONTRACT 4.10；方案 4.7 + 43 §7.3 降级语义）。

- api_key_id 为空（JWT 登录 / 内部调用）时跳过配额与限流；
- 限流：cache.rate_hit(api_key, api.rate_per_min, 60s)；缓存异常 -> 本地分钟桶兜底，
  limit 按 instances 折算（ceil(limit/instances)），结果标记 rate_limit_local；
- 配额：以 api_key 行的 quota_month 为准；cache.quota_incr 后判断，超限 429 + retry_after；
  多实例 + 无共享存储或计数异常 -> fail-open（配额非安全边界），标记 quota_unavailable；
- 单实例无 Redis 时 MemoryCache 本地计数（现状不变）。
"""
from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from ..dgcommon.config import instance_count, requires_shared
from ..dgcommon.errors import DGError
from ..dgcommon.logging import get_logger

__all__ = ["TZ", "current_month", "check_and_incr"]

TZ = timezone(timedelta(hours=8))
_log = get_logger("quota")

_LOCAL_RATE: Dict[str, int] = {}
_LOCAL_RATE_LOCK = threading.Lock()


def current_month(now: Optional[datetime] = None) -> str:
    """当前月份键 YYYYMM（+08:00）。"""
    return (now or datetime.now(TZ)).astimezone(TZ).strftime("%Y%m")


def _seconds_to_next_month(now: Optional[datetime] = None) -> int:
    """距离下月 1 日 00:00（+08:00）的整秒数，用于 429 的 Retry-After。"""
    current = (now or datetime.now(TZ)).astimezone(TZ)
    year, month = (current.year + 1, 1) if current.month == 12 else (current.year, current.month + 1)
    nxt = datetime(year, month, 1, tzinfo=TZ)
    return max(1, int((nxt - current).total_seconds()))


def _local_rate_hit(api_key_id: str, limit: int, instances: int, window: int = 60) -> bool:
    """Redis 限流不可用时的进程内分钟桶；多实例按副本数折算。"""
    effective = max(1, int(math.ceil(float(limit) / max(1, instances))))
    bucket = int(time.time() // max(1, window))
    key = "%s:%s" % (api_key_id, bucket)
    with _LOCAL_RATE_LOCK:
        if len(_LOCAL_RATE) > 10000:  # 惰性清理过期分钟桶
            for item in [k for k in _LOCAL_RATE if int(k.rsplit(":", 1)[-1]) < bucket - 3]:
                _LOCAL_RATE.pop(item, None)
        count = _LOCAL_RATE.get(key, 0) + 1
        _LOCAL_RATE[key] = count
    return count <= effective


def _rate_limited(limit: int) -> DGError:
    return DGError(
        "rate_limited",
        "请求过于频繁：超过 %d 次/分钟" % limit,
        details={"retry_after": 60, "limit": limit},
    )


def _skipped(tenant_id: str, month: str) -> Dict[str, Any]:
    return {
        "api_key_id": None,
        "tenant_id": tenant_id,
        "skipped": True,
        "reason": "jwt_or_internal",
        "month": month,
        "used": None,
        "limit": None,
        "remaining": None,
        "retry_after": None,
        "degraded": None,
    }


def _degraded(api_key_id: str, tenant_id: str, month: str, reason: str,
              degraded: str) -> Dict[str, Any]:
    return {
        "api_key_id": str(api_key_id),
        "tenant_id": tenant_id,
        "skipped": False,
        "reason": reason,
        "month": month,
        "used": None,
        "limit": None,
        "remaining": None,
        "retry_after": None,
        "degraded": degraded,
    }


def check_and_incr(cache: Any, repo: Any, ctx: Any, cfg: Any) -> Dict[str, Any]:
    """限流 -> 配额自增 -> 超限判断；返回本次计量结果（成功/降级路径）。"""
    api_key_id = getattr(ctx, "api_key_id", None)
    tenant_id = str(getattr(ctx, "tenant_id", "") or "")
    month = current_month()
    instances = instance_count(cfg)
    if not api_key_id:
        return _skipped(tenant_id, month)

    rate_per_min = int(cfg.get("api.rate_per_min", 60) or 60) if cfg is not None else 60
    degraded: Optional[str] = None
    if rate_per_min > 0:
        try:
            allowed = bool(cache.rate_hit(api_key_id, rate_per_min, window=60))
        except Exception as exc:  # noqa: BLE001 - 限流后端故障时本地兜底，不 500
            _log.warning("rate_hit unavailable, using local bucket: %s", exc)
            allowed = _local_rate_hit(api_key_id, rate_per_min, instances)
            degraded = "rate_limit_local"
        if not allowed:
            raise _rate_limited(rate_per_min)

    row: Dict[str, Any] = {}
    try:
        row = repo.get_key(api_key_id) or {}
    except Exception:  # noqa: BLE001 - 配额查询失败不阻塞主流程，退回 ctx 缓存值（待核查）
        row = {}
    quota = int(row.get("quota_month") or getattr(ctx, "quota_month", 0) or 0)

    # 多实例 + 无共享存储：配额 fail-open（非安全边界；宁可用超也不全站 429）
    if instances > 1 and requires_shared(cfg) and str(getattr(cache, "driver", "")) != "redis":
        return _degraded(api_key_id, tenant_id, month, "shared_store_unavailable", "quota_unavailable")

    try:
        used = int(cache.quota_incr(tenant_id) or 0)
    except Exception as exc:  # noqa: BLE001 - 计数不可用时 fail-open + 可观测
        _log.warning("quota_incr unavailable (fail-open): %s", exc)
        return _degraded(api_key_id, tenant_id, month, "quota_incr_unavailable", "quota_unavailable")

    if quota > 0 and used > quota:
        raise DGError(
            "quota_exceeded",
            "本月配额已用尽（%d/%d）" % (used - 1, quota),
            details={
                "retry_after": _seconds_to_next_month(),
                "used": used - 1,
                "limit": quota,
                "month": month,
            },
        )
    return {
        "api_key_id": str(api_key_id),
        "tenant_id": tenant_id,
        "skipped": False,
        "reason": None,
        "month": month,
        "used": used,
        "limit": quota,
        "remaining": max(quota - used, 0) if quota > 0 else None,
        "retry_after": None,
        "degraded": degraded,
    }
