"""outbox 重发（v2.2）：总线被清空/重置后，把已发布事件按时间窗补投回 `dg:events`。

为什么需要：relay 一旦把 outbox 标 `published` 就认为交付完成；Redis 清空后这些事件不会自动重发
（见 HANDOVER §3 P1-5 的取舍）。本脚本是**运维动作**：重放会产生重复，消费者按 `event_delivery`
幂等跳过已投递的，业务侧仍按 `event_id` 去重。

用法：
    python scripts/replay_outbox.py --since 2026-12-05T00:00:00+08:00 --dry-run
    python scripts/replay_outbox.py --since 2026-12-05T00:00:00+08:00 --limit 500
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

__all__ = ["replay"]


def replay(repo, cache, since, limit=500, dry_run=False):
    """把 since 之后、已发布的 outbox 事件重新推到总线；返回 {matched, republished}。"""
    rows = [r for r in repo._all("outbox", {}, order="id", desc=False)  # noqa: SLF001 - 迁移/运维脚本
            if r.get("published_at") and str(r.get("created_at") or "") >= str(since)]
    rows = rows[:max(1, int(limit or 1))]
    if not dry_run:
        for row in rows:
            cache.publish_event(row.get("topic"), row.get("payload"))
    return {"matched": len(rows), "republished": 0 if dry_run else len(rows)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG outbox 事件重发（总线丢失恢复）")
    parser.add_argument("--since", required=True, help="ISO 时间（含）之后创建的 outbox 事件")
    parser.add_argument("--limit", type=int, default=500)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    from inference.dgcommon.config import load_config
    from inference.store.redis_store import get_cache
    from inference.store.repo import get_repo

    try:
        summary = replay(get_repo(load_config()), get_cache(load_config()),
                         args.since, args.limit, args.dry_run)
    except Exception as exc:  # noqa: BLE001 - 缺表/连不上给出可执行提示
        print("ERROR: outbox 重发失败：%s；若提示缺表，请先执行 scripts/migrate_db.py --apply" % exc)
        return 2
    if args.json:
        print(summary)
    else:
        print("dry_run=%s matched=%d republished=%d"
              % (bool(args.dry_run), summary["matched"], summary["republished"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())