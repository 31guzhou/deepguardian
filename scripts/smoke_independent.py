"""独立证据族端到端冒烟（需要权重与标定表；不跑在 CI 里，手动执行）。

用法：python scripts/smoke_independent.py
做三件事：
1. 人脸 ViT：合成"人脸"图 → p_fake（无人脸时给 undetermined，不猜）；
2. 音频 wav2vec2：噪声/正弦 WAV → p_spoof；
3. 视频时序 RAFT：连拍（低分）vs 乱序帧（高分）；
4. 可选：合成 A/V（同步 vs 错位）→ 调度中枢 → 跨模态仲裁（两族已标定 → agree/conflict）。
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
import cv2

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.dgcommon.config import load_config  # noqa: E402


def _face(with_face=True, size=(200, 200)):
    h, w = size
    rgb = np.full((h, w, 3), 40, np.uint8)
    if with_face:
        yy, xx = np.mgrid[0:h, 0:w]
        cy, cx = h // 2, w // 2
        mask = ((yy - cy) / 55.0) ** 2 + ((xx - cx) / 45.0) ** 2 <= 1.0
        rgb[mask] = (205, 160, 130)
        rng = np.random.default_rng(12)
        rgb = np.clip(rgb.astype(np.int16) + rng.integers(-8, 8, size=rgb.shape), 0, 255).astype(np.uint8)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def _wav(x, sr=16000):
    x = np.clip(x, -1, 1)
    buf = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    with wave.open(buf.name, "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(sr)
        fh.writeframes((x * 32767).astype(np.int16).tobytes())
    data = Path(buf.name).read_bytes()
    os.remove(buf.name)
    return data


def _avi(frames, size=(256, 256), fps=10.0) -> bytes:
    path = os.path.join(tempfile.mkdtemp(), "v.avi")
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    for f in frames:
        writer.write(f)
    writer.release()
    blob = open(path, "rb").read()
    os.remove(path)
    return blob


def _movie(mismatch: bool) -> bytes:
    rng = np.random.default_rng(2026 if not mismatch else 2027)
    fps, seconds = 12.0, 2.0
    n_frames = int(fps * seconds)
    sr = 16000
    n_samples = int(sr * seconds)
    env = np.abs(rng.normal(0, 1, n_frames)).astype(np.float32)
    env = np.convolve(env, np.ones(3) / 3.0, mode="same")
    env = env / (env.max() + 1e-9)
    audio_env = np.interp(np.linspace(0, 1, n_samples), np.linspace(0, 1, n_frames), env)
    wav = (audio_env * rng.normal(0, 0.4, n_samples)).astype(np.float32)
    if mismatch:  # 音频平移约 2 帧（≤ av.lite.max_lag_frames=4）
        wav = np.roll(wav, int(2 / fps * sr))
    tmp = Path(tempfile.mkdtemp(prefix="dg-avdemo-"))
    avi = tmp / "v.avi"
    writer = cv2.VideoWriter(str(avi), cv2.VideoWriter_fourcc(*"MJPG"), fps, (160, 160))
    for i in range(n_frames):
        frame = np.full((160, 160, 3), 30, np.uint8)
        yy, xx = np.mgrid[0:160, 0:160]
        mask = ((yy - 80) / 45.0) ** 2 + ((xx - 80) / 38.0) ** 2 <= 1.0
        frame[mask] = (170, 150, 130)
        mouth = env[::-1][i] if mismatch else env[i]
        frame[106:160, 56:104] = int(40 + 140 * float(mouth))
        writer.write(frame)
    writer.release()
    wav_path = tmp / "a.wav"
    with wave.open(str(wav_path), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(sr)
        fh.writeframes((np.clip(wav, -1, 1) * 32767).astype(np.int16).tobytes())
    mp4 = tmp / "out.mp4"
    ff = r"D:\work\bin\ffmpeg\bin\ffmpeg.exe"
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(avi), "-i", str(wav_path),
                    "-c:v", "copy", "-c:a", "aac", "-shortest", str(mp4)], check=True, timeout=120)
    blob = mp4.read_bytes()
    for p in tmp.iterdir():
        os.remove(p)
    os.rmdir(tmp)
    return blob


def main() -> int:
    cfg = load_config()
    from inference.channels.independent import audio_model, face, video_temporal

    t0 = time.time()
    out = face.predict(_face(True), cfg)
    print("face      : status=%s score=%s" % (out["status"], out["score"]))
    out = face.predict(_face(False), cfg)
    print("face(none): status=%s score=%s" % (out["status"], out["score"]))

    rng = np.random.default_rng(1)
    x = rng.normal(0, 0.2, 4 * 16000)
    out = audio_model.predict(_wav(x), cfg)
    print("audio     : status=%s score=%s （噪声，非语音，分数无意义）" % (out["status"], out["score"]))

    base = rng.integers(0, 255, (256, 256, 3), dtype=np.uint8)
    same = [base] * 9
    noise = [rng.integers(0, 255, (256, 256, 3), dtype=np.uint8) for _ in range(9)]
    print("temporal same : %s" % video_temporal.detect({"bytes": _avi(same)}, cfg)["score"])
    print("temporal noise: %s" % video_temporal.detect({"bytes": _avi(noise)}, cfg)["score"])

    if os.path.exists(str(ROOT / "calib" / "crossmodal" / "av_sync.json")):
        from inference.arbiter import calib_cross
        from inference.orchestrator import scheduler

        st = calib_cross.status(cfg)
        print("calibrated:", [k for k, v in st["sources"].items() if v["calibrated"]])
        for label, mismatch in (("synced", False), ("mismatch", True)):
            data = scheduler.run_material("video", {"bytes": _movie(mismatch),
                                                    "filename": "demo.mp4", "scene": "free"}, cfg)
            cross = data.get("cross_modal") or {}
            print("[%s] verdict=%s cross.status=%s fused_p=%s conflict=%s human_review=%s" % (
                label, data.get("verdict"), cross.get("status"), cross.get("fused_p"),
                cross.get("conflict"), cross.get("human_review")))
    print("total %.1fs" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
