"""生成判据 parity golden 生成器（M0）。

用途：在任何改动 `arbiter.nsource` 前，把三源仲裁的既有行为钉成 golden；
`test_generated_contract.TestGeneratedParity` 每次回归都对着它比。

用法：python scripts/snapshot_golden.py [--check]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.tests.test_generated_contract import (  # noqa: E402
    GOLDEN, cfg_with, digest, fixed_sources,
)
from inference.arbiter.nsource import arbitrate_sources  # noqa: E402


def build() -> dict:
    res = arbitrate_sources(fixed_sources(), cfg_with())
    return {
        "_note": "生成判据 parity 锚点：改 nsource 求和循环前后必须一致；由 scripts/snapshot_golden.py 生成",
        "scalars": {
            "s1": round(float(res.s1), 6),
            "s2": round(float(res.s2), 6),
            "divergence": round(float(res.divergence), 6),
            "w": round(float(res.w), 6),
            "stage": res.stage,
            "branch": res.branch,
            "need_review": bool(res.need_review),
            "tampered_ratio": round(float(res.tampered_ratio), 6),
            "is_tampered": bool(res.is_tampered),
            "confidence": round(float(res.confidence), 6),
        },
        "p_final": digest(res.p_final),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只比对，不写盘")
    args = ap.parse_args()
    payload = build()
    text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    if args.check:
        if not GOLDEN.exists():
            print("缺少 golden：%s" % GOLDEN)
            return 2
        same = GOLDEN.read_text(encoding="utf-8") == text
        print("golden %s" % ("一致" if same else "不一致"))
        return 0 if same else 1
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN.write_text(text, encoding="utf-8")
    print("已写入 %s" % GOLDEN)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())