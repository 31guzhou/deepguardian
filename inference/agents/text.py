"""文本基线智能体：重复段落（复制粘贴型文本篡改）检测。

方法：字符 n-gram 索引 + 远端重复片段的连续延展；只检测“同一段落重复出现”，
不检测 AI 改写/同义替换/事实错误。阈值未标定（calibrated=false）。
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

from ..dgcommon.errors import DGError
from . import common

__all__ = ["detect"]

_MAX_OCCURRENCES = 50  # 同一 n-gram 最多取前 50 个位置，防止 O(k^2) 爆炸


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _find_spans(norm: str, n: int) -> Tuple[List[Tuple[int, int, int]], set]:
    index: Dict[str, List[int]] = {}
    for i in range(max(0, len(norm) - n + 1)):
        index.setdefault(norm[i:i + n], []).append(i)
    spans: List[Tuple[int, int, int]] = []
    covered: set = set()
    for positions in index.values():
        if len(positions) < 2:
            continue
        positions = positions[:_MAX_OCCURRENCES]
        for a in range(len(positions) - 1):
            pa, pb = positions[a], positions[a + 1]
            if pb - pa < n * 2:
                continue
            length = n
            while (pa + length < len(norm) and pb + length < len(norm)
                   and norm[pa + length] == norm[pb + length]):
                length += 1
            if length >= n * 2:
                spans.append((pa, pb, length))
                covered.update(range(pa, pa + length))
                covered.update(range(pb, pb + length))
    return spans, covered


def detect(text: Any, cfg: Any) -> Dict[str, Any]:
    t0 = time.perf_counter()
    raw = str(text or "")
    norm = " ".join(raw.split())
    n = int(_get(cfg, "multimodal.text.ngram", 8))
    span_fake = int(_get(cfg, "multimodal.text.span_min", 40))
    span_review = int(_get(cfg, "multimodal.text.span_review", 20))
    ratio_thr = float(_get(cfg, "multimodal.text.dup_ratio", 0.30))
    notes = [
        "方法：字符 n-gram 重复段检测（ngram=%d）；只检测复制粘贴型重复，不检测 AI 改写/事实错误" % n,
        "阈值未标定（span_min=%d、span_review=%d、dup_ratio=%.2f）：输出仅作证据强度，不是准确率" % (
            span_fake, span_review, ratio_thr),
    ]
    if len(norm) < n * 4:
        raise DGError("invalid_request", "文本过短（至少 %d 字符），无法判断" % (n * 4))

    spans, covered = _find_spans(norm, n)
    spans.sort(key=lambda item: item[2], reverse=True)
    longest = int(spans[0][2]) if spans else 0
    dup_ratio = len(covered) / float(len(norm)) if norm else 0.0
    if longest >= span_fake or dup_ratio >= ratio_thr:
        verdict = "fake"
    elif longest >= span_review or dup_ratio >= ratio_thr * 0.5:
        verdict = "suspicious"
    else:
        verdict = "real"
    is_tampered = verdict == "fake"
    score = max(min(1.0, longest / float(max(1, span_fake))), min(1.0, dup_ratio / max(1e-9, ratio_thr)))
    if verdict == "real":
        score = min(score, 0.49)
    elif verdict == "suspicious":
        score = max(score, 0.5)
    else:
        score = max(score, 0.75)
    top = [{"start": int(pa), "other_start": int(pb), "length": int(length)} for pa, pb, length in spans[:5]]
    timings = {"total_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    items = [
        common.rationale("R-TEXT-DUP", "检测到 %d 处重复片段，最长 %d 字符、重复覆盖率 %.3f" % (
            len(spans), longest, dup_ratio), {"spans": len(spans), "longest": longest, "dup_ratio": round(dup_ratio, 6)}),
        common.rationale("R-TEXT-RULE", "判定为%s：最长重复 %d 字符（fake≥%d，review≥%d），覆盖率 %.3f（fake≥%.2f）" % (
            {"fake": "篡改", "suspicious": "可疑", "real": "未发现重复"}[verdict],
            longest, span_fake, span_review, dup_ratio, ratio_thr), {"verdict": verdict}),
        common.rationale("R-TEXT-LIMIT", "仅文本层面重复检测；不含语义/事实核查，阈值未标定（待核查）"),
    ]
    metrics = {
        "method": "ngram_duplicate_span",
        "backend": "numpy",
        "text_chars": int(len(norm)),
        "ngram": n,
        "spans": len(spans),
        "longest_span": longest,
        "dup_ratio": round(dup_ratio, 6),
        "top_spans": top,
    }
    return common.build_data(
        "text",
        verdict=verdict,
        is_tampered=is_tampered,
        score=score,
        tampered_ratio=dup_ratio,
        metrics=metrics,
        rationale=items,
        notes=notes,
        timings=timings,
    )
