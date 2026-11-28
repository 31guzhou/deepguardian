"""Flask HTTP 指标中间件（Phase D）：路径用 url_rule 模板，绝不带 tenant/key/task_id。"""
from __future__ import annotations

import time
from typing import Any

from flask import g, request

from .metrics import METRICS

__all__ = ["install"]


def _path_template() -> str:
    rule = request.url_rule
    if rule is None:
        return "<unmatched>"
    return str(getattr(rule, "rule", "") or "<unmatched>")


def install(app: Any) -> None:
    """注册 before/after 钩子；/metrics 自身不计数，避免抓取噪声。"""

    @app.before_request
    def _metrics_start():  # noqa: ANN202
        g.dg_metrics_start = time.perf_counter()

    @app.after_request
    def _metrics_finish(response):  # noqa: ANN001, ANN202
        if request.path == "/metrics":
            return response
        started = g.get("dg_metrics_start")
        if started is None:
            return response
        path = _path_template()
        METRICS.inc("dg_http_requests_total", method=request.method, path=path,
                    status=str(response.status_code))
        METRICS.observe("dg_http_request_duration_seconds", time.perf_counter() - started,
                        method=request.method, path=path)
        return response
