"""图像解码 / 编码 / 缩放（优先 cv2，无 cv2 时退回 PIL）。

设计：本模块在 import 时不加载 cv2，避免在无 OpenCV 的环境 import 失败；
调用时才按需加载。PIL 为兜底（本机已装 Pillow）。
"""
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np

__all__ = ["have_cv2", "decode_bytes", "decode_file", "to_rgb8", "resize", "encode_png", "write_png", "read_image"]


def have_cv2() -> bool:
    try:
        import cv2  # noqa: F401

        return True
    except Exception:
        return False


def decode_bytes(data: bytes) -> Tuple[np.ndarray, bool]:
    """解码为 BGR uint8 HxWx3；返回 (image, color_converted)。

    无 cv2 时用 PIL，返回 RGB 顺序但会转成 BGR，保证下游一致。
    """
    if have_cv2():
        import cv2

        arr = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
        if arr is None:
            raise ValueError("image decode failed")
        return arr, False
    from io import BytesIO

    from PIL import Image

    img = Image.open(BytesIO(data))
    converted = img.mode != "RGB"
    img = img.convert("RGB")
    rgb = np.asarray(img, dtype=np.uint8)
    return rgb[:, :, ::-1].copy(), converted


def decode_file(path: str) -> Tuple[np.ndarray, bool]:
    with open(path, "rb") as fh:
        return decode_bytes(fh.read())


def read_image(path: str) -> np.ndarray:
    return decode_file(path)[0]


def to_rgb8(img: np.ndarray, color_converted: bool = False) -> Tuple[np.ndarray, bool]:
    """保证输出 RGB uint8 HxWx3；BGR 输入转 RGB。"""
    if img.ndim == 2:
        img = np.stack([img] * 3, axis=-1)
        color_converted = True
    if img.shape[2] == 4:
        img = img[:, :, :3]
        color_converted = True
    if img.dtype != np.uint8:
        img = np.clip(img, 0, 255).astype(np.uint8)
        color_converted = True
    return img, color_converted


def resize(img: np.ndarray, size: Tuple[int, int]) -> np.ndarray:
    """size=(w, h)。优先 cv2.INTER_LINEAR，无 cv2 用 PIL BILINEAR。"""
    if have_cv2():
        import cv2

        return cv2.resize(img, size, interpolation=cv2.INTER_LINEAR)
    from PIL import Image

    w, h = int(size[0]), int(size[1])
    out = Image.fromarray(img).resize((w, h), Image.BILINEAR)
    return np.asarray(out)


def encode_png(img: np.ndarray) -> bytes:
    if have_cv2():
        import cv2

        ok, buf = cv2.imencode(".png", img)
        if not ok:
            raise ValueError("png encode failed")
        return buf.tobytes()
    from io import BytesIO

    from PIL import Image

    arr = img
    if arr.ndim == 3 and arr.shape[2] == 3:
        arr = arr[:, :, ::-1]
    buf = BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def write_png(path: str, img: np.ndarray) -> int:
    data = encode_png(img)
    with open(path, "wb") as fh:
        fh.write(data)
    return len(data)
