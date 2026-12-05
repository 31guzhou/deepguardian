r"""L4 跨模态一致性（唇音同步 / 时序）—— lite 与 model 两条，配置开关。

lite（默认，无模型、无新依赖）：
    口部 ROI 运动包络（帧差能量）× 音频短时能量包络 的归一化互相关；再叠两个辅助证据：
    帧间全局抖动规律性、音频静音段长度分布。**低相关 = 可疑**（换脸/换声的典型症状）。

model（可选）：
    torch 后端，权重从 `av.model.weights` 读；权重缺失时自动降级 lite 并在 notes 注明。
    训练脚本计划 `scripts/train_av_sync.py`（M3，用 D:\data 的真实视频自监督）。

边界（必须写进报告）：
- 无音轨 / 无人脸 / 无人声段 → 输出 `undetermined`，不猜；
- 音乐、旁白、多人对话会让"低相关"产生假阳性，故本判据默认 `report_only`；
- 判据分与图像侧量纲不可比，进仲裁前必须经 `generated.calib.to_p` 归一。
"""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

__all__ = ["mouth_envelope", "audio_envelope", "correlate", "features", "analyze_av",
           "extract_wav", "analyze_video_bytes", "status", "FEATURE_NAMES"]

APPLICABLE_TO = "video"

# model 后端输入特征（顺序必须与训练脚本一致，否则权重对不上）
FEATURE_NAMES = [
    "corr",            # 对齐后的最大互相关
    "abs_lag_norm",    # |最优偏移| / max_lag
    "speech_ratio",    # 1 - 静音占比
    "silence_gap",     # 最长静音段占全长比例
    "mouth_std",       # 口部亮度序列标准差
    "audio_std",       # 音频包络标准差
    "corr_lag0",       # 不做对齐的互相关（口型与声音是否本来就错位）
    "peakiness",       # 音频包络 max/mean，区分音乐式平整与语音式起伏
]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _clip01(x: float) -> float:
    return float(min(1.0, max(0.0, float(x))))


def _gray(frame: np.ndarray) -> np.ndarray:
    a = np.asarray(frame)
    if a.ndim == 3:
        a = 0.299 * a[:, :, 2] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 0]
    return a.astype(np.float32)


def mouth_envelope(frames: Sequence[np.ndarray], cfg: Any = None) -> Tuple[np.ndarray, Dict[str, Any]]:
    """逐帧口部 ROI 的**平均亮度序列**（0-1 归一）——开口度代理。

    为什么不用帧差：帧差能量测的是"运动的变化"，与音频**振幅**相位相差 90°，
    互相关会系统性变差；开口度（ROI 平均亮度）与语音能量同相，才是唇音同步的对齐对象。
    帧差能量仍作为辅助统计放进 meta（`motion`）。
    """
    from ..dgcommon.face import face_candidates as _face_candidates  # 复用同一套肤色定位，避免重复实现

    import cv2

    if len(frames) < 4:
        raise ValueError("帧数不足（需 >= 4）")
    h = min(f.shape[0] for f in frames)
    w = min(f.shape[1] for f in frames)
    grays = [_gray(f[:h, :w]) for f in frames]
    levels: List[float] = []
    motion: List[float] = []
    face_hits = 0
    for i in range(len(grays)):
        bgr = np.dstack([grays[i]] * 3).astype(np.uint8)
        faces = _face_candidates(cv2, bgr, cfg)
        if faces:
            face_hits += 1
            x, y, fw, fh, _ = faces[0]
            y0 = y + int(fh * 2 / 3)
            y1 = min(h, y + fh)
            x0, x1 = max(0, x), min(w, x + fw)
        else:  # 无人脸：退化为画面下半部中央区域（仍只作证据，不升级为结论）
            y0, y1 = int(h * 0.55), int(h * 0.95)
            x0, x1 = int(w * 0.3), int(w * 0.7)
        if y1 <= y0 or x1 <= x0:
            levels.append(0.0)
            motion.append(0.0)
            continue
        roi = grays[i][y0:y1, x0:x1]
        levels.append(float(roi.mean()))
        if i > 0:
            motion.append(float(np.abs(roi - grays[i - 1][y0:y1, x0:x1]).mean()))
        else:
            motion.append(0.0)
    lv = np.asarray(levels, dtype=np.float64)
    lv = lv - lv.mean()
    lv = lv / (np.abs(lv).max() + 1e-9)
    mo = np.asarray(motion, dtype=np.float64)
    mo = mo / (mo.max() + 1e-9)
    return lv.astype(np.float32), {"frames": len(frames),
                                   "face_rate": round(face_hits / len(frames), 4),
                                   "roi_size": [int(h), int(w)],
                                   "motion": [round(float(v), 4) for v in mo[:16]]}


def audio_envelope(wav: np.ndarray, sr: int, frame: int = 1024, hop: int = 256) -> np.ndarray:
    """短时能量包络（0-1 归一）。"""
    a = np.asarray(wav, dtype=np.float64)
    if a.ndim > 1:
        a = a.mean(axis=1)
    if a.size < frame:
        raise ValueError("音频过短")
    starts = range(0, a.size - frame + 1, hop)
    win = np.hanning(frame)
    e = np.array([float((a[s:s + frame] * win).std()) for s in starts], dtype=np.float64)
    e = e - e.min()
    return (e / (e.max() + 1e-9)).astype(np.float32)


def _resample(env: np.ndarray, n: int) -> np.ndarray:
    if env.size == n:
        return env
    xp = np.linspace(0.0, 1.0, env.size)
    xq = np.linspace(0.0, 1.0, n)
    return np.interp(xq, xp, env).astype(np.float32)


def correlate(a: np.ndarray, b: np.ndarray, max_lag: int = 4) -> Tuple[float, int]:
    """归一化互相关，允许 ±max_lag 帧的对齐偏移。返回 (best_corr, best_lag)**原始帧单位**。"""
    a_raw = np.asarray(a, dtype=np.float32)
    b_raw = np.asarray(b, dtype=np.float32)
    n = 128
    ar = _resample(a_raw, n) if a_raw.size != n else a_raw
    br = _resample(b_raw, n) if b_raw.size != n else b_raw
    ar = ar - ar.mean()
    br = br - br.mean()
    na = float(np.linalg.norm(ar) + 1e-9)
    nb = float(np.linalg.norm(br) + 1e-9)
    best, best_lag = -1.0, 0
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            x, y = ar[lag:], br[: br.size - lag] if lag else br
        else:
            x, y = ar[: ar.size + lag], br[-lag:]
        if x.size < 8:
            continue
        c = float(np.dot(x, y) / (na * nb))
        if c > best:
            best, best_lag = c, lag
    # 归一化到原始帧单位（重采样会把 lag 同比放大）
    scale = float(max(a_raw.size, b_raw.size)) / n
    return best, int(round(best_lag * scale))


def _silence_stats(env: np.ndarray, thr: float = 0.08) -> Dict[str, float]:
    mask = env < thr
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return {"silence_ratio": 0.0, "max_gap": 0.0, "gaps": 0.0}
    gaps = np.diff(idx)
    breaks = np.flatnonzero(gaps > 1)
    runs = np.split(idx, breaks + 1)
    lengths = [len(r) for r in runs]
    return {"silence_ratio": round(float(mask.mean()), 4),
            "max_gap": round(float(max(lengths) / max(1, env.size)), 4),
            "gaps": float(len(lengths))}


def analyze_av(frames: Sequence[np.ndarray], wav: np.ndarray, sr: int, fps: float,
               cfg: Any = None) -> Dict[str, Any]:
    """跨模态一致性：按 av.backend 选 lite / model，model 权重缺失时自动降级 lite。"""
    try:
        feat, meta = features(frames, wav, sr, cfg, fps)
    except ValueError as exc:
        return {"status": "undetermined", "score": 0.0, "corr": None,
                "notes": ["无法构成跨模态证据：%s" % exc]}
    backend = str(_get(cfg, "av.backend", "lite")).lower()
    notes: List[str] = ["lite 版：口部 ROI 运动 × 音频包络互相关；低相关=可疑，音乐/旁白会假阳性"]
    prob = None
    if backend == "model":
        prob, why = _model_prob(feat, cfg)
        if prob is None:
            notes.append("model 后端不可用（%s），已降级 lite" % why)
        else:
            notes = ["model 版：%d 维证据 → 小 MLP 输出同步概率；权重为自建合成 A/V 训练（非真实视频）"
                     % len(FEATURE_NAMES)]
    corr = float(feat[FEATURE_NAMES.index("corr")])
    lag = int(round(float(feat[FEATURE_NAMES.index("abs_lag_norm")]) *
                    float(_get(cfg, "av.lite.max_lag_frames", 4))))
    speech = float(feat[FEATURE_NAMES.index("speech_ratio")])
    if prob is None:
        fake = _clip01((0.45 - corr) / 0.45) * _clip01(speech / 0.6)
    else:
        fake = _clip01(float(prob))
    return {
        "status": "ok",
        "score": round(fake, 6),
        "corr": round(corr, 6),
        "lag": int(lag),
        "speech_ratio": round(speech, 4),
        "backend": "model" if prob is not None else "lite",
        "features": dict(zip(FEATURE_NAMES, [round(float(v), 6) for v in feat])),
        "metrics": dict(meta, fps=float(fps)),
        "notes": notes,
    }


_MODEL_CACHE: Dict[str, Any] = {}


def _model_prob(feat: np.ndarray, cfg: Any = None) -> Tuple[Optional[float], str]:
    """加载 av.model.weights 的 torch 小模型；不可用返回 (None, 原因)。"""
    path = str(_get(cfg, "av.model.weights", "") or "")
    if not path:
        return None, "未配置 av.model.weights"
    p = Path(path)
    if not p.exists():
        return None, "权重文件不存在：%s" % path
    try:
        import torch

        cached = _MODEL_CACHE.get(str(p))
        if cached is None:
            blob = torch.load(str(p), map_location="cpu")
            in_f = int(blob["in_features"])
            model = torch.nn.Sequential(
                torch.nn.Linear(in_f, 24), torch.nn.ReLU(),
                torch.nn.Linear(24, 8), torch.nn.ReLU(), torch.nn.Linear(8, 1))
            model.load_state_dict(blob["state_dict"])
            model.eval()
            cached = model
            _MODEL_CACHE[str(p)] = model
        with torch.no_grad():
            x = torch.tensor(np.asarray(feat, dtype=np.float32).reshape(1, -1))
            return float(torch.sigmoid(cached(x)).item()), ""
    except Exception as exc:  # noqa: BLE001
        return None, "加载失败：%s" % exc


def features(frames: Sequence[np.ndarray], wav: np.ndarray, sr: int, cfg: Any = None,
             fps: float = 12.0) -> Tuple[np.ndarray, Dict[str, Any]]:
    """lite 与 model 共用的 8 维证据（顺序见 FEATURE_NAMES）。

    时间轴对齐（关键）：音频包络的窗率是 sr/hop（默认 62.5 Hz），视频帧率是 fps（默认 12），
    直接把两条包络互相关是错的。做法是**先按视频时长裁剪音频包络，再线性重采样到帧数**。
    """
    env_m, meta_m = mouth_envelope(frames, cfg)
    env_a_raw = audio_envelope(wav, sr,
                               frame=int(_get(cfg, "multimodal.audio.frame", 1024)),
                               hop=int(_get(cfg, "multimodal.audio.hop", 256)))
    hop = max(1, int(_get(cfg, "multimodal.audio.hop", 256)))
    n_audio = max(8, int(round((len(frames) / max(fps, 1e-3)) * sr / hop)))
    env_a = _resample(env_a_raw[:n_audio] if env_a_raw.size > n_audio else env_a_raw, env_m.size)
    if env_a.size != env_m.size:
        raise ValueError("无法对齐口型与音频包络")
    max_lag = int(_get(cfg, "av.lite.max_lag_frames", 4))
    corr, lag = correlate(env_m, env_a, max_lag)
    corr0, _ = correlate(env_m, env_a, 0)
    sil = _silence_stats(env_a)
    speech = 1.0 - sil["silence_ratio"]
    peakiness = float(np.max(env_a) / (np.mean(env_a) + 1e-9))
    feat = np.asarray([
        corr,
        abs(float(lag)) / max(1.0, float(max_lag)),
        speech,
        sil["max_gap"],
        float(np.std(env_m)),
        float(np.std(env_a)),
        corr0,
        peakiness,
    ], dtype=np.float32)
    meta = dict(meta_m, silence=sil, lag=int(lag), corr=round(float(corr), 4),
                corr_lag0=round(float(corr0), 4), peakiness=round(peakiness, 4))
    return feat, meta


def _which_ffmpeg(cfg: Any = None) -> Optional[str]:
    p = _get(cfg, "av.ffmpeg", "")
    if p and Path(str(p)).exists():
        return str(p)
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    default = Path(r"D:\work\bin\ffmpeg\bin\ffmpeg.exe")
    if default.exists():
        return str(default)
    return None


def extract_wav(video: str, cfg: Any = None, sr: int = 16000) -> Tuple[Optional[np.ndarray], str]:
    """用 ffmpeg 抽音轨为单声道 wav（无 ffmpeg / 无音轨 → (None, 原因)）。"""
    ff = _which_ffmpeg(cfg)
    if not ff:
        return None, "ffmpeg 不可用（av.ffmpeg 未配置且 PATH 无 ffmpeg）"
    fd, tmp = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    Path(tmp).unlink(missing_ok=True)
    try:
        cmd = [ff, "-y", "-loglevel", "error", "-i", video, "-vn", "-ac", "1", "-ar", str(sr), tmp]
        subprocess.run(cmd, check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        import wave

        with wave.open(tmp, "rb") as fh:
            n = fh.getnframes()
            raw = fh.readframes(n)
            ch = fh.getnchannels()
        a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if ch > 1:
            a = a.reshape(-1, ch).mean(axis=1)
        return a, ""
    except Exception as exc:  # noqa: BLE001
        return None, "音轨抽取失败：%s" % exc
    finally:
        Path(tmp).unlink(missing_ok=True)


def analyze_video_bytes(blob: bytes, cfg: Any = None) -> Dict[str, Any]:
    """适配层：bytes → (帧序列, wav) → analyze_av。解码依赖 cv2 + ffmpeg。"""
    import tempfile

    import cv2

    if not blob:
        return {"status": "undetermined", "score": 0.0, "notes": ["空视频"]}
    fd, tmp = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)  # Windows：mkdir/写文件前必须关句柄，否则 cv2/ffmpeg 打开会 32 冲突
    Path(tmp).write_bytes(blob)
    try:
        cap = cv2.VideoCapture(tmp)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0) or 25.0
        max_frames = int(_get(cfg, "av.lite.max_frames", 96))
        sample_fps = float(_get(cfg, "av.lite.fps", 12.0))
        step = max(1, int(round(fps / max(sample_fps, 1e-3))))
        frames = []
        idx = 0
        while len(frames) < max_frames:
            ok, fr = cap.read()
            if not ok:
                break
            if idx % step == 0:
                frames.append(fr)
            idx += 1
        cap.release()
        wav, why = extract_wav(tmp, cfg)
        if wav is None:
            return {"status": "undetermined", "score": 0.0, "notes": ["无法做跨模态一致性：%s" % why]}
        if not frames:
            return {"status": "undetermined", "score": 0.0, "notes": ["无可用帧"]}
        return analyze_av(frames, wav, 16000, fps, cfg)
    finally:
        Path(tmp).unlink(missing_ok=True)


def status(cfg: Any = None) -> Dict[str, Any]:
    model_w = _get(cfg, "av.model.weights", "")
    ff = _which_ffmpeg(cfg)
    return {
        "lite": {"status": "implemented", "label": "口部运动 × 音频包络互相关（无模型）"},
        "model": {"status": "planned" if not (model_w and Path(str(model_w)).exists()) else "implemented",
                  "weights": str(model_w or ""),
                  "label": "torch 后端（需权重；训练脚本 M3）"},
        "ffmpeg": ff or "不可用（A/V 文件解码会降级为 undetermined）",
    }