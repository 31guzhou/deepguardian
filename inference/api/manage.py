"""密钥 / 统计 / 审计 / 登录（A-S5、A-F4/A-F5 后端）。"""
from __future__ import annotations

import hmac
from typing import Any, Dict

from flask import Blueprint, jsonify, request

from ..dgcommon.errors import DGError
from ..dgcommon.logging import get_logger
from ..dgcommon.response import ok
from . import deps

__all__ = ["manage_bp"]

manage_bp = Blueprint("manage", __name__, url_prefix="/v1")
_log = get_logger("api.manage")


def _ok(data, status: int = 200, message: str = "ok"):
    return jsonify(ok(data, request_id=deps.request_id(), message=message)), status


@manage_bp.route("/auth/login", methods=["POST"])
def login():
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    username = str(body.get("username") or "")
    password = str(body.get("password") or "")
    cfg = deps.cfg()
    expected_user = str(cfg.get("api.admin_user", "admin"))
    expected_pass = str(cfg.get("api.admin_password", ""))
    if not hmac.compare_digest(username, expected_user) or not hmac.compare_digest(password, expected_pass):
        raise DGError("unauthorized", "用户名或口令错误")
    from ..auth import jwt_auth

    token = jwt_auth.issue_jwt(
        subject=str(cfg.get("api.default_tenant", "00000000-0000-0000-0000-000000000001")),
        secret=str(cfg.get("api.jwt_secret", "")),
        ttl_hours=int(cfg.get("api.jwt_ttl_hours", 8)),
        extra={"role": "admin", "username": username},
    )
    repo = deps.repo()
    tenant = repo.get_tenant(str(cfg.get("api.default_tenant"))) if hasattr(repo, "get_tenant") else None
    return _ok(
        {
            "token": token,
            "token_type": "Bearer",
            "expires_in": int(cfg.get("api.jwt_ttl_hours", 8)) * 3600,
            "tenant": tenant or {"tenant_id": cfg.get("api.default_tenant"), "name": "default"},
        }
    )


@manage_bp.route("/auth/refresh", methods=["POST"])
def refresh():
    from ..auth import jwt_auth

    header = request.headers.get("Authorization", "")
    token = jwt_auth.decode_bearer(header)
    if not token:
        raise DGError("unauthorized", "缺少 Bearer Token")
    cfg = deps.cfg()
    payload = jwt_auth.verify_jwt(token, str(cfg.get("api.jwt_secret", "")), allow_expired=True)
    if not payload:
        raise DGError("unauthorized", "Token 无效")
    new_token = jwt_auth.issue_jwt(
        subject=str(payload.get("sub", "")),
        secret=str(cfg.get("api.jwt_secret", "")),
        ttl_hours=int(cfg.get("api.jwt_ttl_hours", 8)),
        extra={"role": payload.get("role", "editor"), "username": payload.get("username", "")},
    )
    return _ok({"token": new_token, "token_type": "Bearer", "expires_in": int(cfg.get("api.jwt_ttl_hours", 8)) * 3600})


@manage_bp.route("/keys", methods=["GET"])
def list_keys():
    ctx = deps.authenticate()
    from ..auth.guard import require_role

    require_role(ctx, "admin")
    rows = deps.repo().list_keys(ctx.tenant_id)
    safe = [
        {
            "api_key_id": r.get("api_key_id"),
            "key_prefix": r.get("key_prefix"),
            "role": r.get("role"),
            "quota_month": r.get("quota_month"),
            "status": r.get("status"),
            "created_at": r.get("created_at"),
        }
        for r in rows
    ]
    return _ok({"items": safe, "total": len(safe)})


@manage_bp.route("/keys", methods=["POST"])
def create_key():
    ctx = deps.authenticate()
    from ..auth.guard import require_role

    require_role(ctx, "admin")
    body = request.get_json(silent=True) or {}
    role = str(body.get("role") or "editor")
    if role not in ("viewer", "editor", "operator", "admin"):
        raise DGError("invalid_request", "role 只能是 viewer/editor/operator/admin")
    quota = int(body.get("quota_month") or deps.cfg().get("api.quota_default", 10000))
    row, plaintext = deps.repo().create_key(ctx.tenant_id, role=role, quota=quota)
    return _ok(
        {
            "api_key_id": row.get("api_key_id"),
            "api_key": plaintext,
            "key_prefix": row.get("key_prefix"),
            "role": row.get("role"),
            "quota_month": row.get("quota_month"),
            "notice": "密钥仅本次返回，服务端只存 sha256；请立即保存",
        },
        status=201,
    )


_KEY_SAFE_FIELDS = ("api_key_id", "key_prefix", "role", "quota_month", "status", "created_at")


def _key_safe(row: Any) -> Dict[str, Any]:
    """密钥对外字段白名单：永不返回 key_hash。"""
    return {key: (row or {}).get(key) for key in _KEY_SAFE_FIELDS}


def _owned_key(api_key_id: str, ctx: Any) -> Any:
    row = deps.repo().get_key(api_key_id)
    if not row or str(row.get("tenant_id")) != str(ctx.tenant_id):
        raise DGError("not_found", "密钥不存在")
    return row


@manage_bp.route("/keys/<api_key_id>", methods=["GET"])
def get_key(api_key_id: str):
    ctx = deps.authenticate()
    from ..auth.guard import require_role

    require_role(ctx, "admin")
    return _ok(_key_safe(_owned_key(api_key_id, ctx)))


@manage_bp.route("/keys/<api_key_id>", methods=["POST"])
def update_key_route(api_key_id: str):
    ctx = deps.authenticate()
    from ..auth.guard import require_role

    require_role(ctx, "admin")
    row = _owned_key(api_key_id, ctx)
    body = request.get_json(silent=True) or {}
    fields: Dict[str, Any] = {}
    if "status" in body:
        status = str(body.get("status") or "")
        if status not in ("active", "disabled"):
            raise DGError("invalid_request", "status 只能是 active/disabled")
        fields["status"] = status
    if "role" in body:
        role = str(body.get("role") or "")
        if role not in ("viewer", "editor", "operator", "admin"):
            raise DGError("invalid_request", "role 只能是 viewer/editor/operator/admin")
        fields["role"] = role
    if "quota_month" in body:
        try:
            quota = int(body.get("quota_month"))
        except (TypeError, ValueError):
            raise DGError("invalid_request", "quota_month 必须是正整数")
        if quota <= 0:
            raise DGError("invalid_request", "quota_month 必须是正整数")
        fields["quota_month"] = quota
    if not fields:
        raise DGError("invalid_request", "没有可更新字段（status/role/quota_month）")
    updated = deps.repo().update_key(api_key_id, **fields) or row
    return _ok(_key_safe(updated))


@manage_bp.route("/keys/<api_key_id>", methods=["DELETE"])
def delete_key(api_key_id: str):
    ctx = deps.authenticate()
    from ..auth.guard import require_role

    require_role(ctx, "admin")
    _owned_key(api_key_id, ctx)
    updated = deps.repo().update_key(api_key_id, status="disabled") or {}
    data = _key_safe(updated)
    data["api_key_id"] = api_key_id
    data["status"] = "disabled"
    return _ok(data)


@manage_bp.route("/stats", methods=["GET"])
def stats():
    ctx = deps.authenticate()
    from ..auth.guard import require_role

    require_role(ctx, "admin")
    days = int(request.args.get("range", "30").rstrip("d") or 30)
    data = deps.repo().stats(ctx.tenant_id, days=days)
    data.setdefault("series", [])
    data.setdefault("total", 0)
    data.setdefault("success_rate", None)
    data.setdefault("avg_latency_ms", None)
    return _ok(data)


@manage_bp.route("/logs", methods=["GET"])
def logs():
    ctx = deps.authenticate()
    from ..auth.guard import require_role

    require_role(ctx, "admin")
    limit = min(int(request.args.get("limit", 100)), 500)
    rows = deps.repo().list_audit(ctx.tenant_id, limit=limit)
    return _ok({"items": rows, "total": len(rows)})
