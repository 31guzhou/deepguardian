"""视频基线智能体：按时间抽样取帧，复用图像检测通道，帧级结论聚合为视频级结论。

边界：不是视频级模型；帧抽样参数（X-14）未定；只检测"某一帧内存在图像篡改证据"，
不覆盖时序拼接、帧率异常等视频特有攻击。阈值/抽样参数未标定（calibrated=false）。

实现分两半（供调度中枢复用，避免重复解码逻辑）：
- `sample_frames`：解码 + 抽样，只拿帧本身（不解码失败就抛 DGError）；
- `analyze_sampled` / `aggregate`：逐帧复用图像通道并聚合结论；
- `detect`：旧入口，等于 sample_frames + analyze_sampled + aggregate（行为不变）。
"""
from __future__ import annotations

import os
import time
import uuid
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..dgcommon.errors import DGError
from . import common

__all__ = ["detect", "sample_frames", "analyze_sampled", "aggregate", "temp_video_path"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _analyze_frame(cv2: Any, frame: Any, index: int, cfg: Any, scene: str) -> Optional[Dict[str, Any]]:
    """把一帧编码成 PNG 后复用 pipeline.analyze_image（不写证据图）。"""
    from ..orchestrator import pipeline

    ok_enc, encoded = cv2.imencode(".png", frame)
    if not ok_enc:
        return None
    frame_task = "video-%s-%d" % (uuid.uuid4().hex[:8], int(index))
    data = pipeline.analyze_image(
        encoded.tobytes(),
        "frame_%d.png" % int(index),
        cfg,
        scene,
        task_id=frame_task,
        save_evidence=False,
    )
    return {
        "index": int(index),
        "verdict": data.get("verdict"),
        "is_tampered": bool(data.get("is_tampered")),
        "confidence": float(data.get("confidence") or 0.0),
        "tampered_ratio": float(data.get("tampered_ratio") or 0.0),
        "max_score": float(data.get("max_score") or 0.0),
        "stage": (data.get("metrics") or {}).get("stage"),
    }


def temp_video_path(blob: bytes, filename: str, cfg: Any) -> Tuple[str, str]:
    """把上传字节落到临时文件（调用方负责删除），返回 (路径, 后缀)。"""
    suffix = "." + (filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp4")
    tmp_dir = os.path.join(str(_get(cfg, "app.data_dir", "./var")), "tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    path = os.path.join(tmp_dir, uuid.uuid4().hex + suffix)
    with open(path, "wb") as fh:
        fh.write(blob)
    return path, suffix


def sample_frames(path: str, cfg: Any, sample_fps: Optional[float] = None,
                  max_frames: Optional[int] = None) -> Dict[str, Any]:
    """按抽样率取帧：返回 {frames, indexes, times, fps, total, sample_fps}。"""
    import cv2

    sample_fps = float(sample_fps if sample_fps is not None else
                       _get(cfg, "multimodal.video.sample_fps", 1.0))
    max_frames = int(max_frames if max_frames is not None else
                     _get(cfg, "multimodal.video.max_frames", 6))
    cap = None
    frames: List[Any] = []
    indexes: List[int] = []
    fps = 0.0
    total = 0
    try:
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            raise DGError("unsupported_media", "视频无法解码（需 ffmpeg 编码支持；本机保证 AVI/MJPG/MP4）")
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0:
            fps = 25.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        stride = max(1, int(round(fps / max(1e-9, sample_fps))))
        next_index = 0
        index = 0
        while len(frames) < max_frames:
            if total > 0 and index >= total:
                break
            if not cap.grab():
                break
            if index == next_index:
                ok, frame = cap.retrieve()
                if ok and frame is not None:
                    frames.append(frame)
                    indexes.append(int(index))
                next_index += stride
            index += 1
    finally:
        if cap is not None:
            cap.release()
    return {"frames": frames, "indexes": indexes, "fps": fps, "total": total,
            "sample_fps": sample_fps, "max_frames": max_frames}


def analyze_sampled(sample: Dict[str, Any], cfg: Any, scene: str) -> List[Dict[str, Any]]:
    """逐帧复用图像通道；单帧异常只丢该帧（不拖垮整段视频）。"""
    import cv2

    fps = float(sample.get("fps") or 25.0)
    infos: List[Dict[str, Any]] = []
    for idx, frame in zip(sample.get("indexes") or [], sample.get("frames") or []):
        try:
            info = _analyze_frame(cv2, frame, int(idx), cfg, scene)
        except DGError:  # 单帧不可处理（尺寸/格式异常）不算视频失败
            info = None
        if info is not None:
            info["time_s"] = round(float(idx) / fps, 3)
            infos.append(info)
    return infos


def aggregate(frames: Sequence[Dict[str, Any]], *, fps: float, total: int,
              sample_fps: float, notes_in: Sequence[str] = ()) -> Dict[str, Any]:
    """帧级结论聚合：任一帧 fake 即 fake；无 fake 但有 suspicious 即 suspicious。"""
    frames = list(frames)
    if not frames:
        return {"verdict": "undetermined", "score": 0.0, "metrics": {}, "notes": ["视频无可用帧"],
                "rationale": []}
    fake_n = sum(1 for f in frames if f["verdict"] == "fake")
    susp_n = sum(1 for f in frames if f["verdict"] == "suspicious")
    real_n = sum(1 for f in frames if f["verdict"] == "real")
    mean_ratio = sum(f["tampered_ratio"] for f in frames) / float(len(frames))
    max_score = max(f["max_score"] for f in frames)
    if fake_n:
        verdict = "fake"
    elif susp_n:
        verdict = "suspicious"
    else:
        verdict = "real"
    score = max(max_score, 0.75 if verdict == "fake" else 0.5 if verdict == "suspicious" else 0.0)
    if verdict == "real":
        score = min(score, 0.49)
    duration_s = (total / fps) if total else 0.0
    metrics = {
        "method": "frame_sampling+image_channel",
        "backend": "image_channel",
        "video_duration_s": round(duration_s, 3),
        "video_frames_total": int(total),
        "fps": round(fps, 3),
        "sample_fps": sample_fps,
        "sampled_frames": len(frames),
        "fake_frames": int(fake_n),
        "suspicious_frames": int(susp_n),
        "real_frames": int(real_n),
        "mean_tampered_ratio": round(mean_ratio, 6),
        "max_frame_score": round(max_score, 6),
        "frames": frames,
    }
    notes = [
        "方法：按 %.1f fps 抽样（本段实际 %d 帧），逐帧复用图像通道（含双通道+仲裁），再按“任一帧 fake 即 fake”聚合" % (
            sample_fps, len(frames)),
        "不是视频级模型：帧抽样参数未定（X-14），不覆盖时序拼接/帧率异常；阈值未标定（calibrated=false）",
    ]
    notes.extend(list(notes_in))
    rationale = [
        common.rationale("R-VIDEO-SAMPLE", "抽样 %d 帧（fps=%.2f、sample_fps=%.1f、总帧数 %d）" % (
            len(frames), fps, sample_fps, total), {"sampled": len(frames), "total": total}),
        common.rationale("R-VIDEO-FRAMES", "帧级结论：fake=%d、suspicious=%d、real=%d；平均篡改占比 %.4f" % (
            fake_n, susp_n, real_n, mean_ratio), {"fake": fake_n, "suspicious": susp_n, "real": real_n}),
        common.rationale("R-VIDEO-RULE", "判定为%s（规则：任一帧 fake 即 fake；无 fake 但有 suspicious 即 suspicious）" % (
            {"fake": "篡改", "suspicious": "可疑", "real": "未发现帧级证据"}[verdict]), {"verdict": verdict}),
    ]
    return {"verdict": verdict, "score": score, "metrics": metrics, "notes": notes, "rationale": rationale}


def detect(payload: Dict[str, Any], cfg: Any) -> Dict[str, Any]:
    """旧入口（不经调度中枢）：行为与 M2 版本逐字节一致。"""
    t0 = time.perf_counter()
    blob = (payload or {}).get("bytes") or b""
    filename = str((payload or {}).get("filename") or "video.mp4")
    if not blob:
        raise DGError("invalid_request", "未收到视频数据")
    max_bytes = int(_get(cfg, "api.max_video_bytes", 209715200))
    if len(blob) > max_bytes:
        raise DGError("payload_too_large", "视频超过 %d 字节" % max_bytes)
    scene = str((payload or {}).get("scene") or "free")
    path, _suffix = temp_video_path(blob, filename, cfg)
    try:
        sample = sample_frames(path, cfg)
        frames = analyze_sampled(sample, cfg, scene)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    if not frames:
        raise DGError("invalid_image", "视频无可用帧（解码后 0 帧）")
    agg = aggregate(frames, fps=float(sample["fps"]), total=int(sample["total"]),
                    sample_fps=float(sample["sample_fps"]))
    timings = {"total_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    return common.build_data(
        "video",
        verdict=agg["verdict"],
        is_tampered=agg["verdict"] == "fake",
        score=agg["score"],
        tampered_ratio=agg["metrics"]["mean_tampered_ratio"],
        metrics=agg["metrics"],
        rationale=agg["rationale"],
        notes=agg["notes"],
        timings=timings,
        scene=scene,
    )
