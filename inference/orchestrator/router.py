"""模态路由（A 线中央仲裁智能体的骨架，不实现五路智能体、不引入任何权重）。"""
from __future__ import annotations

from typing import Any, Dict, List

from ..dgcommon.errors import DGError
from ..dgcommon.types import STAGE_ZH

__all__ = ["CAPABILITIES", "route_agents", "capabilities", "not_implemented"]

# 如实标注能力三态（A-2/A-20/X-13）
CAPABILITIES = {
    "image": {
        "status": "implemented",
        "maturity": "baseline_uncalibrated",
        "label": "图像篡改检测",
        "agents": ["image"],
        "model": "MVSS-Net + ResFCN（经现行资产桥接入，0.7/0.3）",
        "evidence": ["original", "deep_mask", "deep_heatmap", "deep_overlay", "trad_mask", "trad_lines"],
        "doc": "A18 4.3 / A23 2.3；B03 3.2-3.5",
    },
    "video": {
        "status": "implemented",
        "maturity": "baseline_uncalibrated",
        "label": "视频帧抽样检测（按 1fps 抽帧复用图像通道；帧抽样参数 X-14 未标定）",
        "agents": ["video"],
        "model": "frame_sampling + image_channel",
        "doc": "A18 4.3；docs/MULTIMODAL.md",
    },
    "audio": {
        "status": "implemented",
        "maturity": "baseline_uncalibrated",
        "label": "音频重复段/拼接启发式（仅 WAV PCM；阈值未标定）",
        "agents": ["audio"],
        "model": "wav_stft_dup_splice（numpy）",
        "doc": "A18 4.1.2.2；docs/MULTIMODAL.md",
    },
    "text": {
        "status": "implemented",
        "maturity": "baseline_uncalibrated",
        "label": "文本重复段落检测（复制粘贴型；阈值未标定）",
        "agents": ["text"],
        "model": "ngram_duplicate_span（numpy）",
        "doc": "A18 4.1.2.2；docs/MULTIMODAL.md",
    },
    "deepfake": {
        "status": "implemented",
        "maturity": "baseline_uncalibrated",
        "label": "深度伪造图像取证启发式（肤色人脸候选；无 deepfake 模型，阈值未标定）",
        "agents": ["deepfake"],
        "model": "skin_face_forensics（cv2+numpy）",
        "doc": "A18 2.6.2；docs/MULTIMODAL.md",
    },
}


def route_agents(content_type: str) -> List[str]:
    ct = str(content_type or "image").lower()
    if ct == "image":
        return ["image"]
    if ct == "video":
        return ["video"]
    if ct not in CAPABILITIES:
        raise DGError("unsupported_media", "unknown content_type: %s" % ct)
    return [ct]


def capabilities(cfg: Any = None) -> Dict[str, Any]:
    deep = {"available": False, "backend": "unavailable", "device": "cpu", "detail": "not initialised"}
    trad = {"backend": "unavailable", "detail": "not importable"}
    try:
        from ..channels import registry

        st = registry.status(cfg)
        deep = st.get("deep", deep)
        trad = st.get("traditional", trad)
    except Exception as exc:  # 能力查询不得因通道未装依赖而失败
        deep = dict(deep, detail="registry unavailable: %s" % exc)

    return {
        "content_types": CAPABILITIES,
        "orchestrator": {
            "mode": "modality_dispatch",
            "responsibilities": ["modality_route", "scene_config", "load_balance"],
            "fusion_weights": "未给定（不编造数值）",
            "note": "A 线中央仲裁只做模态分发：image 走双通道+仲裁，video/audio/text/deepfake 各走一个基线智能体；不做跨模态置信度加权/冲突裁决",
        },
        "channels": {
            "deep": deep,
            "traditional": trad,
            "arbiter": {
                "operator": "noisy_or_2d",
                "tau_weight": 0.5,
                "thr_prob": 0.50,
                "stages": list(STAGE_ZH.keys()),
                "note": "B 线证据级仲裁（与 A 线中央仲裁智能体无关，不可互换）",
            },
        },
        "scenes": ["free", "judicial", "financial", "ticket"],
        "generated": _generated_status(cfg),
        "limits": {
            "max_upload_bytes": 524288000,
            "max_batch_files": 50,
            "max_image_bytes": 10485760,
            "max_audio_bytes": 52428800,
            "max_video_bytes": 209715200,
            "max_text_chars": 10000,
        },
        "version": "1.0.0",
    }


def not_implemented(content_type: str) -> DGError:
    err = DGError("not_implemented", "content_type=%s 不在本轮实现范围" % content_type)
    err.details.update({"content_type": content_type, "status": "not_implemented"})
    return err


def _generated_status(cfg: Any = None) -> Dict[str, Any]:
    """AIGC/整幅生成判据族的对外可见状态（只报状态，不暴露判据内部阈值）。"""
    try:
        from ..channels.generated import status as gen_status

        st = gen_status(cfg)
        return {
            "enabled": bool(st.get("enabled")),
            "predicates": {k: {"status": v.get("status"), "applicable_to": v.get("applicable_to"),
                               "report_only": bool(v.get("report_only"))}
                           for k, v in (st.get("predicates") or {}).items()},
            "note": st.get("note", ""),
        }
    except Exception as exc:  # noqa: BLE001  能力查询不得因判据包缺失而失败
        return {"enabled": False, "predicates": {}, "note": "generated 不可用：%s" % exc}
