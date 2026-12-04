"""视频时序一致性独立源：RAFT 光流残差 + 前后向一致性（torchvision RAFT-large 权重）。

诚实边界：
- RAFT 的原任务是**光流估计**，这里复用它的"帧间运动建模"来量时序一致性，**它不是伪造检测模型**；
- 只覆盖帧间时序异常（换帧/插帧/抖动/拼接痕迹），不覆盖帧内抠改（那仍归图像通道）；
- 阈值锚点全部自定、未标定（calibrated=false），只能当证据强度。

独立性：只吃连续原始帧（不经图像通道、不抽 1fps 关键帧）。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ...dgcommon.errors import DGError

__all__ = ["detect", "analyze_frames", "score_flow_pair", "unload"]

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
    path = str(_get(cfg, "independent.video_temporal.weights", "") or "")
    if not path or not os.path.exists(path):
        raise DGError("detector_unavailable", "视频时序权重缺失：independent.video_temporal.weights=%s"
                      % path, details={"weights": path})
    device = _device(cfg)
    key = (path, device)
    if key in _MODEL_CACHE:
        return _MODEL_CACHE[key]
    try:
        import torch
        from torchvision.models.optical_flow import raft_large

        net = raft_large(weights=None, progress=False)
        blob = torch.load(path, map_location="cpu")
        state = blob.get("state_dict", blob) if isinstance(blob, dict) else blob
        state = {k.replace("module.", ""): v for k, v in state.items()}
        net.load_state_dict(state, strict=False)
        net.eval()
        net.to(device)
    except Exception as exc:  # noqa: BLE001
        raise DGError("detector_unavailable", "视频时序模型加载失败：%s" % exc, details={"weights": path})
    _MODEL_CACHE[key] = (net, device)
    return _MODEL_CACHE[key]


def unload() -> None:
    _MODEL_CACHE.clear()


def _to_tensor(frames: List[np.ndarray], cfg: Any, device: str) -> Any:
    """BGR uint8 帧 → [1,3,H,W] float 0-1，H/W 裁到 8 的倍数（RAFT 要求）。"""
    import cv2
    import torch

    max_side = int(_get(cfg, "independent.video_temporal.max_side", 448))
    h = min(f.shape[0] for f in frames)
    w = min(f.shape[1] for f in frames)
    scale = min(1.0, max_side / float(max(h, w)))
    h2, w2 = int(round(h * scale)) // 8 * 8, int(round(w * scale)) // 8 * 8
    h2, w2 = max(64, h2), max(64, w2)
    arrs = []
    for f in frames:
        rgb = cv2.cvtColor(cv2.resize(f, (w2, h2), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        arrs.append(rgb.astype(np.float32) / 255.0)
    stacked = np.stack(arrs)  # N,H,W,3
    return torch.from_numpy(stacked.transpose(0, 3, 1, 2)).to(device)


def score_flow_pair(net: Any, img1: Any, img2: Any, iters: int = 12) -> Dict[str, float]:
    """一对帧的时序指标：重采样残差 + 前后向一致性误差。

    torchvision 的 RAFT.forward(image1, image2, num_flow_updates=iters) 直接返回 [B,2,H,W] 光流。
    """
    import torch

    with torch.no_grad():
        preds = net(img1, img2, num_flow_updates=iters)
        flow_fwd = preds[-1] if isinstance(preds, (list, tuple)) else preds
        warped = _warp_with_flow(img2, flow_fwd)
        residual = float((img1 - warped).abs().mean().item())
        preds_b = net(img2, img1, num_flow_updates=iters)
        flow_bwd = preds_b[-1] if isinstance(preds_b, (list, tuple)) else preds_b
        back_warped = _warp_with_flow(flow_bwd, -flow_fwd)
        cons = float((flow_fwd + back_warped).abs().mean().item())
    return {"residual": residual, "consistency": cons}


def _warp_with_flow(src: Any, flow: Any) -> Any:
    """按光流把 src 采到参考帧网格（双线性）。"""
    import torch
    import torch.nn.functional as F

    b, _c, h, w = src.shape
    yy, xx = torch.meshgrid(torch.arange(h, device=src.device, dtype=torch.float32),
                            torch.arange(w, device=src.device, dtype=torch.float32), indexing="ij")
    gx = xx.unsqueeze(0) + flow[:, 0]
    gy = yy.unsqueeze(0) + flow[:, 1]
    nx = 2.0 * gx / max(w - 1, 1) - 1.0
    ny = 2.0 * gy / max(h - 1, 1) - 1.0
    grid = torch.stack([nx, ny], dim=-1)
    return F.grid_sample(src, grid, mode="bilinear", padding_mode="border", align_corners=True)


def _score_from_metrics(residual: float, cons: float, cfg: Any) -> float:
    """残差/一致性 → [0,1] 可疑度；锚点自定（待标定），不是概率。"""
    r_tau = float(_get(cfg, "independent.video_temporal.residual_tau", 0.06))
    c_tau = float(_get(cfg, "independent.video_temporal.consistency_tau", 1.2))
    r = min(1.0, max(0.0, residual / max(r_tau, 1e-6)))
    c = min(1.0, max(0.0, cons / max(c_tau, 1e-6)))
    return float(0.5 * r + 0.5 * c)


def analyze_frames(frames: List[np.ndarray], cfg: Any) -> Dict[str, Any]:
    """连续帧序列 → 时序一致性证据（帧数不足 2 时 undetermined）。"""
    if len(frames) < 2:
        return {"status": "undetermined", "score": None, "metrics": {"frames": len(frames)},
                "notes": ["帧数不足 2，无法计算帧间时序证据"]}
    net, device = _load(cfg)
    max_pairs = int(_get(cfg, "independent.video_temporal.max_pairs", 8))
    tensor = _to_tensor(frames[: max_pairs + 1], cfg, device)
    iters = int(_get(cfg, "independent.video_temporal.iters", 12))
    pairs = []
    for i in range(min(max_pairs, tensor.shape[0] - 1)):
        pairs.append(score_flow_pair(net, tensor[i: i + 1], tensor[i + 1: i + 2], iters=iters))
    residual = float(np.mean([p["residual"] for p in pairs]))
    cons = float(np.mean([p["consistency"] for p in pairs]))
    score = _score_from_metrics(residual, cons, cfg)
    return {"status": "ok", "score": score,
            "metrics": {"pairs": len(pairs), "residual_mean": round(residual, 6),
                        "consistency_mean": round(cons, 6),
                        "frames": len(frames), "model": "raft_large", "device": device},
            "notes": ["RAFT 光流残差 + 前后向一致性；**不是伪造检测模型**，只覆盖帧间时序异常",
                      "锚点 residual_tau/consistency_tau 自定、未标定（calibrated=false）"]}


def detect(payload: Dict[str, Any], cfg: Any) -> Dict[str, Any]:
    """字节入口：解出前 N 帧（原生帧率，不抽关键帧）→ analyze_frames。"""
    import cv2
    import tempfile
    from pathlib import Path

    blob = (payload or {}).get("bytes") or b""
    if not blob:
        raise DGError("invalid_request", "未收到视频数据")
    max_pairs = int(_get(cfg, "independent.video_temporal.max_pairs", 8))
    fd, tmp = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)  # Windows：写文件前关句柄，否则 cv2 打开会 32 冲突
    Path(tmp).write_bytes(blob)
    cap = None
    frames: List[np.ndarray] = []
    try:
        cap = cv2.VideoCapture(tmp)
        if not cap.isOpened():
            raise DGError("unsupported_media", "视频无法解码（时序通道需要 cv2/ffmpeg 支持）")
        while len(frames) < max_pairs + 1:
            ok, frame = cap.read()
            if not ok:
                break
            frames.append(frame)
    finally:
        if cap is not None:
            cap.release()
        try:
            os.remove(tmp)
        except OSError:
            pass
    return analyze_frames(frames, cfg)
