"""离线复验 CLI（P1）：只依赖 bundle JSON + 公钥，不需要连库。

用法：
    python scripts/dg_verify.py bundle.json
    python scripts/dg_verify.py bundle.json --trusted-key var/keys/dg_ed25519.pub.pem
退出码：0 = VERIFIED / VERIFIED_WITH_WARNINGS；2 = FAILED。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.evidence.verify import verify_bundle  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 证据包离线复验")
    parser.add_argument("bundle", help="bundle.json 路径")
    parser.add_argument("--trusted-key", default=None,
                        help="独立发布的公钥 PEM；给定时 bundle 内公钥必须一致")
    args = parser.parse_args(argv)
    with open(args.bundle, "r", encoding="utf-8") as fh:
        bundle = json.load(fh)
    pem = b""
    fingerprint = None
    if args.trusted_key:
        pem = Path(args.trusted_key).read_bytes()
        fingerprint = hashlib.sha256(pem).hexdigest()
    status, reasons = verify_bundle(bundle, pem)
    print(json.dumps({"status": status, "reasons": reasons,
                      "trusted_key": fingerprint}, ensure_ascii=False, indent=2))
    return 0 if status.startswith("VERIFIED") else 2


if __name__ == "__main__":
    raise SystemExit(main())