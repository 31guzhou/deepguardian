"""证据落盘（B，契约 4.6 / 方案 3.4-3.5 / 5.1）：写 PNG 并返回 URL/尺寸/字节/哈希。

路径：<app.evidence_dir>/<task_id>/<name>.png；URL：/evidence/<task_id>/<name>.png（网关静态代理）。
颜色约定：compose 输出为 RGB；dgcommon.imaging.write_png 内部按 BGR 语义编码
（有 cv2 时直接 imencode，无 cv2 时翻转成 RGB 再交 PIL），因此本模块统一先把 RGB 翻成
BGR 再落盘，保证两条实现路径写出的 PNG 颜色一致。
安全：task_id 与文件名只允许 [A-Za-z0-9._-]，防 ../ 路径穿越（契约第 5 节 path_traversal）。
顶层只依赖标准库 / numpy / dgcommon。
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Dict, Mapping

import numpy as np

from ..dgcommon import imaging
from ..dgcommon.errors import DGError

__all__ = ["save", "evidence_dir_for", "url_for"]

_SAFE_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def _cfg_get(cfg: Any, dotted: str, default: Any = None) -> Any:
    if cfg is None:
        return default
    getter = getattr(cfg, "get", None)
    if callable(getter):
        try:
            value = getter(dotted, default)
        except TypeError:
            value = getter(dotted)
        return default if value is None else value
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return default if node is None else node


def _cfg_root(cfg: Any) -> Any:
    root = getattr(cfg, "root", None)
    if root:
        return Path(str(root))
    raw = _cfg_get(cfg, "root", None)
    return Path(str(raw)) if raw else None


def evidence_dir_for(cfg: Any) -> Path:
    """证据根目录：优先 app.evidence_dir，否则 <app.data_dir>/evidence。"""
    configured = _cfg_get(cfg, "app.evidence_dir", None)
    if configured:
        path = Path(str(configured)).expanduser()
    else:
        data_dir = _cfg_get(cfg, "app.data_dir", "var")
        path = Path(str(data_dir)).expanduser() / "evidence"
    if not path.is_absolute():
        root = _cfg_root(cfg)
        if root is not None:
            path = root / path
    return path


def url_for(task_id: str, name: str) -> str:
    return "/evidence/%s/%s.png" % (task_id, name)


def _check_token(value: str, field: str) -> str:
    text = str(value or "")
    if not _SAFE_TOKEN.match(text) or ".." in text:
        raise DGError("path_traversal", "非法 %s: %r" % (field, value),
                      details={"field": field})
    return text


def save(task_id: str, images: Mapping[str, np.ndarray], cfg: Any) -> Dict[str, Dict[str, Any]]:
    """把六件套写成 PNG（契约 4.6）。

    返回 {name: {url, w, h, bytes, sha256}}；images 的值按 RGB uint8 处理
    （2 通道单通道图原样写，3 通道图先 RGB->BGR 再交给 imaging.write_png）。
    """
    if not isinstance(images, Mapping) or not images:
        raise DGError("invalid_request", "images 为空，无可落盘证据")
    safe_task = _check_token(task_id, "task_id")
    folder = evidence_dir_for(cfg) / safe_task
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise DGError("internal_error", "证据目录创建失败: %s" % exc)
    result: Dict[str, Dict[str, Any]] = {}
    for name in sorted(images.keys()):
        safe_name = _check_token(name, "evidence_name")
        array = np.asarray(images[name])
        if array.dtype != np.uint8:
            array = np.clip(np.nan_to_num(array.astype(np.float32)), 0, 255).astype(np.uint8)
        if array.ndim == 3 and array.shape[2] == 4:
            array = array[:, :, :3]
        if array.ndim not in (2, 3):
            raise DGError("internal_error", "证据 %s 维度非法: %s" % (name, array.shape))
        height, width = int(array.shape[0]), int(array.shape[1])
        payload = array
        if array.ndim == 3:
            payload = np.ascontiguousarray(array[:, :, ::-1])  # RGB -> BGR（write_png 语义）
        path = folder / (safe_name + ".png")
        try:
            written = imaging.write_png(str(path), payload)
        except Exception as exc:  # noqa: BLE001
            raise DGError("internal_error", "证据写盘失败 %s: %s" % (path, exc))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result[name] = {
            "url": url_for(safe_task, safe_name),
            "w": width,
            "h": height,
            "bytes": int(written),
            "sha256": digest,
        }
    return result
