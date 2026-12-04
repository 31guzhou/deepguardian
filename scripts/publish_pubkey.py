"""导出检查点公钥（v2.1 P7-2）：独立发布信任锚，别只信 bundle 自带公钥。

用法：
    python scripts/publish_pubkey.py                     # 写 var/keys/dg_ed25519.pub.pem
    python scripts/publish_pubkey.py --out keys/dg.pub.pem
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="导出 DG 检查点公钥（信任锚）")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    from inference.ledger import signing

    pem = signing.public_pem()
    out = Path(args.out or (Path("var") / "keys" / "dg_ed25519.pub.pem"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(pem)
    print("public_key=%s" % out)
    print("fingerprint_sha256=%s" % hashlib.sha256(pem).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())