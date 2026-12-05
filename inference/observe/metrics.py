"""零依赖指标原语（Phase D）：Counter / Histogram / Gauge + Prometheus 文本渲染。

约束（43 §8.1）：
- 标签基数受控：只允许 method/path(模板)/status/content_type/verdict/reason/queue/version；
  禁止 tenant_id / api_key / task_id 等高基数或敏感标签；
- 进程内计数，多实例由 Prometheus 多 target 聚合，不做 pushgateway。
"""
from __future__ import annotations

import threading
import time
from typing import Any, Dict, List, Optional, Tuple

__all__ = ["DEFAULT_BUCKETS", "Metrics", "METRICS", "render_prometheus", "counter", "observe", "gauge"]

DEFAULT_BUCKETS: Tuple[float, ...] = (0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0)

_HELP: Dict[str, str] = {
    "dg_http_requests_total": "HTTP requests by method/path template/status",
    "dg_http_request_duration_seconds": "HTTP request duration by method/path template",
    "dg_detect_total": "Successful detections by content_type/verdict",
    "dg_detect_degraded_total": "Degraded detections by reason",
    "dg_task_total": "Task rows written by content_type/status",
    "dg_callback_total": "Callback delivery attempts by status",
    "dg_queue_length": "Task queue length",
    "dg_dead_letter_depth": "Task dead-letter queue depth",
    "dg_events_depth": "Event queue depth (dg:events)",
    "dg_events_dead_depth": "Event dead-letter depth (dg:events:dead)",
    "dg_events_retry_depth": "Delayed retry queue depth (dg:events:retry)",
    "dg_run_replay_match_total": "Run replay comparisons by result (reproduced/diverged/inconclusive)",
    "dg_event_cursor_age_seconds": "Seconds since the last successfully delivered event",
    "dg_outbox_pending": "Outbox rows not yet published (flag-off backlog)",
    "dg_event_total": "Event consumption by status",
    "dg_log_leaves": "Append-only ledger leaves",
    "dg_checkpoint_age_seconds": "Age of the latest signed checkpoint",
    "dg_report_projection_rows": "Rows in the report projection",
    "dg_projection_age_seconds": "Age of the newest projection row",
    "dg_gpu_lock_unavailable_total": "GPU lock backend failures (fail-closed -> deep degraded)",
    "dg_cache_up": "Cache backend health (1=ok)",
    "dg_store_up": "Store backend health (1=ok)",
    "dg_build_info": "Build info (value is always 1)",
}

_LABEL = Tuple[Tuple[str, str], ...]


def _escape(value: Any) -> str:
    text = str(value)
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def _labels(pairs: _LABEL) -> str:
    if not pairs:
        return ""
    return "{" + ",".join('%s="%s"' % (key, _escape(value)) for key, value in pairs) + "}"


def _key(labels: Optional[Dict[str, Any]]) -> _LABEL:
    return tuple(sorted((str(k), str(v)) for k, v in (labels or {}).items()))


class Metrics:
    """线程安全的进程内指标集合（无第三方依赖）。"""

    def __init__(self, buckets: Optional[Tuple[float, ...]] = None) -> None:
        self._lock = threading.RLock()
        self._buckets = tuple(sorted(float(b) for b in (buckets or DEFAULT_BUCKETS)))
        self._counters: Dict[Tuple[str, _LABEL], float] = {}
        self._gauges: Dict[Tuple[str, _LABEL], float] = {}
        self._hist: Dict[Tuple[str, _LABEL], Dict[str, Any]] = {}

    # ---- 写入 ----
    def inc(self, name: str, amount: float = 1.0, **labels: Any) -> None:
        key = (name, _key(labels))
        with self._lock:
            self._counters[key] = self._counters.get(key, 0.0) + float(amount)

    def set_gauge(self, name: str, value: float, **labels: Any) -> None:
        key = (name, _key(labels))
        with self._lock:
            self._gauges[key] = float(value)

    def observe(self, name: str, value: float, **labels: Any) -> None:
        key = (name, _key(labels))
        with self._lock:
            record = self._hist.get(key)
            if record is None:
                record = {"buckets": [0] * len(self._buckets), "sum": 0.0, "count": 0}
                self._hist[key] = record
            record["sum"] += float(value)
            record["count"] += 1
            for index, upper in enumerate(self._buckets):
                if float(value) <= upper:
                    record["buckets"][index] += 1

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._gauges.clear()
            self._hist.clear()

    # ---- 渲染 ----
    def render(self) -> str:
        with self._lock:
            counters = dict(self._counters)
            gauges = dict(self._gauges)
            hist = {key: {"buckets": list(rec["buckets"]), "sum": rec["sum"], "count": rec["count"]}
                    for key, rec in self._hist.items()}
        lines: List[str] = []
        for name in sorted({key[0] for key in counters}):
            lines.append("# HELP %s %s" % (name, _HELP.get(name, name.replace("_", " "))))
            lines.append("# TYPE %s counter" % name)
            for (item_name, labels), value in sorted((k, v) for k, v in counters.items() if k[0] == name):
                lines.append("%s%s %s" % (item_name, _labels(labels), _fmt(value)))
        for name in sorted({key[0] for key in gauges}):
            lines.append("# HELP %s %s" % (name, _HELP.get(name, name.replace("_", " "))))
            lines.append("# TYPE %s gauge" % name)
            for (item_name, labels), value in sorted((k, v) for k, v in gauges.items() if k[0] == name):
                lines.append("%s%s %s" % (item_name, _labels(labels), _fmt(value)))
        for name in sorted({key[0] for key in hist}):
            lines.append("# HELP %s %s" % (name, _HELP.get(name, name.replace("_", " "))))
            lines.append("# TYPE %s histogram" % name)
            for (item_name, labels), record in sorted((k, v) for k, v in hist.items() if k[0] == name):
                for upper, count in zip(self._buckets, record["buckets"]):
                    tag = labels + (("le", _fmt(upper)),)
                    lines.append("%s_bucket%s %d" % (item_name, _labels(tag), count))
                tag = labels + (("le", "+Inf"),)
                lines.append("%s_bucket%s %d" % (item_name, _labels(tag), record["count"]))
                lines.append("%s_sum%s %s" % (item_name, _labels(labels), _fmt(record["sum"])))
                lines.append("%s_count%s %d" % (item_name, _labels(labels), record["count"]))
        return ("\n".join(lines) + "\n") if lines else ""


def _fmt(value: float) -> str:
    number = float(value)
    if number == int(number):
        return str(int(number))
    return repr(number)


METRICS = Metrics()


def render_prometheus() -> str:
    """渲染默认注册表（/metrics 调用）。"""
    return METRICS.render()


def counter(name: str, amount: float = 1.0, **labels: Any) -> None:
    METRICS.inc(name, amount, **labels)


def observe(name: str, value: float, **labels: Any) -> None:
    METRICS.observe(name, value, **labels)


def gauge(name: str, value: float, **labels: Any) -> None:
    METRICS.set_gauge(name, value, **labels)
