"""内容溯源证据（来源线索 + 内容指纹），只产证据、不判真伪。

- 元数据线索：EXIF/XMP/PNG-text 中的相机、软件、AI 生成器标记；C2PA/JUMBF 仅探测存在，**不验签**；
- 内容指纹：64 位感知哈希（DCT）+ 文件 SHA-256，用于同租户内跨提交近似比对；
- 边界：本模块回答“这份内容看起来由什么产生、以前是否见过近似件”，不回答“是否伪造”；
  没有 C2PA 验签、没有水印提取、没有传播链（那需要外部平台配合）。
"""
from __future__ import annotations

import hashlib
import io
import re
import struct
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

__all__ = ["extract", "phash64", "hamming", "NOTE"]

NOTE = ("来源线索与内容指纹：元数据可为空、可被改写，C2PA 仅探测存在未验签；"
        "phash 仅在本租户近期任务内比对，不等于传播链；均不得作为真伪结论")

_AI_HINTS = (
    "dall-e", "dall·e", "midjourney", "stable diffusion", "stablediffusion", "comfyui",
    "automatic1111", "a1111", "novelai", "firefly", "adobe firefly", "flux", "sdxl",
    "runway", "pika", "sora", "imagen", "grok", "leonardo.ai", "playground ai",
)

_XMP_RE = re.compile(r"<x:xmpmeta|<xmpmeta|xpacket", re.I)
_AI_RE = re.compile("|".join(re.escape(h) for h in _AI_HINTS), re.I)


def phash64(blob: bytes) -> Optional[str]:
    """64 位感知哈希（32x32 灰度 → 2D DCT 低频 8x8 → 与中位数比较）。解码失败返回 None。"""
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(blob)).convert("L").resize((32, 32), Image.BILINEAR)
        arr = np.asarray(img, dtype=np.float64)
    except Exception:  # noqa: BLE001 - 解码失败只是缺指纹，不阻断主流程
        return None
    n = 32
    k = np.arange(n, dtype=np.float64)
    cos = np.cos(np.pi * (2 * k[None, :] + 1) * k[:, None] / (2.0 * n))
    dct = cos.T @ arr @ cos
    low = dct[:8, :8].flatten()
    med = float(np.median(low[1:]))
    bits = 0
    for value in low:
        bits = (bits << 1) | (1 if value > med else 0)
    return "%016x" % bits


def hamming(a: str, b: str) -> int:
    """两个 16 位十六进制感知哈希的汉明距离；非法输入返回 64（视为不相似）。"""
    try:
        return bin(int(str(a), 16) ^ int(str(b), 16)).count("1")
    except (TypeError, ValueError):
        return 64


def _tiff_tags(tiff: bytes) -> Dict[str, str]:
    """最小 TIFF 解析：只取 IFD0 的 Make/Model/Software/DateTime/Artist。"""
    out: Dict[str, str] = {}
    if len(tiff) < 8:
        return out
    endian = "<" if tiff[:2] == b"II" else ">" if tiff[:2] == b"MM" else None
    if endian is None:
        return out
    try:
        offset = struct.unpack(endian + "I", tiff[4:8])[0]
        if offset + 2 > len(tiff):
            return out
        count = struct.unpack(endian + "H", tiff[offset:offset + 2])[0]
        names = {0x010F: "make", 0x0110: "model", 0x0131: "software",
                 0x0132: "datetime", 0x013B: "artist"}
        for i in range(min(count, 64)):
            base = offset + 2 + i * 12
            if base + 12 > len(tiff):
                break
            tag, typ, cnt = struct.unpack(endian + "HHI", tiff[base:base + 8])
            if tag not in names or typ not in (2, 1):
                continue
            size = cnt if typ == 1 else cnt
            if size <= 4:
                raw = tiff[base + 8:base + 8 + size]
            else:
                voff = struct.unpack(endian + "I", tiff[base + 8:base + 12])[0]
                raw = tiff[voff:voff + size] if voff + size <= len(tiff) else b""
            text = raw.decode("utf-8", "replace").strip("\x00").strip()
            if text:
                out[names[tag]] = text[:128]
    except (struct.error, IndexError):
        pass
    return out


def _segments(blob: bytes) -> List[Tuple[str, bytes]]:
    """JPEG 段扫描（APP0-APP15）；PNG 单独处理。"""
    segs: List[Tuple[str, bytes]] = []
    if blob[:2] != b"\xff\xd8":
        return segs
    pos = 2
    while pos + 4 <= len(blob) and len(segs) < 256:
        if blob[pos] != 0xFF:
            break
        marker = blob[pos + 1]
        if marker in (0xD8, 0xD9):
            pos += 2
            continue
        if marker == 0xDA:  # SOS 之后是压缩数据，不再扫描
            break
        length = struct.unpack(">H", blob[pos + 2:pos + 4])[0]
        if length < 2 or pos + 2 + length > len(blob):
            break
        segs.append(("APP%d" % (marker - 0xE0) if 0xE0 <= marker <= 0xEF else "M%d" % marker,
                     blob[pos + 4:pos + 2 + length]))
        pos += 2 + length
    return segs


def _png_chunks(blob: bytes) -> Dict[str, List[bytes]]:
    out: Dict[str, List[bytes]] = {}
    if blob[:8] != b"\x89PNG\r\n\x1a\n":
        return out
    pos = 8
    while pos + 12 <= len(blob) and sum(len(v) for v in out.values()) < 64:
        length = struct.unpack(">I", blob[pos:pos + 4])[0]
        ctype = blob[pos + 4:pos + 8].decode("latin-1")
        if pos + 12 + length > len(blob):
            break
        out.setdefault(ctype, []).append(blob[pos + 8:pos + 8 + length][:65536])
        pos += 12 + length
    return out


def extract(blob: bytes, filename: str = "") -> Dict[str, Any]:
    """提取来源线索与内容指纹；任何解析失败都降级为字段缺失，不抛异常。"""
    raw = bytes(blob or b"")
    ext = str(filename or "").rsplit(".", 1)[-1].lower() if "." in str(filename or "") else ""
    segs = _segments(raw)
    chunks = _png_chunks(raw)

    exif = {}
    xmp_texts: List[str] = []
    c2pa_present = False
    c2pa_bytes = 0
    for name, payload in segs:
        if payload.startswith(b"Exif\x00\x00"):
            exif.update(_tiff_tags(payload[6:]))
        if payload.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
            xmp_texts.append(payload.split(b"\x00", 1)[-1][:65536].decode("utf-8", "replace"))
        if b"jumb" in payload[:16].lower() or b"c2pa" in payload[:16].lower():
            c2pa_present = True
            c2pa_bytes += len(payload)
    if "eXIf" in chunks:
        exif.update(_tiff_tags(chunks["eXIf"][0]))
    for ctype in ("iTXt", "tEXt", "zTXt"):
        for payload in chunks.get(ctype, []):
            text = payload.decode("utf-8", "replace")
            if _XMP_RE.search(text):
                xmp_texts.append(text)
            if "c2pa" in text.lower() or "jumb" in text.lower():
                c2pa_present = True
    for ctype in ("caBX", "c2pa"):
        if ctype in chunks:
            c2pa_present = True
            c2pa_bytes += sum(len(p) for p in chunks[ctype])

    joined = "\n".join(xmp_texts)
    hints = sorted({m.group(0).lower() for m in _AI_RE.finditer(joined)})
    if "c2pa" in joined.lower() or "jumb" in joined.lower():
        c2pa_present = True

    software = exif.get("software", "")
    if software and _AI_RE.search(software):
        hints = sorted(set(hints) | {m.group(0).lower() for m in _AI_RE.finditer(software)})

    prov: Dict[str, Any] = {
        "version": 1,
        "file": {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "ext": ext},
        "metadata": {
            "exif_present": bool(exif),
            "camera_make": exif.get("make"),
            "camera_model": exif.get("model"),
            "software": software or None,
            "datetime": exif.get("datetime"),
            "xmp_present": bool(xmp_texts),
            "c2pa_present": bool(c2pa_present),
            "c2pa_bytes": int(c2pa_bytes),
            "ai_generator_hints": hints,
        },
        "fingerprint": {"phash64": phash64(raw), "algo": "dct64-median"},
        "note": NOTE,
    }
    return prov