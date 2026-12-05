"""outbox relay：把事务里写下的事件真正投递出去（worker 内循环 / 可单独 --once）。

投递端当前为 Redis list `dg:events`（同栈、无需新增中间件）；下游消费者或 webhook 可后续接入。
"""
from __future__ import annotations

import argparse
from typing import Any, Dict

from .dgcommon.logging import get_logger
from .flags import enabled as flag_enabled

__all__ = ["relay_once", "main"]

_log = get_logger("relay")


def relay_once(repo: Any, cache: Any, limit: int = 64) -> Dict[str, int]:
    """把 outbox 未发布事件推到总线；flag 未命中的租户留在 outbox（放量后补发，不丢）。

    shortcut: 未命中行只把 attempts 加一，靠 outbox_due 的 attempts 升序轮转防头部堵塞；
    长期高流量下被推迟的行重试会滞后，量级上来要改成 `next_try_at` 列。
    """
    rows = repo.outbox_due(limit)
    published = failed = skipped = 0
    for row in rows:
        if not flag_enabled("event_consumer", row.get("tenant_id") or None, default=True):
            repo.outbox_mark_failed(row.get("id"), "flag_off")
            skipped += 1
            continue
        try:
            cache.publish_event(row.get("topic"), row.get("payload"))
            repo.outbox_mark_published(row.get("id"))
            published += 1
        except Exception as exc:  # noqa: BLE001 - 单条失败不阻塞其余事件
            repo.outbox_mark_failed(row.get("id"), exc)
            failed += 1
            _log.warning("publish %s failed: %s", row.get("topic"), exc)
    return {"due": len(rows), "published": published, "failed": failed, "skipped": skipped}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG outbox relay")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--limit", type=int, default=64)
    args = parser.parse_args(argv)
    from .dgcommon.config import load_config
    from .store.redis_store import get_cache
    from .store.repo import get_repo

    cfg = load_config()
    try:
        summary = relay_once(get_repo(cfg), get_cache(cfg), args.limit)
    except Exception as exc:  # noqa: BLE001 - 缺表/连不上给出可执行提示
        print("ERROR: relay 失败：%s；若提示缺表，请先执行 scripts/migrate_db.py --apply" % exc)
        return 2
    print("due=%(due)d published=%(published)d failed=%(failed)d skipped=%(skipped)d" % summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())