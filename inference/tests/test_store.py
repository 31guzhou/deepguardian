"""存储层单测（CONTRACT 4.8 / 4.9；方案 4.5 七表、4.6 六键）。

覆盖：MemoryRepo 任务/报告/证据/异议/审计 CRUD、JSON 列原样回读、list_tasks 过滤排序、
stats 空态与有任务成功率、密钥 create/find/verify、ensure_default_tenant 幂等；
MemoryCache 入队/出队/过期/配额/限流/GPU 锁/回调调度；LocalObjectStore 读写删与路径穿越。
本机无 MySQL / Redis / MinIO：真实连库连缓存未跑，MySQLRepo 只验证"构造不抛 ImportError"（待核查）。
"""
from __future__ import annotations

import importlib.util
import shutil
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from inference.auth.keys import hash_key, verify_key
from inference.dgcommon.config import load_config
from inference.dgcommon.errors import DGError
from inference.store import objects as objects_mod
from inference.store import redis_store
from inference.store import repo as repo_mod
from inference.store.repo import MemoryRepo, MySQLRepo, get_repo, now_iso, reset_repo


HAS_PYMYSQL = importlib.util.find_spec("pymysql") is not None


def make_cfg(pairs=()):
    """基于 DG/config/config.yaml 的独立 Config，按 (dotted, value) 覆盖。"""
    cfg = load_config()
    for path, value in pairs:
        cfg.with_override(path, value)
    return cfg


def iso(hour=10, minute=0):
    return "2026-11-29T%02d:%02d:00.000+08:00" % (hour, minute)


class MemoryRepoTest(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()
        self.tenant = "11111111-1111-1111-1111-111111111111"

    def test_health(self):
        health = self.repo.health()
        self.assertEqual(health["driver"], "memory")
        self.assertTrue(health["ok"])
        self.assertIn("待核查", health["detail"])

    def test_tenant_and_key_crud(self):
        tenant = self.repo.create_tenant("测试租户", plan="pro")
        self.assertEqual(tenant["name"], "测试租户")
        self.assertEqual(tenant["plan"], "pro")
        self.assertIn("+08:00", tenant["created_at"])
        self.assertEqual(self.repo.get_tenant(tenant["tenant_id"])["tenant_id"], tenant["tenant_id"])
        self.assertIsNone(self.repo.get_tenant("missing"))

        row, plaintext = self.repo.create_key(tenant["tenant_id"], role="editor", quota=500)
        self.assertTrue(plaintext.startswith("dgk_"))
        self.assertEqual(len(plaintext), 36)
        self.assertEqual(row["key_prefix"], plaintext[:8])
        self.assertEqual(row["key_hash"], hash_key(plaintext))
        self.assertEqual(row["role"], "editor")
        self.assertEqual(row["quota_month"], 500)
        self.assertNotIn(plaintext, row.values())  # 只存哈希，不存明文

        found = self.repo.find_key(plaintext[:8])
        self.assertIsNotNone(found)
        self.assertTrue(verify_key(plaintext, found["key_hash"]))
        self.assertFalse(verify_key(plaintext + "x", found["key_hash"]))
        self.assertIsNone(self.repo.find_key("nope1234"))

        self.assertEqual(len(self.repo.list_keys(tenant["tenant_id"])), 1)
        updated = self.repo.update_key(row["api_key_id"], status="disabled")
        self.assertEqual(updated["status"], "disabled")
        self.assertEqual(self.repo.get_key(row["api_key_id"])["status"], "disabled")
        self.assertIsNone(self.repo.update_key("missing-id", status="disabled"))

    def test_ensure_default_tenant_idempotent(self):
        for _ in range(2):
            self.repo.ensure_default_tenant(self.tenant, "dgk_dev_00000000000000000000000000000000")
        self.assertIsNotNone(self.repo.get_tenant(self.tenant))
        keys = self.repo.list_keys(self.tenant)
        self.assertEqual(len(keys), 1)
        self.assertEqual(keys[0]["role"], "admin")
        self.assertEqual(keys[0]["quota_month"], 1000000)
        found = self.repo.find_key("dgk_dev_")
        self.assertIsNotNone(found)
        self.assertTrue(verify_key("dgk_dev_00000000000000000000000000000000", found["key_hash"]))

    def test_task_crud_and_json_roundtrip(self):
        metrics = {"s1": 0.612, "stage": "weighted_disagreement", "nested": {"pair_count": 17}}
        evidence = {"images": {"original": {"url": "/evidence/t/original.png", "w": 512, "h": 512}},
                    "boxes": [{"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}], "timings": {"total_ms": 123.4}}
        created = self.repo.create_task({"task_id": "t-1", "tenant_id": self.tenant, "created_at": iso(10, 0),
                                        "status": "running", "metrics_json": metrics, "evidence_json": evidence})
        self.assertEqual(created["task_id"], "t-1")
        self.assertIn("+08:00", created["created_at"])
        self.assertIsNone(created["finished_at"])

        row = self.repo.get_task("t-1")
        self.assertEqual(row["metrics_json"], metrics)  # JSON 对象原样回读
        self.assertEqual(row["evidence_json"], evidence)
        self.assertIsInstance(row["evidence_json"]["images"], dict)
        self.assertIsNone(self.repo.get_task("missing"))

        updated = self.repo.update_task("t-1", status="done", error_code=None,
                                        finished_at=iso(10, 1), metrics_json=metrics)
        self.assertEqual(updated["status"], "done")
        self.assertEqual(updated["finished_at"], iso(10, 1))
        self.assertIsNone(updated["error_code"])
        self.assertIsNone(self.repo.update_task("missing", status="done"))

    def test_list_tasks_filter_and_order(self):
        self.repo.create_task({"task_id": "a", "tenant_id": self.tenant, "created_at": iso(9, 0), "status": "pending"})
        self.repo.create_task({"task_id": "b", "tenant_id": self.tenant, "created_at": iso(10, 0), "status": "done"})
        self.repo.create_task({"task_id": "c", "tenant_id": self.tenant, "created_at": iso(11, 0), "status": "done"})
        self.repo.create_task({"task_id": "x", "tenant_id": "other", "created_at": iso(12, 0), "status": "done"})

        rows = self.repo.list_tasks(self.tenant)
        self.assertEqual([r["task_id"] for r in rows], ["c", "b", "a"])  # created_at desc
        self.assertEqual([r["task_id"] for r in self.repo.list_tasks(self.tenant, status="done")], ["c", "b"])
        self.assertEqual(len(self.repo.list_tasks(self.tenant, limit=2)), 2)
        self.assertEqual(self.repo.list_tasks(self.tenant, status="running"), [])

    def test_report_evidence_objection_audit(self):
        self.repo.create_task({"task_id": "t-1", "tenant_id": self.tenant, "created_at": iso(10, 0),
                               "status": "running"})
        report_row = {"report_id": "r-1", "task_id": "t-1", "verdict": "fake", "confidence": 87.4,
                      "is_tampered": True, "tampered_ratio": 0.0312, "report_json": {"result": "fake"},
                      "report_sha256": "abc123", "chain_json": [{"step": "ingest"}], "created_at": iso(10, 0)}
        saved = self.repo.create_report(report_row)
        self.assertEqual(saved["verdict"], "fake")
        self.assertEqual(self.repo.get_report("r-1")["report_json"], {"result": "fake"})
        self.assertEqual(self.repo.get_report_by_task("t-1")["chain_json"], [{"step": "ingest"}])
        self.assertIsNone(self.repo.get_report("missing"))
        self.assertIsNone(self.repo.get_report_by_task("missing"))

        items = [{"kind": "original", "path": "/e/original.png", "bytes": 10, "sha256": "s1"},
                 {"kind": "deep_mask", "path": "/e/deep_mask.png", "bytes": 20, "sha256": "s2"}]
        self.assertEqual(self.repo.add_evidence_files("t-1", items), 2)
        evidence = self.repo.list_evidence("t-1")
        self.assertEqual([e["kind"] for e in evidence], ["original", "deep_mask"])
        self.assertEqual(evidence[0]["bytes"], 10)

        objection = self.repo.add_objection({"report_id": "r-1", "contact_method": "email",
                                             "contact_info": "a@b.c", "reason": "有异议",
                                             "tenant_id": self.tenant})
        self.assertEqual(objection["status"], "pending")
        self.assertNotIn("tenant_id", objection)  # 异议表没有该列
        self.assertEqual(len(self.repo.list_objections(self.tenant, report_id="r-1")), 1)
        self.assertEqual(len(self.repo.list_objections("other", report_id="r-1")), 0)
        updated = self.repo.update_objection(objection["objection_id"], {"status": "completed", "reply": "维持"})
        self.assertEqual(updated["status"], "completed")
        self.assertIsNotNone(updated["handled_at"])
        self.assertIsNone(self.repo.update_objection(objection["objection_id"], {"status": "processing"},
                                                    expected_status="pending"))

        self.repo.audit({"tenant_id": self.tenant, "method": "POST", "path": "/v1/detect/image",
                         "status_code": 200, "ms": 15, "request_id": "req-1", "created_at": iso(10, 0)})
        self.repo.audit({"tenant_id": "other", "method": "GET", "path": "/v1/tasks",
                         "status_code": 200, "ms": 5})
        logs = self.repo.list_audit(self.tenant)
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["request_id"], "req-1")
        self.assertIn("+08:00", logs[0]["created_at"])

    def test_stats_empty(self):
        stats = self.repo.stats(self.tenant)
        self.assertEqual(stats["total"], 0)
        self.assertEqual(stats["success"], 0)
        self.assertEqual(stats["failed"], 0)
        self.assertEqual(stats["series"], [])
        self.assertIsNone(stats["success_rate"])
        self.assertIsNone(stats["avg_latency_ms"])
        self.assertEqual(stats["range_days"], 30)

    def test_stats_with_tasks(self):
        day = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")  # 今天（+08:00）
        self.repo.create_task({"task_id": "s1", "tenant_id": self.tenant, "created_at": day, "status": "done",
                               "started_at": day, "finished_at": day})
        self.repo.create_task({"task_id": "s2", "tenant_id": self.tenant, "created_at": day, "status": "done",
                               "started_at": day, "finished_at": day})
        self.repo.create_task({"task_id": "s3", "tenant_id": self.tenant, "created_at": day, "status": "failed",
                               "started_at": day, "finished_at": day})
        self.repo.create_task({"task_id": "s4", "tenant_id": self.tenant, "created_at": day, "status": "pending"})
        stats = self.repo.stats(self.tenant, days=30)
        self.assertEqual(stats["total"], 4)
        self.assertEqual(stats["success"], 2)
        self.assertEqual(stats["failed"], 1)
        self.assertAlmostEqual(stats["success_rate"], round(2 / 3.0, 4))
        self.assertEqual(len(stats["series"]), 1)
        self.assertEqual(stats["series"][0]["date"], day[:10])
        self.assertEqual(stats["series"][0]["total"], 4)
        self.assertIsNotNone(stats["avg_latency_ms"])  # 三条任务有起止时间（0.0 ms 也算实测）


class _BrokenMySQLRepo:
    """模拟"pymysql 不可用 / MySQL 连不上"：探活失败，用于验证回退与 503 分支（真实连库待核查）。"""

    driver = "mysql"

    def __init__(self, cfg=None):
        self.cfg = cfg

    def health(self):
        return {"driver": "mysql", "ok": False, "detail": "mysql 不可用（待核查）：模拟无 MySQL 服务"}


class MySQLRepoNoDependencyTest(unittest.TestCase):
    """无 MySQL 依赖时：构造不抛 ImportError，health 如实标待核查（真实连库未跑，待核查）。"""

    def test_construct_does_not_raise_import_error(self):
        cfg = make_cfg([("store.mysql.host", "127.0.0.1"), ("store.mysql.port", 3306)])
        repo = MySQLRepo(cfg)  # 构造只读配置，不建连（pymysql 延迟 import）
        self.assertEqual(repo.driver, "mysql")
        with mock.patch.object(repo, "_connect", side_effect=ImportError("No module named 'pymysql'")):
            health = repo.health()
        self.assertEqual(health["driver"], "mysql")
        self.assertFalse(health["ok"])
        self.assertIn("待核查", health["detail"])
        self.assertIsInstance(health["detail"], str)

    def test_get_repo_auto_falls_back_to_memory(self):
        reset_repo()
        try:
            with mock.patch.object(repo_mod, "MySQLRepo", _BrokenMySQLRepo):
                repo = get_repo(make_cfg([("store.driver", "auto")]))
            self.assertEqual(repo.driver, "memory")
            self.assertIn("mysql 不可用（待核查）", repo.health()["detail"])
            self.assertIn("已回退 memory", repo.health()["detail"])
        finally:
            reset_repo()

    def test_get_repo_mysql_without_fallback_raises(self):
        reset_repo()
        try:
            with mock.patch.object(repo_mod, "MySQLRepo", _BrokenMySQLRepo):
                with self.assertRaises(DGError) as ctx:
                    get_repo(make_cfg([("store.driver", "mysql"), ("store.local_fallback", False)]))
            self.assertEqual(ctx.exception.code, "detector_unavailable")
        finally:
            reset_repo()

    def test_get_repo_memory_driver_and_singleton(self):
        reset_repo()
        try:
            cfg = make_cfg([("store.driver", "memory")])
            first = get_repo(cfg)
            self.assertIs(first, get_repo(cfg))  # 进程内单例
            self.assertEqual(first.health()["driver"], "memory")
        finally:
            reset_repo()


class MySQLRepoMissingDriverTest(unittest.TestCase):
    """无 pymysql 环境（本机已装则 skip）：导入/构造均不得抛 ImportError（真实连库待核查）。"""

    @unittest.skipUnless(not HAS_PYMYSQL, "本机已装 pymysql，跳过无驱动分支（待核查）")
    def test_get_repo_without_pymysql_falls_back(self):
        reset_repo()
        try:
            repo = get_repo(make_cfg([("store.driver", "auto")]))
            self.assertEqual(repo.driver, "memory")
            self.assertIn("mysql 不可用（待核查）", repo.health()["detail"])
        finally:
            reset_repo()


class MemoryCacheTest(unittest.TestCase):
    def setUp(self):
        self.cache = redis_store.MemoryCache()

    def test_health(self):
        self.assertEqual(self.cache.health()["driver"], "memory")
        fallback = redis_store.MemoryCache(detail="redis 不可用（待核查）：Connection refused；已回退 memory",
                                          ok=False)
        self.assertFalse(fallback.health()["ok"])
        self.assertIn("待核查", fallback.health()["detail"])

    def test_json_roundtrip_and_ttl(self):
        self.cache.set_json("batch:b1", {"batch_id": "b1", "task_ids": ["t1", "t2"]})
        self.assertEqual(self.cache.get_json("batch:b1")["task_ids"], ["t1", "t2"])
        self.assertIsNone(self.cache.get_json("batch:missing"))
        self.cache.cache_set("res:abc:v1", {"verdict": "fake"}, ttl=60)
        self.assertEqual(self.cache.cache_get("res:abc:v1"), {"verdict": "fake"})
        self.cache.set_json("short", {"x": 1}, ttl=0.01)
        time.sleep(0.05)
        self.assertIsNone(self.cache.get_json("short"))  # TTL 到期即失效

    def test_queue_fifo_and_timeout(self):
        self.assertEqual(self.cache.queue_len(), 0)
        self.cache.enqueue_task("t1")
        self.cache.enqueue_task("t2")
        self.assertEqual(self.cache.queue_len(), 2)
        self.assertEqual(self.cache.dequeue_task(timeout=1), "t1")
        self.assertEqual(self.cache.dequeue_task(timeout=1), "t2")
        start = time.time()
        self.assertIsNone(self.cache.dequeue_task(timeout=0.05))  # 空队列阻塞至超时
        self.assertGreaterEqual(time.time() - start, 0.04)

    def test_quota(self):
        self.assertEqual(self.cache.quota_get("t1"), 0)
        self.assertEqual(self.cache.quota_incr("t1"), 1)
        self.assertEqual(self.cache.quota_incr("t1", 3), 4)
        self.assertEqual(self.cache.quota_get("t1"), 4)
        self.assertEqual(self.cache.quota_get("t1", month="202601"), 0)  # 月份隔离

    def test_rate_hit(self):
        self.assertTrue(self.cache.rate_hit("k1", 2))
        self.assertTrue(self.cache.rate_hit("k1", 2))
        self.assertFalse(self.cache.rate_hit("k1", 2))
        self.assertTrue(self.cache.rate_hit("k2", 2))  # 不同 key 独立计数
        self.assertTrue(self.cache.rate_hit("k3", 0))  # limit<=0 视为不限流

    def test_gpu_lock(self):
        self.assertTrue(self.cache.gpu_lock(timeout_s=30))
        self.assertFalse(self.cache.gpu_lock(timeout_s=30))
        self.cache.gpu_unlock()
        self.assertTrue(self.cache.gpu_lock(timeout_s=1))

    def test_callback_schedule(self):
        self.cache.callback_schedule("b1", 100)
        self.cache.callback_schedule("b2", 200)
        self.assertEqual(self.cache.callback_due(150), ["b1"])
        self.assertEqual(self.cache.callback_due(150), [])  # 取走即删除
        self.assertEqual(self.cache.callback_due(250), ["b2"])
        self.assertEqual(self.cache.callback_due(999), [])

    def test_get_cache_fallback(self):
        redis_store.reset_cache()
        try:
            cfg = make_cfg([("store.redis.enabled", False)])
            cache = redis_store.get_cache(cfg)
            self.assertEqual(cache.health()["driver"], "memory")
            self.assertIn("待核查", cache.health()["detail"])
            self.assertIs(cache, redis_store.get_cache(cfg))
        finally:
            redis_store.reset_cache()


class LocalObjectsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dg-obj-")
        self.cfg = make_cfg([("app.data_dir", self.tmp), ("store.minio.enabled", False)])
        objects_mod.reset_objects()
        self.store = objects_mod.get_objects(self.cfg)

    def tearDown(self):
        objects_mod.reset_objects()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_local_roundtrip(self):
        self.assertEqual(self.store.driver, "local")
        buckets = self.store.ensure_buckets()
        self.assertIn("dg-upload", buckets)
        self.assertIn("dg-evidence", buckets)
        self.assertTrue(buckets["dg-upload"].startswith(self.tmp))

        meta = self.store.put_bytes("dg-upload", "ab/original.png", b"\x89PNG-bytes")
        self.assertEqual(meta["bytes"], 10)
        self.assertRegex(meta["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(self.store.get_bytes("dg-upload", "ab/original.png"), b"\x89PNG-bytes")

        self.store.delete("dg-upload", "ab/original.png")
        with self.assertRaises(DGError) as ctx:
            self.store.get_bytes("dg-upload", "ab/original.png")
        self.assertEqual(ctx.exception.code, "not_found")

    def test_path_traversal_rejected(self):
        for bad in ("../etc/passwd", "..", "", "/"):
            with self.assertRaises(DGError) as ctx:
                self.store.put_bytes("dg-upload", bad, b"x")
            self.assertEqual(ctx.exception.code, "path_traversal")

    def test_health_marks_pending(self):
        health = self.store.health()
        self.assertEqual(health["driver"], "local")
        self.assertFalse(health["ok"])  # minio 未启用 -> 如实标待核查
        self.assertIn("待核查", health["detail"])


if __name__ == "__main__":
    unittest.main()
