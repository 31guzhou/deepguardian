"""视频基线智能体：按时间抽样取帧，复用图像检测通道，帧级结论聚合为视频级结论。

边界：不是视频级模型；帧抽样参数（X-14）未定；只检测“某一帧内存在图像篡改证据”，
不覆盖时序拼接、帧率异常等视频特有攻击。阈值/抽样参数未标定（calibrated=false）。
"""
from __future__ import annotations

import os
import time
import uuid
from typing import Any, Dict, List, Optional

from ..dgcommon.errors import DGError
from . import common

__all__ = ["detect"]


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _analyze_frame(cv2: Any, frame: Any, index: int, cfg: Any, scene: str) -> Optional[Dict[str, Any]]:
    "把一帧编码成 PNG 后复用 pipeline.analyze_image（不写证据图）。"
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


def detect(payload: Dict[str, Any], cfg: Any) -> Dict[str, Any]:
    t0 = time.perf_counter()
    blob = (payload or {}).get("bytes") or b""
    filename = str((payload or {}).get("filename") or "video.mp4")
    if not blob:
        raise DGError("invalid_request", "未收到视频数据")
    max_bytes = int(_get(cfg, "api.max_video_bytes", 209715200))
    if len(blob) > max_bytes:
        raise DGError("payload_too_large", "视频超过 %d 字节" % max_bytes)
    import cv2

    max_frames = int(_get(cfg, "multimodal.video.max_frames", 6))
    sample_fps = float(_get(cfg, "multimodal.video.sample_fps", 1.0))
    scene = str((payload or {}).get("scene") or "free")
    suffix = "." + (filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp4")
    tmp_dir = os.path.join(str(_get(cfg, "app.data_dir", "./var")), "tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    path = os.path.join(tmp_dir, uuid.uuid4().hex + suffix)
    with open(path, "wb") as fh:
        fh.write(blob)
    cap = None
    frames: List[Dict[str, Any]] = []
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
                    info = _analyze_frame(cv2, frame, index, cfg, scene)
                    if info is not None:
                        info["time_s"] = round(float(index) / fps, 3)
                        frames.append(info)
                next_index += stride
            index += 1
    finally:
        if cap is not None:
            cap.release()
        try:
            os.remove(path)
        except OSError:
            pass
    if not frames:
        raise DGError("invalid_image", "视频无可用帧（解码后 0 帧）")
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
        "方法：按 %.1f fps 最多抽 %d 帧，逐帧复用图像通道（含双通道+仲裁），再按“任一帧 fake 即 fake”聚合" % (
            sample_fps, max_frames),
        "不是视频级模型：帧抽样参数未定（X-14），不覆盖时序拼接/帧率异常；阈值未标定（calibrated=false）",
        "每帧证据图不写盘（save_evidence=false）；经接口调用时任务/报告/原始件由 pipeline.run_multimodal 落库",
    ]
    items = [
        common.rationale("R-VIDEO-SAMPLE", "抽样 %d 帧（fps=%.2f、sample_fps=%.1f、总帧数 %d）" % (
            len(frames), fps, sample_fps, total), {"sampled": len(frames), "total": total}),
        common.rationale("R-VIDEO-FRAMES", "帧级结论：fake=%d、suspicious=%d、real=%d；平均篡改占比 %.4f" % (
            fake_n, susp_n, real_n, mean_ratio), {"fake": fake_n, "suspicious": susp_n, "real": real_n}),
        common.rationale("R-VIDEO-RULE", "判定为%s（规则：任一帧 fake 即 fake；无 fake 但有 suspicious 即 suspicious）" % (
            {"fake": "篡改", "suspicious": "可疑", "real": "未发现帧级证据"}[verdict]), {"verdict": verdict}),
    ]
    timings = {"total_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    return common.build_data(
        "video",
        verdict=verdict,
        is_tampered=verdict == "fake",
        score=score,
        tampered_ratio=mean_ratio,
        metrics=metrics,
        rationale=items,
        notes=notes,
        timings=timings,
        scene=scene,
    )
