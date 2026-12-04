"""统一错误码（HTTP 状态即错误码，message 为符号名，details 为细项）。

响应约定（4.12 节）：
    成功 {"code": 0, "message": "ok", "request_id": ..., "data": {...}}
    失败 {"code": <HTTP 状态>, "message": "<符号名>", "request_id": ..., "data": null, "details": {...}}
符号名清单见 ERROR_SPEC，前端与网关共用。
"""
from __future__ import annotations

from typing import Any, Dict, Optional

__all__ = ["DGError", "ERROR_SPEC"]

ERROR_SPEC: Dict[str, Dict[str, Any]] = {
    "invalid_request": {"status": 400, "message": "invalid_request"},
    "invalid_image": {"status": 422, "message": "invalid_image"},
    "image_too_large": {"status": 413, "message": "image_too_large"},
    "unsupported_media": {"status": 415, "message": "unsupported_media"},
    "payload_too_large": {"status": 413, "message": "payload_too_large"},
    "batch_too_large": {"status": 422, "message": "batch_too_large"},
    "unauthorized": {"status": 401, "message": "unauthorized"},
    "forbidden": {"status": 403, "message": "forbidden"},
    "not_found": {"status": 404, "message": "not_found"},
    "conflict": {"status": 409, "message": "conflict"},
    "not_implemented": {"status": 501, "message": "not_implemented"},
    "quota_exceeded": {"status": 429, "message": "quota_exceeded"},
    "rate_limited": {"status": 429, "message": "rate_limited"},
    "detector_unavailable": {"status": 503, "message": "detector_unavailable"},
    "internal_error": {"status": 500, "message": "internal_error"},
    "path_traversal": {"status": 400, "message": "path_traversal"},
}


class DGError(Exception):
    """业务异常：由 API 层转成统一错误 JSON，不泄露堆栈。"""

    def __init__(
        self,
        code: str,
        detail: str = "",
        status: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        spec = ERROR_SPEC.get(code, ERROR_SPEC["internal_error"])
        self.code = code
        self.status = int(status or spec["status"])
        self.message = spec["message"]
        self.detail = detail
        self.details = dict(details or {})
        if detail:
            self.details.setdefault("detail", detail)
        super().__init__("%s: %s" % (self.code, detail or self.message))

    def to_dict(self) -> Dict[str, Any]:
        return {"code": self.status, "message": self.message, "details": self.details}
