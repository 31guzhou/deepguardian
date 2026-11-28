"""Phase D 可观测性单测：指标渲染、/metrics 端点、业务计数、request_id 贯穿。"""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

from inference.dgcommon.config import load_config
from inference.observe.metrics import METRICS, Metrics


def _png(w=96, h=64) -> bytes:
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[:, :, 0] = 90
    rgb[20:44, 30:66] = (20, 180, 90)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-obs-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("app.upload_dir", os.path.join(tmp, "uploads"))
    cfg.with_override("app.evidence_dir", os.path.join(tmp, "evidence"))
    cfg.with_override("store.driver", "memory")
    cfg.with_override("store.redis.enabled", False)
    cfg.with_override("store.minio.enabled", False)
    cfg.with_override("deep.backend", "stub")
    cfg.with_override("deep.allow_stub", True)
    cfg.with_override("traditional.backend", "stub")
    cfg.with_override("traditional.allow_stub", True)
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


class TestMetricsPrimitives(unittest.TestCase):
    def test_counter_render(self):
        m = Metrics()
        m.inc("dg_x_total", 2, method="GET")
        text = m.render()
        self.assertIn("# HELP dg_x_total", text)
        self.assertIn("# TYPE dg_x_total counter", text)
        self.assertIn('dg_x_total{method="GET"} 2', text)

    def test_histogram_cumulative_buckets(self):
        m = Metrics(buckets=(0.1, 1.0, 10.0))
        m.observe("dg_y_seconds", 0.05)
        m.observe("dg_y_seconds", 2.0)
        text = m.render()
        self.assertIn('dg_y_seconds_bucket{le="0.1"} 1', text)
        self.assertIn('dg_y_seconds_bucket{le="1"} 1', text)
        self.assertIn('dg_y_seconds_bucket{le="10"} 2', text)
        self.assertIn('dg_y_seconds_bucket{le="+Inf"} 2', text)
        self.assertIn("dg_y_seconds_count 2", text)
        self.assertIn("dg_y_seconds_sum 2.05", text)

    def test_gauge_and_reset(self):
        m = Metrics()
        m.set_gauge("dg_up", 1, backend="cache")
        self.assertIn('dg_up{backend="cache"} 1', m.render())
        m.reset()
        self.assertEqual(m.render(), "")


class MetricAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg()
        cls.app = create_app(cls.cfg)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.key = str(cls.cfg.get("api.default_key"))

    def setUp(self):
        from inference import app as app_module

        METRICS.reset()
        app_module._GAUGE_AT["at"] = 0.0  # 让下一次 /metrics 重新采集动态 gauge

    def _detect(self, request_id=""):
        headers = {"X-Api-Key": self.key}
        if request_id:
            headers["X-Request-Id"] = request_id
        r = self.client.post(
            "/v1/detect/image",
            data={"file": (io.BytesIO(_png()), "a.png"), "scene": "free"},
            headers=headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(r.status_code, 200, r.data[:300])
        return json.loads(r.data)["data"]

    def test_metrics_endpoint_and_build_info(self):
        self.client.get("/healthz")
        r = self.client.get("/metrics")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["Content-Type"].startswith("text/plain; version=0.0.4"))
        text = r.get_data(as_text=True)
        self.assertIn("# HELP dg_http_requests_total", text)
        self.assertIn('path="/healthz"', text)
        self.assertIn('dg_build_info{version="1.0.0"} 1', text)
        self.assertIn('dg_queue_length{queue="task"}', text)
        self.assertIn("dg_cache_up", text)
        self.assertIn("dg_store_up", text)

    def test_detect_and_task_counters(self):
        self._detect()
        text = self.client.get("/metrics").get_data(as_text=True)
        self.assertIn('dg_detect_total{content_type="image"', text)
        self.assertIn('dg_task_total{content_type="image",status="done"}', text)
        self.assertIn('dg_http_requests_total{method="POST",path="/v1/detect/image",status="200"}', text)
        self.assertNotIn("tenant", text)
        self.assertNotIn("api_key", text)

    def test_request_id_in_chain_and_report(self):
        data = self._detect(request_id="req-fixed-1")
        r = self.client.get("/v1/report/%s" % data["report_id"],
                            headers={"X-Api-Key": self.key})
        report = json.loads(r.data)["data"]
        self.assertEqual(report["report"]["request_id"], "req-fixed-1")
        self.assertEqual(len(report["chain_json"]), 4)
        for step in report["chain_json"]:
            self.assertEqual(step.get("request_id"), "req-fixed-1", step)

    def test_multimodal_request_id_in_chain(self):
        text = ("明鉴秋毫系统对图像篡改区域进行像素级定位并输出可复核的证据链。"
                "本段用于填充上下文的普通说明文字，不包含重复内容。这段是独立内容。"
                "明鉴秋毫系统对图像篡改区域进行像素级定位并输出可复核的证据链。"
                "本段用于填充上下文的普通说明文字，不包含重复内容。")
        r = self.client.post(
            "/v1/detect/text",
            json={"text": text},
            headers={"X-Api-Key": self.key, "X-Request-Id": "req-mm-1"},
        )
        self.assertEqual(r.status_code, 200, r.data[:300])
        data = json.loads(r.data)["data"]
        rep = json.loads(self.client.get(
            "/v1/report/%s" % data["report_id"], headers={"X-Api-Key": self.key}).data)["data"]
        self.assertEqual(rep["report"]["request_id"], "req-mm-1")
        self.assertEqual(len(rep["chain_json"]), 3)
        for step in rep["chain_json"]:
            self.assertEqual(step.get("request_id"), "req-mm-1", step)

    def test_degraded_counter(self):
        from inference.orchestrator import pipeline
        from inference.store.redis_store import MemoryCache

        cfg = _cfg(**{"deep.enabled": False})
        pipeline.analyze_image(_png(), "a.png", cfg, cache=MemoryCache(cfg))
        text = self.client.get("/metrics").get_data(as_text=True)
        self.assertIn("dg_detect_degraded_total{reason=", text)


if __name__ == "__main__":
    unittest.main()
