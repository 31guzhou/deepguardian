"""内网接口（网关专用，X-Internal-Token 保护；4.3 节）。"""
from __future__ import annotations

import json

from flask import Blueprint, Response, g, jsonify, request

from ..dgcommon.errors import DGError, ERROR_SPEC
from ..dgcommon.response import fail_from_error, new_request_id, ok
from ..orchestrator import pipeline
from ..orchestrator.router import capabilities
from . import deps

__all__ = ["internal_bp"]

internal_bp = Blueprint("internal", __name__, url_prefix="/internal")


@internal_bp.before_request
def _guard():
    deps.require_internal()


def _ok(data, status: int = 200):
    return jsonify(ok(data, request_id=request.headers.get("X-Request-Id") or new_request_id())), status


@internal_bp.route("/detect/image", methods=["POST"])
def detect_image():
    ctx = _ctx()
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        raise DGError("invalid_request", "未上传文件")
    blob = upload.read()
    if len(blob) > int(deps.cfg().get("api.max_image_bytes", 10485760)):
        raise DGError("image_too_large", "图片超过 10 MB（A18 4.1.2.1）")
    data = pipeline.run_single(
        blob,
        upload.filename,
        ctx["tenant_id"],
        ctx["api_key_id"],
        request.form.get("scene", "free"),
        deps.repo(),
        deps.cache(),
        deps.cfg(),
        request.headers.get("X-Request-Id"),
    )
    return _ok(data)


def _ctx():
    """内网调用身份：一律就地认证，不再信任任何客户端身份头（P0-0）。

    网关只透传 X-Api-Key / Authorization；若请求仍带 X-Tenant-Id，必须与认证
    结果一致，否则 403（纵深防御，防止直连 8081 时伪造租户）。配额单点在 Flask。
    """
    ctx = deps.authenticate(require_key=True)
    claimed = (request.headers.get("X-Tenant-Id") or "").strip()
    if claimed and claimed != str(ctx.tenant_id):
        raise DGError(
            "forbidden",
            "租户头与认证结果不一致",
            details={"claimed_tenant": claimed},
        )
    from ..auth.quota import check_and_incr

    deps.mark_degraded(check_and_incr(deps.cache(), deps.repo(), ctx, deps.cfg()))
    return {"tenant_id": ctx.tenant_id, "api_key_id": ctx.api_key_id, "role": ctx.role}


@internal_bp.route("/detect/batch", methods=["POST"])
def detect_batch():
    ctx = _ctx()
    files = request.files.getlist("files")
    if not files:
        raise DGError("invalid_request", "未上传文件（字段 files）")
    max_files = int(deps.cfg().get("api.max_batch_files", 50))
    if len(files) > max_files:
        raise DGError("batch_too_large", "单批最多 %d 个文件" % max_files, details={"count": len(files)})
    blobs, names = [], []
    for f in files:
        blobs.append(f.read())
        names.append(f.filename)
    data = pipeline.run_batch(
        blobs,
        names,
        ctx["tenant_id"],
        ctx["api_key_id"],
        request.form.get("scene", "free"),
        request.form.get("callback_url") or None,
        deps.repo(),
        deps.cache(),
        deps.cfg(),
        request.headers.get("X-Request-Id"),
    )
    return _ok(data, status=202)


def _multimodal(content_type: str):
    from . import multimodal

    ctx = _ctx()
    req = multimodal.parse(content_type)
    data = pipeline.run_multimodal(
        req["content_type"],
        req["payload"],
        req["filename"],
        req["blob"],
        ctx["tenant_id"],
        ctx["api_key_id"],
        req["scene"],
        deps.repo(),
        deps.cfg(),
        request_id=request.headers.get("X-Request-Id"),
    )
    return _ok(data)


@internal_bp.route("/detect/video", methods=["POST"])
def detect_video():
    return _multimodal("video")


@internal_bp.route("/detect/audio", methods=["POST"])
def detect_audio():
    return _multimodal("audio")


@internal_bp.route("/detect/text", methods=["POST"])
def detect_text():
    return _multimodal("text")


@internal_bp.route("/detect/deepfake", methods=["POST"])
def detect_deepfake():
    return _multimodal("deepfake")


@internal_bp.route("/task/<task_id>", methods=["GET"])
def task(task_id: str):
    ctx = _ctx()
    from .access import visible_task

    row = visible_task(deps.repo(), ctx, task_id)
    report = deps.repo().get_report_by_task(task_id)
    return _ok(
        {
            "task_id": row.get("task_id"),
            "batch_id": row.get("batch_id"),
            "status": row.get("status"),
            "error_code": row.get("error_code"),
            "created_at": row.get("created_at"),
            "finished_at": row.get("finished_at"),
            "metrics": row.get("metrics_json"),
            "evidence": row.get("evidence_json"),
            "report_id": report.get("report_id") if report else None,
        }
    )


@internal_bp.route("/report/<report_id>", methods=["GET"])
def report(report_id: str):
    ctx = _ctx()
    from .access import visible_report

    row = visible_report(deps.repo(), ctx, report_id)
    fmt = (request.args.get("format") or "json").lower()
    if fmt == "html":
        from .v1 import _report_html

        return Response(_report_html(row), mimetype="text/html; charset=utf-8")
    if fmt == "pdf":
        raise DGError("not_implemented", "PDF 导出未启用（X-16）")
    return _ok(
        {
            "report_id": row.get("report_id"),
            "task_id": row.get("task_id"),
            "verdict": row.get("verdict"),
            "confidence": row.get("confidence"),
            "report_sha256": row.get("report_sha256"),
            "chain_json": row.get("chain_json"),
            "report": row.get("report_json"),
        }
    )


@internal_bp.route("/capabilities", methods=["GET"])
def caps():
    return _ok(capabilities(deps.cfg()))


@internal_bp.route("/capabilities/raw", methods=["GET"])
def caps_raw():
    return jsonify(ERROR_SPEC)
