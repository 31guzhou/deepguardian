"""JWT（HS256，stdlib 实现，不引入 PyJWT；CONTRACT 4.10 / 方案 4.7）。

payload 固定含 sub/iat/exp/role/username；签发与校验都用 hmac.compare_digest 防时序攻击。
verify 失败一律返回 None（不抛异常），allow_expired=True 供 /v1/auth/refresh 复用过期 token。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional

__all__ = ["ALGORITHM", "issue_jwt", "verify_jwt", "decode_bearer"]

ALGORITHM = "HS256"


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(text: Any) -> Optional[bytes]:
    if not isinstance(text, str) or not text:
        return None
    pad = "=" * (-len(text) % 4)
    try:
        return base64.urlsafe_b64decode((text + pad).encode("ascii"))
    except (ValueError, TypeError):
        return None


def _json_obj(raw: Optional[bytes]) -> Optional[Dict[str, Any]]:
    if raw is None:
        return None
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return obj if isinstance(obj, dict) else None


def _segment(obj: Dict[str, Any]) -> str:
    body = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _b64encode(body)


def _sign(signing_input: bytes, secret: str) -> str:
    return _b64encode(hmac.new(str(secret).encode("utf-8"), signing_input, hashlib.sha256).digest())


def issue_jwt(subject: str, secret: str, ttl_hours: float = 8, extra: Optional[Dict[str, Any]] = None) -> str:
    """签发 HS256 JWT；exp = 当前时间 + ttl_hours*3600（ttl_hours 可为负，便于测试过期）。"""
    if not secret:
        raise ValueError("jwt secret 不能为空")
    now = int(time.time())
    payload: Dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "exp": now + int(round(float(ttl_hours or 0) * 3600)),
    }
    extra = dict(extra or {})
    payload["role"] = str(extra.get("role") or "editor")
    payload["username"] = str(extra.get("username") or "")
    for key, value in extra.items():
        payload.setdefault(str(key), value)
    header = {"alg": ALGORITHM, "typ": "JWT"}
    signing_input = ("%s.%s" % (_segment(header), _segment(payload))).encode("ascii")
    return "%s.%s" % (signing_input.decode("ascii"), _sign(signing_input, secret))


def verify_jwt(token: Any, secret: str, allow_expired: bool = False) -> Optional[Dict[str, Any]]:
    """校验签名与过期时间；成功返回 payload，任何失败返回 None。"""
    if not token or not secret or not isinstance(token, str):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header_raw, payload_raw, signature = parts
    expected = _sign(("%s.%s" % (header_raw, payload_raw)).encode("ascii"), secret)
    if not hmac.compare_digest(expected, signature):
        return None
    header = _json_obj(_b64decode(header_raw))
    if not header or str(header.get("alg")) != ALGORITHM:
        return None
    payload = _json_obj(_b64decode(payload_raw))
    if not payload:
        return None
    exp = payload.get("exp")
    if not isinstance(exp, (int, float)):
        return None
    if not allow_expired and float(exp) <= time.time():
        return None
    return payload


def decode_bearer(header: Any) -> Optional[str]:
    """从 Authorization 头取 Bearer token；缺失/格式错误返回 None。"""
    text = str(header or "").strip()
    parts = text.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None
