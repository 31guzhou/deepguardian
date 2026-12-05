"""事件消费者（P6）：信封、幂等、重试进死信、死信重放。"""
from __future__ import annotations

import os
import unittest
from unittest import mock

from inference.consumer import CONSUMER, begin, consume_once, reclaim
from inference.dgcommon.config import load_config
from inference.events import EVENT_VERSION, event_envelope, event_id_of
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo


def _cfg(url="http://sink.local/hook"):
    cfg = load_config()
    cfg.with_override("app.webhook_url", url)
    cfg.with_override("app.webhook_secret", "s3cret")
    return cfg


def _publish(cache, tenant="t1"):
    env = event_envelope("run.finished", tenant, {"task_id": "x"})
    cache.publish_event("run.finished", env)
    return env


class ConsumerTest(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()
        self.cache = MemoryCache()
        self.cfg = _cfg()

    def test_envelope_shape(self):
        env = event_envelope("run.finished", "t1", {"n": 1})
        self.assertEqual(EVENT_VERSION, env["version"])
        self.assertEqual("run.finished", env["type"])
        self.assertEqual("t1", env["tenant_id"])
        self.assertEqual(32, len(env["event_id"]))
        legacy = {"task_id": "x"}
        self.assertEqual(event_id_of(legacy), event_id_of(dict(legacy)))

    def test_delivers_once_and_skips_duplicate(self):
        env = _publish(self.cache)
        calls = []

        def ok(url, body, secret=""):
            calls.append((url, secret))
            return True, ""

        first = consume_once(self.repo, self.cache, self.cfg, deliver_fn=ok)
        self.assertEqual(1, first["delivered"])
        self.cache.publish_event("run.finished", env)
        second = consume_once(self.repo, self.cache, self.cfg, deliver_fn=ok)
        self.assertEqual(1, second["skipped"])
        self.assertEqual(1, len(calls))
        row = self.repo.event_delivery_get(env["event_id"], CONSUMER)
        self.assertEqual("delivered", row["status"])

    def test_retry_then_dead(self):
        env = _publish(self.cache)

        def down(url, body, secret=""):
            return False, "boom"

        out = consume_once(self.repo, self.cache, self.cfg, attempts=2,
                           deliver_fn=down, sleeper=lambda _s: None)
        self.assertEqual(1, out["failed"])
        self.assertEqual(1, self.cache.dead_event_len())
        row = self.repo.event_delivery_get(env["event_id"], CONSUMER)
        self.assertEqual("failed", row["status"])
        self.assertEqual(2, row["attempts"])

    def test_missing_webhook_goes_dead(self):
        _publish(self.cache)
        cfg = _cfg(url="")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DG_WEBHOOK_URL", None)
            out = consume_once(self.repo, self.cache, cfg)
        self.assertEqual("webhook_url_missing", out["reason"])
        self.assertEqual(1, self.cache.dead_event_len())

    def test_dead_event_replay_delivers(self):
        env = _publish(self.cache)
        consume_once(self.repo, self.cache, self.cfg, attempts=1,
                     deliver_fn=lambda *a: (False, "down"), sleeper=lambda _s: None)
        dead = self.cache.pop_dead_event()
        self.assertIsNotNone(dead)
        body = dict(dead)
        body.pop("reason", None)
        body.pop("at", None)
        self.cache.requeue_event(body)
        out = consume_once(self.repo, self.cache, self.cfg, deliver_fn=lambda *a: (True, ""))
        self.assertEqual(1, out["delivered"])
        self.assertEqual("delivered", self.repo.event_delivery_get(env["event_id"], CONSUMER)["status"])

    def test_ack_clears_inflight_and_reclaim_redelivers(self):
        env = _publish(self.cache)
        consume_once(self.repo, self.cache, self.cfg, deliver_fn=lambda *a: (True, ""))
        self.assertEqual(0, reclaim(self.cache))  # 成功后 wip 为空
        # 模拟崩溃：出队未 ack，重启后 reclaim 回队并重投（业务按 event_id 幂等）
        self.cache.publish_event("run.finished", env)
        self.assertIsNotNone(self.cache.pop_event(timeout=0))
        self.assertEqual(1, reclaim(self.cache))
        out = consume_once(self.repo, self.cache, self.cfg, deliver_fn=lambda *a: (True, ""))
        self.assertEqual(1, out["skipped"])

    def test_begin_skips_reclaim_when_peer_alive(self):
        _publish(self.cache)
        self.assertIsNotNone(self.cache.pop_event(timeout=0))  # 在飞未 ack
        self.cache.consumer_heartbeat("peer:1")
        self.assertEqual(1, begin(self.cache, consumer_id="me:2"))
        self.assertIsNone(self.cache.pop_event(timeout=0))  # 没被抢回队列

    def test_begin_reclaims_when_alone(self):
        env = _publish(self.cache)
        self.assertIsNotNone(self.cache.pop_event(timeout=0))
        self.assertEqual(0, begin(self.cache, consumer_id="me:2"))
        back = self.cache.pop_event(timeout=0)
        self.assertIsNotNone(back)
        self.assertEqual(env["event_id"], back["payload"]["event_id"])
        self.cache.consumer_leave("me:2")
        self.assertEqual([], self.cache.consumer_alive())


if __name__ == "__main__":
    unittest.main()