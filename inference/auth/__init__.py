"""鉴权包（CONTRACT 4.10；方案 4.7）：api_key / JWT / 配额 / 限流。

对外导出：
    keys:      generate_key / hash_key / verify_key
    jwt_auth:  issue_jwt / verify_jwt / decode_bearer
    guard:     AuthContext / authenticate / require_role / ROLE_ORDER
    quota:     check_and_incr / current_month
"""
from .guard import ROLE_ORDER, AuthContext, authenticate, require_role
from .jwt_auth import decode_bearer, issue_jwt, verify_jwt
from .keys import generate_key, hash_key, verify_key
from .quota import check_and_incr, current_month

__all__ = [
    "ROLE_ORDER",
    "AuthContext",
    "authenticate",
    "require_role",
    "decode_bearer",
    "issue_jwt",
    "verify_jwt",
    "generate_key",
    "hash_key",
    "verify_key",
    "check_and_incr",
    "current_month",
]
