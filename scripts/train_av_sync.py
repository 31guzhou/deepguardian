"""训练 L4-model 后端：唇音同步的可学习判别器（无外部权重，自建合成 A/V 训练）。

为什么需要：lite 版是**固定的互相关 + 阈值**，在音乐/旁白/多人对话上不稳。model 版把同一批
证据（互相关、对齐偏移、静音结构、两路包络的形态统计）交给一个小 MLP，用合成数据学会
"什么形状才算同步"，输出概率。

为避免"自己造数据骗自己"，训练集必须包含**难负样本**：时间平移、时域拉伸、振幅重排、
与音频无关的随机口型序列、几乎无人声的片段。

用法：
    python scripts/train_av_sync.py --out D:\\data\\models\\av_sync.pt --epochs 40
产物：权重 + 同目录 metrics.json（AUC/F1@0.5）+ 训练配置，供 av.backend=model 使用。

时间轴口径：视频帧率 12 fps、音频包络窗率 sr/hop，`av_sync.features` 会先按视频时长裁音频
再重采样到帧数；训练与推理共用同一个 `features()`，否则权重对不上。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.agents import av_sync  # noqa: E402
from inference.dgcommon.config import load_config  # noqa: E402

SKIN_BGR = (120, 150, 200)
FPS = 12.0
DUR = 4.0


def synth_pair(rng: np.random.Generator, synced: bool, h=72, w=72, n=48, sr=16000):
    """造一对 (frames, wav)：synced=True 口型跟随音频，否则用难负样本。"""
    t = np.linspace(0, DUR, n)
    f = float(rng.uniform(1.5, 5.0))
    env_a = 0.5 + 0.5 * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28))
    env_a = np.clip(env_a + rng.normal(0, 0.08, n), 0.0, 1.0)
    if synced:
        env_m = env_a
        mode = "synced"
    else:
        mode = str(rng.choice(["shift", "stretch", "shuffle", "unrelated", "silent"]))
        if mode == "shift":
            env_m = np.roll(env_a, int(rng.integers(6, 16)))
        elif mode == "stretch":
            x = np.linspace(0, 1, n)
            env_m = np.interp(x * float(rng.uniform(0.6, 1.6)), np.linspace(0, 1, n), env_a)
        elif mode == "shuffle":
            env_m = rng.permutation(env_a)
        elif mode == "unrelated":
            env_m = 0.5 + 0.5 * np.sin(2 * np.pi * float(rng.uniform(6, 14)) * t)
        else:
            env_m = np.clip(0.5 + 0.5 * np.sin(2 * np.pi * f * t), 0, 1)
            env_a = np.clip(rng.normal(0, 0.05, n), 0, 1)
    frames = []
    for v in env_m:
        img = np.full((h, w, 3), 40, dtype=np.uint8)
        img[6:54, 14:58] = SKIN_BGR
        mouth = int(255 * (1.0 - 0.8 * float(v)))
        img[34:50, 24:48] = mouth
        frames.append(img)
    seg = int(sr * DUR / n)
    wav = np.concatenate([
        (0.15 + 0.35 * float(v)) * np.sin(2 * np.pi * 200 * np.arange(seg) / sr)
        for v in env_a]).astype(np.float32)
    return frames, wav, mode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=r"D:\data\models\av_sync.pt")
    ap.add_argument("--samples", type=int, default=600)
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--seed", type=int, default=20261129)
    args = ap.parse_args()

    import torch
    import torch.nn as nn

    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)
    cfg = load_config()
    device = "cuda" if torch.cuda.is_available() else "cpu"

    xs, ys = [], []
    for i in range(args.samples):
        synced = (i % 2 == 0)
        frames, wav, _mode = synth_pair(rng, synced)
        feat, _meta = av_sync.features(frames, wav, 16000, cfg, FPS)
        xs.append(np.asarray(feat, dtype=np.float32))
        ys.append(1.0 if synced else 0.0)
    X = torch.tensor(np.stack(xs), dtype=torch.float32, device=device)
    Y = torch.tensor(np.asarray(ys), dtype=torch.float32, device=device).unsqueeze(1)
    print("训练集 %d，设备 %s，特征 %d 维" % (len(xs), device, X.shape[1]))

    n_val = max(100, len(xs) // 5)
    Xtr, Ytr, Xva, Yva = X[n_val:], Y[n_val:], X[:n_val], Y[:n_val]

    model = nn.Sequential(nn.Linear(X.shape[1], 24), nn.ReLU(),
                          nn.Linear(24, 8), nn.ReLU(), nn.Linear(8, 1)).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=2e-3)
    lossf = nn.BCEWithLogitsLoss()
    for ep in range(args.epochs):
        model.train()
        perm = torch.randperm(Xtr.shape[0], device=device)
        total = 0.0
        for k in range(0, Xtr.shape[0], 64):
            idx = perm[k:k + 64]
            opt.zero_grad()
            loss = lossf(model(Xtr[idx]), Ytr[idx])
            loss.backward()
            opt.step()
            total += float(loss.detach()) * idx.numel()
        if (ep + 1) % 10 == 0:
            model.eval()
            with torch.no_grad():
                p = torch.sigmoid(model(Xva))
                acc = float(((p > 0.5).float() == Yva).float().mean())
            print("epoch %2d  loss %.4f  val_acc %.3f" % (ep + 1, total / Xtr.shape[0], acc))

    model.eval()
    with torch.no_grad():
        pv = torch.sigmoid(model(Xva)).cpu().numpy().ravel()
    yv = Yva.cpu().numpy().ravel()
    order = np.argsort(pv)
    ranks = np.empty_like(order)
    ranks[order] = np.arange(1, pv.size + 1)
    pos = yv == 1
    auc = float((ranks[pos].sum() - pos.sum() * (pos.sum() + 1) / 2) / max(1, pos.sum() * (~pos).sum()))
    pred = pv > 0.5
    tp = int(np.sum(pred & pos))
    prec = tp / max(1, int(pred.sum()))
    rec = tp / max(1, int(pos.sum()))
    f1 = 2 * prec * rec / max(1e-9, prec + rec)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(),
                "in_features": int(X.shape[1]),
                "feature_names": list(av_sync.FEATURE_NAMES),
                "train": {"samples": args.samples, "epochs": args.epochs, "seed": args.seed,
                          "device": device, "synthetic": True, "fps": FPS,
                          "note": "自建合成 A/V（含平移/拉伸/重排/无关/近静音五类难负样本）；"
                                  "真实视频训练需 ffmpeg 解码 D:\\data\\FakeTT_DATA_OPENSOURCE（M3）"}},
               out)
    metrics = {"auc": round(auc, 4), "f1_at_05": round(float(f1), 4),
               "val_n": int(yv.size), "device": device, "weights": str(out)}
    (out.parent / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())