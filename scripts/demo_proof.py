"""3 分钟演示（P3）：封存 → 分析结果 → 证据链 → 离线复验 → 篡改必失败。

不依赖 DB/Redis/GPU，只演示"证据可复验"的对外口径。
用法：python scripts/demo_proof.py [--out var/demo]
退出码：0 = 两个预期都成立（VERIFIED + 篡改 FAILED）；2 = 任一不成立。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.evidence import bundle as bundle_mod  # noqa: E402
from inference.evidence.verify import verify_bundle  # noqa: E402
from inference.ledger import ledger  # noqa: E402
from inference.store.repo import MemoryRepo  # noqa: E402

_REPORT = "c" * 64


def run(out_dir: str) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    repo = MemoryRepo()
    task = repo.create_task({"tenant_id": "demo", "sha256": "a" * 64})
    task_id = task["task_id"]
    repo.create_report({"task_id": task_id, "report_sha256": _REPORT, "verdict": "fake",
                        "confidence": 0.82})
    repo.add_report_projection({"report_id": "r-demo", "tenant_id": "demo", "task_id": task_id,
                                "verdict": "fake", "confidence": 0.82})
    meta = ledger.append(repo, {"task_id": task_id, "tenant_id": "demo",
                                "report_sha256": _REPORT, "evidence_sha256": "0" * 64},
                         batch_size=1)
    bundle = bundle_mod.build(repo, task_id)
    path = out / "bundle.json"
    path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    verified = verify_bundle(bundle)
    tampered = json.loads(json.dumps(bundle))
    tampered["manifest"]["report_sha256"] = "d" * 64
    failed = verify_bundle(tampered)
    return {"task_id": task_id, "ledger": meta, "bundle": str(path),
            "verify": {"status": verified[0], "reasons": verified[1]},
            "tampered": {"status": failed[0], "reasons": failed[1]}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 证据链 3 分钟演示")
    parser.add_argument("--out", default=str(DG_ROOT / "var" / "demo"))
    args = parser.parse_args(argv)
    result = run(args.out)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    ok = (result["verify"]["status"].startswith("VERIFIED")
          and result["tampered"]["status"] == "FAILED")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())