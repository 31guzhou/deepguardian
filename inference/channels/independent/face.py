"""人脸伪造独立源：ViT 图像分类（agasta/virtus，MIT 许可）。

独立性：只吃人脸裁剪后的原始像素；裁剪框来自肤色候选，但**不读图像通道的分数/掩膜**。
权重目录须含 `config.json` + `model.safetensors` + `preprocessor_config.json`。
"""
from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np

from ...dgcommon.errors import DGError

__all__ = ["detect", "predict", "unload"]

_MODEL_CACHE: Dict[Tuple[str, str], Any] = {}


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _device(cfg: Any) -> str:
    want = str(_get(cfg, "independent.device", "auto") or "auto").lower()
    if want == "auto":
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    return want


def _load(cfg: Any) -> Any:
    path = str(_get(cfg, "independent.face.weights", "") or "")
    if not path or not __import__("os").path.exists(path):
        raise DGError("detector_unavailable", "人脸伪造权重缺失：independent.face.weights=%s" % path,
                      details={"weights": path})
    device = _device(cfg)
    key = (path, device)
    if key in _MODEL_CACHE:
        return _MODEL_CACHE[key]
    try:
        import torch
        from transformers import ViTForImageClassification

        net = ViTForImageClassification.from_pretrained(path, local_files_only=True)
        net.eval()
        net.to(device)
    except Exception as exc:  # noqa: BLE001  依赖缺失/权重损坏一律 detector_unavailable
        raise DGError("detector_unavailable", "人脸伪造模型加载失败：%s" % exc,
                      details={"weights": path})
    _MODEL_CACHE[key] = (net, device)
    return _MODEL_CACHE[key]


def unload() -> None:
    _MODEL_CACHE.clear()


def _crop(bgr: np.ndarray, cfg: Any) -> Tuple[np.ndarray, Dict[str, Any]]:
    """裁人脸；无人脸候选就退回整幅（并在 notes 注明，不假装检测过脸）。"""
    from ...dgcommon.face import face_candidates as _face_candidates

    import cv2

    min_px = int(_get(cfg, "independent.face.min_face_px", 48))
    margin = float(_get(cfg, "independent.face.crop_margin", 0.25))
    faces = _face_candidates(cv2, bgr, cfg)
    if not faces:
        h, w = bgr.shape[:2]
        side = min(h, w)
        y0, x0 = max(0, (h - side) // 2), max(0, (w - side) // 2)
        return bgr[y0:y0 + side, x0:x0 + side], {"face": False, "box_norm": [0.0, 0.0, 1.0, 1.0]}
    x, y, fw, fh, _ = faces[0]
    if max(int(fw), int(fh)) < min_px:
        return bgr, {"face": False, "box_norm": [0.0, 0.0, 1.0, 1.0], "why": "候选过小"}
    pad_x, pad_y = int(fw * margin), int(fh * margin)
    h, w = bgr.shape[:2]
    x0, y0 = max(0, x - pad_x), max(0, y - pad_y)
    x1, y1 = min(w, x + fw + pad_x), min(h, y + fh + pad_y)
    return bgr[y0:y1, x0:x1], {"face": True, "box_norm": [round(x0 / w, 4), round(y0 / h, 4),
                                                          round((x1 - x0) / w, 4), round((y1 - y0) / h, 4)]}


def predict(bgr: np.ndarray, cfg: Any) -> Dict[str, Any]:
    """对一帧/一张图给出人脸伪造概率；无人脸 → status=undetermined，不猜（也不加载权重）。"""
    crop, meta = _crop(bgr, cfg)
    require_face = bool(_get(cfg, "independent.face.require_face", True))
    if crop.size == 0:
        return {"status": "undetermined", "score": None, "metrics": meta, "notes": ["裁剪为空"]}
    if require_face and not meta.get("face"):
        return {"status": "undetermined", "score": None, "metrics": meta,
                "notes": ["无人脸候选：人脸模型不跑（require_face=true），不猜"]}
    import torch

    net, device = _load(cfg)
    import cv2

    rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
    rgb = cv2.resize(rgb, (224, 224), interpolation=cv2.INTER_AREA)
    arr = rgb.astype(np.float32) / 255.0
    arr = (arr - 0.5) / 0.5
    tensor = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0).to(device)
    with torch.no_grad():
        logits = net(pixel_values=tensor).logits.float()
        probs = torch.softmax(logits, dim=-1)[0]
    fake_p = float(probs[1].item())  # id2label: 0=Real, 1=Fake
    return {"status": "ok", "score": fake_p,
            "metrics": dict(meta, p_fake=round(fake_p, 6), p_real=round(float(probs[0].item()), 6),
                            model="virtus_vit_base", device=device),
            "notes": ["人脸伪造 ViT 前向（id2label: 0=Real,1=Fake）；阈值未标定（calibrated=false）",
                      "裁剪仅用肤色候选定位（不读图像通道分数）；无脸时退回整幅并在 metrics.face 注明"]}


def detect(payload: Dict[str, Any], cfg: Any) -> Dict[str, Any]:
    """字节入口（被调度中枢/智能体调用）：解码 → predict。"""
    import cv2

    blob = (payload or {}).get("bytes") or b""
    if not blob:
        raise DGError("invalid_request", "未收到图片数据")
    arr = cv2.imdecode(np.frombuffer(blob, dtype=np.uint8), cv2.IMREAD_COLOR)
    if arr is None:
        raise DGError("invalid_image", "图片无法解码")
    return predict(arr, cfg)


def predict_frames(frames: Any, cfg: Any) -> Dict[str, Any]:
    """视频帧序列 → 逐帧人脸伪造分，返回最强帧与均值（给视频路径复用）。"""
    scores = []
    for frame in frames:
        try:
            out = predict(frame, cfg)
        except DGError:
            raise
        if out.get("score") is not None:
            scores.append(float(out["score"]))
    if not scores:
        return {"status": "undetermined", "score": None, "metrics": {"frames": 0},
                "notes": ["所有帧都没有可用人脸证据"]}
    return {"status": "ok", "score": max(scores),
            "metrics": {"frames": len(scores), "max": round(max(scores), 6),
                        "mean": round(sum(scores) / len(scores), 6)},
            "notes": ["逐帧人脸伪造分取最大值；帧数 %d" % len(scores)]}
