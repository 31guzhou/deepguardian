"""检测重放 CLI：同输入重跑并比对语义结论（公理 2「过程也是证据」的离线执行路径）。

退出码：0=REPRODUCED、2=DIVERGED、3=INCONCLUSIVE、4=NOT_FOUND。
只读业务表；结果记入 audit_log（method=REPLAY）。

用法：
    python scripts/replay_run.py --task-id <uuid>
    python scripts/replay_run.py --task-id <uuid> --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.replay import run  # noqa: E402

_EXIT = {"reproduced": 0, "diverged": 2, "inconclusive": 3, "not_found": 4}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 检测重放比对")
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    from inference.dgcommon.config import load_config
    from inference.store.redis_store import get_cache
    from inference.store.repo import get_repo

    cfg = load_config()
    out = run(get_repo(cfg), cfg, args.task_id, cache=get_cache(cfg))
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print("replay: status=%s task=%s" % (out["status"], out["task_id"]))
        for item in out.get("diff") or []:
            print("DIFF %s stored=%s rerun=%s" % (item["field"], item["stored"], item["rerun"]))
        if out.get("reason"):
            print("reason=%s" % out["reason"])
    return _EXIT.get(str(out["status"]), 2)


if __name__ == "__main__":
    raise SystemExit(main())