"""事件死信重放（v2.1 P6-4）：列出 / 重放 / 丢弃 dg:events:dead。

用法：
    python scripts/replay_events.py --list
    python scripts/replay_events.py --replay 5
    python scripts/replay_events.py --drop 5
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 事件死信重放")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--replay", type=int, default=0)
    parser.add_argument("--drop", type=int, default=0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    from inference.dgcommon.config import load_config
    from inference.store.redis_store import get_cache

    try:
        cache = get_cache(load_config())
        depth = cache.dead_event_len()
    except Exception as exc:  # noqa: BLE001 - 缓存不可用给出可执行提示
        print("ERROR: 读取 dg:events:dead 失败：%s；检查 Redis 配置" % exc)
        return 2

    if args.list:
        rows = []
        for _ in range(depth):
            item = cache.pop_dead_event()
            if item is None:
                break
            rows.append(item)
            cache.push_dead_event(item)  # 列出不等于消费：原样放回死信
        for item in rows:
            print(json.dumps(item, ensure_ascii=False) if args.json else
                  "topic=%s reason=%s at=%s" % (
                      (item.get("topic") or (item.get("payload") or {}).get("type") or "?"),
                      item.get("reason", ""), item.get("at", "")))
        print("depth=%d" % depth)
        return 0

    action, count = ("replay", args.replay) if args.replay else ("drop", args.drop)
    if not count:
        print("用法：--list | --replay N | --drop N")
        return 1
    done = 0
    for _ in range(max(0, int(count))):
        item = cache.pop_dead_event()
        if item is None:
            break
        if action == "replay":
            body = dict(item)
            body.pop("reason", None)
            body.pop("at", None)
            cache.requeue_event(body)
        done += 1
    print("%s=%d remaining=%d" % (action, done, cache.dead_event_len()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())