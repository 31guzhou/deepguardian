"""跨模态仲裁（报告态引擎）：证据族记账 + 标定归一 + 冲突策略。

它和 `arbiter/nsource.py` 的区别：
- `nsource` 是**图像通道内部**的证据级仲裁（稀疏/稠密/块级在像素坐标上合并），与模态无关；
- 本模块只处理**跨模态**的标量证据（图片通道、视频帧、音视频一致性、音频重复段、文本重复段），
  像素级融合不在这里做，两套东西不得混说（docs/MULTIMODAL.md §5）。

三条硬规则：
1. **同族只算一次**：视频帧证据派生自图像通道，族标记为 image；同族多源取最大值，不求和，
   否则同一份证据被数两遍，置信度虚高（这是"证据不独立"的保守处理，不是把依赖说成独立）。
2. **未标定不入融合**：没有标定表的源只上报（report_only），不参与 fused_p；
   独立且已标定的族不足 2 个时，整个仲裁状态就是 `report_only`，**不产出裁决**。
3. **冲突不强行合并**：两族都标定且分歧超过门槛 → status=conflict、human_review=true，
   并列两方证据；只有配置 `crossmodal.mode=adjudicate` 且满足 1/2 条时才允许给出裁决建议。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from . import calib_cross

__all__ = ["Source", "FAMILY_OF", "arbitrate", "image_source", "video_frames_source",
           "av_source", "audio_source", "audio_model_source", "face_source",
           "face_model_source", "temporal_source", "text_source", "families_of"]

FAMILY_OF = {
    "image_channel": "image",
    "video_frames": "image",       # 派生：视频帧复用图像通道 → 同族
    "face_forgery": "face",        # 经典人脸取证启发式（同族、不独立）
    "face_vit": "face",            # 预训练 ViT（独立模型）
    "av_sync": "av",
    "audio_dup": "audio",          # 相似矩阵启发式
    "audio_ssl": "audio",          # wav2vec2 预训练模型（独立）
    "video_temporal": "temporal",  # RAFT 光流一致性（独立）
    "text_dup": "text",
}
# 参与融合前必须独立于其它族的族（派生族不算独立证据）
_DERIVED = {"video_frames": "image_channel"}


@dataclass
class Source:
    name: str
    score: Optional[float]                    # 自有尺度原始分（可空：该路没给结论）
    note: str = ""
    applicable_to: str = "any"
    independent: Optional[bool] = None        # None = 按 FAMILY_OF 默认判断
    evidence: Dict[str, Any] = field(default_factory=dict)

    @property
    def family(self) -> str:
        return FAMILY_OF.get(self.name, self.name)

    def to_dict(self, p: Optional[float]) -> Dict[str, Any]:
        return {
            "name": self.name, "family": self.family,
            "score_raw": None if self.score is None else round(float(self.score), 4),
            "p": None if p is None else round(float(p), 4),
            "calibrated": p is not None,
            "independent": self.independence,
            "report_only": p is None,
            "note": self.note,
            "evidence": dict(self.evidence),
        }

    @property
    def independence(self) -> bool:
        if self.independent is not None:
            return bool(self.independent)
        return self.name not in _DERIVED


def families_of(sources: Sequence[Source]) -> List[str]:
    seen: List[str] = []
    for src in sources:
        if src.family not in seen:
            seen.append(src.family)
    return seen


def arbitrate(sources: Sequence[Source], cfg: Any) -> Dict[str, Any]:
    """对本次材料的所有标量证据做跨模态仲裁；永远返回结构（不抛异常）。"""
    mode = str(_get(cfg, "crossmodal.mode", "report_only") or "report_only")
    theta = float(_get(cfg, "crossmodal.theta_conflict", 0.35))
    thr = float(_get(cfg, "crossmodal.thr_fake", 0.50))
    review_on_conflict = bool(_get(cfg, "crossmodal.conflict_review", True))

    rows: List[Dict[str, Any]] = []
    p_by_family: Dict[str, float] = {}
    any_score = False
    for src in sources:
        p = None
        if src.score is not None:
            any_score = True
            p = calib_cross.to_p(src.name, float(src.score), cfg, src.applicable_to)
        row = src.to_dict(p)
        rows.append(row)
        # 族内取最大值：派生源（视频帧）与图像通道同族，合并时不求和
        if p is not None:
            p_by_family[src.family] = max(p_by_family.get(src.family, 0.0), float(p))

    families = families_of(sources)
    calibrated_families = sorted(p_by_family)
    notes: List[str] = []
    if not any_score:
        status, verdict_hint = "undetermined", None
        notes.append("所有证据源都没给结论，仲裁不猜")
    elif len(families) < 2:
        status, verdict_hint = "single_source", None
        notes.append("只有一个证据族（%s）：没有跨模态可比对象，不产出裁决" % (families[0] if families else "无"))
    elif len(calibrated_families) < 2:
        status, verdict_hint = "report_only", None
        missing = [f for f in families if f not in p_by_family]
        notes.append("已标定且独立的证据族不足 2 个（缺 %s）：只上报，不融合（calib_cross 无表即未标定）"
                     % (",".join(missing) or "无"))
    else:
        fused = 1.0 - _prod(p_by_family[f] for f in calibrated_families)
        spread = max(p_by_family.values()) - min(p_by_family.values())
        conflict = spread >= theta
        verdict_hint = "fake" if fused >= thr else "real"
        status = "conflict" if conflict else "agree"
        notes.append("族间噪声或合并：p = 1-Π(1-p_i)，参与族 = %s，fused_p = %.4f" % (
            ",".join(calibrated_families), fused))
        if conflict:
            notes.append("族间分歧 %.2f ≥ %.2f：并列两方证据，不强行合并" % (spread, theta))
    if status in ("agree", "conflict"):
        notes.append("模式=%s；%s" % (mode, "报告态不覆盖单路结论，裁决建议仅供复核"
                                        if mode != "adjudicate" else "adjudicate：分歧转人工，一致才给裁决建议"))

    fused_p = None
    if len(calibrated_families) >= 2:
        fused_p = round(1.0 - _prod(p_by_family[f] for f in calibrated_families), 6)
    applied = bool(mode == "adjudicate" and fused_p is not None and status in ("agree", "conflict"))
    return {
        "status": status,
        "mode": mode,
        "calibrated": bool(fused_p is not None),
        "families": families,
        "calibrated_families": calibrated_families,
        "sources": rows,
        "fused_p": fused_p if status not in ("single_source", "report_only", "undetermined") else None,
        "conflict": status == "conflict",
        "human_review": bool(status == "conflict" and review_on_conflict),
        "verdict_hint": verdict_hint if status in ("agree", "conflict") else None,
        "applied": applied,
        "notes": notes,
    }


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _prod(values: Sequence[float]) -> float:
    """噪声或的互补量：Π(1-p_i)，p_i 为各独立族的篡改概率。"""
    out = 1.0
    for v in values:
        out *= max(1e-9, 1.0 - max(0.0, min(1.0, float(v))))
    return out


# ---------------------------------------------------------------- 证据装配

def image_source(data: Dict[str, Any], cfg: Any) -> Source:
    """图像通道（或单帧）的原始得分 → image 族证据。"""
    score = data.get("max_score")
    return Source("image_channel", None if score is None else float(score),
                  note="图像通道证据级仲裁后的综合分（与像素级融合同源，不重复计数）",
                  applicable_to="image",
                  evidence={"verdict": data.get("verdict"), "stage": (data.get("metrics") or {}).get("stage")})


def video_frames_source(frames: Sequence[Dict[str, Any]], cfg: Any) -> Source:
    """视频抽帧结论 → image 族（派生）证据：同族只取最大值。"""
    if not frames:
        return Source("video_frames", None, note="视频无可用帧", applicable_to="video")
    score = max(float(f.get("max_score") or 0.0) for f in frames)
    return Source("video_frames", score, applicable_to="video",
                  note="视频帧证据派生自图像通道（同族，不独立）",
                  evidence={"sampled": len(frames), "frames_fake": sum(1 for f in frames if f.get("verdict") == "fake")})


def av_source(result: Dict[str, Any], cfg: Any) -> Source:
    """音视频一致性（lite）：低同步相关 = 可疑，分值与"篡改可能性"同向。"""
    status = str((result or {}).get("status") or "")
    score = (result or {}).get("score")
    if status != "ok" or score is None:
        return Source("av_sync", None, applicable_to="video",
                      note="跨模态一致性无结论：%s" % ";".join((result or {}).get("notes") or []))
    return Source("av_sync", float(score), applicable_to="video",
                  note="lite 版口型×音频包络互相关；音乐/旁白会假阳性（report_only 默认）",
                  evidence={"corr": (result or {}).get("corr"), "backend": (result or {}).get("backend")})


def audio_source(result: Dict[str, Any], cfg: Any) -> Source:
    score = None
    dup = (result or {}).get("metrics", {}).get("dup_similarity")
    if dup is not None:
        score = max(0.0, (float(dup) - 0.5) * 2.0)
    return Source("audio_dup", score, applicable_to="audio",
                  note="音频重复段/拼接启发式（仅 WAV）",
                  evidence={"verdict": (result or {}).get("verdict")})


def text_source(result: Dict[str, Any], cfg: Any) -> Source:
    score = (result or {}).get("max_score")
    return Source("text_dup", None if score is None else float(score), applicable_to="text",
                  note="文本重复段落检测（复制粘贴型）",
                  evidence={"verdict": (result or {}).get("verdict")})


def face_source(result: Dict[str, Any], cfg: Any) -> Source:
    """经典人脸取证启发式（agents/deepfake）→ face 族，标 independent=false。"""
    score = (result or {}).get("max_score")
    return Source("face_forgery", None if score is None else float(score), applicable_to="image",
                  independent=False,
                  note="肤色候选+高通/块效应/色度启发式；不是 deepfake 模型",
                  evidence={"verdict": (result or {}).get("verdict")})


def face_model_source(result: Dict[str, Any], cfg: Any) -> Source:
    """预训练 ViT（independent.face）→ face 族里的独立模型证据。"""
    status = str((result or {}).get("status") or "")
    score = (result or {}).get("score")
    if status != "ok" or score is None:
        return Source("face_vit", None, applicable_to="image",
                      note="人脸伪造模型无结论：%s" % ";".join((result or {}).get("notes") or []))
    return Source("face_vit", float(score), applicable_to="image",
                  note="vit (virtus) 前向；图像级二分类，不做时序/身份一致性",
                  evidence=dict((result or {}).get("metrics") or {}))


def audio_model_source(result: Dict[str, Any], cfg: Any) -> Source:
    """wav2vec2 语音反欺骗（independent.audio）→ audio 族（与启发式同族取最大）。"""
    status = str((result or {}).get("status") or "")
    score = (result or {}).get("score")
    if status != "ok" or score is None:
        return Source("audio_ssl", None, applicable_to="audio",
                      note="音频伪造模型无结论：%s" % ";".join((result or {}).get("notes") or []))
    return Source("audio_ssl", float(score), applicable_to="audio",
                  note="wav2vec2 语音反欺骗前向；只判合成语音",
                  evidence=dict((result or {}).get("metrics") or {}))


def temporal_source(result: Dict[str, Any], cfg: Any) -> Source:
    """RAFT 时序一致性（independent.video_temporal）→ temporal 族。"""
    status = str((result or {}).get("status") or "")
    score = (result or {}).get("score")
    if status != "ok" or score is None:
        return Source("video_temporal", None, applicable_to="video",
                      note="时序通道无结论：%s" % ";".join((result or {}).get("notes") or []))
    return Source("video_temporal", float(score), applicable_to="video",
                  note="RAFT 光流残差+前后向一致性；不是伪造检测模型",
                  evidence=dict((result or {}).get("metrics") or {}))
