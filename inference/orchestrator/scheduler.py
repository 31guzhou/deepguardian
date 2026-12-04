"""调度中枢：把"模态分发"升级为"带预算的执行计划"。

分工（不许混说）：
- 模态分发只回答"哪一路"（router.route_agents）；
- 本模块回答"先跑什么、依赖谁、超时多久、失败重试还是降级、预算不够砍谁、证据弱要不要升级重跑"。

三条边界（写进响应轨迹，评审可直接看）：
1. **协作式超时**：超时在步边界检查，不能抢占正在推理的模型；步骤返回后若已超时，结果作废并记账。
2. **预算优先于穷举**：任何一步开始前先看剩余预算，不够就走截断（truncated_budget），不硬跑。
3. **升级只做有增益的那一种**：视频证据弱 → 提高抽样率重跑；图像通道的上采样已由 CRAF R0 在内部完成，
   调度层不再重复"高分辨率重跑"（重复只会拉长耗时，不增加证据）。

计划（Plan）是纯数据，可测试、可落盘；执行（execute）只认一个"跑某一步"的回调，便于替换与单测。
"""
from __future__ import annotations

import hashlib
import json
import time

import numpy as np
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..dgcommon.errors import DGError

__all__ = ["Step", "Plan", "devise", "devise_escalation", "execute", "run_material",
           "plan_dict", "TRANSIENT_CODES"]

# 可重试的错误：环境/资源类，重试有意义；参数/格式类重试只会重复失败
TRANSIENT_CODES = frozenset({"internal_error", "detector_unavailable", "timeout", "resource_busy",
                             "callback_failed"})


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


@dataclass
class Step:
    """一步执行：谁、依赖谁、预算多少、失败了怎么办。"""
    sid: str
    label: str
    agent: str
    depends_on: Tuple[str, ...] = ()
    est_ms: float = 500.0
    timeout_ms: Optional[float] = None      # None = 取 est_ms*3，再被剩余预算截短
    retries: int = 1
    on_fail: str = "degrade"               # degrade | skip | abort
    degrade_note: str = ""
    optional: bool = False                  # True：失败/跳过不影响主结论

    def __post_init__(self) -> None:
        if self.timeout_ms is None:
            self.timeout_ms = max(self.est_ms * 3.0, float(_MIN_TIMEOUT_MS))

    def to_dict(self) -> Dict[str, Any]:
        return {"sid": self.sid, "label": self.label, "agent": self.agent,
                "depends_on": list(self.depends_on), "est_ms": round(float(self.est_ms), 1),
                "timeout_ms": round(float(self.timeout_ms or 0.0), 1), "retries": int(self.retries),
                "on_fail": self.on_fail, "optional": bool(self.optional)}


_MIN_TIMEOUT_MS = 50.0


@dataclass
class Plan:
    content_type: str
    steps: List[Step] = field(default_factory=list)
    escalation: Optional[List[Step]] = None
    budget_ms: float = 120000.0
    reasons: List[Dict[str, str]] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def deps_of(self, sid: str) -> Tuple[str, ...]:
        for step in self.steps:
            if step.sid == sid:
                return step.depends_on
        return ()

    def to_dict(self, with_sha: bool = True) -> Dict[str, Any]:
        out = {
            "content_type": self.content_type,
            "budget_ms": round(float(self.budget_ms), 1),
            "steps": [s.to_dict() for s in self.steps],
            "escalation": [s.to_dict() for s in (self.escalation or [])],
            "reasons": list(self.reasons),
            "notes": list(self.notes),
        }
        if with_sha:
            out["plan_sha256"] = _plan_sha(self)
        return out


def _plan_sha(plan: Plan) -> str:
    payload = json.dumps(plan.to_dict(with_sha=False), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- 计划生成

def devise(content_type: str, cfg: Any, probe: Optional[Dict[str, Any]] = None) -> Plan:
    """按模态生成执行计划（不执行任何检测，纯决策）。

    probe：材料已知信息（字节数/时长估算），无则用保守默认。
    """
    ct = str(content_type or "").lower()
    budget = float(_get(cfg, "orchestrator.planning.budget_ms", 120000))
    retries = int(_get(cfg, "orchestrator.planning.retries", 1))
    plan = Plan(content_type=ct, budget_ms=budget, reasons=[])
    plan.reasons.append({"rule": "P1", "why": "统一预算 %.0f ms；每步开工前先看剩余预算" % budget})

    if ct == "video":
        frames = int(_get(cfg, "multimodal.video.max_frames", 6))
        per_frame = float(_get(cfg, "orchestrator.planning.est_ms.frame", 600.0))
        plan.steps.append(Step(
            "decode", "解码并抽样", "video.decode",
            est_ms=float(_get(cfg, "orchestrator.planning.est_ms.decode", 500.0)),
            retries=retries, on_fail="abort", degrade_note="视频无法解码"))
        plan.steps.append(Step(
            "frames_image", "逐帧复用图像通道", "video.frames_image",
            depends_on=("decode",),
            est_ms=per_frame * max(1, frames),
            retries=retries, on_fail="degrade",
            degrade_note="帧级检测失败：视频结论降为 undetermined，不猜"))
        if bool(_get(cfg, "av.enabled", True)):
            plan.steps.append(Step(
                "av_sync", "音视频一致性（lite）", "av_sync.lite",
                depends_on=("decode",),
                est_ms=float(_get(cfg, "orchestrator.planning.est_ms.av_sync", 2500.0)),
                retries=retries, on_fail="skip", optional=True,
                degrade_note="无音轨/无 ffmpeg：跨模态一致性证据缺失，不降级成猜"))
            plan.reasons.append({"rule": "P2", "why": "视频含音轨，追加跨模态一致性证据源（默认 report_only）"})
        if bool(_get(cfg, "independent.enabled", True)):
            plan.steps.append(Step(
                "video_temporal", "视频时序一致性（RAFT 光流）", "independent.video_temporal",
                depends_on=("decode",),
                est_ms=float(_get(cfg, "orchestrator.planning.est_ms.video_temporal", 4000.0)),
                retries=0, on_fail="skip", optional=True,
                degrade_note="时序权重缺失/显存不足：时序证据缺失，不当结论"))
            plan.steps.append(Step(
                "audio_model", "音频伪造（wav2vec2）", "independent.audio_model",
                depends_on=("decode",),
                est_ms=float(_get(cfg, "orchestrator.planning.est_ms.audio_model", 2500.0)),
                retries=0, on_fail="skip", optional=True,
                degrade_note="无音轨/无 ffmpeg/模型缺失：音频模型证据缺失，不降级成猜"))
            plan.reasons.append({"rule": "P4", "why": "独立模型族：时序与音频模型各自成族，供跨模态仲裁（需先标定才裁决）"})
        plan.escalation = [
            Step("decode_dense", "解码并加密抽样", "video.decode",
                 est_ms=float(_get(cfg, "orchestrator.planning.est_ms.decode", 500.0))),
            Step("frames_image_dense", "逐帧复用图像通道（加密）", "video.frames_image_dense",
                 depends_on=("decode_dense",),
                 est_ms=per_frame * max(1, frames * 2)),
        ]
        plan.reasons.append({"rule": "P3", "why": "证据弱（无帧命中/undetermined/置信度中带）才升级加密抽样"})
        return plan

    budget_ok = ct in ("audio", "text", "deepfake")
    if not budget_ok:
        raise DGError("unsupported_media", "调度中枢不认识的模态: %s（image 由图像通道内部编排）" % ct)
    step = Step(
        "agent", "基线智能体", "agents.%s" % ct,
        est_ms=float(_get(cfg, "orchestrator.planning.est_ms.agent", 2000.0)),
        retries=retries, on_fail="abort",
    )
    plan.steps.append(step)
    plan.notes.append("%s 为单部件材料：计划只有一步，调度收益在预算/重试记账，不在分解" % ct)
    return plan


def devise_escalation(content_type: str, cfg: Any, remaining_ms: float,
                      reason: str) -> Optional[Plan]:
    """升级重跑：只对"提高抽样率确有新证据"的视频开放；其余模态返回 None 并说明原因。"""
    ct = str(content_type or "").lower()
    if not bool(_get(cfg, "orchestrator.planning.escalate", True)):
        return None
    if ct != "video":
        return None
    base = devise(ct, cfg)
    if not base.escalation:
        return None
    needed = sum(s.est_ms for s in base.escalation)
    margin = float(_get(cfg, "orchestrator.planning.escalate_margin_ms", 2000.0))
    if remaining_ms < needed + margin:
        return None
    sub = Plan(content_type=ct, steps=list(base.escalation), budget_ms=remaining_ms,
               reasons=[{"rule": "E1", "why": "证据弱（%s）且剩余 %.0f ms ≥ 预估 %.0f ms，升级加密抽样"
                                            % (reason, remaining_ms, needed)}],
               notes=["加密抽样只增加视频帧密度；不改变每帧检测方法"])
    return sub


# ---------------------------------------------------------------- 执行

def execute(plan: Plan, run_step: Callable[[Step, Dict[str, Any], float], Any],
            ctx: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """按依赖顺序执行计划；返回 (步骤结果, 轨迹)。

    run_step(step, ctx, timeout_ms) 返回该步结果；抛 DGError 视为可重试失败（仅 TRANSIENT_CODES）。
    轨迹字段固定，便于复核：每步 status ∈ ok|failed|skipped|truncated|timeout，attempts、elapsed_ms、reason。
    """
    ctx = dict(ctx or {})
    t0 = time.perf_counter()
    deadline = t0 + max(0.0, float(plan.budget_ms)) / 1000.0
    min_step_ms = float(_get(ctx.get("cfg"), "orchestrator.planning.min_step_ms", 200.0))
    results: Dict[str, Any] = {}
    steps_trace: List[Dict[str, Any]] = []
    failed = False

    for step in plan.steps:
        if failed and step.on_fail != "degrade":
            steps_trace.append(_trace(step, "skipped", 0, 0.0, "前置步骤未成功"))
            continue
        missing = [d for d in step.depends_on if d not in results]
        if missing:
            steps_trace.append(_trace(step, "skipped", 0, 0.0, "依赖未完成: %s" % ",".join(missing)))
            continue
        remaining = max(0.0, (deadline - time.perf_counter()) * 1000.0)
        if remaining < min_step_ms:
            steps_trace.append(_trace(step, "truncated", 0, 0.0,
                                      "预算耗尽（剩余 %.0f ms < 最小步 %.0f ms）" % (remaining, min_step_ms)))
            if not step.optional:
                failed = True
            continue
        timeout = min(float(step.timeout_ms or step.est_ms * 3.0), remaining)
        attempts = 0
        status = "failed"
        detail = "未知失败"
        elapsed = 0.0
        while attempts <= max(0, int(step.retries)):
            attempts += 1
            t_step = time.perf_counter()
            try:
                got = run_step(step, ctx, timeout)
            except Exception as exc:  # noqa: BLE001  失败必须落轨迹，不能吞
                elapsed = (time.perf_counter() - t_step) * 1000.0
                code = getattr(exc, "code", "") or type(exc).__name__
                detail = "%s: %s" % (code, exc)
                remaining = max(0.0, (deadline - time.perf_counter()) * 1000.0)
                retriable = (isinstance(exc, DGError) and code in TRANSIENT_CODES)
                if retriable and attempts <= int(step.retries) and remaining >= step.est_ms:
                    time.sleep(min(0.2 * attempts, 0.5))
                    steps_trace.append(_trace(step, "retry", attempts, elapsed,
                                              "可重试失败（%s），剩余 %.0f ms" % (code, remaining)))
                    continue
                break
            elapsed = (time.perf_counter() - t_step) * 1000.0
            if elapsed > timeout + 5.0:  # 协作式超时：回来晚了，结果作废
                status = "timeout"
                detail = "协作式超时（%.0f > %.0f ms），结果作废" % (elapsed, timeout)
                break
            results[step.sid] = got
            status = "ok"
            detail = ""
            break

        if status == "ok":
            steps_trace.append(_trace(step, "ok", attempts, elapsed, ""))
            continue
        if step.on_fail == "abort":
            failed = True
            steps_trace.append(_trace(step, status, attempts, elapsed,
                                      (step.degrade_note + "；" if step.degrade_note else "") + detail))
        elif step.on_fail == "skip" or step.optional:
            steps_trace.append(_trace(step, "skipped", attempts, elapsed,
                                      (step.degrade_note or "可选证据源缺失") + "；" + detail))
        else:  # degrade：保留已完成的其余步骤，整体标记降级
            steps_trace.append(_trace(step, "degraded", attempts, elapsed,
                                      (step.degrade_note or "降级继续") + "；" + detail))

    total_elapsed = (time.perf_counter() - t0) * 1000.0
    trace = {
        "mode": "planned",
        "plan_sha256": _plan_sha(plan),
        "budget_ms": round(float(plan.budget_ms), 1),
        "elapsed_ms": round(total_elapsed, 1),
        "cooperative_timeout": True,
        "steps": steps_trace,
        "reasons": list(plan.reasons),
        "notes": list(plan.notes),
        "truncated": any(s["status"] == "truncated" for s in steps_trace),
        "degraded": any(s["status"] in ("degraded", "failed") for s in steps_trace),
        "escalated": False,
    }
    return results, trace


def _trace(step: Step, status: str, attempts: int, elapsed_ms: float, reason: str) -> Dict[str, Any]:
    return {"sid": step.sid, "label": step.label, "agent": step.agent, "status": status,
            "attempts": int(attempts), "elapsed_ms": round(float(elapsed_ms), 1),
            "reason": reason, "optional": bool(step.optional)}


def plan_dict(plan: Optional[Plan]) -> Dict[str, Any]:
    return {} if plan is None else plan.to_dict()


# ---------------------------------------------------------------- 材料执行

def run_material(content_type: str, payload: Any, cfg: Any) -> Dict[str, Any]:
    """按计划执行一次材料检测：video 走分解计划，其余模态走单步计划；返回带轨迹的 data 段。"""
    ct = str(content_type or "").lower()
    if ct == "image":
        # 图像由 pipeline.analyze_image（含 CRAF 内部编排）处理，调度层不重复包裹
        raise DGError("unsupported_media", "image 由图像通道内部编排处理，不经调度中枢")
    plan = devise(ct, cfg)
    if ct == "video":
        return _run_video(plan, payload, cfg)
    return _run_single(ct, plan, payload, cfg)


def _run_single(ct: str, plan: Plan, payload: Any, cfg: Any) -> Dict[str, Any]:
    from ..agents import analyze
    from ..arbiter import crossmodal as cm
    from ..channels import independent

    def run_step(step: Step, ctx: Dict[str, Any], timeout_ms: float) -> Any:
        return analyze(ct, payload, cfg)

    results, trace = execute(plan, run_step, {"cfg": cfg})
    data = results.get("agent")
    if not isinstance(data, dict):
        raise DGError("internal_error", "基线智能体未产出结果（content_type=%s）" % ct)
    data["orchestration"] = trace

    source = {"audio": cm.audio_source, "text": cm.text_source,
              "deepfake": cm.face_source}.get(ct, cm.audio_source)(data, cfg)
    sources = [source]
    # 独立模型族：音频（与启发式同族取最大）、人脸（face 族的独立证据）
    kind = {"audio": "audio_model", "deepfake": "face"}.get(ct)
    if kind and bool(_get(cfg, "independent.enabled", True)):
        try:
            model_out = independent.analyze(kind, payload, cfg)
            data["independent"] = {"kind": kind, "status": model_out.get("status"),
                                   "score": model_out.get("score"),
                                   "metrics": model_out.get("metrics") or {},
                                   "notes": list(model_out.get("notes") or [])}
            sources.append(cm.audio_model_source(model_out, cfg) if ct == "audio"
                           else cm.face_model_source(model_out, cfg))
        except DGError as exc:
            data.setdefault("independent", {"kind": kind, "status": "unavailable",
                                            "score": None, "metrics": {}, "notes": [str(exc)]})
            sources.append(cm.Source("audio_ssl" if ct == "audio" else "face_vit", None,
                                     applicable_to="audio" if ct == "audio" else "image",
                                     note="模型不可用：%s" % exc))
    cross = cm.arbitrate(sources, cfg)
    if cross["status"] == "conflict" and cross["human_review"]:
        data.setdefault("metrics", {})["human_review"] = True
    data["cross_modal"] = cross
    return data


def _audio_from_video(path: str, cfg: Any) -> Dict[str, Any]:
    """从视频里抽音轨 → 编码 WAV bytes → 音频伪造模型（无音轨/无 ffmpeg 抛 unsupported_media）。"""
    from ..agents import av_sync

    wav, why = av_sync.extract_wav(path, cfg)
    if wav is None:
        raise DGError("unsupported_media", "无法抽取音轨做音频模型：%s" % why)
    import io
    import wave as _wave

    pcm = (np.clip(wav, -1.0, 1.0) * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with _wave.open(buf, "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(16000)
        fh.writeframes(pcm.tobytes())
    from ..channels import independent

    return independent.analyze("audio_model", {"bytes": buf.getvalue()}, cfg)


def _run_video(plan: Plan, payload: Any, cfg: Any) -> Dict[str, Any]:
    from ..agents import av_sync
    from ..agents import video as v_agent
    from ..arbiter import crossmodal as cm

    blob = (payload or {}).get("bytes") or b""
    filename = str((payload or {}).get("filename") or "video.mp4")
    scene = str((payload or {}).get("scene") or "free")
    if not blob:
        raise DGError("invalid_request", "未收到视频数据")
    state: Dict[str, Any] = {"path": None, "error": None, "frames": [],
                             "fps": 0.0, "total": 0, "sample_fps": 0.0, "av": None,
                             "temporal": None, "audio_model": None,
                             "dense": False, "sample": None, "sample_dense": None}
    t0 = time.perf_counter()
    try:
        state["path"], _suffix = v_agent.temp_video_path(blob, filename, cfg)

        dense_fps = float(_get(cfg, "orchestrator.planning.escalate_sample_fps", 2.0))
        dense_frames = int(_get(cfg, "orchestrator.planning.escalate_max_frames", 12))
        base_fps = float(_get(cfg, "multimodal.video.sample_fps", 1.0))
        base_frames = int(_get(cfg, "multimodal.video.max_frames", 6))

        def _sample(dense: bool) -> Dict[str, Any]:
            key = "sample_dense" if dense else "sample"
            if state.get(key) is None:
                state[key] = v_agent.sample_frames(
                    state["path"], cfg,
                    sample_fps=dense_fps if dense else base_fps,
                    max_frames=dense_frames if dense else base_frames,
                )
                sample = state[key]
                state["fps"] = float(sample["fps"])
                state["total"] = int(sample["total"])
                state["dense"] = state["dense"] or dense
                if dense:
                    state["sample_fps"] = float(sample["sample_fps"])
                elif not state["sample_fps"]:
                    state["sample_fps"] = float(sample["sample_fps"])
            return state[key]

        def run_step(step: Step, ctx: Dict[str, Any], timeout_ms: float) -> Any:
            try:
                if step.sid in ("decode", "decode_dense"):
                    sample = _sample(step.sid == "decode_dense")
                    return {"fps": sample["fps"], "total": sample["total"],
                            "frames": len(sample["frames"]), "sample_fps": sample["sample_fps"]}
                if step.sid in ("frames_image", "frames_image_dense"):
                    sample = _sample(step.sid == "frames_image_dense")
                    infos = v_agent.analyze_sampled(sample, cfg, scene)
                    seen = {int(f["index"]) for f in state["frames"]}
                    state["frames"].extend([f for f in infos if int(f["index"]) not in seen])
                    return infos
                if step.sid == "av_sync":
                    result = av_sync.analyze_video_bytes(blob, cfg)
                    state["av"] = result
                    return result
                if step.sid == "video_temporal":
                    from ..channels import independent

                    result = independent.analyze("video_temporal",
                                                 {"bytes": blob, "filename": filename}, cfg)
                    state["temporal"] = result
                    return result
                if step.sid == "audio_model":
                    result = _audio_from_video(state["path"], cfg)
                    state["audio_model"] = result
                    return result
            except DGError as exc:
                state["error"] = state.get("error") or exc
                raise
            raise DGError("not_implemented", "未知步骤: %s" % step.sid)

        _results, trace = execute(plan, run_step, {"cfg": cfg})
    finally:
        if state.get("path"):
            try:
                import os

                os.remove(state["path"])
            except OSError:
                pass

    if not state["frames"] and state.get("error"):
        raise state["error"]

    agg = v_agent.aggregate(state["frames"], fps=state["fps"], total=state["total"],
                            sample_fps=state["sample_fps"] or float(_get(cfg, "multimodal.video.sample_fps", 1.0)))

    # 升级：证据弱（未判 fake）且预算够 → 加密抽样重跑；只增加帧密度，不换方法
    weak = agg["verdict"] != "fake"
    remaining = float(plan.budget_ms) - float(trace.get("elapsed_ms") or 0.0)
    sub = devise_escalation("video", cfg, remaining, "verdict=%s" % agg["verdict"]) if weak else None
    if sub is not None:
        before = agg["verdict"]
        ext_results, ext_trace = execute(sub, run_step, {"cfg": cfg})
        escalation_ok = any(s["status"] == "ok" for s in ext_trace["steps"])
        trace["steps"].extend([dict(s, stage="escalation") for s in ext_trace["steps"]])
        trace["escalated"] = bool(escalation_ok)
        trace["escalation_reason"] = "verdict=%s、剩余预算 %.0f ms" % (before, remaining)
        trace["elapsed_ms"] = round(float(trace["elapsed_ms"]) + float(ext_trace["elapsed_ms"]), 1)
        if escalation_ok:
            agg = v_agent.aggregate(state["frames"], fps=state["fps"], total=state["total"],
                                    sample_fps=state["sample_fps"],
                                    notes_in=["已升级加密抽样：首轮 verdict=%s，第二轮完整抽样 %d 帧后重算"
                                              % (before, len(state["frames"]))])

    av = state.get("av") or {"status": "undetermined", "notes": ["未获取音视频一致性证据"]}
    sources = [cm.video_frames_source(state["frames"], cfg), cm.av_source(av, cfg)]
    # 独立模型族（模型缺失/无音轨时是 score=None 的 report_only 源，如实出现在 sources 里）
    sources.append(cm.temporal_source(state.get("temporal") or {"status": "undetermined",
                                                               "notes": ["时序通道未执行"]}, cfg))
    sources.append(cm.audio_model_source(state.get("audio_model") or {"status": "undetermined",
                                                                     "notes": ["音频模型未执行"]}, cfg))
    cross = cm.arbitrate(sources, cfg)
    timings = {"total_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    if state.get("dense"):
        trace.setdefault("notes", []).append("已执行加密抽样（sample_fps=%.1f、上限 %d 帧）" % (
            float(_get(cfg, "orchestrator.planning.escalate_sample_fps", 2.0)),
            int(_get(cfg, "orchestrator.planning.escalate_max_frames", 12))))

    from ..agents import common

    data = common.build_data(
        "video",
        verdict=agg["verdict"],
        is_tampered=agg["verdict"] == "fake",
        score=agg["score"],
        tampered_ratio=agg["metrics"]["mean_tampered_ratio"],
        metrics=agg["metrics"],
        rationale=agg["rationale"],
        notes=list(agg["notes"]) + list(cross.get("notes") or []),
        timings=timings,
        scene=scene,
    )
    data["orchestration"] = trace
    data["cross_modal"] = cross
    return data

