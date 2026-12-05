"""P1/P2 证据链：只追加叶子 + 批量 Ed25519 检查点 + 子树节点快照。

- 叶子：sha256("dg:leaf:v1\\0" + canonical(payload))；
- 检查点：每累计 `batch_size` 个叶子（或显式 checkpoint / 出包时）写一次 log_head；
- log_subtree 存该检查点的分层节点快照（审计/重建用，复验不依赖；`scripts/check_ledger.py` 校验）；
- 单树 tree_id=1，单写者：跨进程用 repo.writer_lock()（MySQL GET_LOCK，崩溃自动释放可接管）。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import merkle, signing
from ..store.repo import now_iso

__all__ = ["TREE_ID", "DEFAULT_BATCH", "append", "checkpoint", "latest_head", "get_head",
           "leaf_hashes", "rows", "pending", "head_bytes", "verify_head", "snapshot", "snapshots"]

TREE_ID = 1
DEFAULT_BATCH = 32


def head_bytes(tree_size: int, root_hash: str, created_at: str) -> bytes:
    return merkle.canonical({"tree_size": int(tree_size), "root_hash": str(root_hash),
                             "created_at": str(created_at)})


def _rows(repo: Any) -> List[Dict[str, Any]]:
    rows = repo._all("log_leaf", {"tree_id": TREE_ID}, order=None)
    rows.sort(key=lambda r: int(r.get("seq") or 0))
    return rows


def rows(repo: Any) -> List[Dict[str, Any]]:
    return _rows(repo)


def leaf_hashes(repo: Any, size: Optional[int] = None) -> List[str]:
    got = _rows(repo)
    if size is not None:
        got = got[:max(0, int(size))]
    return [str(r["leaf_hash"]) for r in got]


def get_head(repo: Any, tree_size: int) -> Optional[Dict[str, Any]]:
    return repo._one("log_head", {"tree_id": TREE_ID, "tree_size": int(tree_size)})


def latest_head(repo: Any) -> Optional[Dict[str, Any]]:
    heads = repo._all("log_head", {"tree_id": TREE_ID}, order=None)
    return max(heads, key=lambda h: int(h.get("tree_size") or 0)) if heads else None


def snapshot(repo: Any, tree_size: int) -> Optional[Dict[str, Any]]:
    """读取某检查点的分层节点快照（审计/重建用，复验不依赖）。"""
    return repo._one("log_subtree", {"tree_id": TREE_ID, "subtree_id": str(int(tree_size))})


def snapshots(repo: Any) -> List[Dict[str, Any]]:
    rows = repo._all("log_subtree", {"tree_id": TREE_ID}, order=None)
    return sorted(rows, key=lambda r: int(str(r.get("subtree_id") or 0)))


def _levels(hashes: List[str]) -> List[List[str]]:
    """自底向上的分层节点（每层含该层全部哈希，复制末节点后两两合并）。"""
    levels, level = [], list(hashes)
    while level:
        levels.append(level)
        if len(level) == 1:
            break
        if len(level) % 2:
            level = level + [level[-1]]
        level = [merkle.node_hash(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return levels


def _write_checkpoint(repo: Any, got: List[Dict[str, Any]]) -> Dict[str, Any]:
    hashes = [str(r["leaf_hash"]) for r in got]
    size = len(hashes)
    existing = repo._one("log_head", {"tree_id": TREE_ID, "tree_size": size})
    if existing is not None:  # 幂等：同一 size 不重复签名（多写者接管/重试都安全）
        return existing
    root = merkle.merkle_root(hashes)
    created = now_iso()
    head = {"tree_id": TREE_ID, "tree_size": size, "root_hash": root,
            "signature": signing.sign(head_bytes(size, root, created)), "created_at": created}
    repo._insert("log_head", head)
    if repo._one("log_subtree", {"tree_id": TREE_ID, "subtree_id": str(size)}) is None:
        repo._insert("log_subtree", {"tree_id": TREE_ID, "subtree_id": str(size),
                                     "nodes": {"levels": _levels(hashes)}, "revision": 1,
                                     "created_at": created})
    return head


def checkpoint(repo: Any, wait_s: float = 0.0) -> Optional[Dict[str, Any]]:
    """显式出检查点（覆盖当前全部叶子）；空树/等锁超时返回 None。

    wait_s=0 时拿不到单写者门就跳过（sequencer 下一轮再试）；出包兜底可等几秒。
    """
    with repo.writer_lock(timeout_s=wait_s) as got:
        if not got:
            return None
        with repo.transaction():
            rows_now = _rows(repo)
            return _write_checkpoint(repo, rows_now) if rows_now else None


def append(repo: Any, payload: Dict[str, Any]) -> Dict[str, Any]:
    """只追加叶子；检查点由独立 sequencer（或出包兜底）生成，不在写路径上。"""
    lh = merkle.leaf_hash(payload)
    for attempt in range(5):
        try:
            with repo.transaction():
                got = _rows(repo)
                seq = (int(got[-1]["seq"]) if got else 0) + 1
                repo._insert("log_leaf", {"tree_id": TREE_ID, "seq": seq, "leaf_hash": lh,
                                          "payload": payload, "created_at": now_iso()})
                return {"seq": seq, "leaf_hash": lh, "tree_size": seq}
        except Exception:  # noqa: BLE001 - seq 冲突：重试
            if attempt == 4:
                raise
    raise RuntimeError("unreachable")


def pending(repo: Any) -> int:
    """尚未被检查点覆盖的叶子数。"""
    head = latest_head(repo)
    return len(_rows(repo)) - int((head or {}).get("tree_size") or 0)


def verify_head(head: Dict[str, Any], pub_pem: bytes) -> bool:
    try:
        raw = head_bytes(head["tree_size"], head["root_hash"], head["created_at"])
        return signing.verify(raw, str(head["signature"]), pub_pem)
    except Exception:  # noqa: BLE001
        return False