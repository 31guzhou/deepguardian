"""检测重放（公理 2「过程也是证据」的执行路径）：同输入重跑，比对语义结论。

- 输入：task.file_path（本机）或对象桶 dg-upload/<task_id>/<basename>（跨主机）；
- 重跑：analyze_image（证据图写到临时目录，不覆盖线上证据）；
- 比对：verdict/is_tampered/confidence/tampered_ratio/max_score/证据图 sha256；
  不比对 report_sha256（它含 created_at/request_id/耗时等非确定字段），这是有意为之；
- 结果记入 audit_log（method=REPLAY，200=一致，409=不一致），供治理面查询。
"""
from __future__ import annotations

import copy
import hashlib
import os
import tempfile
from typing import Any, Dict, Optional

from .dgcommon.errors import DGError
from .dgcommon.logging import get_logger
from .orchestrator import pipeline

__all__ = ["run", "semantic", "compare"]

_log = get_logger("replay")

_FIELDS = ("verdict", "is_tampered", "confidence", "tampered_ratio", "max_score")


def _images(data: Dict[str, Any]) -> Dict[str, str]:
    images = (data.get("evidence") or {}).get("images") or {}
    return {str(k): str((v or {}).get("sha256") or "") for k, v in sorted(images.items())}


def semantic(data: Dict[str, Any]) -> Dict[str, Any]:
    """抽可复现的语义字段（排除时间、耗时、request_id 等非确定项）。"""
    out: Dict[str, Any] = {}
    for key in _FIELDS:
        if key in ("confidence", "tampered_ratio", "max_score"):
            out[key] = round(float(data.get(key) or 0.0), 6)
        elif key == "is_tampered":
            out[key] = bool(data.get(key))
        else:
            out[key] = str(data.get(key) or "")
    out["evidence_sha256"] = _images(data)
    return out


def compare(stored: Dict[str, Any], rerun: Dict[str, Any]) -> Dict[str, Any]:
    """逐字段比对，返回 {reproduced: bool, diff: [...]}。"""
    diff = []
    for key, value in semantic(stored).items():
        if rerun.get(key) != value:
            diff.append({"field": key, "stored": value, "rerun": rerun.get(key)})
    return {"reproduced": not diff, "diff": diff}


def _input_bytes(task: Dict[str, Any], cfg: Any) -> Optional[bytes]:
    path = str(task.get("file_path") or "")
    if path and os.path.exists(path):
        with open(path, "rb") as fh:
            return fh.read()
    name = os.path.basename(path) or ("%s.bin" % task.get("task_id"))
    return pipeline._object_get(cfg, "dg-upload", "%s/%s" % (task.get("task_id"), name))


def run(repo: Any, cfg: Any, task_id: str, cache: Any = None) -> Dict[str, Any]:
    """重放一次 run 并比对；返回 {status: reproduced|diverged|inconclusive|not_found, ...}。"""
    task_id = str(task_id)
    task = repo.get_task(task_id)
    if not task:
        return {"status": "not_found", "task_id": task_id}
    report = repo.get_report_by_task(task_id)
    if not report:
        return {"status": "inconclusive", "task_id": task_id, "reason": "no_report"}
    stored = report.get("report_json") or {}
    blob = _input_bytes(task, cfg)
    if blob is None:
        return {"status": "inconclusive", "task_id": task_id, "reason": "input_missing"}
    digest = hashlib.sha256(blob).hexdigest()
    if str(task.get("sha256") or "") and digest != str(task.get("sha256")):
        return {"status": "diverged", "task_id": task_id, "reason": "input_sha256_changed",
                "stored_input_sha256": task.get("sha256"), "input_sha256": digest}

    filename = os.path.basename(str(task.get("file_path") or "")) or ("%s.bin" % task_id)
    tmp = tempfile.mkdtemp(prefix="dg-replay-")
    rcfg = copy.deepcopy(cfg)
    rcfg.with_override("app.evidence_dir", tmp)
    try:
        data = pipeline.analyze_image(blob, filename, rcfg, str(task.get("scene") or "free"),
                                      task_id=task_id, cache=cache, save_evidence=True)
    except DGError as exc:
        return {"status": "inconclusive", "task_id": task_id, "reason": exc.code, "message": exc.message}
    result = compare(stored, semantic(data))
    out = {"status": "reproduced" if result["reproduced"] else "diverged", "task_id": task_id,
           "input_sha256": digest, "diff": result["diff"],
           "stored_report_sha256": report.get("report_sha256"),
           "rerun": semantic(data)}
    try:  # 治理留痕（状态码：一致 200 / 不一致 409 / 无法判定 202）
        repo.audit({"tenant_id": str(task.get("tenant_id") or ""), "method": "REPLAY",
                    "path": "/internal/replay/%s" % task_id,
                    "status_code": 200 if out["status"] == "reproduced" else 409,
                    "request_id": ""})
    except Exception as exc:  # noqa: BLE001 - 留痕失败不改变复现结论
        _log.warning("replay audit failed: %s", exc)
    return out