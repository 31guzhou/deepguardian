"""API Key 生成与校验（CONTRACT 4.10；方案 4.7「只存 sha256、只回前 8 位」）。

本模块只用标准库，可被仓库层与鉴权层同时引用。
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Tuple

__all__ = ["KEY_PREFIX", "PREFIX_LEN", "generate_key", "hash_key", "verify_key"]

KEY_PREFIX = "dgk_"
PREFIX_LEN = 8


def hash_key(plaintext: str) -> str:
    """明文 key -> sha256 十六进制（64 位）；数据库只存这个值。"""
    return hashlib.sha256(str(plaintext).encode("utf-8")).hexdigest()


def verify_key(plaintext: str, key_hash: str) -> bool:
    """常数时间比较明文 key 与库里哈希（hmac.compare_digest，防时序侧信道）。"""
    if not plaintext or not key_hash:
        return False
    return hmac.compare_digest(hash_key(plaintext), str(key_hash))


def generate_key() -> Tuple[str, str, str]:
    """生成 ("dgk_"+32hex 明文, 前 8 位 prefix, sha256 哈希)；明文只在创建时返回一次。"""
    plaintext = KEY_PREFIX + secrets.token_hex(16)
    prefix = plaintext[:PREFIX_LEN]
    return plaintext, prefix, hash_key(plaintext)
