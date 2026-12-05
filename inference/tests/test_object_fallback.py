"""跨主机异步（P1）：worker 本机无文件时从对象桶取回上传件；两处都没有才 file_missing。

背景：API 与 worker 不同机时，run_batch/run_single_async 落盘只在 API 侧，worker 侧
`file_path` 不存在。对象桶（minio）已双写，这里验证读取回退与 key 约定一致。
"""
from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

from inference.dgcommon.config import load_config
from inference.dgcommon.errors import DGError
from inference.orchestrator import pipeline
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo


class ObjectFallbackTest(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()
        self.cache = MemoryCache()
        self.cfg = load_config()
        self.tmp = tempfile.mkdtemp()
        self.cfg.with_override("app.upload_dir", self.tmp)
        self.row = {"task_id": "t-1", "tenant_id": "tenant", "scene": "free",
                    "file_path": os.path.join(self.tmp, "t-1", "a.png"),
                    "created_at": "2026-12-05T10:00:00.000+08:00"}
        self.repo.create_task(self.row)

    def _execute(self, blob):
        calls = []

        def fake_get(cfg, bucket, key):
            calls.append((bucket, key))
            return blob

        data = {"verdict": "real", "confidence": 90.0, "is_tampered": False}
        with mock.patch.object(pipeline, "_object_get", fake_get), \
                mock.patch.object(pipeline, "analyze_image", lambda *a, **k: dict(data)), \
                mock.patch.object(pipeline, "_attach_provenance", lambda out, *a: out), \
                mock.patch.object(pipeline, "_persist_result", lambda out, *a, **k: out):
            return pipeline.execute_task(self.row, self.cfg, self.repo, self.cache), calls

    def test_missing_local_file_reads_object(self):
        out, calls = self._execute(b"png-bytes")
        self.assertEqual("real", out["verdict"])
        self.assertEqual([("dg-upload", "t-1/a.png")], calls)

    def test_local_file_skips_object_store(self):
        os.makedirs(os.path.dirname(self.row["file_path"]), exist_ok=True)
        with open(self.row["file_path"], "wb") as fh:
            fh.write(b"local-bytes")
        _, calls = self._execute(b"never-used")
        self.assertEqual([], calls)

    def test_missing_everywhere_fails_file_missing(self):
        with self.assertRaises(DGError) as ctx:
            self._execute(None)
        self.assertEqual("invalid_image", ctx.exception.code)
        stored = self.repo.get_task("t-1")
        self.assertEqual("failed", stored["status"])
        self.assertEqual("file_missing", stored["error_code"])

    def test_batch_upload_key_matches_reader(self):
        calls = []
        with mock.patch.object(pipeline, "_object_put",
                               lambda cfg, bucket, key, blob: calls.append((bucket, key, len(blob)))):
            out = pipeline.run_batch([b"abc"], ["x.png"], "tenant", None, "free", None,
                                     self.repo, self.cache, self.cfg)
        task_id = out["task_ids"][0]
        self.assertEqual([("dg-upload", "%s/%s_%s" % (task_id, task_id, "x.png"), 3)], calls)
        row = self.repo.get_task(task_id)
        self.assertEqual(calls[0][1], "%s/%s" % (task_id, os.path.basename(row["file_path"])))


if __name__ == "__main__":
    unittest.main()