"""Ed25519 检查点签名（P1）：私钥不出进程，公钥随 bundle 交给复验方。

- 私钥路径：`DG_SIGNING_KEY_PATH` > `keys/index.json` 的 active.private_path > `var/keys/dg_ed25519.pem`（不存在则生成）；
- 公钥索引 `keys/index.json`（可提交，只含公钥）：记录 active + retired，轮换后旧检查点仍可验；
- 签名对象：`canonical({tree_size, root_hash, created_at})` 的字节。
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, List, Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

__all__ = ["DEFAULT_KEY_PATH", "KEY_REGISTRY_PATH", "load_or_create", "public_pem",
           "public_keys", "sign", "verify", "fingerprint", "head_bytes", "verify_head"]

DEFAULT_KEY_PATH = os.environ.get("DG_SIGNING_KEY_PATH") or os.path.join("var", "keys", "dg_ed25519.pem")
KEY_REGISTRY_PATH = os.environ.get("DG_KEY_REGISTRY") or os.path.join("keys", "index.json")

_CACHE = {}


def fingerprint(pem: bytes) -> str:
    """公钥指纹 = sha256(公钥 PEM 原始字节)（与 keys/SHA256SUMS 同一算法）。"""
    return hashlib.sha256(bytes(pem)).hexdigest()


def _registry() -> Dict[str, Any]:
    try:
        with open(KEY_REGISTRY_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def active_private_path() -> str:
    entry = _registry().get("active") or {}
    return str(entry.get("private_path") or DEFAULT_KEY_PATH)


def load_or_create(path: Optional[str] = None) -> Tuple[Ed25519PrivateKey, bytes]:
    """返回 (私钥对象, 公钥 PEM 字节)；首次调用生成密钥并落盘。"""
    path = path or active_private_path()
    key = _CACHE.get(path)
    if key is None:
        if os.path.exists(path):
            with open(path, "rb") as fh:
                key = serialization.load_pem_private_key(fh.read(), password=None)
        else:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            key = Ed25519PrivateKey.generate()
            with open(path, "wb") as fh:
                fh.write(key.private_bytes(serialization.Encoding.PEM,
                                           serialization.PrivateFormat.PKCS8,
                                           serialization.NoEncryption()))
        _CACHE[path] = key
    pub = key.public_key().public_bytes(serialization.Encoding.PEM,
                                        serialization.PublicFormat.SubjectPublicKeyInfo)
    return key, pub


def public_pem(path: Optional[str] = None) -> bytes:
    return load_or_create(path)[1]


def public_keys() -> List[Dict[str, str]]:
    """active + retired 公钥（bundle 自带；轮换后旧检查点仍可验）。

    只读公钥，不在复验方机器上生成新私钥。
    """
    reg = _registry()
    entries = [("active", reg.get("active"))] + [("retired", e) for e in (reg.get("retired") or [])]
    out: List[Dict[str, str]] = []
    for status, entry in entries:
        if not isinstance(entry, dict):
            continue
        raw = str(entry.get("public_pem") or "")
        if not raw.strip():
            continue
        fp = fingerprint(raw.encode("utf-8"))  # 指纹按原始 PEM 字节（与 keys/SHA256SUMS 一致）
        out.append({"key_id": str(entry.get("key_id") or fp), "fingerprint_sha256": fp,
                    "status": status, "public_pem": raw})
    if out:
        return out
    path = active_private_path()
    if not os.path.exists(path) and not os.environ.get("DG_SIGNING_KEY_PATH"):
        return []
    pem = public_pem()
    return [{"key_id": fingerprint(pem), "fingerprint_sha256": fingerprint(pem),
             "status": "active", "public_pem": pem.decode("utf-8")}]


def sign(head_bytes: bytes, path: Optional[str] = None) -> str:
    return load_or_create(path)[0].sign(head_bytes).hex()


def verify(head_bytes: bytes, sig_hex: str, pub_pem: bytes) -> bool:
    try:
        pub = serialization.load_pem_public_key(pub_pem)
        pub.verify(bytes.fromhex(sig_hex), head_bytes)
        return True
    except Exception:  # noqa: BLE001 - 验签失败就是 False，不抛
        return False

def head_bytes(tree_size: int, root_hash: str, created_at: str) -> bytes:
    """检查点签名对象：canonical({tree_size,root_hash,created_at})。

    与 core 仓同实现；放在 signing 里是为了让复验侧不必 import 依赖 store 的日志模块（W3 解耦点）。
    """
    from . import merkle  # 延迟 import：merkle 只依赖 hashlib，无环

    return merkle.canonical({"tree_size": int(tree_size), "root_hash": str(root_hash),
                             "created_at": str(created_at)})


def verify_head(head, pub_pem: bytes) -> bool:
    try:
        raw = head_bytes(head["tree_size"], head["root_hash"], head["created_at"])
        return verify(raw, str(head["signature"]), pub_pem)
    except Exception:  # noqa: BLE001
        return False
