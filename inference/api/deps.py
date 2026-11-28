"""API 依赖注入：配置、仓库、缓存、鉴权、配额/限流、审计。"""
from __future__ import annotations

from typing import Any, Optional

from flask import current_app, g, request

from ..dgcommon.errors import DGError
from ..dgcommon.logging import get_logger
from ..dgcommon.response import new_request_id

__all__ = ["cfg", "repo", "cache", "authenticate", "require_internal", "audit", "request_id",
           "client_ip", "mark_degraded"]

_log = get_logger("api")


def cfg() -> Any:
    return current_app.config["DG_CFG"]


def repo() -> Any:
    return current_app.config["DG_REPO"]


def cache() -> Any:
    return current_app.config["DG_CACHE"]


def request_id() -> Optional[str]:
    return request.headers.get("X-Request-Id") or None


def client_ip() -> str:
    return request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()


def _internal_token_matches() -> bool:
    """X-Internal-Token 是否匹配当前配置（空期望值表示未配置，一律不匹配）。"""
    expected = str(cfg().get("app.internal_token", ""))
    return bool(expected) and request.headers.get("X-Internal-Token", "") == expected


def _consume_quota(ctx: Any) -> None:
    """4.7 节：每个检测 POST 计 1 次配额。

    只有带合法 X-Internal-Token 的网关内部调用才承认 X-DG-Quota-Consumed
    （网关已计数）；公开直连请求伪造该头不能跳过配额（P0-0）。
    """
    if request.method != "POST" or not request.path.startswith("/v1/detect/"):
        return
    if request.headers.get("X-DG-Quota-Consumed") in ("1", "true") and _internal_token_matches():
        return
    try:
        from ..auth.quota import check_and_incr

        mark_degraded(check_and_incr(cache(), repo(), ctx, cfg()))
    except DGError:
        raise
    except Exception as exc:  # noqa: BLE001
        _log.warning("quota check failed (fail-open): %s", exc)


def mark_degraded(result: Any) -> None:
    """把配额/限流降级原因挂到 g，由 app.after_request 回写 X-DG-Degraded。"""
    if isinstance(result, dict) and result.get("degraded"):
        g.dg_degraded = str(result["degraded"])


def authenticate(require_key: bool = True):
    """按 4.7 节：先 X-Api-Key，再 Authorization: Bearer。返回 AuthContext 并挂到 request.dg_ctx。"""
    from ..auth.guard import authenticate as _authenticate

    ctx = _authenticate(request.headers, repo(), cfg(), require_key=require_key)
    g.dg_ctx = ctx
    _consume_quota(ctx)
    return ctx


def require_internal() -> None:
    if not _internal_token_matches():
        raise DGError("unauthorized", "内部令牌缺失或不匹配")


def audit(status_code: int, ms: int = 0) -> None:
    try:
        ctx = g.get("dg_ctx")
        repo().audit(
            {
                "tenant_id": getattr(ctx, "tenant_id", None),
                "api_key_id": getattr(ctx, "api_key_id", None),
                "method": request.method,
                "path": request.path[:256],
                "status_code": int(status_code),
                "ip": client_ip()[:45],
                "ms": int(ms),
                "request_id": request.headers.get("X-Request-Id") or new_request_id(),
            }
        )
    except Exception as exc:  # noqa: BLE001
        _log.warning("audit failed: %s", exc)
