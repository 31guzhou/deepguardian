"""P1 证据链：只追加叶子 + 每个叶子一个签名检查点（单树 tree_id=1）。

- append()：在事务内取 seq → 写 log_leaf → 重算根 → 写 log_head（签名）。
- 崩溃/并发：PK(tree_id, seq) 冲突即重试；单 writer 语义由事务串行保证。
- P1 简化：每 leaf 一个检查点（批量建树优化留 P2），规模在万级 leaf 内可接受。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import merkle, signing
from ..store.repo import now_iso

__all__ = ["TREE_ID", "append", "get_head", "leaf_hashes", "rows", "head_bytes", "verify_head"]

TREE_ID = 1


def head_bytes(tree_size: int, root_hash: str, created_at: str) -> bytes:
    return merkle.canonical({"tree_size": int(tree_size), "root_hash": str(root_hash),
                             "created_at": str(created_at)})


def _rows(repo: Any) -> List[Dict[str, Any]]:
    rows = repo._all("log_leaf", {"tree_id": TREE_ID}, order=None)
    rows.sort(key=lambda r: int(r.get("seq") or 0))
    return rows


def leaf_hashes(repo: Any, size: Optional[int] = None) -> List[str]:
    rows = _rows(repo)
    if size is not None:
        rows = rows[:max(0, int(size))]
    return [str(r["leaf_hash"]) for r in rows]


def rows(repo: Any) -> List[Dict[str, Any]]:
    return _rows(repo)


def append(repo: Any, payload: Dict[str, Any]) -> Dict[str, Any]:
    """追加一个叶子并写检查点；返回 {seq, leaf_hash, tree_size, root_hash, signature, created_at}。"""
    lh = merkle.leaf_hash(payload)
    for attempt in range(5):
        try:
            with repo.transaction():
                rows = _rows(repo)
                seq = (int(rows[-1]["seq"]) if rows else 0) + 1
                repo._insert("log_leaf", {"tree_id": TREE_ID, "seq": seq, "leaf_hash": lh,
                                          "payload": payload, "created_at": now_iso()})
                root = merkle.merkle_root([str(r["leaf_hash"]) for r in rows] + [lh])
                created = now_iso()
                sig = signing.sign(head_bytes(seq, root, created))
                repo._insert("log_head", {"tree_id": TREE_ID, "tree_size": seq, "root_hash": root,
                                          "signature": sig, "created_at": created})
                return {"seq": seq, "leaf_hash": lh, "tree_size": seq, "root_hash": root,
                        "signature": sig, "created_at": created}
        except Exception:  # noqa: BLE001 - seq 冲突/连接抖动：重试
            if attempt == 4:
                raise
    raise RuntimeError("unreachable")


def get_head(repo: Any, tree_size: int) -> Optional[Dict[str, Any]]:
    return repo._one("log_head", {"tree_id": TREE_ID, "tree_size": int(tree_size)})


def verify_head(head: Dict[str, Any], pub_pem: bytes) -> bool:
    try:
        raw = head_bytes(head["tree_size"], head["root_hash"], head["created_at"])
        return signing.verify(raw, str(head["signature"]), pub_pem)
    except Exception:  # noqa: BLE001
        return False