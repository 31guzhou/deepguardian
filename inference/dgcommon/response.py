"""统一响应封装（4.12 节契约）。"""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from .errors import DGError

__all__ = ["new_request_id", "ok", "fail", "fail_from_error"]


def new_request_id() -> str:
    return str(uuid.uuid4())


def ok(data: Any, request_id: Optional[str] = None, message: str = "ok") -> Dict[str, Any]:
    return {
        "code": 0,
        "message": message,
        "request_id": request_id or new_request_id(),
        "data": data,
    }


def fail(code: int, message: str, request_id: Optional[str] = None, details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "code": int(code),
        "message": message,
        "request_id": request_id or new_request_id(),
        "data": None,
        "details": dict(details or {}),
    }


def fail_from_error(err: DGError, request_id: Optional[str] = None) -> Dict[str, Any]:
    return fail(err.status, err.message, request_id=request_id, details=err.details)
