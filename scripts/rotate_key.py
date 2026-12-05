"""密钥轮换（治理面）：旧公钥归档、新私钥生成、索引与发布清单更新。

- 索引 `keys/index.json` 只含公钥（可提交）：active + retired；bundle 带全部公钥，
  轮换后旧检查点/旧 bundle 仍可验（显式 --trusted-key 仍只认指定那一把）。
- 旧私钥不被删除（留在 var/keys/，gitignored），轮换只是换签名者。
- 脚本只打印新指纹，不代发外部渠道（官网/赛方材料由人发布）。

用法：
    python scripts/rotate_key.py --dry-run
    python scripts/rotate_key.py
    python scripts/rotate_key.py --registry keys/index.json --keys-dir keys \
        --new-key-path var/keys/dg_ed25519_2026-12.pem
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.ledger import signing  # noqa: E402
from inference.store.repo import now_iso  # noqa: E402

__all__ = ["rotate"]


def _load(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_pub(keys_dir: str, key_id: str, pem: str) -> str:
    out = Path(keys_dir) / ("%s.pub.pem" % key_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(pem.encode("utf-8"))
    return str(out)


def _update_sums(keys_dir: str, entries) -> None:
    """发布清单追加（保留已有行；同名文件按指纹重算）。"""
    path = Path(keys_dir) / "SHA256SUMS"
    lines = []
    if path.is_file():
        lines = [ln.rstrip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    known = {ln.split()[-1] for ln in lines if ln.split()}
    for key_id, pem in entries:
        name = "%s.pub.pem" % key_id
        if name in known:
            continue
        digest = signing.fingerprint(pem.encode("utf-8"))
        lines.append("%s  %s" % (digest, name))
        known.add(name)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def rotate(registry_path: str = None, keys_dir: str = None, new_key_path: str = None,
           dry_run: bool = False) -> dict:
    """执行（或演练）一次轮换；返回 {changed, active, retired, ...}。"""
    registry_path = registry_path or signing.KEY_REGISTRY_PATH
    keys_dir = keys_dir or "keys"
    reg = _load(registry_path)
    old_active = reg.get("active") or {}
    old_pem = str(old_active.get("public_pem") or "")
    if not old_pem.strip():
        default_path = signing.active_private_path()
        if os.path.exists(default_path):
            old_pem = signing.public_pem(default_path).decode("utf-8")
    old_fp = signing.fingerprint(old_pem.encode("utf-8")) if old_pem.strip() else None

    new_key_path = new_key_path or os.path.join(
        "var", "keys", "dg_ed25519-%s.pem" % now_iso().replace(":", "").replace(".", "")[:15])
    new_pem = signing.public_pem(new_key_path).decode("utf-8")
    new_fp = signing.fingerprint(new_pem.encode("utf-8"))
    if old_fp == new_fp:
        return {"changed": False, "active": old_fp, "registry": registry_path,
                "reason": "already_active"}

    retired = [e for e in (reg.get("retired") or []) if str(e.get("key_id")) != str(old_fp)]
    if old_pem.strip():
        retired.append({"key_id": old_fp, "public_pem": old_pem, "retired_at": now_iso()})
    stamp = now_iso()
    new_reg = {
        "version": 1,
        "active": {"key_id": new_fp, "public_pem": new_pem,
                   "private_path": new_key_path, "activated_at": stamp},
        "retired": retired,
    }
    summary = {"changed": True, "active": new_fp, "retired": [e["key_id"] for e in retired],
               "registry": registry_path, "private_path": new_key_path, "activated_at": stamp}
    if dry_run:
        summary["dry_run"] = True
        return summary

    Path(registry_path).parent.mkdir(parents=True, exist_ok=True)
    with open(registry_path, "w", encoding="utf-8") as fh:
        json.dump(new_reg, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    entries = [(new_fp, new_pem)] + [(str(e["key_id"]), str(e["public_pem"])) for e in retired]
    summary["public_files"] = [_write_pub(keys_dir, key_id, pem) for key_id, pem in entries]
    _update_sums(keys_dir, entries)
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 检查点密钥轮换")
    parser.add_argument("--registry", default=None)
    parser.add_argument("--keys-dir", default=None)
    parser.add_argument("--new-key-path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if os.environ.get("DG_SIGNING_KEY_PATH"):
        print("WARN: DG_SIGNING_KEY_PATH 已设置，会覆盖 indexes 的 active.private_path；"
              "生产轮换后请去掉该变量")
    summary = rotate(args.registry, args.keys_dir, args.new_key_path, args.dry_run)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print("changed=%s active=%s retired=%s"
              % (summary["changed"], summary.get("active"), ",".join(summary.get("retired") or []) or "-"))
        if summary.get("dry_run"):
            print("DRY-RUN：未写索引/公钥文件")
        if summary.get("private_path"):
            print("private_key=%s" % summary["private_path"])
        if summary["changed"]:
            print("next: 把新指纹发到外部发布渠道；旧 bundle 自带 retired 公钥仍可验")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())