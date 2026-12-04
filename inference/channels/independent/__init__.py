"""独立证据族（跨模态交叉验证的模型层）：人脸伪造 ViT、音频伪造 wav2vec2、视频时序一致性 RAFT。

与既有的启发式通道（肤色人脸候选 / WAV 重复段 / 抽帧复用图像通道）的区别：
- 这里的每一路都是**预训练模型的前向**，不是几何/统计启发式；
- 每一路只吃原始像素或原始波形，**不消费图像通道的任何输出**（不共享分数、不共享掩膜）；
- 权重放在仓库外（`D:\\data\\models`），下载脚本 `scripts/fetch_independent_models.py`；
  权重缺失 → 该源 `status=unavailable`，调用方必须把它当"没有这一路"，不得降级成启发式冒充。

诚实边界（写进响应 notes，见 docs/MULTIMODAL.md §10）：
- 人脸 ViT（agasta/virtus，MIT）是图像级二分类，**不做时序、不做身份一致性**；
- 音频 wav2vec2（WWWxp/wav2vec2_spoof_dection1，Apache-2.0）是 16 kHz 波形分类，**只判合成语音**；
- 视频时序（RAFT 光流，BSD-3）原任务是光流估计，这里复用它的**光流一致性**作时序证据，
  它不是伪造检测模型，阈值未标定。
"""
from __future__ import annotations

import os
from typing import Any, Dict

__all__ = ["status", "analyze", "KINDS", "FACE", "AUDIO", "TEMPORAL"]

KINDS = ("face", "audio_model", "video_temporal")
FACE = "face"
AUDIO = "audio_model"
TEMPORAL = "video_temporal"


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _exists(path: str) -> bool:
    return bool(path) and os.path.exists(str(path))


def _status_one(kind: str, cfg: Any) -> Dict[str, Any]:
    if kind == FACE:
        path = str(_get(cfg, "independent.face.weights", "") or "")
        return {"kind": kind, "label": "人脸伪造 ViT（virtus，224×224 二分类）",
                "weights": path, "available": _exists(path),
                "label_map": {"Real": 0, "Fake": 1},
                "doc": "docs/MULTIMODAL.md §10.1",
                "limit": "图像级二分类；不做时序/身份一致性；输入人脸裁剪来自肤色候选（仅裁剪，不取分）"}
    if kind == AUDIO:
        path = str(_get(cfg, "independent.audio.weights", "") or "")
        return {"kind": kind, "label": "音频伪造 wav2vec2（spoof/bonafide 二分类）",
                "weights": path, "available": _exists(path),
                "label_map": {"bonafide": 0, "spoof": 1},
                "doc": "docs/MULTIMODAL.md §10.2",
                "limit": "16 kHz 单声道；只判合成语音；长音频按前 N 秒截断"}
    path = str(_get(cfg, "independent.video_temporal.weights", "") or "")
    return {"kind": kind, "label": "视频时序一致性（RAFT 光流残差 + 前后向一致）",
            "weights": path, "available": _exists(path),
            "label_map": {"consistent": 0, "inconsistent": 1},
            "doc": "docs/MULTIMODAL.md §10.3",
            "limit": "复用光流模型，不是伪造检测模型；只覆盖帧间时序异常，不覆盖帧内抠改"}


def status(cfg: Any = None) -> Dict[str, Any]:
    """三路独立源的可用状态；不读权重、不做推理。"""
    items = {kind: _status_one(kind, cfg) for kind in KINDS}
    return {"sources": items,
            "device": str(_get(cfg, "independent.device", "auto") or "auto"),
            "enabled": bool(_get(cfg, "independent.enabled", True)),
            "note": "权重在仓库外；缺失即 unavailable。标定表在 var/calib/crossmodal（无表即未标定，只上报）"}


def analyze(kind: str, payload: Any, cfg: Any) -> Dict[str, Any]:
    """按 kind 分发给对应模型；权重缺失抛 DGError(detector_unavailable)，不静默降级。"""
    from ...dgcommon.errors import DGError

    if not bool(_get(cfg, "independent.enabled", True)):
        raise DGError("detector_unavailable", "独立证据族被 independent.enabled=false 关闭")
    if kind == FACE:
        from .face import detect

        return detect(payload, cfg)
    if kind == AUDIO:
        from .audio_model import detect

        return detect(payload, cfg)
    if kind == TEMPORAL:
        from .video_temporal import detect

        return detect(payload, cfg)
    raise DGError("not_implemented", "未知独立源: %s（可选 %s）" % (kind, ",".join(KINDS)))
