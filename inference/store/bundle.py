"""P1 证据包（bundle）：manifest + leaf + Merkle 路径 + 签名检查点 + 公钥。

- bundle 自包含：第三方只凭 JSON 与公钥即可复验，不需要连库；
- P1 粒度：每个 run 追加一个 leaf，检查点大小 = 该 leaf 的 seq。
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from . import ledger
from ..ledger import merkle, signing

__all__ = ["build"]


def build(repo: Any, task_id: str) -> Optional[Dict[str, Any]]:
    task_id = str(task_id)
    task = repo.get_task(task_id)
    if not task:
        return None
    rows = ledger.rows(repo)
    index = None
    payload = None
    for i, row in enumerate(rows):
        body = row.get("payload") or {}
        if str(body.get("task_id")) == task_id:
            index, payload = i, body
            break
    if index is None or payload is None:
        return None
    head = ledger.latest_head(repo)
    if head is None or int(head.get("tree_size") or 0) < index + 1:
        head = ledger.checkpoint(repo, wait_s=5.0)
    if head is None:
        return None
    size = int(head["tree_size"])
    hashes = [str(r["leaf_hash"]) for r in ledger.rows(repo)[:size]]
    proof = merkle.inclusion_path(hashes, index)
    report = repo.get_report_by_task(task_id) or {}
    evidence = repo.list_evidence(task_id) or []
    pubkeys = signing.public_keys()
    if not pubkeys:
        pubkeys = [{"key_id": "", "fingerprint_sha256": "", "status": "active",
                    "public_pem": signing.public_pem().decode("utf-8")}]
    return {
        "manifest": {
            "task_id": task_id,
            "tenant_id": str(task.get("tenant_id") or ""),
            "report_id": report.get("report_id"),
            "report_sha256": report.get("report_sha256"),
            "evidence": [{"kind": e.get("kind"), "sha256": e.get("sha256"), "bytes": e.get("bytes")}
                         for e in evidence],
            "note": "bundle 自包含；签名公钥随包，信任锚由外部核对",
        },
        "leaf": {"index": index, "seq": payload.get("seq", index + 1), "leaf_hash": rows[index]["leaf_hash"],
                 "payload": payload},
        "proof": proof,
        "checkpoint": {"tree_id": head.get("tree_id"), "tree_size": head.get("tree_size"),
                       "root_hash": head.get("root_hash"), "signature": head.get("signature"),
                       "created_at": head.get("created_at")},
        # 轮换后仍可验旧 bundle：带全部 active+retired 公钥；pubkey 保留首个供旧复验器使用
        "pubkeys": pubkeys,
        "pubkey": pubkeys[0]["public_pem"],
    }