"""配额与限流（CONTRACT 4.10；方案 4.7：超额 429 + Retry-After）。

- api_key_id 为空（JWT 登录 / 内部调用）时跳过配额与限流；
- 限流：cache.rate_hit(api_key, cfg api.rate_per_min, 60s) 返回 False -> rate_limited(429)；
- 配额：以 api_key 行的 quota_month 为准（ctx 缓存值兜底），cache.quota_incr 后判断，
  超限 -> quota_exceeded(429) + details.retry_after = 距离下月 1 日 00:00(+08:00) 的秒数；
- 无 Redis 时 cache 为 MemoryCache，计数仅进程内有效（health 已标"待核查"）。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from ..dgcommon.errors import DGError

__all__ = ["TZ", "current_month", "check_and_incr"]

TZ = timezone(timedelta(hours=8))


def current_month(now: Optional[datetime] = None) -> str:
    """当前月份键 YYYYMM（+08:00）。"""
    return (now or datetime.now(TZ)).astimezone(TZ).strftime("%Y%m")


def _seconds_to_next_month(now: Optional[datetime] = None) -> int:
    """距离下月 1 日 00:00（+08:00）的整秒数，用于 429 的 Retry-After。"""
    current = (now or datetime.now(TZ)).astimezone(TZ)
    year, month = (current.year + 1, 1) if current.month == 12 else (current.year, current.month + 1)
    nxt = datetime(year, month, 1, tzinfo=TZ)
    return max(1, int((nxt - current).total_seconds()))


def check_and_incr(cache: Any, repo: Any, ctx: Any, cfg: Any) -> Dict[str, Any]:
    """限流 -> 配额自增 -> 超限判断；返回本次计量结果（成功路径）。"""
    api_key_id = getattr(ctx, "api_key_id", None)
    tenant_id = str(getattr(ctx, "tenant_id", "") or "")
    month = current_month()
    if not api_key_id:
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
        }
    rate_per_min = int(cfg.get("api.rate_per_min", 60) or 60) if cfg is not None else 60
    if rate_per_min > 0 and not cache.rate_hit(api_key_id, rate_per_min, window=60):
        raise DGError(
            "rate_limited",
            "请求过于频繁：超过 %d 次/分钟" % rate_per_min,
            details={"retry_after": 60, "limit": rate_per_min},
        )
    row: Dict[str, Any] = {}
    try:
        row = repo.get_key(api_key_id) or {}
    except Exception:  # noqa: BLE001 - 配额查询失败不阻塞主流程，退回 ctx 缓存值（待核查）
        row = {}
    quota = int(row.get("quota_month") or getattr(ctx, "quota_month", 0) or 0)
    used = int(cache.quota_incr(tenant_id) or 0)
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
    }
