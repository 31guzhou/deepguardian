"""音频基线智能体：WAV PCM 的重复段（copy-move）与拼接突变检测。

方法：短时傅里叶幅度谱 -> 帧间余弦相似矩阵；
- 重复段：扫描对角偏移 lag，找高相似对角带（同一段音频被复制到另一时间）；
- 拼接：对数能量一阶差分的稳健 z 分数。
只用 numpy 与标准库 wave；仅支持 WAV PCM（本机无 ffmpeg，mp3 需先转 WAV）。
阈值未标定（calibrated=false），输出是证据强度不是准确率。
"""
from __future__ import annotations

import io
import time
import wave
from typing import Any, Dict, Tuple

import numpy as np

from ..dgcommon.errors import DGError
from . import common

__all__ = ["detect"]

_DTYPES = {1: np.uint8, 2: np.int16, 4: np.int32}


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _decode_wav(blob: bytes, cfg: Any) -> Tuple[np.ndarray, int, int]:
    "返回 (mono float64 [-1,1], sample_rate, channels)；格式不支持抛 415。"
    try:
        with wave.open(io.BytesIO(blob), "rb") as wf:
            channels = int(wf.getnchannels())
            width = int(wf.getsampwidth())
            rate = int(wf.getframerate())
            raw = wf.readframes(int(wf.getnframes()))
    except Exception as exc:  # noqa: BLE001
        raise DGError("unsupported_media", "音频仅支持 WAV PCM（无 ffmpeg，mp3 请先转 WAV）：%s" % exc)
    if width not in _DTYPES:
        raise DGError("unsupported_media", "暂不支持 %d 位 WAV（支持 8/16/32 位 PCM）" % (width * 8))
    samples = np.frombuffer(raw, dtype=_DTYPES[width]).astype(np.float64)
    if width == 1:
        samples = samples - 128.0
    if channels > 1:
        usable = (samples.size // channels) * channels
        samples = samples[:usable].reshape(-1, channels).mean(axis=1)
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if peak > 0:
        samples = samples / peak
    return samples, rate, channels


def _dup_scan(S: np.ndarray, min_lag: int, max_lag: int, threshold: float, min_hits: int) -> Dict[str, Any]:
    "扫描对角偏移，返回最佳重复段（强命中帧的相似均值、lag、命中帧数）。"
    n = int(S.shape[0])
    best = {"similarity": 0.0, "lag": 0, "hits": 0}
    for lag in range(int(min_lag), min(int(max_lag), n - max(8, n // 20)) + 1):
        diag = np.clip(np.diagonal(S, offset=lag), 0.0, 1.0)
        if diag.size < 8:
            continue
        strong = diag[diag >= threshold]
        hits = int(strong.size)
        if hits < max(1, int(min_hits)):
            continue
        mean = float(strong.mean())
        if mean > best["similarity"]:
            best = {"similarity": mean, "lag": int(lag), "hits": hits}
    return best


def detect(payload: Any, cfg: Any) -> Dict[str, Any]:
    """payload: {bytes, filename}（与 video/deepfake 一致）。"""
    t0 = time.perf_counter()
    blob = (payload or {}).get("bytes") if isinstance(payload, dict) else payload
    if not blob:
        raise DGError("invalid_request", "未收到音频数据")
    samples, rate, channels = _decode_wav(blob, cfg)
    frame = int(_get(cfg, "multimodal.audio.frame", 1024))
    hop = int(_get(cfg, "multimodal.audio.hop", 256))
    max_seconds = float(_get(cfg, "multimodal.audio.max_seconds", 30.0))
    dup_thr = float(_get(cfg, "multimodal.audio.dup_threshold", 0.90))
    splice_z_thr = float(_get(cfg, "multimodal.audio.splice_z", 8.0))
    min_lag_s = float(_get(cfg, "multimodal.audio.min_lag_s", 0.10))
    max_lag_s = float(_get(cfg, "multimodal.audio.max_lag_s", 5.0))
    min_hits = int(_get(cfg, "multimodal.audio.min_hits", 5))
    if samples.size < frame * 4:
        raise DGError("invalid_request", "音频过短（至少 %.2f 秒）" % (frame * 4.0 / max(1, rate)))
    notes = [
        "方法：WAV 幅度谱帧间相似矩阵 + 对角重复扫描；阈值未标定（dup=%.2f、splice_z=%.1f）" % (dup_thr, splice_z_thr),
        "仅支持 WAV PCM（无 ffmpeg）；只检测复制段/拼接突变，不覆盖重录、AI 语音等类型",
    ]
    usable = samples[: int(max_seconds * rate)]
    if usable.size < samples.size:
        notes.append("音频长度超过 %.1fs，只分析前 %.1fs（multimodal.audio.max_seconds）" % (max_seconds, max_seconds))
    num = 1 + max(0, (usable.size - frame) // hop)
    window = np.hanning(frame)
    spec = np.empty((num, frame // 2 + 1), dtype=np.float64)
    for i in range(num):
        seg = usable[i * hop: i * hop + frame] * window
        spec[i] = np.abs(np.fft.rfft(seg))
    feat = np.log1p(spec)
    feat = feat - feat.mean(axis=1, keepdims=True)
    feat = feat / np.maximum(np.linalg.norm(feat, axis=1, keepdims=True), 1e-9)
    S = feat @ feat.T
    hop_rate = max(1e-9, rate / float(hop))
    min_lag = max(1, int(round(min_lag_s * hop_rate)))
    max_lag = min(num - 2, int(round(max_lag_s * hop_rate)))
    dup = _dup_scan(S, min_lag, max_lag, dup_thr, min_hits)
    energy = np.sqrt((spec ** 2).mean(axis=1))
    diffs = np.abs(np.diff(energy))
    med = float(np.median(diffs)) if diffs.size else 0.0
    mad = float(np.median(np.abs(diffs - med))) * 1.4826
    splice_z = float((diffs.max() - med) / (mad + 1e-9)) if diffs.size else 0.0
    dup_hit = bool(dup["similarity"] >= dup_thr and dup["hits"] >= min_hits)
    splice_hit = bool(splice_z >= splice_z_thr)
    if dup_hit:
        verdict = "fake"
    elif splice_hit:
        verdict = "suspicious"
    else:
        verdict = "real"
    dup_rel = max(0.0, (dup["similarity"] - 0.5) / max(1e-9, dup_thr - 0.5))
    splice_rel = min(1.0, splice_z / max(1e-9, splice_z_thr * 2.0))
    score = max(dup_rel, splice_rel)
    if verdict == "real":
        score = min(score, 0.49)
    elif verdict == "suspicious":
        score = max(score, 0.5)
    else:
        score = max(score, 0.75)
    tampered_ratio = min(1.0, 2.0 * dup["hits"] / float(max(1, num))) if dup_hit else 0.0
    duration_s = samples.size / float(max(1, rate))
    metrics = {
        "method": "wav_stft_dup_splice",
        "backend": "numpy",
        "sample_rate": int(rate),
        "channels": int(channels),
        "duration_s": round(duration_s, 3),
        "analyzed_s": round(min(duration_s, max_seconds), 3),
        "frames": int(num),
        "dup_similarity": round(float(dup["similarity"]), 6),
        "dup_lag_s": round(dup["lag"] / hop_rate, 4) if dup["lag"] else 0.0,
        "dup_hits": int(dup["hits"]),
        "splice_z": round(splice_z, 3),
        "thresholds": {"dup": dup_thr, "splice_z": splice_z_thr, "min_hits": min_hits},
    }
    items = [
        common.rationale("R-AUDIO-DUP", "最佳重复段：相似度 %.4f、位移 %.3fs、命中 %d 帧（阈值 %.2f）" % (
            metrics["dup_similarity"], metrics["dup_lag_s"], metrics["dup_hits"], dup_thr),
            {"dup_similarity": metrics["dup_similarity"], "dup_lag_s": metrics["dup_lag_s"]}),
        common.rationale("R-AUDIO-SPLICE", "能量突变稳健 z=%.2f（阈值 %.1f）" % (splice_z, splice_z_thr),
                         {"splice_z": metrics["splice_z"]}),
        common.rationale("R-AUDIO-RULE", "判定为%s：重复段=%s、拼接突变=%s；阈值未标定（待核查）" % (
            {"fake": "篡改", "suspicious": "可疑", "real": "未发现异常"}[verdict],
            "命中" if dup_hit else "未命中", "命中" if splice_hit else "未命中")),
    ]
    timings = {"total_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    return common.build_data(
        "audio",
        verdict=verdict,
        is_tampered=verdict == "fake",
        score=score,
        tampered_ratio=tampered_ratio,
        metrics=metrics,
        rationale=items,
        notes=notes,
        timings=timings,
    )
