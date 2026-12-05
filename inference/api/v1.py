"""对外 REST（A18 2.4.3 / A23 2.3 取并集，4.4 节）：检测、任务、报告、能力、异议。"""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

from flask import Blueprint, Response, jsonify, request

from ..dgcommon.errors import DGError
from ..dgcommon.logging import get_logger
from ..dgcommon.response import ok
from ..evidence import bundle as bundle_mod
from ..evidence.verify import verify_bundle
from .. import flags
from ..orchestrator import pipeline
from ..orchestrator.router import capabilities, not_implemented
from . import deps
from .access import visible_report, visible_task

__all__ = ["v1_bp"]

v1_bp = Blueprint("v1", __name__, url_prefix="/v1")
_log = get_logger("api.v1")

IMAGE_EXT = {"jpg", "jpeg", "png", "bmp", "webp", "tif", "tiff"}

# 同步检测保留一版（v2.1 P5-3）：日期到点后由 flag 全量切异步，再删同步端点。
_SYNC_SUNSET = "Sat, 01 Mar 2027 00:00:00 GMT"


def _deprecate(resp):
    resp.headers["Deprecation"] = "true"
    resp.headers["Sunset"] = _SYNC_SUNSET
    resp.headers["Link"] = '</v1/detect/image/async>; rel="successor-version"'
    return resp


def _accepted(data: Any):
    body = ok(data, request_id=deps.request_id(), message="accepted")
    resp = jsonify(body)
    resp.status_code = 202
    task_id = str(data.get("task_id") or "")
    if task_id:
        resp.headers["Location"] = "/v1/task/%s" % task_id
    resp.headers["Retry-After"] = "1"
    return resp


def _async_accept(ctx: Any, idem: str):
    """校验上传 → 建任务入队 → 202（检测由 worker 执行）。两个入口共用。"""
    upload = request.files.get("file") or (request.files.getlist("files")[0] if request.files.getlist("files") else None)
    if upload is None or not upload.filename:
        raise DGError("invalid_request", "未上传文件（字段 file）")
    ext = _ext(upload.filename)
    if ext not in IMAGE_EXT:
        raise DGError("unsupported_media", "不支持的图片扩展名: %s" % ext, details={"ext": ext})
    if request.form.get("content_type", "image") != "image":
        raise not_implemented(request.form.get("content_type"))
    data = pipeline.run_single_async(
        upload.read(), upload.filename, ctx.tenant_id, ctx.api_key_id,
        request.form.get("scene", "free"), deps.repo(), deps.cache(), deps.cfg(),
        deps.request_id(),
    )
    deps.audit(202)
    body = ok(data, request_id=deps.request_id(), message="accepted")
    if idem:
        deps.repo().idem_put(ctx.tenant_id, idem, body)
    return _accepted(data)


def _json_ok(data: Any, status: int = 200, message: str = "ok"):
    return jsonify(ok(data, request_id=deps.request_id(), message=message)), status


def _ext(name: str) -> str:
    return str(name or "").rsplit(".", 1)[-1].lower() if "." in str(name or "") else ""


@v1_bp.route("/client-error", methods=["POST"])
def client_error():
    """前端口径阻断/客户端错误上报（V2 I4/I8）：只记日志，不建任务、不存证。

    匿名可调（网关仅做限流）；载荷只取固定字段，避免把任意用户输入写进日志。
    """
    payload = request.get_json(silent=True) or {}
    kind = str(payload.get("kind") or "")[:64]
    claim = str(payload.get("claim") or "")[:64]
    path = str(payload.get("path") or "")[:200]
    _log.warning("client_error kind=%s claim=%s path=%s", kind, claim, path)
    return _json_ok(None, status=202)


def _read_upload(name: str = "file") -> tuple:
    files = request.files.getlist("files") or request.files.getlist("file")
    if not files:
        raise DGError("invalid_request", "未上传文件（字段 files/file）")
    return files


@v1_bp.route("/detect/image", methods=["POST"])
def detect_image():
    ctx = deps.authenticate()
    idem = (request.headers.get("Idempotency-Key") or "").strip()
    if idem:
        row = deps.repo().idem_get(ctx.tenant_id, idem)
        if row is not None:
            return _deprecate(jsonify(row.get("response_json") or {}))
    if flags.enabled("async_default", ctx.tenant_id):
        return _async_accept(ctx, idem)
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
    body = ok(data, request_id=deps.request_id(), message="ok")
    if idem:
        deps.repo().idem_put(ctx.tenant_id, idem, body)
    return _deprecate(jsonify(body))


@v1_bp.route("/detect/image/async", methods=["POST"])
def detect_image_async():
    """异步单图：202 + task_id，检测由 worker 执行（API 不再等 GPU）。"""
    ctx = deps.authenticate()
    idem = (request.headers.get("Idempotency-Key") or "").strip()
    if idem:
        row = deps.repo().idem_get(ctx.tenant_id, idem)
        if row is not None:
            return jsonify(row.get("response_json") or {})
    return _async_accept(ctx, idem)


@v1_bp.route("/detect/aigc", methods=["POST"])
def detect_aigc():
    """AIGC 判据族诊断端点（M3）：只回判据证据、不给结论，不建任务也不存证。

    与 `/detect/image` 的区别：不跑 CRAF/仲裁/存证链，供"只看生成判据"的体检用途。
    未标定判据仍 report_only；`generated.enabled=false` 时返回空证据而**不报错**。
    """
    deps.authenticate()
    import cv2  # 惰性导入：只此端点自行解码（其它路由由 pipeline 解码）
    import numpy as np

    from ..channels.generated import analyze_all, status as gen_status
    from ..orchestrator.craf import material_from_scene

    files = _read_upload()
    cap = int(deps.cfg().get("api.max_batch_files", 50))
    if len(files) > cap:
        raise DGError("batch_too_large", "单批最多 %d 个文件" % cap,
                      details={"count": len(files), "limit": cap})
    material = (request.form.get("material") or "").strip().lower()
    if material in ("", "auto"):
        material = material_from_scene(request.form.get("scene", "free"))
    if material not in ("natural", "document"):
        raise DGError("invalid_request", "material 只支持 auto/natural/document",
                      details={"material": material})
    cfg = deps.cfg()
    images = []
    for f in files:
        ext = _ext(f.filename)
        if ext not in IMAGE_EXT:
            raise DGError("unsupported_media", "不支持的图片扩展名: %s" % ext, details={"ext": ext})
        img = cv2.imdecode(np.frombuffer(f.read(), np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise DGError("invalid_request", "图片解码失败: %s" % f.filename)
        t0 = time.perf_counter()
        timings: Dict[str, float] = {}
        outs = analyze_all(img, cfg, timings=timings, material=material)
        images.append({
            "filename": f.filename,
            "material": material,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "timings": timings,
            "evidence": [o.to_dict() for o in outs],
        })
    deps.audit(200)
    return _json_ok({
        "enabled": bool(gen_status(cfg)["enabled"]),
        "report_only": True,
        "material": material,
        "capabilities": gen_status(cfg),
        "images": images,
        "note": "判据只产证据：未标定判据 report_only，本端点不给结论；"
                "spectral 为单向（低分=无意见，不等于真实）",
    })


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
        request_id=deps.request_id(),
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


@v1_bp.route("/task/<task_id>", methods=["GET"])
def get_task(task_id: str):
    ctx = deps.authenticate()
    row = visible_task(deps.repo(), ctx, task_id)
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
    prov = (report.get("report_json") or {}).get("provenance") or {}
    meta = prov.get("metadata") or {}
    hints = meta.get("ai_generator_hints") or []
    prov_rows = "".join(
        "<tr><td>%s</td><td class=mono>%s</td></tr>" % (label, value)
        for label, value in (
            ("文件 SHA-256", (prov.get("file") or {}).get("sha256", "")),
            ("感知哈希 phash64", (prov.get("fingerprint") or {}).get("phash64") or "未提取"),
            ("C2PA / JUMBF", "检测到（未验签）" if meta.get("c2pa_present") else "未检测到"),
            ("EXIF", "存在" if meta.get("exif_present") else "缺失（不代表伪造）"),
            ("AI 生成器线索", "、".join(hints) if hints else "无"),
        )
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
        "<h2>内容溯源</h2><table>%s</table>"
        "<p style=color:#666>来源线索可被改写或剥离；C2PA 只探测存在、未验签；phash 仅本租户内比对，"
        "不构成真伪结论。本报告由 DG 系统生成；哈希可用 sha256 外部复核。</p></html>"
        % (
            report.get("report_id", ""),
            report.get("verdict", ""),
            report.get("confidence", ""),
            report.get("tampered_ratio", ""),
            report.get("report_sha256", ""),
            rows,
            prov_rows,
        )
    )


@v1_bp.route("/report/<report_id>", methods=["GET"])
def get_report(report_id: str):
    ctx = deps.authenticate()
    row = visible_report(deps.repo(), ctx, report_id)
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


@v1_bp.route("/reports", methods=["GET"])
def list_reports():
    """P2：报告列表（读投影表，不解析 report_json）。"""
    ctx = deps.authenticate()
    limit = min(200, max(1, int(request.args.get("limit", 50) or 50)))
    verdict = (request.args.get("verdict") or "").strip() or None
    rows = deps.repo().list_report_projection(ctx.tenant_id, limit=limit, verdict=verdict)
    deps.audit(200)
    return _json_ok({"items": rows, "count": len(rows)})


@v1_bp.route("/bundles/<task_id>", methods=["GET"])
def get_bundle(task_id: str):
    """P1：证据包（自包含，可离线复验；不含内部路径与密钥）。"""
    deps.authenticate()
    bundle = bundle_mod.build(deps.repo(), task_id)
    if bundle is None:
        raise DGError("not_found", "证据包不存在: %s" % task_id)
    deps.audit(200)
    return jsonify(bundle)


@v1_bp.route("/bundles/<task_id>/verify", methods=["POST"])
def verify_bundle_endpoint(task_id: str):
    """P1：在线复验（离线请用 scripts/dg_verify.py）。"""
    deps.authenticate()
    bundle = bundle_mod.build(deps.repo(), task_id)
    if bundle is None:
        raise DGError("not_found", "证据包不存在: %s" % task_id)
    status, reasons = verify_bundle(bundle)
    deps.audit(200)
    return jsonify({"task_id": str(task_id), "status": status, "reasons": reasons})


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
    visible_report(deps.repo(), ctx, report_id)
    for key in ("contact_method", "contact_info", "reason"):
        if not body.get(key):
            raise DGError("invalid_request", "缺少 %s" % key)
    saved = deps.repo().add_objection({
        "report_id": report_id,
        "contact_method": str(body.get("contact_method"))[:32],
        "contact_info": str(body.get("contact_info"))[:128],
        "reason": str(body.get("reason"))[:2000],
    })
    deps.audit(201)
    return _json_ok(saved, status=201)


def _objection_out(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "objection_id": row.get("objection_id"),
        "report_id": row.get("report_id"),
        "contact_method": row.get("contact_method"),
        "contact_info": row.get("contact_info"),
        "reason": row.get("reason"),
        "status": row.get("status"),
        "reply": row.get("reply"),
        "created_at": row.get("created_at"),
        "handled_at": row.get("handled_at"),
    }


@v1_bp.route("/objections", methods=["GET"])
def list_objections():
    ctx = deps.authenticate()
    limit = min(int(request.args.get("limit", 50) or 50), 200)
    rows = deps.repo().list_objections(
        ctx.tenant_id,
        report_id=request.args.get("report_id") or None,
        status=request.args.get("status") or None,
        limit=limit,
    )
    items = [_objection_out(row) for row in rows]
    deps.audit(200)
    return _json_ok({"items": items, "total": len(items)})


@v1_bp.route("/objection/<objection_id>", methods=["GET"])
def get_objection(objection_id: str):
    ctx = deps.authenticate()
    row = deps.repo().get_objection(objection_id)
    if row is None:
        raise DGError("not_found", "异议不存在: %s" % objection_id)
    visible_report(deps.repo(), ctx, row.get("report_id"))
    deps.audit(200)
    return _json_ok(_objection_out(row))


@v1_bp.route("/objection/<objection_id>", methods=["POST"])
def handle_objection(objection_id: str):
    """处理异议：admin 才能改状态；pending -> processing -> completed，completed 必须有 reply。"""
    from ..auth.guard import require_role

    ctx = deps.authenticate()
    require_role(ctx, "admin")
    row = deps.repo().get_objection(objection_id)
    if row is None:
        raise DGError("not_found", "异议不存在: %s" % objection_id)
    visible_report(deps.repo(), ctx, row.get("report_id"))
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    status = str(body.get("status") or "").strip()
    reply = body.get("reply")
    current = str(row.get("status") or "pending")
    if status not in ("processing", "completed"):
        raise DGError("invalid_request", "status 只支持 processing/completed")
    if status == "processing" and current != "pending":
        raise DGError("conflict", "只有 pending 异议可转 processing（当前 %s）" % current)
    if status == "completed":
        if current not in ("pending", "processing"):
            raise DGError("conflict", "该异议已处理（当前 %s）" % current)
        if not str(reply or "").strip():
            raise DGError("invalid_request", "完成异议需在 reply 给出结论")
    updated = deps.repo().update_objection(objection_id, {"status": status, "reply": reply},
                                           expected_status=current)
    if updated is None:
        raise DGError("conflict", "异议状态已被他人改动，请刷新后重试")
    deps.audit(200)
    return _json_ok(_objection_out(updated))


@v1_bp.route("/trace", methods=["POST"])
def trace_content():
    """内容溯源：来源线索 + 内容指纹 + 本租户跨提交比对（不判真伪）。"""
    from ..evidence import provenance

    ctx = deps.authenticate()
    files = request.files.getlist("files") or request.files.getlist("file")
    if not files or not files[0].filename:
        raise DGError("invalid_request", "未上传文件（字段 file）")
    upload = files[0]
    prov = provenance.extract(upload.read(), upload.filename)
    sha = str(prov["file"]["sha256"])
    phash = prov["fingerprint"].get("phash64")
    repo = deps.repo()
    same = []
    for row in repo.find_tasks_by_sha256(ctx.tenant_id, sha, limit=50):
        report = repo.get_report_by_task(row["task_id"])
        same.append({"task_id": row.get("task_id"), "report_id": report.get("report_id") if report else None,
                     "created_at": row.get("created_at"), "content_type": row.get("content_type")})
    near = []
    if phash:
        # shortcut: 近重复只在近期 500 条任务内比对；量级上来后换带索引的指纹表
        for row in repo.list_tasks(ctx.tenant_id, limit=500):
            meta = row.get("metrics_json") or {}
            node = meta.get("provenance") if isinstance(meta, dict) else None
            fp = (node or {}).get("fingerprint") or node or {}
            other = fp.get("phash64")
            if not other:
                continue
            distance = provenance.hamming(phash, other)
            if distance <= 8:
                near.append({"task_id": row.get("task_id"), "sha256": row.get("sha256"),
                             "hamming": distance, "created_at": row.get("created_at")})
    near.sort(key=lambda item: item["hamming"])
    deps.audit(200)
    return _json_ok({
        "provenance": prov,
        "same_sha256": same,
        "near_duplicate": near[:20],
        "note": "来源线索与内容指纹：C2PA 仅探测存在未验签；近似比对仅限本租户近期任务，"
                "不等于传播链，不构成真伪结论",
    })
