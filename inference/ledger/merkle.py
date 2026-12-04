"""Merkle 树（RFC 6962 风格）：叶/节点域分离哈希、根、包含路径。

- 叶子哈希 = sha256("dg:leaf:v1\\0" + canonical(payload))
- 节点哈希 = sha256("dg:node:v1\\0" + left + right)（左右为 32 字节原值）
- 纯函数、无 I/O、无第三方依赖；可在无 DB 环境单测。
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

__all__ = ["canonical", "leaf_hash", "node_hash", "merkle_root", "inclusion_path", "root_from_path"]

LEAF_PREFIX = b"dg:leaf:v1\x00"
NODE_PREFIX = b"dg:node:v1\x00"


def canonical(obj: Any) -> bytes:
    """RFC 8785 风格：键排序 + 无多余空白 + UTF-8；同一语义只有一种字节表示。"""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def leaf_hash(payload: Dict[str, Any]) -> str:
    return _sha256_hex(LEAF_PREFIX + canonical(payload))


def node_hash(left: str, right: str) -> str:
    return _sha256_hex(NODE_PREFIX + bytes.fromhex(left) + bytes.fromhex(right))


def merkle_root(hashes: List[str]) -> Optional[str]:
    """对叶子哈希列表求根；空列表返回 None。奇数层复制最后一个节点（RFC 6962）。"""
    if not hashes:
        return None
    level = list(hashes)
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [node_hash(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


def inclusion_path(hashes: List[str], index: int) -> List[Dict[str, str]]:
    """返回 index 处的包含路径：[{side: left|right, hash}]，自底向上。"""
    if not 0 <= index < len(hashes):
        raise ValueError("index out of range")
    level = list(hashes)
    idx = index
    path: List[Dict[str, str]] = []
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        sibling = idx ^ 1
        path.append({"side": "left" if sibling < idx else "right", "hash": level[sibling]})
        idx //= 2
        level = [node_hash(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return path


def root_from_path(leaf: str, path: List[Dict[str, str]]) -> str:
    """由叶子与路径重算根；任何一步被篡改都会得到不同根。"""
    current = leaf
    for step in path:
        current = node_hash(step["hash"], current) if step["side"] == "left" else node_hash(current, step["hash"])
    return current