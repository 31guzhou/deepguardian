"""深度伪造基线智能体：肤色人脸候选 + 经典图像取证特征。

方法（无深度学习模型、无 OpenCV Haar 级联可用）：
1) YCrCb 肤色阈值 + 形态学 + 最大连通域 -> 人脸候选框；
2) 候选区高通残差能量比（换脸融合常偏平滑）、8×8 JPEG 块边界强度比（二次压缩痕迹）、
   色度高频占比（颜色不一致）；三者归一化为证据强度。
边界：不是 deepfake 模型，也未做身份/时序一致性；判定为 undetermined/real/suspicious/fake 均属
启发式，阈值未标定（calibrated=false）。
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

import numpy as np

from ..dgcommon import imaging
from ..dgcommon.errors import DGError
from . import common

__all__ = ["detect"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _face_candidates(cv2: Any, bgr: np.ndarray, cfg: Any) -> List[Tuple[int, int, int, int, float]]:
    """返回 [(x,y,w,h,fill_ratio)]；肤色阈值 + 形态学 + 连通域。"""
    ycrcb = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    cr = ycrcb[:, :, 1]
    cb = ycrcb[:, :, 2]
    mask = ((cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    min_area = int(_get(cfg, "multimodal.deepfake.min_face_px", 48)) ** 2
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    out: List[Tuple[int, int, int, int, float]] = []
    for label in range(1, int(count)):
        x, y, w, h, area = (int(stats[label, k]) for k in range(5))
        if area < min_area or h <= 0 or w <= 0:
            continue
        aspect = w / float(h)
        fill = area / float(w * h)
        if not (0.5 <= aspect <= 2.4) or fill < 0.45:
            continue
        out.append((x, y, w, h, float(fill)))
    out.sort(key=lambda item: item[2] * item[3], reverse=True)
    return out[:3]


def _block_ratio(gray: np.ndarray) -> float:
    """8×8 块边界梯度均值 / 块内梯度均值；JPEG 二次压缩常偏离 1。"""
    h, w = gray.shape[:2]
    yy = h // 8 * 8
    xx = w // 8 * 8
    if yy < 16 or xx < 16:
        return 1.0
    g = gray[:yy, :xx].astype(np.float64)
    col = np.abs(np.diff(g, axis=1)).mean(axis=0)
    row = np.abs(np.diff(g, axis=0)).mean(axis=1)

    def _ratio(values: np.ndarray) -> float:
        boundary = values[7::8].mean() if values[7::8].size else 0.0
        interior_idx = np.setdiff1d(np.arange(values.size), np.arange(7, values.size, 8))
        interior = values[interior_idx].mean() if interior_idx.size else 0.0
        return float(boundary / (interior + 1e-9))

    return (_ratio(col) + _ratio(row)) / 2.0


def _forensics(cv2: Any, bgr: np.ndarray, box: Tuple[int, int, int, int], cfg: Any) -> Dict[str, float]:
    x, y, w, h = box
    crop = bgr[y:y + h, x:x + w]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).astype(np.float64)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    hf_face = float(lap.var()) / (float(gray.std()) ** 2 + 1e-6)
    full = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float64)
    full_lap = cv2.Laplacian(full, cv2.CV_64F)
    full_lap[y:y + h, x:x + w] = 0.0
    rest = full_lap[np.abs(full_lap) > 0]
    hf_bg = float(rest.var()) if rest.size else 0.0
    hf_ratio = hf_face / (hf_bg + 1e-6)
    block = _block_ratio(gray)
    ycrcb = cv2.cvtColor(crop, cv2.COLOR_BGR2YCrCb).astype(np.float64)
    y_ch = ycrcb[:, :, 0]
    cr = ycrcb[:, :, 1]
    cb = ycrcb[:, :, 2]
    y_hp = y_ch - cv2.GaussianBlur(y_ch, (0, 0), 2)
    cr_hp = cr - cv2.GaussianBlur(cr, (0, 0), 2)
    cb_hp = cb - cv2.GaussianBlur(cb, (0, 0), 2)
    chroma_ratio = (float(np.std(cr_hp)) + float(np.std(cb_hp))) / (2.0 * float(np.std(y_hp)) + 1e-6)
    hf_tol = float(_get(cfg, "multimodal.deepfake.hf_tolerance", 0.5))
    block_tol = float(_get(cfg, "multimodal.deepfake.block_tolerance", 0.35))
    chroma_tol = float(_get(cfg, "multimodal.deepfake.chroma_tolerance", 0.6))
    dev_hf = max(0.0, min(1.0, (1.0 - min(hf_ratio, 1.0)) / max(1e-9, hf_tol)))
    dev_block = max(0.0, min(1.0, abs(block - 1.0) / max(1e-9, block_tol)))
    dev_chroma = max(0.0, min(1.0, chroma_ratio / max(1e-9, chroma_tol)))
    return {
        "hf_ratio": hf_ratio,
        "hf_face": hf_face,
        "hf_bg": hf_bg,
        "block_ratio": block,
        "chroma_ratio": chroma_ratio,
        "dev_hf": dev_hf,
        "dev_block": dev_block,
        "dev_chroma": dev_chroma,
    }


def detect(payload: Dict[str, Any], cfg: Any) -> Dict[str, Any]:
    t0 = time.perf_counter()
    blob = (payload or {}).get("bytes") or b""
    if not blob:
        raise DGError("invalid_request", "未收到图像数据")
    max_bytes = int(_get(cfg, "api.max_image_bytes", 10485760))
    if len(blob) > max_bytes:
        raise DGError("image_too_large", "图片超过 %d 字节" % max_bytes)
    import cv2

    try:
        bgr, _ = imaging.decode_bytes(blob)
    except Exception as exc:  # noqa: BLE001
        raise DGError("invalid_image", "图像解码失败: %s" % exc)
    if bgr is None or bgr.size == 0:
        raise DGError("invalid_image", "图像为空")
    h, w = int(bgr.shape[0]), int(bgr.shape[1])
    faces = _face_candidates(cv2, bgr, cfg)
    notes = [
        "方法：肤色人脸候选 + 高通残差/8×8 块效应/色度高频三特征；不是 deepfake 模型，阈值未标定（待核查）",
        "未做人脸对齐、身份一致性、时序一致性；无 OpenCV Haar 级联可用（cv2 5.1 wheel 未带 xml）",
    ]
    metrics: Dict[str, Any] = {
        "method": "skin_face_forensics",
        "backend": "cv2+numpy",
        "faces": len(faces),
        "image": {"w": w, "h": h},
    }
    boxes: List[Dict[str, Any]] = []
    if not faces:
        items = [
            common.rationale("R-DF-FACE", "未检测到人脸候选区域（肤色阈值）"),
            common.rationale("R-DF-RULE", "判定为无法判定：不满足 deepfake 取证前提，不能当作 real"),
        ]
        return common.build_data(
            "deepfake",
            verdict="undetermined",
            is_tampered=False,
            score=0.0,
            tampered_ratio=0.0,
            metrics=metrics,
            rationale=items,
            notes=notes,
            timings={"total_ms": round((time.perf_counter() - t0) * 1000.0, 3)},
        )
    best = {"score": 0.0, "box": faces[0], "feat": {}}
    face_area = 0
    for box in faces:
        feat = _forensics(cv2, bgr, box[:4], cfg)
        score = max(feat["dev_hf"], feat["dev_block"], feat["dev_chroma"])
        face_area += int(box[2]) * int(box[3])
        if score > best["score"]:
            best = {"score": float(score), "box": box, "feat": feat}
    score = float(best["score"])
    if score >= 0.75:
        verdict = "fake"
    elif score >= 0.5:
        verdict = "suspicious"
    else:
        verdict = "real"
    face_ratio = min(1.0, face_area / float(max(1, h * w)))
    for box in faces:
        feat = _forensics(cv2, bgr, box[:4], cfg)
        face_score = max(feat["dev_hf"], feat["dev_block"], feat["dev_chroma"])
        boxes.append(
            {
                "x": round(box[0] / float(w), 6),
                "y": round(box[1] / float(h), 6),
                "w": round(box[2] / float(w), 6),
                "h": round(box[3] / float(h), 6),
                "score": round(float(face_score), 6),
            }
        )
    metrics.update(
        {
            "hf_ratio": round(best["feat"]["hf_ratio"], 6),
            "block_ratio": round(best["feat"]["block_ratio"], 6),
            "chroma_ratio": round(best["feat"]["chroma_ratio"], 6),
            "dev_hf": round(best["feat"]["dev_hf"], 6),
            "dev_block": round(best["feat"]["dev_block"], 6),
            "dev_chroma": round(best["feat"]["dev_chroma"], 6),
            "face_area_ratio": round(face_ratio, 6),
        }
    )
    items = [
        common.rationale("R-DF-FACE", "检测到 %d 个人脸候选；最大候选面积占比 %.4f" % (len(faces), face_ratio),
                         {"faces": len(faces)}),
        common.rationale("R-DF-FEAT", "高通比 %.3f、块边界比 %.3f、色度高占比 %.3f" % (
            metrics["hf_ratio"], metrics["block_ratio"], metrics["chroma_ratio"])),
        common.rationale("R-DF-RULE", "证据强度 %.3f -> %s（阈值 0.50/0.75，未标定）" % (
            score, {"fake": "篡改", "suspicious": "可疑", "real": "未发现异常"}[verdict])),
    ]
    timings = {"total_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    return common.build_data(
        "deepfake",
        verdict=verdict,
        is_tampered=verdict == "fake",
        score=score,
        tampered_ratio=face_ratio if verdict in ("fake", "suspicious") else 0.0,
        metrics=metrics,
        rationale=items,
        notes=notes,
        timings=timings,
        boxes=boxes,
    )
