"""对外 REST（A18 2.4.3 / A23 2.3 取并集，4.4 节）：检测、任务、报告、能力、异议。"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from flask import Blueprint, Response, jsonify, request

from ..dgcommon.errors import DGError
from ..dgcommon.logging import get_logger
from ..dgcommon.response import ok
from ..orchestrator import pipeline
from ..orchestrator.router import capabilities, not_implemented
from . import deps

__all__ = ["v1_bp"]

v1_bp = Blueprint("v1", __name__, url_prefix="/v1")
_log = get_logger("api.v1")

IMAGE_EXT = {"jpg", "jpeg", "png", "bmp", "webp", "tif", "tiff"}


def _json_ok(data: Any, status: int = 200, message: str = "ok"):
    return jsonify(ok(data, request_id=deps.request_id(), message=message)), status


def _ext(name: str) -> str:
    return str(name or "").rsplit(".", 1)[-1].lower() if "." in str(name or "") else ""


def _read_upload(name: str = "file") -> tuple:
    files = request.files.getlist("files") or request.files.getlist("file")
    if not files:
        raise DGError("invalid_request", "未上传文件（字段 files/file）")
    return files


@v1_bp.route("/detect/image", methods=["POST"])
def detect_image():
    ctx = deps.authenticate()
    upload = request.files.get("file") or (request.files.getlist("files")[0] if request.files.getlist("files") else None)
    if upload is None or not upload.filename:
        raise DGError("invalid_request", "未上传文件（字段 file）")
    ext = _ext(upload.filename)
    if ext not in IMAGE_EXT:
        raise DGError("unsupported_media", "不支持的图片扩展名: %s" % ext, details={"ext": ext})
    blob = upload.read()
    scene = request.form.get("scene", "free")
    if request.form.get("content_type", "image") != "image":
        raise not_implemented(request.form.get("content_type"))
    data = pipeline.run_single(
        blob,
        upload.filename,
        ctx.tenant_id,
        ctx.api_key_id,
        scene,
        deps.repo(),
        deps.cache(),
        deps.cfg(),
        deps.request_id(),
    )
    deps.audit(200)
    return _json_ok(data)


@v1_bp.route("/detect/batch", methods=["POST"])
def detect_batch():
    ctx = deps.authenticate()
    files = _read_upload()
    max_files = int(deps.cfg().get("api.max_batch_files", 50))
    if len(files) > max_files:
        raise DGError(
            "batch_too_large",
            "单批最多 %d 个文件" % max_files,
            details={"count": len(files), "limit": max_files},
        )
    blobs: List[bytes] = []
    names: List[str] = []
    for f in files:
        ext = _ext(f.filename)
        if ext not in IMAGE_EXT:
            raise DGError("unsupported_media", "不支持的图片扩展名: %s" % ext)
        blobs.append(f.read())
        names.append(f.filename)
    callback_url = request.form.get("callback_url") or None
    data = pipeline.run_batch(
        blobs,
        names,
        ctx.tenant_id,
        ctx.api_key_id,
        request.form.get("scene", "free"),
        callback_url,
        deps.repo(),
        deps.cache(),
        deps.cfg(),
        deps.request_id(),
    )
    deps.audit(202)
    return _json_ok(data, status=202, message="accepted")


def _multimodal(content_type: str, ctx: Any) -> Dict[str, Any]:
    """解析请求 -> pipeline.run_multimodal（建任务/报告/存证链，与图像同形）。"""
    from . import multimodal

    req = multimodal.parse(content_type)
    return pipeline.run_multimodal(
        req["content_type"],
        req["payload"],
        req["filename"],
        req["blob"],
        ctx.tenant_id,
        ctx.api_key_id,
        req["scene"],
        deps.repo(),
        deps.cfg(),
    )


@v1_bp.route("/detect/video", methods=["POST"])
def detect_video():
    data = _multimodal("video", deps.authenticate())
    deps.audit(200)
    return _json_ok(data)


@v1_bp.route("/detect/audio", methods=["POST"])
def detect_audio():
    data = _multimodal("audio", deps.authenticate())
    deps.audit(200)
    return _json_ok(data)


@v1_bp.route("/detect/text", methods=["POST"])
def detect_text():
    data = _multimodal("text", deps.authenticate())
    deps.audit(200)
    return _json_ok(data)


@v1_bp.route("/detect/deepfake", methods=["POST"])
def detect_deepfake():
    data = _multimodal("deepfake", deps.authenticate())
    deps.audit(200)
    return _json_ok(data)


def _task_visible(task: Dict[str, Any], ctx: Any) -> bool:
    if getattr(ctx, "role", "viewer") == "admin":
        return True
    return str(task.get("tenant_id")) == str(getattr(ctx, "tenant_id", ""))


@v1_bp.route("/task/<task_id>", methods=["GET"])
def get_task(task_id: str):
    ctx = deps.authenticate()
    row = deps.repo().get_task(task_id)
    if not row:
        raise DGError("not_found", "任务不存在: %s" % task_id)
    if not _task_visible(row, ctx):
        raise DGError("forbidden", "无权访问该任务")
    out = {
        "task_id": row.get("task_id"),
        "batch_id": row.get("batch_id"),
        "status": row.get("status"),
        "content_type": row.get("content_type"),
        "scene": row.get("scene"),
        "error_code": row.get("error_code"),
        "sha256": row.get("sha256"),
        "created_at": row.get("created_at"),
        "started_at": row.get("started_at"),
        "finished_at": row.get("finished_at"),
        "duration_ms": _duration_ms(row),
        "metrics": row.get("metrics_json"),
        "evidence": row.get("evidence_json"),
    }
    report = deps.repo().get_report_by_task(task_id)
    out["report_id"] = report.get("report_id") if report else None
    return _json_ok(out)


def _duration_ms(row: Dict[str, Any]) -> Optional[float]:
    from datetime import datetime

    try:
        start = row.get("started_at") or row.get("created_at")
        end = row.get("finished_at")
        if not start or not end:
            return None
        s = datetime.fromisoformat(str(start))
        e = datetime.fromisoformat(str(end))
        return round((e - s).total_seconds() * 1000.0, 1)
    except Exception:  # noqa: BLE001
        return None


@v1_bp.route("/tasks", methods=["GET"])
def list_tasks():
    ctx = deps.authenticate()
    limit = min(int(request.args.get("limit", 50)), 200)
    status = request.args.get("status") or None
    rows = deps.repo().list_tasks(ctx.tenant_id, limit=limit, status=status)
    items = []
    for row in rows:
        report = deps.repo().get_report_by_task(row["task_id"])
        items.append(
            {
                "task_id": row.get("task_id"),
                "report_id": report.get("report_id") if report else None,
                "status": row.get("status"),
                "content_type": row.get("content_type"),
                "scene": row.get("scene"),
                "submitTime": row.get("created_at"),
                "completeTime": row.get("finished_at"),
                "error_code": row.get("error_code"),
            }
        )
    return _json_ok({"items": items, "total": len(items)})


def _report_html(report: Dict[str, Any]) -> str:
    chain = report.get("chain_json") or []
    rows = "".join(
        "<tr><td>%s</td><td>%s</td><td class=mono>%s</td></tr>"
        % (
            c.get("step", ""),
            c.get("at", ""),
            c.get("sha256") or c.get("report_sha256") or c.get("model_ver") or "",
        )
        for c in chain
    )
    return (
        "<!doctype html><html lang=zh><meta charset=utf-8><title>DG 检测报告</title>"
        "<style>body{font-family:system-ui,sans-serif;margin:32px;color:#111}"
        "table{border-collapse:collapse;width:100%%}td,th{border:1px solid #ddd;padding:6px}"
        ".mono{font-family:ui-monospace,monospace;font-size:12px;word-break:break-all}"
        ".tag{display:inline-block;padding:2px 8px;border-radius:4px;background:#fee;color:#900}</style>"
        "<h1>DG 检测报告</h1><p>报告编号：%s</p><p>结论：<span class=tag>%s</span>，置信度 %s，"
        "篡改占比 %s</p><p>报告哈希：<span class=mono>%s</span></p>"
        "<h2>存证链</h2><table><tr><th>步骤</th><th>时间</th><th>哈希/版本</th></tr>%s</table>"
        "<p style=color:#666>本报告由 DG 系统生成；哈希可用 sha256 外部复核。</p></html>"
        % (
            report.get("report_id", ""),
            report.get("verdict", ""),
            report.get("confidence", ""),
            report.get("tampered_ratio", ""),
            report.get("report_sha256", ""),
            rows,
        )
    )


@v1_bp.route("/report/<report_id>", methods=["GET"])
def get_report(report_id: str):
    ctx = deps.authenticate()
    row = deps.repo().get_report(report_id)
    if not row:
        raise DGError("not_found", "报告不存在: %s" % report_id)
    task = deps.repo().get_task(row.get("task_id"))
    if task and not _task_visible(task, ctx):
        raise DGError("forbidden", "无权访问该报告")
    fmt = (request.args.get("format") or "json").lower()
    if fmt == "json":
        return _json_ok(
            {
                "report_id": row.get("report_id"),
                "task_id": row.get("task_id"),
                "verdict": row.get("verdict"),
                "confidence": row.get("confidence"),
                "is_tampered": bool(row.get("is_tampered")),
                "tampered_ratio": row.get("tampered_ratio"),
                "report_sha256": row.get("report_sha256"),
                "chain_json": row.get("chain_json"),
                "report": row.get("report_json"),
                "created_at": row.get("created_at"),
            }
        )
    if fmt == "html":
        html = _report_html(row)
        return Response(html, mimetype="text/html; charset=utf-8")
    if fmt == "pdf":
        raise DGError("not_implemented", "PDF 导出未启用（X-16：首版只做 JSON/HTML）")
    raise DGError("invalid_request", "format 只支持 json|html|pdf")


@v1_bp.route("/agent/capabilities", methods=["GET"])
def agent_capabilities():
    deps.authenticate()
    return _json_ok(capabilities(deps.cfg()))


@v1_bp.route("/objection", methods=["POST"])
def create_objection():
    ctx = deps.authenticate()
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    report_id = str(body.get("report_id") or "")
    if not report_id:
        raise DGError("invalid_request", "缺少 report_id")
    if not deps.repo().get_report(report_id):
        raise DGError("not_found", "报告不存在: %s" % report_id)
    for key in ("contact_method", "contact_info", "reason"):
        if not body.get(key):
            raise DGError("invalid_request", "缺少 %s" % key)
    row = {
        "objection_id": _uuid(),
        "report_id": report_id,
        "contact_method": str(body.get("contact_method"))[:32],
        "contact_info": str(body.get("contact_info"))[:128],
        "reason": str(body.get("reason"))[:2000],
        "status": "pending",
        "reply": None,
        "created_at": pipeline.now_iso(),
        "handled_at": None,
        "tenant_id": ctx.tenant_id,
    }
    saved = deps.repo().add_objection(row)
    deps.audit(200)
    return _json_ok(saved, status=201)


def _uuid() -> str:
    import uuid

    return str(uuid.uuid4())
