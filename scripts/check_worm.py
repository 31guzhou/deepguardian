"""WORM 演练：写入 → 同内容重写（幂等）→ 不同内容覆盖（应拒）→ 删除（应拒）。

用法：
    python scripts/check_worm.py            # 按当前配置演练
    python scripts/check_worm.py --json

说明：`store.worm=false` 时只报 SKIP（不改数据）；探针对象按 WORM 语义可能留在桶里，
文件名固定前缀 `_worm-probe/`，便于识别。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.dgcommon.errors import DGError  # noqa: E402
from inference.store.objects import BUCKET_EVIDENCE  # noqa: E402

__all__ = ["drill"]


def drill(store, bucket: str = BUCKET_EVIDENCE) -> dict:
    """对给定对象存储跑一遍 WORM 语义探针；返回 {ok, skipped?, steps}。"""
    key = "_worm-probe/%s.bin" % time.strftime("%Y%m%d%H%M%S")
    out = {"driver": getattr(store, "driver", "?"), "worm": bool(getattr(store, "worm", False)),
           "bucket": bucket, "key": key, "steps": [], "ok": False}
    if not out["worm"]:
        out["skipped"] = "store.worm=false"
        out["ok"] = True
        return out

    def step(name, fn):
        try:
            detail = fn()
            out["steps"].append({"step": name, "ok": True, "detail": detail})
            return True
        except Exception as exc:  # noqa: BLE001 - 演练要如实记录，不中断
            out["steps"].append({"step": name, "ok": False, "error": str(exc)})
            return False

    first = b"dg-worm-probe-1"
    step("write", lambda: store.put_bytes(bucket, key, first)["sha256"])
    try:
        same = store.put_bytes(bucket, key, first)
    except Exception as exc:  # noqa: BLE001 - 记录失败，继续跑后续探针
        same = {"idempotent": False, "error": str(exc)}
    out["steps"].append({"step": "rewrite_same", "ok": bool(same.get("idempotent")),
                         "detail": "idempotent" if same.get("idempotent") else "rewritten"})

    def overwrite():
        try:
            store.put_bytes(bucket, key, b"dg-worm-probe-2")
        except DGError as exc:
            return exc.code
        raise AssertionError("不同内容覆盖未被拒绝")

    step("reject_overwrite", overwrite)

    def remove():
        try:
            store.delete(bucket, key)
        except DGError as exc:
            return exc.code
        raise AssertionError("删除未被拒绝")

    step("reject_delete", remove)
    out["ok"] = all(item["ok"] for item in out["steps"])
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG WORM 语义演练")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    from inference.dgcommon.config import load_config
    from inference.store.objects import get_objects

    out = drill(get_objects(load_config()))
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print("worm: driver=%s enabled=%s" % (out["driver"], out["worm"]))
        if out.get("skipped"):
            print("SKIP drill (%s)" % out["skipped"])
        for item in out["steps"]:
            print("%s %s %s" % ("OK  " if item["ok"] else "FAIL", item["step"],
                               item.get("detail") or item.get("error") or ""))
        print("PASS check_worm" if out["ok"] else "FAIL check_worm")
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())