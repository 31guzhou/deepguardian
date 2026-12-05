"""治理面 API（operator 角色）：跨租户审计查询 + 全局总览。

为什么单独一层：/v1/logs 与 /v1/keys 是租户内 admin 视图；治理需要跨租户只读面，
且不能顺手拿到写权限（改密钥仍要 admin）。
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..dgcommon.errors import DGError
from ..dgcommon.response import ok
from . import deps

__all__ = ["admin_bp"]

admin_bp = Blueprint("admin", __name__, url_prefix="/v1/admin")


def _ok(data):
    return jsonify(ok(data, request_id=deps.request_id(), message="ok")), 200


def _operator():
    ctx = deps.authenticate()
    from ..auth.guard import require_role

    require_role(ctx, "operator")
    return ctx


@admin_bp.route("/audit", methods=["GET"])
def audit():
    _operator()
    tenant = request.args.get("tenant") or None
    since = request.args.get("since") or None
    limit = min(int(request.args.get("limit", 100)), 500)
    rows = deps.repo().list_audit_all(tenant_id=tenant, since=since, limit=limit)
    return _ok({"items": rows, "total": len(rows)})


@admin_bp.route("/replay/<task_id>", methods=["POST"])
def replay_run(task_id: str):
    """按需重放一次 run 并比对（同输入重跑）；结果记 audit_log + 指标。"""
    _operator()
    from ..observe.metrics import counter
    from ..replay import run

    out = run(deps.repo(), deps.cfg(), task_id, cache=deps.cache())
    counter("dg_run_replay_match_total", result=str(out["status"]))
    if out["status"] == "not_found":
        raise DGError("not_found", "任务不存在")
    status = {"reproduced": 200, "diverged": 409}.get(out["status"], 202)
    return jsonify(ok(out, request_id=deps.request_id(), message=out["status"])), status


@admin_bp.route("/overview", methods=["GET"])
def overview():
    """跨租户只读总览：租户/密钥/任务、outbox 积压、事件队列、证据链头。"""
    _operator()
    repo, cache = deps.repo(), deps.cache()
    keys = repo.list_all_keys()
    by_role = {}
    for row in keys:
        role = str(row.get("role") or "unknown")
        by_role[role] = by_role.get(role, 0) + 1
    from ..ledger import ledger

    head = ledger.latest_head(repo) if hasattr(repo, "_all") else None
    return _ok(
        {
            "tenants": len(repo.list_tenants()),
            "keys": {
                "total": len(keys),
                "by_role": by_role,
                "disabled": len([k for k in keys if str(k.get("status")) != "active"]),
            },
            "tasks": repo.task_status_counts(),
            "outbox_pending": repo.outbox_pending(),
            "events": {
                "depth": cache.events_len(),
                "retry": cache.retry_len(),
                "dead": cache.dead_event_len(),
                "cursor": (cache.event_cursor() or {}).get("event_id"),
            },
            "ledger": {
                "tree_size": int((head or {}).get("tree_size") or 0),
                "checkpoint_at": (head or {}).get("created_at"),
            },
        }
    )