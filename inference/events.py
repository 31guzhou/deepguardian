"""事件信封 v1（v2.1 P6-1）：outbox payload 的统一形状。

    {"event_id": 32-hex, "type": "run.finished", "version": 1,
     "tenant_id": "...", "occurred_at": ISO8601, "data": {...}}

- `event_id` 在事务内生成，跨重投递不变；消费者用它做幂等键。
- `type` 与 outbox.topic 一致（topic 保留给 relay/人工排查）。
- 旧事件没有信封时，消费者按 `event_id_of(payload)` 的哈希兜底，不丢事件。
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

__all__ = ["EVENT_VERSION", "event_envelope", "event_id_of"]

TZ = timezone(timedelta(hours=8))
EVENT_VERSION = 1


def event_envelope(event_type, tenant_id, data, event_id=None, occurred_at=None):
    return {
        "event_id": str(event_id or uuid.uuid4().hex),
        "type": str(event_type or ""),
        "version": EVENT_VERSION,
        "tenant_id": str(tenant_id or ""),
        "occurred_at": str(occurred_at or datetime.now(TZ).isoformat(timespec="milliseconds")),
        "data": dict(data or {}),
    }


def event_id_of(payload):
    """取信封 event_id；旧格式按 canonical JSON 的 sha256 兜底（稳定、可重入）。"""
    if isinstance(payload, dict) and payload.get("event_id"):
        return str(payload["event_id"])
    body = json.dumps(payload or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()