"""证据链审计校验（分层快照的读路径）：重算节点、比对检查点与 log_subtree。

复验（bundle + 公钥）不依赖本脚本；这里回答运维问题：库里的叶子/快照有没有被改写。
检查项：叶子数、Merkle 根、检查点签名、分层节点快照（缺失只算警告，不一致算失败）。

用法：
    python scripts/check_ledger.py                 # 校验全部检查点
    python scripts/check_ledger.py --tree-size 32  # 只校验某一次
    python scripts/check_ledger.py --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.store import ledger  # noqa: E402
from inference.ledger import merkle, signing  # noqa: E402

__all__ = ["check"]


def _pubkeys(pubkeys=None):
    if pubkeys is not None:
        return [k if isinstance(k, bytes) else str(k).encode("utf-8") for k in pubkeys]
    return [str(k.get("public_pem") or "").encode("utf-8") for k in signing.public_keys()]


def check(repo, tree_size=None, pubkeys=None) -> dict:
    """校验检查点与快照；返回 {ok, heads, checked, problems, warnings}。"""
    heads = repo._all("log_head", {"tree_id": ledger.TREE_ID}, order="tree_size", desc=False)
    if tree_size is not None:
        heads = [h for h in heads if int(h.get("tree_size") or 0) == int(tree_size)]
    keys = _pubkeys(pubkeys)
    problems, warnings, checked = [], [], []
    for head in heads:
        size = int(head.get("tree_size") or 0)
        leaves = ledger.leaf_hashes(repo, size)
        if len(leaves) != size:
            problems.append({"tree_size": size, "code": "leaf_count_mismatch",
                             "detail": "%s leaves for size %s" % (len(leaves), size)})
            continue
        root = merkle.merkle_root(leaves)
        if root != str(head.get("root_hash") or ""):
            problems.append({"tree_size": size, "code": "root_mismatch"})
        if not keys:
            problems.append({"tree_size": size, "code": "no_public_key"})
        elif not any(ledger.verify_head(head, key) for key in keys):
            problems.append({"tree_size": size, "code": "checkpoint_signature_invalid"})
        snap = ledger.snapshot(repo, size)
        if snap is None:
            warnings.append({"tree_size": size, "code": "snapshot_missing"})
        elif (snap.get("nodes") or {}) != {"levels": ledger._levels(leaves)}:
            problems.append({"tree_size": size, "code": "snapshot_mismatch"})
        checked.append(size)
    return {"ok": not problems, "heads": len(heads), "checked": checked,
            "problems": problems, "warnings": warnings}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 证据链审计校验")
    parser.add_argument("--tree-size", type=int, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    from inference.dgcommon.config import load_config
    from inference.store.repo import get_repo

    repo = get_repo(load_config())
    out = check(repo, args.tree_size)
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print("ledger: heads=%s checked=%s problems=%s warnings=%s"
              % (out["heads"], out["checked"], len(out["problems"]), len(out["warnings"])))
        for item in out["problems"]:
            print("FAIL %s %s" % (item["code"], item.get("detail") or item.get("tree_size")))
        for item in out["warnings"]:
            print("WARN %s %s" % (item["code"], item["tree_size"]))
    if not out["problems"]:
        print("PASS check_ledger")
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())