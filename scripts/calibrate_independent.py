"""独立证据族标定：用公开数据/合成协议拟合 Platt 表（p = P(篡改|分)），落 calib/crossmodal。

用法：
    # 人脸（公开数据：Hemg/deepfake-and-real-images 的 parquet 分片）
    python scripts/calibrate_independent.py --face-parquet D:\\data\\calibset\\face_train_01.parquet --face-n 80
    # 音频（公开数据：DynamicSuperb/AudioDeepFakeDetection... parquet）
    python scripts/calibrate_independent.py --audio-parquet D:\\data\\calibset\\audio_test_00.parquet --audio-n 80
    # 音视频一致性（合成协议：口型包络×音频包络，正=错位/反转/无关，负=对齐）
    python scripts/calibrate_independent.py --av-synthetic 80
    # 查看
    python scripts/calibrate_independent.py --status

诚实边界（写进 calib/crossmodal/README.md 与 docs/MULTIMODAL.md §10.4）：
- 标定集指纹 = parquet 分片字节 sha256（合成集 = 生成参数 sha256），表里记录来源与样本数，换数据必须重标；
- 人脸的公开集可能与该 ViT 的训练集重叠，标定只解决"跨源可比"，不代表泛化精度；
- av_sync 是合成标定集，结论只对合成分布成立；真实视频上仍是 report_only 候选。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.arbiter import calib_cross  # noqa: E402
from inference.dgcommon.config import load_config  # noqa: E402

OUT_DIR = DG_ROOT / "calib" / "crossmodal"


def _cfg():
    cfg = load_config()
    cfg.with_override("crossmodal.calib_dir", str(OUT_DIR))
    cfg.with_override("crossmodal.min_calib_n", 50)
    return cfg


def _sha_of_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _auc(real, fake) -> float:
    r = np.asarray(real, dtype=np.float64)[:, None]
    f = np.asarray(fake, dtype=np.float64)[None, :]
    return float((r < f).mean() + 0.5 * (r == f).mean())


def _eer(real, fake) -> float:
    """简化 EER：分数按"可疑度"方向，FAR=真样本被判嫌疑，FRR=假样本被漏掉，取最近交点。"""
    scores = np.sort(np.unique(np.concatenate([real, fake])))
    best, best_gap = None, 1e9
    for t in scores:
        far = float(np.mean(np.asarray(real) >= t))
        frr = float(np.mean(np.asarray(fake) < t))
        gap = abs(far - frr)
        if gap < best_gap:
            best_gap, best = gap, (far + frr) / 2.0
    return float(best if best is not None else 0.0)


def _report(name, real, fake, table) -> None:
    msg = (f"{name:<14} n_real={len(real):<4} n_fake={len(fake):<4} "
           f"AUC={_auc(real, fake):.4f} EER≈{_eer(real, fake):.3f} "
           f"p(real中位)={table.p(float(np.median(real))):.3f} "
           f"p(fake中位)={table.p(float(np.median(fake))):.3f}")
    print(msg)


# ---------------------------------------------------------------- face

def _guard(name: str, real, fake) -> bool:
    """建表前置检查：标定集上 AUC ≤ 0.6 说明该模型在此分布不可分（域外/退化），
    拒绝建表并清掉旧表——发布一个 a≈0 的"标定"比不标定更误导。"""
    auc = _auc(real, fake)
    if auc < 0.6:
        print("REFUSE: %s 在标定集上 AUC=%.3f ≤ 0.6（域外或退化），拒绝建表并清除旧表" % (name, auc))
        stale = OUT_DIR / ("%s.json" % name)
        if stale.exists():
            stale.unlink()
        return False
    return True


def run_face(path: Path, n: int, cfg) -> int:
    """人脸 parquet：从 HF features 的 label names 读语义（Fake/Real），不按 0/1 猜。"""
    import cv2
    import pyarrow.parquet as pq
    import json as _json

    from inference.channels.independent import face

    pf = pq.ParquetFile(path)
    names: list = []
    try:
        meta = pf.schema_arrow.metadata or {}
        hf = _json.loads(meta.get(b"huggingface", b"{}").decode("utf-8"))
        names = list(((hf.get("info") or {}).get("features", {}).get("label") or {}).get("names") or [])
    except Exception:  # noqa: BLE001  没有元数据时按文件名里的约定
        names = []
    fake_idx = names.index("Fake") if "Fake" in names else 0
    real_idx = names.index("Real") if "Real" in names else 1
    per_class = {"real": [], "fake": []}
    target = int(n)
    for batch in pf.iter_batches(batch_size=128, columns=["image", "label"]):
        imgs = batch.column("image").to_pylist()
        labels = batch.column("label").to_pylist()
        for item, label in zip(imgs, labels):
            kind = "fake" if int(label) == fake_idx else "real"
            if len(per_class[kind]) >= target:
                continue
            arr = cv2.imdecode(np.frombuffer(item["bytes"], dtype=np.uint8), cv2.IMREAD_COLOR)
            if arr is None:
                continue
            out = face.predict(arr, cfg)
            if out.get("score") is None:
                continue
            per_class[kind].append(float(out["score"]))
        if all(len(v) >= target for v in per_class.values()):
            break
    if len(per_class["real"]) < 50 or len(per_class["fake"]) < 50:
        print("FAIL: 有效样本不足 real=%d fake=%d" % (len(per_class["real"]), len(per_class["fake"])))
        return 1
    if not _guard("face_vit", per_class["real"], per_class["fake"]):
        return 1
    table = calib_cross.fit_platt("face_vit", per_class["real"], per_class["fake"],
                                  applicable_to="image",
                                  dataset_sha256=_sha_of_file(path),
                                  source="公开人脸集 %s（label names=%s；n_real=%d/n_fake=%d；"
                                         "可能与模型训练集重叠，标定只解决跨源可比）"
                                         % (path.name, names or "Fake=0/Real=1",
                                            len(per_class["real"]), len(per_class["fake"])),
                                  cfg=cfg)
    calib_cross.save(table, cfg)
    _report("face_vit", per_class["real"], per_class["fake"], table)
    return 0


# ---------------------------------------------------------------- audio

def _label_kind(label) -> str:
    """音频集标签有两种约定：字符串 REAL/FAKE（大写）或整数 0=bonafide/1=spoof。"""
    if isinstance(label, str):
        text = label.strip().lower()
        return "fake" if text in ("fake", "spoof", "1", "bona fide=false") else "real"
    return "fake" if int(label) == 1 else "real"


def run_audio(path: Path, n: int, cfg) -> int:
    """音频 parquet：自动找音频列与标签列；标签支持字符串与整数两种约定。"""
    import pyarrow.parquet as pq

    from inference.channels.independent import audio_model

    pf = pq.ParquetFile(path)
    names = pf.schema_arrow.names
    audio_col = next((c for c in ("audio", "speech", "wav", "input_values") if c in names), None)
    label_col = next((c for c in ("label", "labels", "target", "spoof") if c in names), None)
    if audio_col is None or label_col is None:
        print("FAIL: 音频 parquet 列不识别：%s" % names)
        return 1
    per_class = {"real": [], "fake": []}
    target = int(n)
    for batch in pf.iter_batches(batch_size=64, columns=[audio_col, label_col]):
        audios = batch.column(audio_col).to_pylist()
        labels = batch.column(label_col).to_pylist()
        for item, label in zip(audios, labels):
            kind = _label_kind(label)
            if len(per_class[kind]) >= target:
                continue
            raw = item.get("bytes") if isinstance(item, dict) else item
            if not isinstance(raw, (bytes, bytearray)):
                continue
            out = audio_model.predict(bytes(raw), cfg)
            if out.get("score") is None:
                continue
            per_class[kind].append(float(out["score"]))
        if all(len(v) >= target for v in per_class.values()):
            break
    if min(len(per_class["real"]), len(per_class["fake"])) < 50:
        print("FAIL: 有效样本不足 real=%d fake=%d" % (len(per_class["real"]), len(per_class["fake"])))
        return 1
    if not _guard("audio_ssl", per_class["real"], per_class["fake"]):
        return 1
    table = calib_cross.fit_platt("audio_ssl", per_class["real"], per_class["fake"],
                                  applicable_to="audio", dataset_sha256=_sha_of_file(path),
                                  source="DynamicSuperb/AudioDeepFakeDetection_LJSpeech_WaveFake %s"
                                         % path.name, cfg=cfg)
    calib_cross.save(table, cfg)
    _report("audio_ssl", per_class["real"], per_class["fake"], table)
    return 0


# ---------------------------------------------------------------- av_sync synthetic

def _synthetic_av(rng: np.random.Generator, mismatch: bool, cfg):
    """造 (frames, wav)：口部亮度序列跟音频能量同步；mismatch 时错位/反转/无关。"""
    import cv2

    fps, seconds = 12.0, 2.0
    n_frames = int(fps * seconds)
    sr = 16000
    n_samples = int(sr * seconds)
    env = np.abs(rng.normal(0, 1, n_frames)).astype(np.float32)
    env = np.convolve(env, np.ones(3) / 3.0, mode="same")
    env = env / (env.max() + 1e-9)
    audio_env = np.interp(np.linspace(0, 1, n_samples),
                          np.linspace(0, 1, n_frames), env)
    wav = (audio_env * rng.normal(0, 0.4, n_samples)).astype(np.float32)
    frames = []
    h, w = 160, 160
    for i in range(n_frames):
        frame = np.full((h, w, 3), 30, np.uint8)
        yy, xx = np.mgrid[0:h, 0:w]
        mask = ((yy - h / 2) / 45.0) ** 2 + ((xx - w / 2) / 38.0) ** 2 <= 1.0
        frame[mask] = (170, 150, 130)
        # 口部 ROI（下 1/3）亮度随包络变化；mismatch 时把包络随机平移/反转
        if mismatch:
            shift = int(rng.integers(3, n_frames // 2))
            mouth = np.roll(env, shift)[i] if rng.random() < 0.6 else env[::-1][i]
        else:
            mouth = env[i]
        y0, y1 = int(h * 2 / 3), h
        frame[y0:y1, int(w * 0.35):int(w * 0.65)] = int(40 + 140 * float(mouth))
        frames.append(frame)
    return frames, wav, sr, fps


def run_av_synthetic(n: int, cfg) -> int:
    from inference.agents import av_sync

    per_class = {"real": [], "fake": []}
    rng = np.random.default_rng(2026)
    for i in range(int(n)):
        for mismatch, kind in ((False, "real"), (True, "fake")):
            frames, wav, sr, fps = _synthetic_av(rng, mismatch, cfg)
            out = av_sync.analyze_av(frames, wav, sr, fps, cfg)
            if out.get("status") == "ok" and out.get("score") is not None:
                per_class[kind].append(float(out["score"]))
    if min(len(per_class["real"]), len(per_class["fake"])) < 50:
        print("FAIL: 合成 A/V 样本不足 real=%d fake=%d" % (len(per_class["real"]), len(per_class["fake"])))
        return 1
    params = json.dumps({"protocol": "av_sync_synthetic_v1", "fps": 12, "seconds": 2,
                         "mismatch": ["roll", "reverse"], "seed": 2026}, sort_keys=True)
    if not _guard("av_sync", per_class["real"], per_class["fake"]):
        return 1
    table = calib_cross.fit_platt("av_sync", per_class["real"], per_class["fake"],
                                  applicable_to="video", dataset_sha256=calib_cross.fingerprint(params),
                                  source="合成 A/V 协议 av_sync_synthetic_v1（非真实视频）", cfg=cfg,
                                  synthetic=True)
    calib_cross.save(table, cfg)
    _report("av_sync", per_class["real"], per_class["fake"], table)
    return 0


def run_temporal_synthetic(n: int, cfg) -> int:
    """合成时序协议：连拍/平滑位移（真） vs 帧序打乱/整帧替换（假）→ video_temporal 分。"""
    from inference.channels.independent import video_temporal

    per_class = {"real": [], "fake": []}
    rng = np.random.default_rng(2027)
    size = (256, 256)
    for _ in range(int(n)):
        base = rng.integers(0, 255, size=(size[1], size[0], 3), dtype=np.uint8)
        real_frames = [np.clip(base.astype(np.int16) + int(4 * i), 0, 255).astype(np.uint8)
                       for i in range(9)]
        fake_frames = [np.roll(base, int(rng.integers(0, size[0])),
                               axis=int(rng.integers(0, 2))) for _ in range(9)]
        for kind, frames in (("real", real_frames), ("fake", fake_frames)):
            out = video_temporal.analyze_frames(frames, cfg)
            if out.get("status") == "ok" and out.get("score") is not None:
                per_class[kind].append(float(out["score"]))
    if min(len(per_class["real"]), len(per_class["fake"])) < 50:
        print("FAIL: 合成时序样本不足 real=%d fake=%d" % (len(per_class["real"]), len(per_class["fake"])))
        return 1
    params = json.dumps({"protocol": "temporal_synthetic_v1", "size": size, "frames": 9,
                         "real": "brightness ramp", "fake": "row roll + frame shuffle", "seed": 2027},
                        sort_keys=True)
    if not _guard("video_temporal", per_class["real"], per_class["fake"]):
        return 1
    table = calib_cross.fit_platt("video_temporal", per_class["real"], per_class["fake"],
                                  applicable_to="video",
                                  dataset_sha256=calib_cross.fingerprint(params),
                                  source="合成时序协议 temporal_synthetic_v1（非真实视频）", cfg=cfg,
                                  synthetic=True)
    calib_cross.save(table, cfg)
    _report("video_temporal", per_class["real"], per_class["fake"], table)
    return 0


def run_status() -> int:
    cfg = _cfg()
    st = calib_cross.status(cfg)
    print("目录：%s（min_n=%d）" % (st["dir"], st["min_n"]))
    for name, item in st["sources"].items():
        print("  %-14s %-10s kind=%-5s n=%-4d %s" % (
            name, "已标定" if item["calibrated"] else "未标定", item["kind"], item["n"],
            (item["source"] or "")[:60]))
    return 0


def _write_readme(cfg) -> None:
    """把 provenance 落到表目录，评审一眼能看到"哪个表从哪来、多少样本"。"""
    st = calib_cross.status(cfg)
    lines = ["# 跨模态标定表（provenance）", "",
             "| 源 | 状态 | 类型 | n | 来源 |", "|---|---|---|---|---|"]
    for name, item in st["sources"].items():
        lines.append("| %s | %s | %s | %d | %s |" % (
            name, "已标定" if item["calibrated"] else "未标定", item["kind"], item["n"],
            (item["source"] or "").replace("|", "/")))
    lines += ["", "生成：`python scripts/calibrate_independent.py ...`（见 docs/MULTIMODAL.md §10.4）",
              "说明：Platt 表 p=P(篡改|分)；face_vit 用公开数据集，av_sync/video_temporal 用合成协议；标定集 AUC≤0.6 的源拒绝建表。",
              "未标定的源（%s）在仲裁里只 report_only。"
              % "、".join(k for k, v in st["sources"].items() if not v["calibrated"])]
    (OUT_DIR / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="独立证据族标定（Platt）")
    parser.add_argument("--face-parquet", default="")
    parser.add_argument("--face-n", type=int, default=80)
    parser.add_argument("--audio-parquet", default="")
    parser.add_argument("--audio-n", type=int, default=80)
    parser.add_argument("--av-synthetic", type=int, default=0)
    parser.add_argument("--temporal-synthetic", type=int, default=0)
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args(argv)
    cfg = _cfg()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    code = 0
    if args.status or not (args.face_parquet or args.audio_parquet or args.av_synthetic
                           or args.temporal_synthetic):
        code = run_status()
    if args.face_parquet:
        code |= run_face(Path(args.face_parquet), args.face_n, cfg)
    if args.audio_parquet:
        code |= run_audio(Path(args.audio_parquet), args.audio_n, cfg)
    if args.av_synthetic:
        code |= run_av_synthetic(args.av_synthetic, cfg)
    if args.temporal_synthetic:
        code |= run_temporal_synthetic(args.temporal_synthetic, cfg)
    _write_readme(cfg)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
