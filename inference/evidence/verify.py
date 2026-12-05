"""P1 离线复验：只依赖 bundle + 公钥，不需要连库。

输出三态：VERIFIED / VERIFIED_WITH_WARNINGS / FAILED，附 reasons。
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from ..ledger import merkle, signing

__all__ = ["verify_bundle"]

_HEX = set("0123456789abcdef")


def _is_hex64(value: Any) -> bool:
    text = str(value or "")
    return len(text) == 64 and set(text.lower()) <= _HEX


def verify_bundle(bundle: Dict[str, Any], pubkey_pem: bytes = b"") -> Tuple[str, List[str]]:
    reasons: List[str] = []
    for key in ("manifest", "leaf", "proof", "checkpoint"):
        if not isinstance(bundle.get(key), (dict, list)):
            reasons.append("missing_%s" % key)
    if reasons:
        return "FAILED", reasons

    payload = bundle["leaf"].get("payload") or {}
    leaf_hash = str(bundle["leaf"].get("leaf_hash") or "")
    if merkle.leaf_hash(payload) != leaf_hash:
        reasons.append("leaf_hash_mismatch")

    head = bundle["checkpoint"]
    root = merkle.root_from_path(leaf_hash, bundle["proof"] or [])
    if root != str(head.get("root_hash") or ""):
        reasons.append("merkle_root_mismatch")

    index = bundle["leaf"].get("index")
    if index is None:
        index = -1
    if int(head.get("tree_size") or 0) < int(index) + 1:
        reasons.append("checkpoint_size_mismatch")

    pem = pubkey_pem or str(bundle.get("pubkey") or "").encode("utf-8")
    if pubkey_pem:
        embedded = str(bundle.get("pubkey") or "").strip()
        if embedded and embedded.encode("utf-8") != pubkey_pem.strip():
            reasons.append("bundle_pubkey_mismatch")
        candidates = [pem]
    else:
        # 轮换兼容：bundle 带 active+retired 公钥时逐个试；显式 --trusted-key 仍只认那一把
        candidates = [str(k.get("public_pem") or "").encode("utf-8")
                      for k in (bundle.get("pubkeys") or [])
                      if str(k.get("public_pem") or "").strip()]
        if not candidates and pem.strip():
            candidates = [pem]
    if not candidates or not any(signing.verify_head(head, key) for key in candidates):
        reasons.append("checkpoint_signature_invalid")

    manifest = bundle["manifest"]
    if str(manifest.get("task_id") or "") != str(payload.get("task_id") or ""):
        reasons.append("manifest_task_mismatch")
    if str(manifest.get("report_sha256") or "") != str(payload.get("report_sha256") or ""):
        reasons.append("manifest_report_mismatch")

    for step in bundle["proof"] or []:
        if step.get("side") not in ("left", "right") or not _is_hex64(step.get("hash")):
            reasons.append("proof_malformed")
            break

    if reasons:
        return "FAILED", reasons
    if not str(bundle.get("pubkey") or "").strip():
        return "VERIFIED_WITH_WARNINGS", ["pubkey_out_of_band_missing"]
    return "VERIFIED", []