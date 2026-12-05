"""鉴权守卫（CONTRACT 4.10；方案 4.7 头部优先级 X-Api-Key > Bearer JWT）。

- X-Api-Key：prefix=key[:8] -> repo.find_key -> sha256 校验 -> status=active；
- Authorization: Bearer：verify_jwt(HS256)，tenant_id=payload.sub、api_key_id=None（跳过配额）；
- 两者都没有且 require_key=True -> DGError("unauthorized")（401）；key 错误同样 401；
- require_role：viewer < editor < operator < admin，越权 DGError("forbidden")（403）；
  operator 是治理面角色（跨租户审计/总览），改本租户密钥仍要 admin。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

from ..dgcommon.errors import DGError
from . import jwt_auth
from .keys import verify_key

__all__ = ["ROLE_ORDER", "AuthContext", "authenticate", "require_role"]

ROLE_ORDER: Dict[str, int] = {"viewer": 1, "editor": 2, "operator": 3, "admin": 4}


@dataclass
class AuthContext:
    """一次请求的鉴权上下文；JWT 路径下 api_key_id/quota_month 为 None。"""

    tenant_id: str
    api_key_id: Optional[str] = None
    role: str = "editor"
    key_prefix: Optional[str] = None
    quota_month: Optional[int] = None


def _header(headers: Any, name: str) -> str:
    """大小写不敏感取头（兼容 werkzeug EnvironHeaders 与普通 dict/测试替身）。"""
    if headers is None:
        return ""
    try:
        value = headers.get(name)
        if value is not None:
            return str(value).strip()
    except Exception:  # noqa: BLE001 - 测试替身可能没有 get
        pass
    getter = getattr(headers, "items", None)
    if callable(getter):
        for key, value in getter():
            if str(key).lower() == name.lower() and value is not None:
                return str(value).strip()
    return ""


def authenticate(headers: Any, repo: Any, cfg: Any, require_key: bool = True) -> AuthContext:
    """按 CONTRACT 4.10 顺序鉴权；失败抛 DGError(unauthorized)，不返回 None。"""
    key = _header(headers, "X-Api-Key")
    if key:
        prefix = key[:8]
        row = repo.find_key(prefix)
        if not row or not verify_key(key, str(row.get("key_hash") or "")):
            raise DGError("unauthorized", "X-Api-Key 无效", details={"key_prefix": prefix})
        if str(row.get("status") or "active") != "active":
            raise DGError("unauthorized", "API Key 已禁用", details={"key_prefix": prefix})
        return AuthContext(
            tenant_id=str(row.get("tenant_id") or ""),
            api_key_id=str(row.get("api_key_id") or "") or None,
            role=str(row.get("role") or "editor"),
            key_prefix=prefix,
            quota_month=int(row.get("quota_month") or 0),
        )
    token = jwt_auth.decode_bearer(_header(headers, "Authorization"))
    if token:
        secret = str(cfg.get("api.jwt_secret", "") if cfg is not None else "")
        payload = jwt_auth.verify_jwt(token, secret)
        if not payload:
            raise DGError("unauthorized", "Bearer Token 无效或已过期")
        subject = str(payload.get("sub") or "")
        if not subject:
            raise DGError("unauthorized", "Bearer Token 缺少 sub")
        return AuthContext(
            tenant_id=subject,
            api_key_id=None,
            role=str(payload.get("role") or "editor"),
            key_prefix=None,
            quota_month=None,
        )
    if require_key:
        raise DGError("unauthorized", "缺少鉴权信息：请提供 X-Api-Key 或 Authorization: Bearer")
    # 匿名上下文：仅供 /upload_pro 等可选鉴权路由；不写库、不占配额
    return AuthContext(tenant_id="", api_key_id=None, role="viewer", key_prefix=None, quota_month=None)


def require_role(ctx: Any, min_role: str) -> None:
    """角色序校验；不足抛 DGError("forbidden")（403）。未知角色按 viewer 处理。"""
    have = ROLE_ORDER.get(str(getattr(ctx, "role", "") or ""), 0)
    need = ROLE_ORDER.get(str(min_role or ""), 99)
    if have < need:
        raise DGError(
            "forbidden",
            "角色权限不足：需要 %s，当前 %s" % (min_role, getattr(ctx, "role", None)),
            details={"role": getattr(ctx, "role", None), "required": min_role},
        )
