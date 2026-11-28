"""多模态智能体共享响应装配（A 线；与 CONTRACT 4.12 的 data 段同形）。"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

__all__ = ["now_iso", "build_data", "empty_evidence"]

TZ = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def empty_evidence(timings: Dict[str, float], boxes: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """非图像模态的 evidence 段：无证据图，timings 补齐六个必填键（不适用项为 0）。"""
    merged = {"pre_ms": 0.0, "deep_ms": 0.0, "trad_ms": 0.0, "arb_ms": 0.0, "evi_ms": 0.0, "total_ms": 0.0}
    merged.update({k: float(v) for k, v in (timings or {}).items()})
    return {"images": {}, "boxes": list(boxes or []), "timings": merged}


def build_data(
    content_type: str,
    *,
    verdict: str,
    is_tampered: bool,
    score: float,
    tampered_ratio: float,
    metrics: Dict[str, Any],
    rationale: List[Dict[str, Any]],
    notes: List[str],
    timings: Dict[str, float],
    boxes: Optional[List[Dict[str, Any]]] = None,
    scene: str = "free",
) -> Dict[str, Any]:
    """装配统一 data 段；非图像模态的 s1/s2/w 置 0 且 stage=not_applicable（不是检测分）。"""
    score = max(0.0, min(1.0, float(score)))
    payload = dict(metrics)
    payload.setdefault("calibrated", False)
    payload.setdefault("s1", 0.0)
    payload.setdefault("s2", 0.0)
    payload.setdefault("divergence", 0.0)
    payload.setdefault("w", 0.0)
    payload.setdefault("stage", "not_applicable")
    payload.setdefault("branch", "modality_agent")
    payload.setdefault("modality", content_type)
    clean_notes: List[str] = []
    for item in list(notes) + list(payload.get("notes") or []):
        if item and item not in clean_notes:
            clean_notes.append(str(item))
    payload["notes"] = clean_notes
    return {
        "task_id": str(uuid.uuid4()),
        "batch_id": None,
        "content_type": content_type,
        "scene": scene,
        "status": "done",
        "result": verdict,
        "verdict": verdict,
        "is_tampered": bool(is_tampered),
        "confidence": round(100.0 * score, 1),
        "tampered_ratio": round(max(0.0, min(1.0, float(tampered_ratio))), 6),
        "max_score": round(score, 6),
        "metrics": payload,
        "evidence": empty_evidence(timings, boxes),
        "rationale": list(rationale),
        "report_id": None,
        "created_at": now_iso(),
        "agents": [content_type],
        "degraded": False,
        "degraded_reason": None,
        "persisted": False,
    }


def rationale(code: str, text: str, inputs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {"code": code, "text": text, "inputs": dict(inputs or {})}
