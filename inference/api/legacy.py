"""现行资产兼容层（4.11 节）：/upload /uploads/<file> /detect /test 行为逐字保留。

/upload 只回 {"url": ...}，seg_<stem>.png 命名不变；异常保持原 JSON 风格 {"error": str}。
真实推理优先调用原仓库 infer.inference（不重写）；本机无 torch/cuda 时退化为
深度通道 soft 的 uint8 落盘（语义等同 th=0 的连续概率图），并在 X-DG-Backend 头标注。
"""
from __future__ import annotations

import os
import sys
import threading

from flask import Blueprint, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from ..dgcommon.errors import DGError
from ..dgcommon.logging import get_logger
from ..dgcommon.response import ok
from ..orchestrator.pipeline import run_upload_pro

__all__ = ["legacy_bp"]

legacy_bp = Blueprint("legacy", __name__)
_log = get_logger("api.legacy")
_INFER_LOCK = threading.Lock()

ALLOWED_EXTENSIONS = {
    "image": {"jpg", "jpeg", "png", "bmp"},
    "video": {"mp4", "mov", "avi"},
}


def _cfg():
    from flask import current_app

    return current_app.config["DG_CFG"]


def _upload_dir() -> str:
    path = _cfg().get("app.upload_dir")
    os.makedirs(path, exist_ok=True)
    return path


def _safe_filename(name: str) -> str:
    raw = str(name or "")
    if ".." in raw or "/" in raw or "\\" in raw or "\x00" in raw:
        raise DGError("path_traversal", "非法文件名（含路径分隔符或 ..）", details={"filename": raw})
    base = os.path.basename(raw)
    if not base or base in (".", ".."):
        raise DGError("path_traversal", "非法文件名", details={"filename": raw})
    return base


def _legacy_infer_image(file_path: str):
    """优先原仓库 infer.inference（torch+cv2 且 cuda 可用时）；失败返回 (None, reason)。"""
    try:
        from ..assets.legacy import legacy_root

        import cv2  # noqa: F401
        import torch  # noqa: F401

        root = legacy_root(_cfg())
        with _INFER_LOCK:
            old_cwd = os.getcwd()
            added = str(root) not in sys.path
            if added:
                sys.path.insert(0, str(root))
            try:
                os.chdir(str(root))
                import infer as legacy_infer  # 原仓库 infer.py，只读复用

                image = legacy_infer.inference(file_path)
                return image, "legacy_infer"
            finally:
                os.chdir(old_cwd)
    except Exception as exc:  # noqa: BLE001
        return None, "legacy_infer_unavailable: %s" % exc


def _stub_seg_image(file_path: str):
    """退化路径：用深度通道的 soft（stub 或 torch）生成 0-255 连续概率图。"""
    from ..channels.deep import get_channel
    from ..dgcommon import imaging

    bgr, _ = imaging.decode_file(file_path)
    channel = get_channel(_cfg())
    if not getattr(channel, "available", False):
        raise DGError("detector_unavailable", "深度通道不可用，且无 torch 环境可复用原 infer.py")
    ev = channel.infer(bgr)
    if ev.soft is None:
        raise DGError("detector_unavailable", "深度通道未返回 soft")
    import numpy as np
    from PIL import Image

    u8 = (np.clip(ev.soft, 0.0, 1.0) * 255.0).astype(np.uint8)
    return Image.fromarray(u8), "deep_soft_uint8"


@legacy_bp.route("/")
def home():
    try:
        from ..assets.legacy import legacy_root

        static_dir = legacy_root(_cfg()) / "static"
        if (static_dir / "index.html").exists():
            return send_from_directory(str(static_dir), "index.html")
    except Exception:  # noqa: BLE001
        pass
    return jsonify(
        {
            "service": "dg-inference",
            "message": "DG 推理服务运行中；页面在 app 前端（Vite）或网关 :8080",
            "legacy_routes": ["/upload", "/uploads/<file>", "/detect", "/test"],
        }
    )


@legacy_bp.route("/detect")
def detect_page():
    try:
        from ..assets.legacy import legacy_root

        static_dir = legacy_root(_cfg()) / "static"
        if (static_dir / "detect.html").exists():
            return send_from_directory(str(static_dir), "detect.html")
    except Exception:  # noqa: BLE001
        pass
    return jsonify({"error": "detect.html 不存在（原仓库 static/detect.html 缺失）"}), 404


@legacy_bp.route("/test")
def test_route():
    # 原 app.py:74-75 逐字保留
    return jsonify({"message": "后端运行正常"})


@legacy_bp.route("/upload", methods=["POST"])
def upload_file():
    """原 app.py:29-63 的行为：file + type -> 保存 -> 推理 -> seg_<stem>.png -> {url}。"""
    cfg = _cfg()
    try:
        if "file" not in request.files:
            return jsonify({"error": "未上传文件"}), 400
        file = request.files["file"]
        file_type = request.form.get("type", "image")
        if file.filename == "":
            return jsonify({"error": "无效文件名"}), 400
        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in ALLOWED_EXTENSIONS.get(file_type, set()):
            return jsonify({"error": "不支持的文件类型"}), 400
        if file_type == "video":
            # 视频 400 unsupported_media（P0 验收项；原实现会在推理阶段 500）
            raise DGError("unsupported_media", "本版本 /upload 不支持视频，请走 /v1/detect/video")

        filename = _safe_filename(file.filename)
        upload_dir = _upload_dir()
        file_path = os.path.join(upload_dir, filename)
        file.save(file_path)

        image, backend = _legacy_infer_image(file_path)
        if image is None:
            image, backend = _stub_seg_image(file_path)

        seg_filename = "seg_%s.png" % filename.rsplit(".", 1)[0]
        seg_path = os.path.join(upload_dir, seg_filename)
        image.save(seg_path)
        seg_url = "/uploads/%s" % seg_filename
        resp = jsonify({"url": seg_url})
        resp.headers["X-DG-Backend"] = backend
        return resp
    except DGError as exc:
        if exc.code == "unsupported_media":
            return jsonify({"error": "不支持的文件类型"}), 400
        return jsonify({"error": exc.detail or exc.message}), exc.status
    except HTTPException:
        raise  # 413/404 等交给 Flask 错误处理器，不被本视图吞成 500
    except Exception as exc:  # noqa: BLE001
        _log.exception("/upload failed: %s", exc)
        return jsonify({"error": str(exc)}), 500


@legacy_bp.route("/uploads/<path:filename>")
def uploaded_file(filename):
    safe = _safe_filename(filename)
    return send_from_directory(_upload_dir(), safe)


@legacy_bp.route("/upload_pro", methods=["POST"])
def upload_pro():
    """B03 3.5：一次请求并行双通道 + 一次 JSON 返回证据与仲裁结论。"""
    cfg = _cfg()
    try:
        if "file" not in request.files:
            raise DGError("invalid_request", "未上传文件（字段名 file）")
        file = request.files["file"]
        if not file.filename:
            raise DGError("invalid_request", "无效文件名")
        blob = file.read()
        scene = request.form.get("scene", "free")
        data = run_upload_pro(blob, file.filename, cfg, scene=scene)
        return jsonify(ok(data, message="ok"))
    except DGError as exc:
        from ..dgcommon.response import fail_from_error

        return jsonify(fail_from_error(exc)), exc.status
