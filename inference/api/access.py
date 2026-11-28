"""任务/报告可见性统一入口（Phase C）：先判存在（404），再判归属（403），admin 跨租户。

调用方：api/v1.py（任务/报告/异议）与 api/internal.py（任务/报告）。
仓储层 get_task/get_report 仍保留给 worker/bootstrap 等可信内部路径。
"""
from __future__ import annotations

from typing import Any

from ..dgcommon.errors import DGError

__all__ = ["tenant_of", "role_of", "is_admin", "visible_task", "visible_report"]


def _attr(ctx: Any, name: str, default: Any = None) -> Any:
    if isinstance(ctx, dict):
        return ctx.get(name, default)
    return getattr(ctx, name, default)


def tenant_of(ctx: Any) -> str:
    return str(_attr(ctx, "tenant_id", "") or "")


def role_of(ctx: Any) -> str:
    return str(_attr(ctx, "role", "") or "")


def is_admin(ctx: Any) -> bool:
    return role_of(ctx) == "admin"


def visible_task(repo: Any, ctx: Any, task_id: str) -> dict:
    row = repo.get_task(task_id)
    if not row:
        raise DGError("not_found", "任务不存在: %s" % task_id)
    if not is_admin(ctx) and str(row.get("tenant_id")) != tenant_of(ctx):
        raise DGError("forbidden", "无权访问该任务")
    return row


def visible_report(repo: Any, ctx: Any, report_id: str) -> dict:
    row = repo.get_report(report_id)
    if not row:
        raise DGError("not_found", "报告不存在: %s" % report_id)
    task_id = row.get("task_id")
    task = repo.get_task(task_id) if task_id else None
    if task is None:
        # 孤儿报告（task 缺失）：按不存在处理，不能让归属校验被跳过
        raise DGError("not_found", "报告不存在: %s" % report_id)
    if not is_admin(ctx) and str(task.get("tenant_id")) != tenant_of(ctx):
        raise DGError("forbidden", "无权访问该报告")
    return row
