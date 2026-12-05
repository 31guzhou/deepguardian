"""Redis 六键缓存（CONTRACT 4.9；方案 4.6）+ 内存兜底。

键空间（前缀取 store.redis.prefix，默认 dg:）：
    dg:quota:{tenant}:{YYYYMM}  月度配额计数（TTL 35 天）
    dg:q:task                   待处理任务队列（LPUSH 入队 / BRPOP 出队，FIFO）
    dg:wip                      运行中任务 zset（score = 租约到期时间戳；P0）
    dg:q:dead                   死信队列（JSON：task_id/reason/at；P0）
    dg:res:{sha256}:{model_ver} 结果缓存（TTL 由调用方给，方案 7 天）
    dg:cb:retry                 回调重试 zset（score = 下次投递时间戳）
    dg:lock:gpu                 GPU 互斥锁（SET NX PX 30s）
    dg:rl:{api_key}:{minute}    限流计数（TTL 60 秒）
    dg:events                   事件队列（outbox relay LPUSH / 消费者 BRPOPLPUSH 出队）
    dg:events:wip               在飞事件（投递成功 ack；进程崩溃后启动时 reclaim 回队）
    dg:events:dead              事件死信（原事件体 + reason/at，可 replay）
    dg:events:consumer:{id}     消费者存活心跳（TTL 30s；多副本重启靠它避免抢 wip）
redis 延迟 import；不可用时 get_cache 回退 MemoryCache，detail 标"redis 不可用（待核查）"，不阻塞主流程。
"""
from __future__ import annotations

import collections
import json
import math
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from ..dgcommon.config import instance_count

__all__ = ["Cache", "MemoryCache", "get_cache", "reset_cache", "QUOTA_TTL", "RESULT_TTL"]

TZ = timezone(timedelta(hours=8))
QUOTA_TTL = 35 * 24 * 3600
RESULT_TTL = 7 * 24 * 3600


def _month(now=None):
    """当前月份键 YYYYMM（+08:00）。"""
    return (now or datetime.now(TZ)).astimezone(TZ).strftime("%Y%m")


def _brief(exc, limit=200):
    return str(exc).strip().replace("\n", " ")[:limit] or exc.__class__.__name__


def _truthy(value, default=True):
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on") if isinstance(value, str) else bool(value)


class Cache:
    """Redis 实现（decode_responses=True，JSON 往返为 str）。"""

    driver = "redis"

    def __init__(self, cfg=None):
        self.cfg = cfg
        self.prefix = str(cfg.get("store.redis.prefix", "dg:") if cfg is not None else "dg:") or "dg:"
        self._conn = None
        self._lock = threading.Lock()

    def client(self):
        """懒加载 redis 连接（重依赖延迟 import；首次调用才建连）。"""
        if self._conn is None:
            with self._lock:
                if self._conn is None:
                    import redis  # 延迟 import
                    conf = {}
                    if self.cfg is not None:
                        conf = {"host": str(self.cfg.get("store.redis.host", "127.0.0.1")),
                                "port": int(self.cfg.get("store.redis.port", 6379) or 6379),
                                "db": int(self.cfg.get("store.redis.db", 0) or 0)}
                    self._conn = redis.Redis(**conf, decode_responses=True,
                                             socket_connect_timeout=2, socket_timeout=5)
        return self._conn

    def _k(self, key):
        text = str(key)
        return text if text.startswith(self.prefix) else self.prefix + text

    def _quota_key(self, tenant_id, month=None):
        return self._k("quota:%s:%s" % (tenant_id, month or _month()))

    def health(self):
        try:
            self.client().ping()
            return {"driver": "redis", "ok": True, "detail": "redis 连接正常（prefix=%s）" % self.prefix}
        except Exception as exc:  # noqa: BLE001 - health 不抛异常
            return {"driver": "redis", "ok": False, "detail": "redis 不可用（待核查）：%s" % _brief(exc)}

    def enqueue_task(self, task_id): return self.client().lpush(self._k("q:task"), str(task_id))

    def dequeue_task(self, timeout=5, lease=60):
        """出队并登记租约（wip zset，score = 到期时间）；崩溃由 reclaim_due 回收。"""
        item = self.client().brpop(self._k("q:task"), timeout=max(1, int(timeout or 1)))
        if not item:
            return None
        task_id = str(item[1])
        self.client().zadd(self._k("wip"), {task_id: time.time() + int(lease or 60)})
        return task_id

    def heartbeat_task(self, task_id, lease=60):
        return self.client().zadd(self._k("wip"), {str(task_id): time.time() + int(lease or 60)})

    def ack_task(self, task_id):
        return self.client().zrem(self._k("wip"), str(task_id))

    def reclaim_due(self, now_ts=None):
        """取回租约到期任务（返回 task_id 列表并移出 wip）。"""
        cutoff = float(now_ts if now_ts is not None else time.time())
        due = self.client().zrangebyscore(self._k("wip"), "-inf", cutoff)
        if due:
            self.client().zrem(self._k("wip"), *due)
        return [str(item) for item in due or []]

    def dead_letter(self, task_id, reason, payload=None):
        body = dict(payload or {})
        body.update({"task_id": str(task_id), "reason": str(reason or ""), "at": int(time.time())})
        return self.client().lpush(self._k("q:dead"), json.dumps(body, ensure_ascii=False))

    def dead_len(self):
        return int(self.client().llen(self._k("q:dead")))

    def publish_event(self, topic, payload):
        """outbox relay 的投递端：事件进 dg:events（list）；`store.redis.events_max>0` 时保留最近 N 条。"""
        body = {"topic": str(topic or ""), "payload": payload or {}, "at": int(time.time())}
        pushed = self.client().lpush(self._k("events"), json.dumps(body, ensure_ascii=False))
        max_len = int(self.cfg.get("store.redis.events_max", 0) or 0) if self.cfg is not None else 0
        if max_len > 0:
            self.client().ltrim(self._k("events"), 0, max_len - 1)
        return pushed

    def events_len(self):
        return int(self.client().llen(self._k("events")))

    def pop_event(self, timeout=1):
        """消费者取一条事件（BRPOPLPUSH：移入 events:wip，投递成功后 ack_event 移出）。"""
        raw = self.client().brpoplpush(self._k("events"), self._k("events:wip"),
                                       timeout=max(1, int(timeout or 1)))
        return None if raw is None else json.loads(raw)

    def ack_event(self, body):
        """投递成功/已处理：从 wip 移出（崩溃则留待 reclaim_events 回队重投）。"""
        return self.client().lrem(self._k("events:wip"), 0, json.dumps(body or {}, ensure_ascii=False))

    def reclaim_events(self, limit=100):
        """启动时回收上次进程遗留在 wip 的事件（放回队首；至少一次语义下可能重复）。"""
        out = []
        for _ in range(max(1, int(limit or 1))):
            raw = self.client().rpoplpush(self._k("events:wip"), self._k("events"))
            if raw is None:
                break
            out.append(raw)
        return out

    def consumer_heartbeat(self, consumer_id, ttl=30):
        """消费者存活心跳（TTL 键）；多副本重启时据此决定是否回收 wip。"""
        return bool(self.client().set(self._k("events:consumer:%s" % consumer_id), "1",
                                      ex=max(5, int(ttl))))

    def consumer_alive(self):
        prefix = self._k("events:consumer:")
        out = []
        for key in self.client().scan_iter(match=prefix + "*", count=100):
            out.append(str(key)[len(prefix):])
        return out

    def consumer_leave(self, consumer_id):
        return self.client().delete(self._k("events:consumer:%s" % consumer_id))

    def retry_event(self, body, delay=5, attempts=1):
        """延迟重试：zset member 带原始事件体与已用轮次，score=下次到期时间。"""
        member = json.dumps({"body": body, "attempts": int(attempts)}, ensure_ascii=False)
        return self.client().zadd(self._k("events:retry"), {member: time.time() + max(0.0, float(delay))})

    def pop_retry(self, now_ts=None):
        """取一条到期重试（先 zrem 再返回；崩溃丢一条，靠死信/replay 兜底）。"""
        now = time.time() if now_ts is None else float(now_ts)
        due = self.client().zrangebyscore(self._k("events:retry"), "-inf", now, start=0, num=1)
        if not due:
            return None
        self.client().zrem(self._k("events:retry"), due[0])
        return json.loads(due[0])

    def retry_len(self):
        return int(self.client().zcard(self._k("events:retry")))

    def event_cursor_set(self, event_id, at=None):
        """消费位点（观测用）：最近一次成功投递的 event_id 与时间。"""
        row = {"event_id": str(event_id), "at": int(at or time.time())}
        return self.client().set(self._k("events:cursor"), json.dumps(row, ensure_ascii=False))

    def event_cursor(self):
        raw = self.client().get(self._k("events:cursor"))
        return None if raw is None else json.loads(raw)

    def requeue_event(self, body):
        """死信重放：把原始事件体放回队列左端。"""
        return self.client().lpush(self._k("events"), json.dumps(body, ensure_ascii=False))

    def dead_event(self, body, reason):
        row = dict(body or {})
        row.update({"reason": str(reason or "")[:250], "at": int(time.time())})
        return self.client().lpush(self._k("events:dead"), json.dumps(row, ensure_ascii=False))

    def dead_event_len(self):
        return int(self.client().llen(self._k("events:dead")))

    def pop_dead_event(self):
        item = self.client().rpop(self._k("events:dead"))
        return None if item is None else json.loads(item)

    def push_dead_event(self, body):
        return self.client().lpush(self._k("events:dead"), json.dumps(body or {}, ensure_ascii=False))

    def queue_len(self): return int(self.client().llen(self._k("q:task")))

    def set_json(self, key, obj, ttl=None):
        self.client().set(self._k(key), json.dumps(obj, ensure_ascii=False), ex=int(ttl) if ttl else None)

    def get_json(self, key):
        raw = self.client().get(self._k(key))
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return None

    def cache_get(self, key): return self.get_json(key)

    def cache_set(self, key, value, ttl=None): self.set_json(key, value, ttl)

    def quota_get(self, tenant_id, month=None):
        return int(self.client().get(self._quota_key(tenant_id, month)) or 0)

    def quota_incr(self, tenant_id, n=1):
        key = self._quota_key(tenant_id)
        count = int(self.client().incrby(key, int(n)))
        if count == int(n):  # 本月首次计数才挂 35 天 TTL
            self.client().expire(key, QUOTA_TTL)
        return count

    def rate_hit(self, api_key_id, limit, window=60):
        """True=允许；False=超限。key 精确到分钟桶，TTL=window。"""
        limit = int(limit or 0)
        if limit <= 0:
            return True
        window = max(1, int(window or 60))
        key = self._k("rl:%s:%s" % (api_key_id, int(time.time() // window)))
        count = int(self.client().incr(key))
        if count == 1:
            self.client().expire(key, window)
        return count <= limit

    def gpu_lock(self, timeout_s=30):
        """SET NX PX 跨进程互斥；返回是否抢到。"""
        return bool(self.client().set(self._k("lock:gpu"), uuid.uuid4().hex, nx=True,
                                      px=int(float(timeout_s or 30) * 1000)))

    def gpu_unlock(self): self.client().delete(self._k("lock:gpu"))

    def callback_schedule(self, batch_id, when_ts):
        self.client().zadd(self._k("cb:retry"), {str(batch_id): float(when_ts)})

    def callback_due(self, now_ts):
        due = self.client().zrangebyscore(self._k("cb:retry"), "-inf", float(now_ts))
        if due:
            self.client().zrem(self._k("cb:retry"), *due)
        return [str(item) for item in due or []]


class MemoryCache(Cache):
    """进程内兜底实现（接口与 Cache 完全一致；TTL 用时间戳模拟；多进程不共享）。"""

    driver = "memory"

    def __init__(self, cfg=None, detail=None, ok=None):
        Cache.__init__(self, cfg)
        self._lock = threading.RLock()  # 可重入：_cond 与 _get/_set 会嵌套持锁
        self.instances = max(1, int(instance_count(cfg) if cfg is not None else 1))
        self.detail = detail or "内存缓存（未连接 redis，进程内有效，待核查）"
        self.ok = (detail is None) if ok is None else bool(ok)
        self._data = {}
        self._queue = collections.deque()
        self._cond = threading.Condition(self._lock)
        self._gpu = None
        self._cb = {}
        self._wip = {}
        self._dead = []
        self._events = []
        self._events_wip = []
        self._events_dead = []
        self._events_retry = []
        self._events_cursor = None

    def health(self):
        return {"driver": "memory", "ok": bool(self.ok), "instances": self.instances,
                "detail": self.detail + ("；多实例模式：本进程计数按 instances=%d 折算" % self.instances
                                         if self.instances > 1 else "")}

    def _set(self, key, value, ttl=None):
        expires = time.time() + float(ttl) if ttl else None
        with self._lock:
            self._data[self._k(key)] = (expires, value)

    def _get(self, key):
        full = self._k(key)
        with self._lock:
            item = self._data.get(full)
            if item is None:
                return None
            expires, value = item
            if expires is not None and expires <= time.time():
                self._data.pop(full, None)
                return None
            return value

    def enqueue_task(self, task_id):
        with self._cond:
            self._queue.append(str(task_id))
            self._cond.notify()

    def dequeue_task(self, timeout=5, lease=60):
        """阻塞最多 timeout 秒；与 Redis BRPOP 语义一致（超时返回 None）。"""
        deadline = time.time() + max(0.0, float(timeout or 0))
        with self._cond:
            while not self._queue:
                remain = deadline - time.time()
                if remain <= 0:
                    return None
                self._cond.wait(min(remain, 1.0))
            task_id = str(self._queue.popleft())
            self._wip[task_id] = time.time() + int(lease or 60)
            return task_id

    def heartbeat_task(self, task_id, lease=60):
        with self._lock:
            if str(task_id) in self._wip:
                self._wip[str(task_id)] = time.time() + int(lease or 60)

    def ack_task(self, task_id):
        with self._lock:
            self._wip.pop(str(task_id), None)

    def reclaim_due(self, now_ts=None):
        cutoff = float(now_ts if now_ts is not None else time.time())
        with self._lock:
            due = [key for key, deadline in self._wip.items() if deadline <= cutoff]
            for key in due:
                self._wip.pop(key, None)
        return due

    def dead_letter(self, task_id, reason, payload=None):
        body = dict(payload or {})
        body.update({"task_id": str(task_id), "reason": str(reason or ""), "at": int(time.time())})
        with self._lock:
            self._dead.append(body)
        return len(self._dead)

    def dead_len(self):
        with self._lock:
            return len(self._dead)

    def publish_event(self, topic, payload):
        body = {"topic": str(topic or ""), "payload": payload or {}, "at": int(time.time())}
        max_len = int(self.cfg.get("store.redis.events_max", 0) or 0) if self.cfg is not None else 0
        with self._lock:
            self._events.append(body)
            if max_len > 0 and len(self._events) > max_len:
                del self._events[:len(self._events) - max_len]
            return len(self._events)

    def events_len(self):
        with self._lock:
            return len(self._events)

    def pop_event(self, timeout=1):
        with self._lock:
            if not self._events:
                return None
            body = self._events.pop(0)
            self._events_wip.append(body)
            return dict(body)

    def ack_event(self, body):
        with self._lock:
            for idx, item in enumerate(self._events_wip):
                if item == body:
                    self._events_wip.pop(idx)
                    break
            return len(self._events_wip)

    def reclaim_events(self, limit=100):
        with self._lock:
            moved = list(self._events_wip)
            self._events_wip = []
            self._events[:0] = moved
            return moved

    def consumer_heartbeat(self, consumer_id, ttl=30):
        self._set("events:consumer:%s" % consumer_id, "1", ttl=max(5, int(ttl)))
        return True

    def consumer_alive(self):
        prefix = self._k("events:consumer:")
        with self._lock:
            return [key[len(prefix):] for key, (expires, _v) in list(self._data.items())
                    if key.startswith(prefix) and (expires is None or expires > time.time())]

    def consumer_leave(self, consumer_id):
        with self._lock:
            self._data.pop(self._k("events:consumer:%s" % consumer_id), None)

    def retry_event(self, body, delay=5, attempts=1):
        with self._lock:
            self._events_retry.append({"due": time.time() + max(0.0, float(delay)),
                                       "body": dict(body or {}), "attempts": int(attempts)})
            return len(self._events_retry)

    def pop_retry(self, now_ts=None):
        now = time.time() if now_ts is None else float(now_ts)
        with self._lock:
            due = [row for row in self._events_retry if row["due"] <= now]
            if not due:
                return None
            row = min(due, key=lambda item: item["due"])
            self._events_retry.remove(row)
            return {"body": row["body"], "attempts": row["attempts"]}

    def retry_len(self):
        with self._lock:
            return len(self._events_retry)

    def event_cursor_set(self, event_id, at=None):
        with self._lock:
            self._events_cursor = {"event_id": str(event_id), "at": int(at or time.time())}
        return True

    def event_cursor(self):
        with self._lock:
            return dict(self._events_cursor) if self._events_cursor else None

    def requeue_event(self, body):
        with self._lock:
            self._events.append(dict(body or {}))
            return len(self._events)

    def dead_event(self, body, reason):
        row = dict(body or {})
        row.update({"reason": str(reason or "")[:250], "at": int(time.time())})
        with self._lock:
            self._events_dead.append(row)
            return len(self._events_dead)

    def dead_event_len(self):
        with self._lock:
            return len(self._events_dead)

    def pop_dead_event(self):
        with self._lock:
            return self._events_dead.pop(0) if self._events_dead else None

    def push_dead_event(self, body):
        with self._lock:
            self._events_dead.append(dict(body or {}))
            return len(self._events_dead)

    def queue_len(self):
        with self._lock:
            return len(self._queue)

    def set_json(self, key, obj, ttl=None): self._set(key, json.dumps(obj, ensure_ascii=False), ttl)

    def get_json(self, key):
        raw = self._get(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return None

    def quota_get(self, tenant_id, month=None):
        return int(self._get(self._quota_key(tenant_id, month)) or 0)

    def quota_incr(self, tenant_id, n=1):
        key = self._quota_key(tenant_id)
        with self._lock:
            count = int(self._get(key) or 0) + int(n)
            self._data[self._k(key)] = (time.time() + QUOTA_TTL, str(count))
            return count

    def rate_hit(self, api_key_id, limit, window=60):
        """本地令牌桶：多实例时 limit 按副本数折算（ceil(limit/instances)）。"""
        limit = int(limit or 0)
        if limit <= 0:
            return True
        effective = max(1, int(math.ceil(float(limit) / self.instances)))
        window = max(1, int(window or 60))
        key = self._k("rl:%s:%s" % (api_key_id, int(time.time() // window)))
        with self._lock:
            count = int(self._get(key) or 0) + 1
            self._data[key] = (time.time() + window, str(count))
            return count <= effective

    def gpu_lock(self, timeout_s=30):
        now = time.time()
        with self._lock:
            if self._gpu and self._gpu[1] > now:
                return False
            self._gpu = (uuid.uuid4().hex, now + float(timeout_s or 30))
            return True

    def gpu_unlock(self):
        with self._lock:
            self._gpu = None

    def callback_schedule(self, batch_id, when_ts):
        with self._lock:
            self._cb[str(batch_id)] = float(when_ts)

    def callback_due(self, now_ts):
        now_ts = float(now_ts)
        with self._lock:
            due = sorted(key for key, when in self._cb.items() if when <= now_ts)
            for key in due:
                self._cb.pop(key, None)
        return due


_CACHE = None
_CACHE_LOCK = threading.Lock()


def get_cache(cfg=None):
    """进程内单例（CONTRACT 4.9）：redis 不可用回退 MemoryCache，health.detail 标待核查。"""
    global _CACHE
    with _CACHE_LOCK:
        if _CACHE is not None:
            return _CACHE
        if cfg is None:
            _CACHE = MemoryCache(detail="未提供配置（待核查）：使用内存缓存")
            return _CACHE
        if not _truthy(cfg.get("store.redis.enabled", True), True):
            _CACHE = MemoryCache(cfg, detail="redis 未启用（store.redis.enabled=false）：使用内存缓存（待核查）")
            return _CACHE
        try:
            cache = Cache(cfg)
            status = cache.health()
            if not status.get("ok"):
                raise RuntimeError(str(status.get("detail") or "redis ping 失败"))
            _CACHE = cache
        except Exception as exc:  # noqa: BLE001 - 缓存不可用不阻塞主流程
            _CACHE = MemoryCache(cfg, detail="redis 不可用（待核查）：%s；已回退 memory" % _brief(exc), ok=False)
        return _CACHE


def reset_cache():
    """测试/重连用：清空进程内单例。"""
    global _CACHE
    with _CACHE_LOCK:
        _CACHE = None
