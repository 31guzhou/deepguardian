"""orchestrator：A 线中央仲裁智能体的骨架（模态路由 / 场景配置 / 负载分流）。

注意：本包不含任何权重、置信度加权或冲突裁决——那是 B 线证据级仲裁（inference.arbiter），
两者不可互换（方案 4.3 节）。
"""
from .pipeline import (
    analyze_image,
    build_legacy_response,
    execute_task,
    maybe_notify_batch,
    now_iso,
    run_batch,
    run_single,
    run_upload_pro,
    sha256_bytes,
)
from .router import capabilities, route_agents
from .scenes import evidence_keys, get_scene, list_scenes

__all__ = [
    "analyze_image",
    "execute_task",
    "run_single",
    "run_batch",
    "run_upload_pro",
    "build_legacy_response",
    "maybe_notify_batch",
    "now_iso",
    "sha256_bytes",
    "capabilities",
    "route_agents",
    "get_scene",
    "list_scenes",
    "evidence_keys",
]
