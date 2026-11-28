"""多模态检测的请求解析（/v1 与 /internal 共用；A 线基线智能体入口）。

只做：读参数/文件 -> 校验扩展名与体积 -> 返回 parse 结果；
执行与落库由 pipeline.run_multimodal 负责（task/report/存证链与图像同形）。
鉴权与审计由调用方蓝图负责（/v1 用 deps.authenticate，/internal 用 _ctx）。
"""
from __future__ import annotations

from typing import Any, Dict

from flask import request

from ..dgcommon.errors import DGError
from . import deps

__all__ = ["VIDEO_EXT", "AUDIO_EXT", "IMAGE_EXT", "handle"]

IMAGE_EXT = {"jpg", "jpeg", "png", "bmp", "webp", "tif", "tiff"}
VIDEO_EXT = {"mp4", "avi", "mov", "mkv", "webm", "m4v"}
AUDIO_EXT = {"wav"}


def _ext(name: str) -> str:
    text = str(name or "")
    return text.rsplit(".", 1)[-1].lower() if "." in text else ""


def _upload(field: str = "file"):
    files = request.files.getlist(field) or request.files.getlist("files")
    if not files:
        raise DGError("invalid_request", "未上传文件（字段 file）")
    upload = files[0]
    if not upload.filename:
        raise DGError("invalid_request", "上传文件缺少文件名")
    return upload


def _blob(upload, limit: int, label: str) -> bytes:
    blob = upload.read()
    if limit > 0 and len(blob) > limit:
        raise DGError("payload_too_large", "%s 超过 %d 字节" % (label, limit))
    return blob


def parse(content_type: str) -> Dict[str, Any]:
    """按模态解析请求，返回 run_multimodal 所需字段。异常统一 DGError。"""
    cfg = deps.cfg()
    ct = str(content_type or "").lower()
    scene = request.form.get("scene") or "free"
    if ct == "text":
        body = request.get_json(silent=True) or {}
        text = request.form.get("text") or body.get("text")
        if not text:
            raise DGError("invalid_request", "缺少 text")
        limit = int(cfg.get("api.max_text_chars", 10000))
        if len(str(text)) > limit:
            raise DGError("invalid_request", "文本超过 %d 字符" % limit)
        scene = body.get("scene") or scene
        raw = str(text)
        return {"content_type": "text", "payload": raw, "blob": raw.encode("utf-8"),
                "filename": "text.txt", "scene": scene}

    upload = _upload()
    ext = _ext(upload.filename)
    name = upload.filename
    if ct == "video":
        if ext not in VIDEO_EXT:
            raise DGError("unsupported_media", "不支持的视频扩展名: %s" % ext, details={"ext": ext})
        blob = _blob(upload, int(cfg.get("api.max_video_bytes", 209715200)), "视频")
        return {"content_type": "video", "blob": blob, "filename": name, "scene": scene,
                "payload": {"bytes": blob, "filename": name, "scene": scene}}
    if ct == "audio":
        if ext not in AUDIO_EXT:
            raise DGError("unsupported_media", "音频仅支持 WAV（无 ffmpeg，mp3 请先转 WAV）", details={"ext": ext})
        blob = _blob(upload, int(cfg.get("api.max_audio_bytes", 52428800)), "音频")
        return {"content_type": "audio", "blob": blob, "filename": name, "scene": scene,
                "payload": {"bytes": blob, "filename": name}}
    if ct == "deepfake":
        if ext not in IMAGE_EXT:
            raise DGError("unsupported_media", "不支持的图片扩展名: %s" % ext, details={"ext": ext})
        blob = _blob(upload, int(cfg.get("api.max_image_bytes", 10485760)), "图片")
        return {"content_type": "deepfake", "blob": blob, "filename": name, "scene": scene,
                "payload": {"bytes": blob, "filename": name}}
    raise DGError("unsupported_media", "未知模态: %s" % content_type)
