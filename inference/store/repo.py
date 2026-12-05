"""存储仓库层（CONTRACT 4.8；方案 4.5 七表 / 4.9 报告哈希存证）。

- Repo：统一接口 + 通用 CRUD（子类只实现 health 与 _insert/_all/_update）。行均为 dict；
  时间字段为带 +08:00 的 ISO8601；JSON 列读出即为 Python 对象。
- MemoryRepo：进程内实现（无 MySQL 开发/测试），数据不持久，health 如实标"待核查"。
- MySQLRepo：pymysql 延迟 import；queue.Queue 连接池（ping(reconnect=True)）；ISO8601 与
  DATETIME(3) 互转保留 +08:00；JSON dumps/loads；表名严格对齐 schema.sql 的 7 张表。
- get_repo(cfg)：进程内单例；auto 探测失败回退 MemoryRepo（detail 标"待核查"）；
  local_fallback=false 时抛 DGError("detector_unavailable")。
"""
from __future__ import annotations

import contextlib
import json
import queue
import threading
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, Tuple

from ..auth.keys import generate_key, hash_key
from ..dgcommon.errors import DGError

__all__ = ["Repo", "MemoryRepo", "MySQLRepo", "get_repo", "reset_repo", "now_iso", "stats_from_rows"]

TZ = timezone(timedelta(hours=8))

# 七张表字段，严格对齐 DG/inference/store/schema.sql（插入/更新只认这些列）
TABLES: Dict[str, Tuple[str, ...]] = {
    "tenant": ("tenant_id", "name", "plan", "created_at"),
    "api_key": ("api_key_id", "tenant_id", "key_prefix", "key_hash", "role", "quota_month", "status", "created_at"),
    "task": ("task_id", "batch_id", "tenant_id", "content_type", "scene", "status", "sha256", "file_path",
             "file_bytes", "error_code", "metrics_json", "evidence_json", "created_at", "started_at", "finished_at",
             "lease_until", "attempts", "max_attempts", "idempotency_key"),
    "report": ("report_id", "task_id", "verdict", "confidence", "is_tampered", "tampered_ratio",
               "report_json", "report_sha256", "chain_json", "created_at"),
    "evidence_file": ("task_id", "kind", "path", "bytes", "sha256"),
    "objection": ("objection_id", "report_id", "contact_method", "contact_info", "reason", "status",
                  "reply", "created_at", "handled_at"),
    "audit_log": ("tenant_id", "api_key_id", "method", "path", "status_code", "ip", "ms", "request_id", "created_at"),
    "outbox": ("tenant_id", "topic", "payload", "created_at", "published_at", "attempts", "last_error"),
    "idempotency_keys": ("tenant_id", "idem_key", "response_json", "created_at"),
    "log_leaf": ("tree_id", "seq", "leaf_hash", "payload", "created_at"),
    "log_head": ("tree_id", "tree_size", "root_hash", "signature", "created_at"),
    "log_subtree": ("tree_id", "subtree_id", "nodes", "revision", "created_at"),
    "report_projection": ("report_id", "tenant_id", "task_id", "verdict", "confidence",
                          "is_tampered", "ledger_seq", "created_at"),
    "event_delivery": ("event_id", "consumer", "status", "attempts", "last_error",
                       "delivered_at", "created_at"),
}
PRIMARY_KEYS = {"tenant": "tenant_id", "api_key": "api_key_id", "task": "task_id",
                "report": "report_id", "objection": "objection_id"}
DT_COLS = {"created_at", "started_at", "finished_at", "handled_at", "lease_until", "published_at",
           "delivered_at"}
JSON_COLS = {"metrics_json", "evidence_json", "report_json", "chain_json", "payload", "response_json", "nodes"}
FLOAT_COLS = {"confidence", "tampered_ratio"}


def now_iso():
    return datetime.now(TZ).isoformat(timespec="milliseconds")


def parse_iso(value):
    if isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _aware(dt):
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=TZ)


def iso_to_db(value):
    dt = parse_iso(value)
    if dt is None:
        return None if value is None else str(value)
    return _aware(dt).astimezone(TZ).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def db_to_iso(value):
    dt = parse_iso(value)
    return None if dt is None else _aware(dt).astimezone(TZ).isoformat(timespec="milliseconds")


def _flag(cfg, path, default=True):
    value = default if cfg is None else cfg.get(path, default)
    return value.strip().lower() in ("1", "true", "yes", "on") if isinstance(value, str) else bool(value)


def _limit(limit, default=50, cap=500):
    try:
        return max(1, min(int(limit), cap))
    except (TypeError, ValueError):
        return default


def _brief(exc, limit=200):
    # DGError 取 detail，避免 "detector_unavailable: ..." 前缀重复出现在 health.detail 里
    text = str(getattr(exc, "detail", "") or exc).strip().replace("\n", " ")[:limit]
    return text or exc.__class__.__name__


def _key_row(tenant_id, role="editor", quota=10000, plaintext=None):
    plaintext = str(plaintext) if plaintext else generate_key()[0]
    return {"api_key_id": str(uuid.uuid4()), "tenant_id": str(tenant_id), "key_prefix": plaintext[:8],
            "key_hash": hash_key(plaintext), "role": str(role or "editor"), "quota_month": int(quota or 0),
            "status": "active", "created_at": now_iso()}, plaintext


def stats_from_rows(rows, days=30):
    days = max(1, int(days or 30))
    cutoff = (datetime.now(TZ) - timedelta(days=days)).date()
    buckets, latency = {}, []
    for row in rows or []:
        created = parse_iso(row.get("created_at"))
        if created is None or _aware(created).astimezone(TZ).date() < cutoff:
            continue
        key = _aware(created).astimezone(TZ).strftime("%Y-%m-%d")
        bucket = buckets.setdefault(key, {"date": key, "total": 0, "success": 0, "failed": 0})
        bucket["total"] += 1
        status = row.get("status")
        if status in ("done", "failed"):
            bucket["success" if status == "done" else "failed"] += 1
        started, finished = parse_iso(row.get("started_at")), parse_iso(row.get("finished_at"))
        if started and finished:
            latency.append((_aware(finished) - _aware(started)).total_seconds() * 1000.0)
    total, success, failed = (sum(b[k] for b in buckets.values()) for k in ("total", "success", "failed"))
    denom = success + failed
    return {"range_days": days, "total": total, "success": success, "failed": failed,
            "success_rate": None if denom == 0 else round(success / float(denom), 4),
            "avg_latency_ms": None if not latency else round(sum(latency) / len(latency), 1),
            "series": [buckets[key] for key in sorted(buckets)]}


def _encode(col, value):
    if value is None:
        return None
    if col in DT_COLS:
        return iso_to_db(value)
    if col in JSON_COLS:
        return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    if col == "is_tampered":
        return int(bool(value))
    return float(value) if col in FLOAT_COLS else value


def _decode(table, row):
    out = dict(row)
    for col, value in list(out.items()):
        if value is None:
            continue
        if col in DT_COLS:
            out[col] = db_to_iso(value)
        elif col in JSON_COLS and isinstance(value, (str, bytes, bytearray)):
            with contextlib.suppress(TypeError, ValueError):
                out[col] = json.loads(value.decode() if isinstance(value, bytes) else value)
        elif col in FLOAT_COLS and isinstance(value, Decimal):
            out[col] = float(value)
    return out


class Repo(ABC):
    """统一仓库接口（CONTRACT 4.8）；子类只实现 health 与 _insert/_all/_update。"""

    driver = "repo"

    @abstractmethod
    def health(self):
        """{"driver": "mysql"|"memory", "ok": bool, "detail": str}"""

    @abstractmethod
    def _insert(self, table, row): ...

    @abstractmethod
    def _all(self, table, where=None, order=None, desc=True, limit=None): ...

    @abstractmethod
    def _update(self, table, where, fields): ...

    def _one(self, table, where):
        return (self._all(table, where, limit=1) or [None])[0]

    @contextlib.contextmanager
    def transaction(self):
        """事务上下文（P0）；默认直通，MySQLRepo 用单连接提交/回滚，MemoryRepo 用快照回滚。"""
        yield self

    @contextlib.contextmanager
    def writer_lock(self, name="dg:sequencer", timeout_s=0.0):
        """跨进程单写者门：yield True=拿到，False=被别人占着（调用方跳过本轮）。"""
        yield True

    def outbox_add(self, topic, payload, tenant_id=""):
        """写一条待投递事件；须在 transaction() 内与业务写同事务。"""
        return self._insert("outbox", {"tenant_id": str(tenant_id or ""), "topic": str(topic or ""),
                                       "payload": payload or {}, "created_at": now_iso(),
                                       "published_at": None, "attempts": 0, "last_error": None})

    def outbox_due(self, limit=64):
        """取未发布事件（attempts 升序：flag 未命中/失败重试的行轮转到队尾，避免头部堵塞）。"""
        rows = self._all("outbox", {}, order="attempts", desc=False)
        due = [r for r in rows if r.get("published_at") is None]
        return due[:max(1, int(limit or 1))]

    def outbox_pending(self):
        """未发布事件数（flag 未命中的租户会在这里积压）。"""
        return len([r for r in self._all("outbox", {}, order=None) if r.get("published_at") is None])

    def outbox_mark_published(self, outbox_id):
        return self._update("outbox", {"id": int(outbox_id)}, {"published_at": now_iso()})

    def outbox_mark_failed(self, outbox_id, error):
        row = self._one("outbox", {"id": int(outbox_id)})
        attempts = int((row or {}).get("attempts") or 0) + 1
        return self._update("outbox", {"id": int(outbox_id)},
                            {"attempts": attempts, "last_error": str(error)[:250]})

    def idem_get(self, tenant_id, idem_key):
        return self._one("idempotency_keys", {"tenant_id": str(tenant_id), "idem_key": str(idem_key)})

    def idem_put(self, tenant_id, idem_key, response):
        """记录幂等响应；已存在则返回既有记录（唯一键冲突以库内为准）。"""
        existing = self.idem_get(tenant_id, idem_key)
        if existing is not None:
            return existing
        try:
            return self._insert("idempotency_keys", {"tenant_id": str(tenant_id), "idem_key": str(idem_key),
                                                     "response_json": response or {}, "created_at": now_iso()})
        except Exception:  # noqa: BLE001 - 并发同键：以库内既有记录为准
            return self.idem_get(tenant_id, idem_key)

    def get_tenant(self, tenant_id): return self._one("tenant", {"tenant_id": str(tenant_id)})

    def create_tenant(self, name, plan="free"):
        return self._insert("tenant", {"tenant_id": str(uuid.uuid4()), "name": str(name or ""),
                                       "plan": str(plan or "free"), "created_at": now_iso()})

    def ensure_default_tenant(self, tenant_id, plaintext_key):
        tid = str(tenant_id)
        if self.get_tenant(tid) is None:
            self._insert("tenant", {"tenant_id": tid, "name": "默认租户（开发）", "plan": "free",
                                    "created_at": now_iso()})
        prefix = str(plaintext_key or "")[:8]
        if prefix and self.find_key(prefix) is None:
            self._insert("api_key", _key_row(tid, "admin", 1000000, plaintext_key)[0])

    def create_key(self, tenant_id, role="editor", quota=10000):
        row, plaintext = _key_row(tenant_id, role, quota)
        return self._insert("api_key", row), plaintext

    def find_key(self, prefix): return self._one("api_key", {"key_prefix": str(prefix)})

    def get_key(self, api_key_id): return self._one("api_key", {"api_key_id": str(api_key_id)})

    def list_keys(self, tenant_id): return self._all("api_key", {"tenant_id": str(tenant_id)}, order="created_at", desc=True)

    def update_key(self, api_key_id, **fields): return self._update("api_key", {"api_key_id": str(api_key_id)}, fields)

    def create_task(self, row):
        out = {"task_id": str(uuid.uuid4()), "batch_id": None, "tenant_id": "", "content_type": "image",
               "scene": "free", "status": "pending", "sha256": "", "file_path": "", "file_bytes": 0,
               "error_code": None, "metrics_json": None, "evidence_json": None, "created_at": now_iso(),
               "started_at": None, "finished_at": None, "lease_until": None,
               "attempts": 0, "max_attempts": 3, "idempotency_key": None}
        out.update({k: v for k, v in (row or {}).items() if k in out})
        return self._insert("task", out)

    def update_task(self, task_id, **fields): return self._update("task", {"task_id": str(task_id)}, fields)

    def get_task(self, task_id): return self._one("task", {"task_id": str(task_id)})

    def list_tasks(self, tenant_id, limit=50, status=None):
        where = {"tenant_id": str(tenant_id), **({"status": str(status)} if status else {})}
        return self._all("task", where, order="created_at", desc=True, limit=_limit(limit))

    def find_tasks_by_sha256(self, tenant_id, sha256, limit=50):
        """同租户内按文件 SHA-256 精确找历史提交（溯源用；无索引时是全表扫描）。"""
        return self._all("task", {"tenant_id": str(tenant_id), "sha256": str(sha256)},
                         order="created_at", desc=True, limit=_limit(limit))

    def list_batch_tasks(self, batch_id): return self._all("task", {"batch_id": str(batch_id)}, order="created_at", desc=False)

    def create_report(self, row):
        out = {"report_id": str(uuid.uuid4()), "task_id": "", "verdict": "undetermined", "confidence": 0.0,
               "is_tampered": 0, "tampered_ratio": 0.0, "report_json": {}, "report_sha256": "",
               "chain_json": [], "created_at": now_iso()}
        out.update({k: v for k, v in (row or {}).items() if k in out})
        return self._insert("report", out)

    def get_report(self, report_id): return self._one("report", {"report_id": str(report_id)})

    def get_report_by_task(self, task_id): return self._one("report", {"task_id": str(task_id)})

    def add_report_projection(self, row):
        """P2：报告投影（列表/统计只读这一张表，不解析 report_json）。"""
        out = {"report_id": "", "tenant_id": "", "task_id": "", "verdict": "undetermined",
               "confidence": 0.0, "is_tampered": 0, "ledger_seq": None, "created_at": now_iso()}
        out.update({k: v for k, v in (row or {}).items() if k in out})
        return self._insert("report_projection", out)

    def list_report_projection(self, tenant_id, limit=50, verdict=None):
        where = {"tenant_id": str(tenant_id)}
        if verdict:
            where["verdict"] = str(verdict)
        return self._all("report_projection", where, order="created_at", desc=True, limit=_limit(limit))

    def reports_missing_projection(self, since=None, limit=100):
        """投影重建用：找出还没有投影的报告（按 created_at 升序）。

        shortcut: 应用层差集（MySQL 也是全表扫描），报告量大时改 LEFT JOIN + 索引。
        """
        reports = self._all("report", {}, order="created_at", desc=False)
        existing = {str(r.get("report_id")) for r in self._all("report_projection", {}, order=None)}
        out = []
        for row in reports:
            rid = str(row.get("report_id") or "")
            if not rid or rid in existing:
                continue
            if since and str(row.get("created_at") or "") < str(since):
                continue
            out.append(row)
            if len(out) >= _limit(limit, default=100, cap=1000):
                break
        return out

    def upsert_report_projection(self, row):
        """幂等写投影：存在则更新，不存在则插入（重建脚本用）。"""
        rid = str((row or {}).get("report_id") or "")
        if not rid:
            raise ValueError("report_id required")
        existing = self._one("report_projection", {"report_id": rid})
        if existing is not None:
            fields = {k: v for k, v in row.items() if k != "report_id"}
            return self._update("report_projection", {"report_id": rid}, fields)
        return self._insert("report_projection", row)

    def event_delivery_get(self, event_id, consumer):
        return self._one("event_delivery", {"event_id": str(event_id), "consumer": str(consumer)})

    def event_delivery_claim(self, event_id, consumer):
        """先占位再投递；已存在（含上次崩溃的 pending）返回既有行，由调用方决定重试。"""
        existing = self.event_delivery_get(event_id, consumer)
        if existing is not None:
            return existing
        try:
            self._insert("event_delivery", {
                "event_id": str(event_id), "consumer": str(consumer), "status": "pending",
                "attempts": 0, "last_error": None, "delivered_at": None, "created_at": now_iso(),
            })
        except Exception:  # noqa: BLE001 - 并发 claim：以库内既有行为准
            pass
        return self.event_delivery_get(event_id, consumer)

    def event_delivery_mark(self, event_id, consumer, status, attempts=0, error=None):
        fields = {"status": str(status), "attempts": int(attempts or 0),
                  "last_error": (str(error)[:250] if error else None)}
        if str(status) == "delivered":
            fields["delivered_at"] = now_iso()
        return self._update("event_delivery", {"event_id": str(event_id), "consumer": str(consumer)}, fields)

    def add_evidence_files(self, task_id, items):
        for item in items or []:
            self._insert("evidence_file", {"task_id": str(task_id), "kind": str(item.get("kind") or ""),
                                           "path": str(item.get("path") or ""),
                                           "bytes": int(item.get("bytes") or 0),
                                           "sha256": str(item.get("sha256") or "")})
        return len(items or [])

    def list_evidence(self, task_id): return self._all("evidence_file", {"task_id": str(task_id)}, order="id", desc=False)

    def add_objection(self, row):
        out = {"objection_id": str(uuid.uuid4()), "report_id": "", "contact_method": "", "contact_info": "",
               "reason": "", "status": "pending", "reply": None, "created_at": now_iso(), "handled_at": None}
        out.update({k: v for k, v in (row or {}).items() if k in out})
        return self._insert("objection", out)

    def list_objections(self, tenant_id, report_id=None, status=None, limit=50):
        """按租户列出异议；租户经由 report -> task 归属判定（异议表本身无 tenant 列）。"""
        where = {}
        if report_id:
            where["report_id"] = str(report_id)
        if status:
            where["status"] = str(status)
        # shortcut: 逐行 join 查租户，列表上限 500；量大时改 MySQL JOIN + 索引
        rows = self._all("objection", where, order="created_at", desc=True, limit=_limit(limit))
        return [r for r in rows if self.owns_objection(tenant_id, r)]

    def get_objection(self, objection_id):
        return self._one("objection", {"objection_id": str(objection_id)})

    def owns_objection(self, tenant_id, row):
        report = self.get_report((row or {}).get("report_id"))
        task = self.get_task(report.get("task_id")) if report else None
        return bool(task) and str(task.get("tenant_id")) == str(tenant_id)

    def update_objection(self, objection_id, fields, expected_status=None):
        """更新异议状态/回复；expected_status 不匹配返回 None（调用方按 409 处理）。"""
        row = self.get_objection(objection_id)
        if row is None:
            return None
        if expected_status and str(row.get("status")) != str(expected_status):
            return None
        allowed = {k: v for k, v in (fields or {}).items() if k in ("status", "reply", "handled_at")}
        if "status" in allowed and str(allowed["status"]) in ("processing", "completed") and not allowed.get("handled_at"):
            allowed["handled_at"] = now_iso()
        if not allowed:
            return row
        return self._update("objection", {"objection_id": str(objection_id)}, allowed)

    def audit(self, entry):
        out = {"tenant_id": None, "api_key_id": None, "method": "", "path": "", "status_code": 0,
               "ip": None, "ms": 0, "request_id": "", "created_at": now_iso()}
        out.update({k: v for k, v in (entry or {}).items() if k in out})
        self._insert("audit_log", out)

    def list_audit(self, tenant_id, limit=100):
        return self._all("audit_log", {"tenant_id": str(tenant_id)}, order="created_at", desc=True,
                         limit=_limit(limit, default=100))

    def list_audit_all(self, tenant_id=None, since=None, limit=100):
        """治理面跨租户审计查询（operator）；since 之后、时间倒序。"""
        where = {"tenant_id": str(tenant_id)} if tenant_id else {}
        rows = self._all("audit_log", where, order="created_at", desc=True)
        since_dt = _aware(parse_iso(since)) if since else None
        if since_dt is not None:
            kept = []
            for row in rows:
                at = _aware(parse_iso(row.get("created_at")))
                if at is not None and at >= since_dt:
                    kept.append(row)
            rows = kept
        return rows[:_limit(limit, default=100)]

    def list_tenants(self, limit=200):
        return self._all("tenant", {}, order="created_at", desc=False, limit=_limit(limit, default=200, cap=1000))

    def list_all_keys(self, limit=500):
        return self._all("api_key", {}, order="created_at", desc=True, limit=_limit(limit, default=500, cap=2000))

    def task_status_counts(self):
        counts = {}
        for row in self._all("task", {}, order=None):
            status = str(row.get("status") or "unknown")
            counts[status] = counts.get(status, 0) + 1
        return counts

    def stats(self, tenant_id, days=30): return stats_from_rows(self._all("task", {"tenant_id": str(tenant_id)}), days)


class MemoryRepo(Repo):
    """进程内仓库：不持久、多进程不共享（health.detail 如实标注）。"""

    driver = "memory"

    def __init__(self, detail=None, ok=True):
        self.ok = bool(ok)
        self.detail = detail or "内存仓库（store.driver=memory）：数据不持久，仅联调/测试（待核查）"
        self._lock = threading.RLock()
        self._writer_lock = threading.Lock()
        self._tables = {name: [] for name in TABLES}
        self._seq = 0

    def health(self): return {"driver": "memory", "ok": self.ok, "detail": self.detail}

    @contextlib.contextmanager
    def writer_lock(self, name="dg:sequencer", timeout_s=0.0):
        """进程内互斥（memory 仓库本身不跨进程共享）。"""
        got = self._writer_lock.acquire(timeout=max(0.0, float(timeout_s)))
        try:
            yield bool(got)
        finally:
            if got:
                self._writer_lock.release()

    @contextlib.contextmanager
    def transaction(self):
        """进程内事务：进入时快照，异常恢复；保证测试/联调下无半成品。"""
        with self._lock:
            snapshot = {name: [dict(r) for r in rows] for name, rows in self._tables.items()}
        try:
            yield self
        except Exception:
            with self._lock:
                self._tables = snapshot
            raise

    def _insert(self, table, row):
        with self._lock:
            stored = dict(row)
            if table not in PRIMARY_KEYS:  # evidence_file / audit_log 自增 id
                self._seq += 1
                stored["id"] = self._seq
            self._tables[table].append(stored)
            return dict(stored)

    def _all(self, table, where=None, order=None, desc=True, limit=None):
        where = where or {}
        with self._lock:
            rows = [dict(r) for r in self._tables[table] if all(str(r.get(k)) == str(v) for k, v in where.items())]
        if order:
            pk = PRIMARY_KEYS.get(table, "id")
            rows.sort(key=lambda r: (str(r.get(order) or ""), str(r.get(pk) or r.get("id") or "")), reverse=desc)
        return rows if limit is None else rows[:max(1, int(limit))]

    def _update(self, table, where, fields):
        with self._lock:
            for row in self._tables[table]:
                if all(str(row.get(k)) == str(v) for k, v in (where or {}).items()):
                    row.update({k: v for k, v in (fields or {}).items() if k in TABLES[table]})
                    return dict(row)
        return None


class MySQLRepo(Repo):
    """MySQL 8：queue.Queue 连接池 + ping(reconnect=True)，JSON/DATETIME 自动转换。"""

    driver = "mysql"

    def __init__(self, cfg):
        get = (lambda path, default=None: cfg.get(path, default)) if cfg is not None else (lambda p, d=None: d)
        self.host = str(get("store.mysql.host", "127.0.0.1"))
        self.port = int(get("store.mysql.port", 3306) or 3306)
        self.user = str(get("store.mysql.user", "dg"))
        self.password = str(get("store.mysql.password", ""))
        self.database = str(get("store.mysql.database", "dg"))
        self.pool_size = max(1, int(get("store.mysql.pool_size", 5) or 5))
        self._pool = queue.Queue(maxsize=self.pool_size)
        self._tx_conn = None

    def _connect(self):
        import pymysql  # 延迟 import：模块顶层不得引入 pymysql

        return pymysql.connect(host=self.host, port=self.port, user=self.user, password=self.password,
                               database=self.database, charset="utf8mb4", autocommit=True,
                               connect_timeout=5, cursorclass=pymysql.cursors.DictCursor)

    def _borrow(self):
        try:
            conn = self._pool.get_nowait()
        except queue.Empty:
            try:
                return self._connect()
            except Exception as exc:  # noqa: BLE001 - 依赖缺失/网络不可达统一 503
                raise DGError("detector_unavailable", "mysql 连接失败（待核查）：%s" % _brief(exc))
        try:
            conn.ping(reconnect=True)  # 空闲连接失效时自动重连
            return conn
        except Exception as exc:  # noqa: BLE001
            self._release(conn, False)
            raise DGError("detector_unavailable", "mysql 连接失效（待核查）：%s" % _brief(exc))

    def _release(self, conn, usable):
        with contextlib.suppress(queue.Full):
            if usable:
                self._pool.put_nowait(conn)
                return
        with contextlib.suppress(Exception):
            conn.close()

    def _q(self, sql, params=None, fetch=True):
        conn = self._tx_conn or self._borrow()
        borrowed = self._tx_conn is None
        cur, usable = None, False
        try:
            cur = conn.cursor()
            cur.execute(sql, tuple(params or ()))
            result = (cur.fetchall() or []) if fetch else cur.rowcount
            usable = True
            return result
        except DGError:
            raise
        except Exception as exc:  # noqa: BLE001
            kind = "detector_unavailable" if type(exc).__name__ in ("OperationalError", "InterfaceError") else "internal_error"
            raise DGError(kind, "mysql 查询失败（待核查）：%s" % _brief(exc))
        finally:
            with contextlib.suppress(Exception):
                cur.close()
            if borrowed:
                self._release(conn, usable)

    @contextlib.contextmanager
    def transaction(self):
        """单连接事务：业务写 + outbox 同提交；异常整体回滚，不留半成品。"""
        if self._tx_conn is not None:  # 嵌套调用并入外层事务
            yield self
            return
        conn = self._borrow()
        try:
            conn.autocommit(False)
            self._tx_conn = conn
            yield self
            conn.commit()
        except Exception:
            with contextlib.suppress(Exception):
                conn.rollback()
            raise
        finally:
            self._tx_conn = None
            with contextlib.suppress(Exception):
                conn.autocommit(True)
            self._release(conn, True)

    def health(self):
        try:
            self._q("SELECT 1")
            return {"driver": "mysql", "ok": True, "detail": "mysql 连接正常：%s:%s/%s" % (self.host, self.port, self.database)}
        except Exception as exc:  # noqa: BLE001 - health 不抛异常
            return {"driver": "mysql", "ok": False, "detail": "mysql 不可用（待核查）：%s" % _brief(exc)}

    def _lock_on(self, conn, name, timeout_s):
        """在当前连接上取 MySQL 咨询锁（GET_LOCK）；连接断开即自动释放。"""
        cur = conn.cursor()
        try:
            cur.execute("SELECT GET_LOCK(%s, %s)", (str(name)[:64], int(max(0.0, float(timeout_s)))))
            row = cur.fetchone() or {}
            return 1 in (list(row.values()) if isinstance(row, dict) else list(row))
        finally:
            with contextlib.suppress(Exception):
                cur.close()

    @contextlib.contextmanager
    def writer_lock(self, name="dg:sequencer", timeout_s=0.0):
        """跨进程单写者门：独立连接持锁到退出；进程崩溃时连接断开自动释放（可安全接管）。"""
        if self._tx_conn is not None:  # 已在事务里：并入当前连接（不额外借连接）
            got = self._lock_on(self._tx_conn, name, timeout_s)
            try:
                yield got
            finally:
                if got:
                    with contextlib.suppress(Exception):
                        self._q("SELECT RELEASE_LOCK(%s)", [str(name)[:64]])
            return
        conn = self._borrow()
        got = False
        try:
            got = self._lock_on(conn, name, timeout_s)
            yield got
        finally:
            if got:
                with contextlib.suppress(Exception):
                    cur = conn.cursor()
                    cur.execute("SELECT RELEASE_LOCK(%s)", (str(name)[:64],))
                    cur.close()
            self._release(conn, True)

    def _insert(self, table, row):
        cols = [c for c in TABLES[table] if c in row]
        sql = "INSERT INTO `{t}` (`{c}`) VALUES ({v})".format(
            t=table, c="`,`".join(cols), v=",".join(["%s"] * len(cols)))
        self._q(sql, [_encode(c, row.get(c)) for c in cols], fetch=False)
        pk = PRIMARY_KEYS.get(table)
        stored = self._one(table, {pk: row.get(pk)}) if pk and row.get(pk) else None
        return stored if stored is not None else dict(row)

    def _all(self, table, where=None, order=None, desc=True, limit=None):
        where = where or {}
        sql, params = "SELECT * FROM `{t}`".format(t=table), []
        if where:
            sql += " WHERE " + " AND ".join("`{c}`=%s".format(c=c) for c in where)
            params.extend(_encode(c, v) for c, v in where.items())
        if order:
            sql += " ORDER BY `{c}` {d}".format(c=order, d="DESC" if desc else "ASC")
        if limit is not None:
            sql, params = sql + " LIMIT %s", params + [int(limit)]
        return [_decode(table, row) for row in self._q(sql, params)]

    def _update(self, table, where, fields):
        cols = [c for c in TABLES[table] if c in (fields or {}) and c not in where]
        if not cols:
            return self._one(table, where)
        sql = "UPDATE `{t}` SET {s} WHERE {w}".format(
            t=table, s=",".join("`{c}`=%s".format(c=c) for c in cols),
            w=" AND ".join("`{c}`=%s".format(c=c) for c in where))
        self._q(sql, [_encode(c, fields.get(c)) for c in cols] + [_encode(c, v) for c, v in where.items()],
                fetch=False)
        return self._one(table, where)


_REPO = None
_REPO_LOCK = threading.Lock()


def get_repo(cfg=None):
    """进程内单例（CONTRACT 4.8）：driver=auto 探测 MySQL，失败回退 memory 并标待核查。"""
    global _REPO
    with _REPO_LOCK:
        if _REPO is not None:
            return _REPO
        if cfg is None:
            _REPO = MemoryRepo(detail="未提供配置（待核查）：默认内存仓库，数据不持久")
            return _REPO
        if str(cfg.get("store.driver", "auto") or "auto").strip().lower() in ("memory", "mem", "local"):
            _REPO = MemoryRepo()
            return _REPO
        try:
            repo = MySQLRepo(cfg)
            probe = repo.health()
            if not probe.get("ok"):
                # 保留真实失败原因（去掉重复的 "mysql 不可用（待核查）：" 前缀）
                raise DGError("detector_unavailable",
                              str(probe.get("detail") or "mysql 不可用").replace("mysql 不可用（待核查）：", ""))
            _REPO = repo
        except Exception as exc:  # noqa: BLE001 - 依赖失败按配置回退或明确 503
            if not _flag(cfg, "store.local_fallback", True):
                raise DGError("detector_unavailable",
                              "mysql 不可用且 store.local_fallback=false（待核查）：%s" % _brief(exc))
            _REPO = MemoryRepo(detail="mysql 不可用（待核查）：%s；已回退 memory（数据不持久）" % _brief(exc),
                               ok=False)
        return _REPO


def reset_repo():
    global _REPO
    with _REPO_LOCK:
        _REPO = None
