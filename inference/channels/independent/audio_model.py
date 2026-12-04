"""音频伪造独立源：wav2vec2 语音反欺骗分类（WWWxp/wav2vec2_spoof_dection1，Apache-2.0）。

独立性：只吃原始波形（16 kHz 单声道），与 `agents/audio.py` 的相似矩阵启发式**算法不同、实现不同**。
权重目录须含 `config.json` + `pytorch_model.bin` + `preprocessor_config.json`。
"""
from __future__ import annotations

import io
import wave
from typing import Any, Dict, Optional, Tuple

import numpy as np

from ...dgcommon.errors import DGError

__all__ = ["detect", "predict", "unload", "read_wav"]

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
    path = str(_get(cfg, "independent.audio.weights", "") or "")
    if not path or not __import__("os").path.exists(path):
        raise DGError("detector_unavailable", "音频伪造权重缺失：independent.audio.weights=%s" % path,
                      details={"weights": path})
    device = _device(cfg)
    key = (path, device)
    if key in _MODEL_CACHE:
        return _MODEL_CACHE[key]
    try:
        import torch
        from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForSequenceClassification

        net = Wav2Vec2ForSequenceClassification.from_pretrained(path, local_files_only=True)
        fe = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
        net.eval()
        net.to(device)
    except Exception as exc:  # noqa: BLE001
        raise DGError("detector_unavailable", "音频伪造模型加载失败：%s" % exc,
                      details={"weights": path})
    _MODEL_CACHE[key] = (net, fe, device)
    return _MODEL_CACHE[key]


def unload() -> None:
    _MODEL_CACHE.clear()


def read_wav(blob: bytes) -> Tuple[np.ndarray, int]:
    """WAV bytes → (float32 [-1,1] 单声道, sr)；不是 WAV PCM 抛 unsupported_media。"""
    try:
        with wave.open(io.BytesIO(blob), "rb") as fh:
            channels = fh.getnchannels()
            width = fh.getsampwidth()
            rate = fh.getframerate()
            raw = fh.readframes(fh.getnframes())
    except Exception as exc:  # noqa: BLE001
        raise DGError("unsupported_media", "音频仅支持 WAV PCM：%s" % exc)
    if width == 2:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif width == 1:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 4:
        x = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise DGError("unsupported_media", "不支持的 WAV 采样位宽: %d" % (width * 8))
    if channels and channels > 1:
        x = x.reshape(-1, channels).mean(axis=1)
    return x.astype(np.float32), int(rate)


def _resample(x: np.ndarray, sr: int, target: int = 16000) -> np.ndarray:
    if sr == target or x.size == 0:
        return x
    n = int(round(x.size * target / float(sr)))
    if n <= 1:
        return x
    idx = np.linspace(0, x.size - 1, n)
    return np.interp(idx, np.arange(x.size), x).astype(np.float32)


def predict(blob: bytes, cfg: Any) -> Dict[str, Any]:
    """波形 → spoof 概率；过短 → undetermined（不猜）。"""
    import torch

    x, sr = read_wav(blob)
    max_s = float(_get(cfg, "independent.audio.max_seconds", 20.0))
    if x.size and sr:
        x = x[: int(max_s * sr)]
    x = _resample(x, sr, 16000)
    min_s = float(_get(cfg, "independent.audio.min_seconds", 1.0))
    if x.size < int(min_s * 16000):
        return {"status": "undetermined", "score": None,
                "metrics": {"seconds": round(x.size / 16000.0, 3), "sr": sr},
                "notes": ["音频短于 %.1f s，不足以判合成语音" % min_s]}
    net, fe, device = _load(cfg)
    inputs = fe(x, sampling_rate=16000, return_tensors="pt", padding=True)
    with torch.no_grad():
        logits = net(inputs.input_values.to(device)).logits.float()
        probs = torch.softmax(logits, dim=-1)[0]
    spoof_p = float(probs[1].item())  # id2label: 0=bonafide, 1=spoof
    return {"status": "ok", "score": spoof_p,
            "metrics": {"seconds": round(x.size / 16000.0, 3), "sr": sr,
                        "p_spoof": round(spoof_p, 6), "p_bonafide": round(float(probs[0].item()), 6),
                        "model": "wav2vec2_spoof", "device": device},
            "notes": ["wav2vec2 语音反欺骗前向（id2label: 0=bonafide,1=spoof）；阈值未标定（calibrated=false）",
                      "只判合成语音；不含环境音/音乐判断；超长音频截断到 %.0f s" % max_s]}


def detect(payload: Dict[str, Any], cfg: Any) -> Dict[str, Any]:
    blob = (payload or {}).get("bytes") or b""
    if not blob:
        raise DGError("invalid_request", "未收到音频数据")
    return predict(blob, cfg)
