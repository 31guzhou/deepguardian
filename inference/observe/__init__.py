"""零依赖指标与中间件（Phase D）：Prometheus 文本渲染，不引入第三方客户端。"""
from .metrics import METRICS, Metrics, render_prometheus

__all__ = ["METRICS", "Metrics", "render_prometheus"]
