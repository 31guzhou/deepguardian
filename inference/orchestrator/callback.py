"""批量回调（4.8 节）：HMAC-SHA256 签名 + 1s/10s/60s 重试 + SSRF 防护。"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional, Tuple

from ..dgcommon.logging import get_logger
from ..dgcommon.errors import DGError

__all__ = ["sign", "check_url", "send_once", "send_with_retry", "send_callback", "RETRY_DELAYS"]

RETRY_DELAYS = (1.0, 10.0, 60.0)
_log = get_logger("callback")


def sign(secret: str, raw_body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def check_url(url: str) -> str:
    """SSRF 防护：必须 https，解析后不得为内网/环回/链路本地。"""
    parsed = urllib.parse.urlparse(str(url))
    if parsed.scheme != "https":
        raise DGError("invalid_request", "callback_url 必须是 https", details={"callback_url": str(url)})
    host = parsed.hostname or ""
    if not host:
        raise DGError("invalid_request", "callback_url 缺少主机名")
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise DGError("invalid_request", "callback_url 无法解析: %s" % exc)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise DGError("invalid_request", "callback_url 指向内网地址，已拒绝", details={"ip": str(ip)})
    return url


def send_once(url: str, payload: Dict[str, Any], secret: str, timeout: float = 5.0) -> Dict[str, Any]:
    """单次投递（不 sleep；worker 重投队列用）。返回 {ok, attempts, status, error}。"""
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "X-DG-Signature": sign(secret, raw),
        "X-DG-Event": str(payload.get("event", "batch.finished")),
        "User-Agent": "dg-worker/1.0",
    }
    req = urllib.request.Request(url, data=raw, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(resp.status)
            if 200 <= status < 300:
                return {"ok": True, "attempts": 1, "status": status, "error": None}
            return {"ok": False, "attempts": 1, "status": status, "error": "http_%d" % status}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "attempts": 1, "status": None, "error": str(exc)}


def send_with_retry(
    url: str,
    payload: Dict[str, Any],
    secret: str,
    timeout: float = 5.0,
    sleeper: Any = None,
) -> Dict[str, Any]:
    """同步投递：首次 + 3 次重试，间隔 1s/10s/60s（4.8 节）。"""
    check_url(url)
    sleeper = time.sleep if sleeper is None else sleeper
    total = len(RETRY_DELAYS) + 1
    last_error: Optional[str] = None
    for attempt in range(1, total + 1):
        result = send_once(url, payload, secret, timeout=timeout)
        if result["ok"]:
            return {"ok": True, "attempts": attempt, "status": result["status"], "error": None}
        last_error = result["error"]
        if attempt < total:
            sleeper(RETRY_DELAYS[attempt - 1])
    _log.warning("callback failed url=%s error=%s", url, last_error)
    return {"ok": False, "attempts": total, "status": None, "error": last_error}


def send_callback(url: str, payload: Dict[str, Any], secret: str, timeout: float = 5.0) -> Dict[str, Any]:
    """兼容别名：同步 1s/10s/60s 重试。"""
    return send_with_retry(url, payload, secret, timeout=timeout)


def envelope(batch_id: str, task_ids: list, status: str, finished_at: str) -> Dict[str, Any]:
    return {
        "event": "batch.finished",
        "batch_id": batch_id,
        "task_ids": list(task_ids),
        "status": status,
        "finished_at": finished_at,
    }
