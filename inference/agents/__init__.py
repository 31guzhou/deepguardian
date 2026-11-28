"""A 线多模态基线智能体（视频帧抽样 / 音频重复段 / 文本重复段 / 图像取证）。

边界（与 docs/MULTIMODAL.md 一致）：
- 全部为可复现的基线算法，阈值未标定（calibrated=false），输出必须带方法名与 notes；
- video 复用图像通道（帧抽样），audio/text/deepfake 为经典信号启发式，不是训练模型；
- 智能体本身不落库（直接调用时 persisted=false）；经 pipeline.run_multimodal 的接口调用由 pipeline 写 task/report/存证链（persisted=true）。
"""
from __future__ import annotations

from typing import Any, Dict

from ..dgcommon.errors import DGError

__all__ = ["AGENT_METHODS", "analyze"]

AGENT_METHODS = {
    "video": "frame_sampling+image_channel",
    "audio": "wav_stft_dup_splice",
    "text": "ngram_duplicate_span",
    "deepfake": "skin_face_forensics",
    "image": "mvssnet_resfcn+arbiter",
}


def analyze(content_type: str, payload: Any, cfg: Any) -> Dict[str, Any]:
    """按模态分发给对应基线智能体；image 仍走 pipeline（本函数不接受 image）。"""
    ct = str(content_type or "").lower()
    if ct == "video":
        from .video import detect

        return detect(payload, cfg)
    if ct == "audio":
        from .audio import detect

        return detect(payload, cfg)
    if ct == "text":
        from .text import detect

        return detect(payload, cfg)
    if ct == "deepfake":
        from .deepfake import detect

        return detect(payload, cfg)
    raise DGError("unsupported_media", "未知模态: %s（image 请走 /v1/detect/image）" % content_type)
