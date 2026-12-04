"""Ed25519 检查点签名（P1）：私钥不出进程，公钥随 bundle 交给复验方。

- 默认密钥：`DG_SIGNING_KEY_PATH` 或 `var/keys/dg_ed25519.pem`（不存在则生成）；
- 签名对象：`canonical({tree_size, root_hash, created_at})` 的字节。
"""
from __future__ import annotations

import os
from typing import Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

__all__ = ["load_or_create", "public_pem", "sign", "verify", "DEFAULT_KEY_PATH"]

DEFAULT_KEY_PATH = os.environ.get("DG_SIGNING_KEY_PATH") or os.path.join("var", "keys", "dg_ed25519.pem")

_CACHE = {}


def load_or_create(path: Optional[str] = None) -> Tuple[Ed25519PrivateKey, bytes]:
    """返回 (私钥对象, 公钥 PEM 字节)；首次调用生成密钥并落盘。"""
    path = path or DEFAULT_KEY_PATH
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


def sign(head_bytes: bytes, path: Optional[str] = None) -> str:
    return load_or_create(path)[0].sign(head_bytes).hex()


def verify(head_bytes: bytes, sig_hex: str, pub_pem: bytes) -> bool:
    try:
        pub = serialization.load_pem_public_key(pub_pem)
        pub.verify(bytes.fromhex(sig_hex), head_bytes)
        return True
    except Exception:  # noqa: BLE001 - 验签失败就是 False，不抛
        return False