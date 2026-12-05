"""事件消费者（v2.1 P6-2 / v2.2 在飞队列+多副本安全）：dg:events → webhook，至少一次 + 幂等表 + 死信。

约定：
- 出队即进 `dg:events:wip`（BRPOPLPUSH）；投递成功/已处理才 ack。进程崩溃后启动时
  `reclaim_events` 把 wip 放回队首，因此最坏重复一次，业务侧按 event_id 幂等。
- 多副本：Redis list pop 本身原子（同一条不会给两个副本）；启动回收用
  `dg:events:consumer:<id>` TTL 心跳判定——见到活着的同伴就不抢 wip，避免抢走别人的在飞事件。
- 先 `event_delivery` claim，再 POST；成功后标 delivered。同一 event_id 重投递直接跳过。
- 灰度在 relay 侧按 `event_consumer` flag 决定是否出站：未命中的租户事件留在 outbox（不丢，放量后补发），
  消费者不做过滤；`event_consumer` 未配置时为全量（保持 v2.1 行为）。
- 签名：`X-DG-Signature: sha256=<hmac(secret, body)>`；secret 来自 `DG_WEBHOOK_SECRET`。
- 投递失败进程内重试（默认 3 次，指数退避 0.1/0.2s），仍失败进 `dg:events:dead`，可用 replay 脚本重放；
  没有长退避延迟队列（重试只占当前消费槽 ≤0.3s）。

用法：
    python -m inference.consumer --once
    python -m inference.consumer --loop --timeout 2
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import hmac
import json
import os
import signal
import socket
import threading
import time
from urllib import request

from .dgcommon.logging import get_logger
from .events import event_id_of
from .observe.metrics import METRICS

__all__ = ["CONSUMER", "deliver", "consume_once", "reclaim", "begin", "main"]

_log = get_logger("consumer")
CONSUMER = "webhook"
_STOP = threading.Event()
_HEARTBEAT_S = 10
_ID = "%s:%d" % (socket.gethostname(), os.getpid())


def _webhook(cfg):
    url = (os.environ.get("DG_WEBHOOK_URL") or str(cfg.get("app.webhook_url", "") or "")).strip()
    secret = (os.environ.get("DG_WEBHOOK_SECRET") or str(cfg.get("app.webhook_secret", "") or "")).strip()
    return url, secret


def deliver(url, body, secret="", timeout=5):
    """POST 原始字节；返回 (ok, error)。"""
    headers = {"Content-Type": "application/json"}
    if secret:
        mac = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        headers["X-DG-Signature"] = "sha256=" + mac
    req = request.Request(url, data=body, headers=headers, method="POST")
    try:
        with request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - URL 由运维配置
            if 200 <= int(resp.status) < 300:
                return True, ""
            return False, "http_%s" % resp.status
    except Exception as exc:  # noqa: BLE001 - 网络错误统一转为失败原因
        return False, str(exc)[:200]


def reclaim(cache) -> int:
    """启动时回收上次崩溃遗留在 wip 的事件；返回回队条数。"""
    try:
        moved = cache.reclaim_events()
    except Exception as exc:  # noqa: BLE001 - 回收失败不应阻止消费
        _log.warning("reclaim events failed: %s", exc)
        return 0
    if moved:
        _log.warning("reclaimed %d in-flight event(s) from previous run", len(moved))
    return len(moved)


def begin(cache, consumer_id=_ID) -> int:
    """多副本安全启动：只有没有其他存活着才回收 wip（否则会抢走同伴在飞事件）。

    存活用 `dg:events:consumer:<id>` TTL 心跳判定；返回看到的同伴数。
    延迟重试仍是进程内 3 次退避（0.1/0.2s），不占长驻队列——见 HANDOVER §3。
    """
    try:
        peers = [c for c in cache.consumer_alive() if c != consumer_id]
    except Exception as exc:  # noqa: BLE001 - 探测失败按"有同伴"处理，宁可不回收
        _log.warning("consumer presence check failed: %s", exc)
        return 1
    if not peers:
        reclaim(cache)
    else:
        _log.info("consumer peers alive (%d); skip wip reclaim", len(peers))
    cache.consumer_heartbeat(consumer_id, _HEARTBEAT_S * 3)
    return len(peers)


def _claim_next(cache, timeout):
    """先取到期延迟重试（返回轮次 2..），没有再取新事件（轮次 1）。"""
    meta = cache.pop_retry()
    if meta is not None:
        return meta.get("body"), int(meta.get("attempts") or 0) + 1
    return cache.pop_event(timeout), 1


def consume_once(repo, cache, cfg, timeout=1, attempts=3, deliver_fn=None, sleeper=time.sleep,
                 rounds=3, retry_base_s=5):
    item, round_no = _claim_next(cache, timeout)
    if item is None:
        return {"consumed": 0}
    payload = item.get("payload") if isinstance(item, dict) else None
    event_id = event_id_of(payload if isinstance(payload, dict) else item)
    state = repo.event_delivery_claim(event_id, CONSUMER)
    if state and str(state.get("status")) == "delivered":
        cache.ack_event(item)
        return {"consumed": 1, "skipped": 1, "event_id": event_id}

    url, secret = _webhook(cfg)
    if not url:
        cache.dead_event(item, "webhook_url_missing")
        repo.event_delivery_mark(event_id, CONSUMER, "failed", 0, "webhook_url_missing")
        cache.ack_event(item)
        METRICS.inc("dg_event_total", status="failed")
        return {"consumed": 1, "failed": 1, "event_id": event_id, "reason": "webhook_url_missing"}

    wire = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    last_error = ""
    sent = 0
    for attempt in range(max(1, int(attempts or 1))):
        ok, last_error = (deliver_fn or deliver)(url, wire, secret)
        sent += 1
        if ok:
            repo.event_delivery_mark(event_id, CONSUMER, "delivered", sent, None)
            cache.ack_event(item)
            with contextlib.suppress(Exception):
                cache.event_cursor_set(event_id)
            METRICS.inc("dg_event_total", status="delivered")
            return {"consumed": 1, "delivered": 1, "attempts": sent, "event_id": event_id}
        if attempt + 1 < attempts:
            sleeper(min(2.0, 0.1 * (2 ** attempt)))
    if int(round_no) < max(1, int(rounds or 1)):
        delay = min(300.0, float(retry_base_s) * (2 ** (int(round_no) - 1)))
        cache.retry_event(item, delay=delay, attempts=int(round_no))
        repo.event_delivery_mark(event_id, CONSUMER, "retrying", sent, last_error)
        cache.ack_event(item)
        METRICS.inc("dg_event_total", status="retrying")
        _log.warning("event %s failed -> retry round %s in %.0fs: %s", event_id, round_no, delay, last_error)
        return {"consumed": 1, "queued": 1, "round": int(round_no), "event_id": event_id,
                "reason": last_error}
    cache.dead_event(item, last_error)
    repo.event_delivery_mark(event_id, CONSUMER, "failed", sent, last_error)
    cache.ack_event(item)
    METRICS.inc("dg_event_total", status="failed")
    _log.warning("event %s failed -> dead: %s", event_id, last_error)
    return {"consumed": 1, "failed": 1, "attempts": sent, "event_id": event_id, "reason": last_error}


def run_forever(cfg, repo, cache, timeout=2, stop_event=None):
    stop = stop_event or _STOP
    begin(cache)
    _log.info("consumer started (id=%s)", _ID)
    try:
        while not stop.is_set():
            try:
                cache.consumer_heartbeat(_ID, _HEARTBEAT_S * 3)
                summary = consume_once(repo, cache, cfg, timeout=timeout)
            except Exception as exc:  # noqa: BLE001 - 单条异常不杀进程
                _log.exception("consume failed: %s", exc)
                time.sleep(0.5)
                continue
            if not summary.get("consumed"):
                time.sleep(0.2)
    finally:
        with contextlib.suppress(Exception):
            cache.consumer_leave(_ID)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 事件消费者（webhook）")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--timeout", type=int, default=2)
    parser.add_argument("--attempts", type=int, default=3)
    args = parser.parse_args(argv)

    from .dgcommon.config import load_config
    from .store.redis_store import get_cache
    from .store.repo import get_repo

    cfg = load_config()
    url, _ = _webhook(cfg)
    if not url:
        print("ERROR: 未配置 webhook（DG_WEBHOOK_URL 或 app.webhook_url）；消费者拒绝启动")
        return 2
    repo, cache = get_repo(cfg), get_cache(cfg)

    if args.once:
        begin(cache)
        try:
            summary = consume_once(repo, cache, cfg, timeout=args.timeout, attempts=args.attempts)
        finally:
            with contextlib.suppress(Exception):
                cache.consumer_leave(_ID)
        print(summary)
        return 0 if summary.get("failed", 0) == 0 else 1

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: _STOP.set())
    run_forever(cfg, repo, cache, timeout=args.timeout)
    _log.info("consumer stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())