"""报告投影重建（v2.1 P5-5）：补偿历史报告缺投影，幂等、可限批。

投影主路径仍在写事务里（读己之写）；本脚本只处理"已有 report 但没有 projection"的漏网数据。

用法：
    python scripts/rebuild_projection.py --dry-run
    python scripts/rebuild_projection.py --since 2026-12-01T00:00:00+08:00 --batch 500
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.dgcommon.errors import DGError  # noqa: E402
from inference.dgcommon.logging import get_logger  # noqa: E402

__all__ = ["projection_row", "rebuild"]

_log = get_logger("rebuild_projection")


def projection_row(report, task, ledger_seq=None):
    return {
        "report_id": str(report.get("report_id") or ""),
        "tenant_id": str((task or {}).get("tenant_id") or ""),
        "task_id": str(report.get("task_id") or ""),
        "verdict": str(report.get("verdict") or "undetermined"),
        "confidence": float(report.get("confidence") or 0.0),
        "is_tampered": 1 if report.get("is_tampered") else 0,
        "ledger_seq": ledger_seq,
        "created_at": report.get("created_at"),
    }


def _ledger_index(repo):
    """report_sha256 -> 叶子序号（ledger 叶子 payload 里有 report_sha256）。

    shortcut: 全表扫描一次；叶子百万级时改为按 report_sha256 建投影列/索引。
    """
    index = {}
    try:
        rows = repo._all("log_leaf", {}, order="seq", desc=False)
    except Exception as exc:  # noqa: BLE001 - 缺表/权限时只丢回填，不阻断补投影
        _log.warning("ledger index unavailable: %s", exc)
        return index
    for row in rows:
        payload = row.get("payload") or {}
        sha = payload.get("report_sha256") if isinstance(payload, dict) else None
        if sha:
            index[str(sha)] = int(row.get("seq") or 0)
    return index


def rebuild(repo, batch: int = 200, since: str = None, limit: int = None, dry_run: bool = False):
    """逐批补投影；返回 {created, failed, rounds}（dry_run 时 created 为"将创建"）。"""
    batch = max(1, min(int(batch or 200), 1000))
    index = {} if dry_run else _ledger_index(repo)
    created = failed = rounds = 0
    while True:
        size = min(batch, limit - created) if limit else batch
        rows = repo.reports_missing_projection(since, size)
        if not rows:
            break
        rounds += 1
        for row in rows:
            if dry_run:
                created += 1
                continue
            try:
                repo.upsert_report_projection(projection_row(
                    row, repo.get_task(row.get("task_id")),
                    index.get(str(row.get("report_sha256") or ""))))
                created += 1
            except Exception as exc:  # noqa: BLE001 - 单条失败不阻塞整批
                failed += 1
                _log.warning("projection rebuild failed %s: %s", row.get("report_id"), exc)
            if limit and created >= limit:
                break
        if dry_run or failed or len(rows) < size or (limit and created >= limit):
            break
    return {"created": created, "failed": failed, "rounds": rounds}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 报告投影重建")
    parser.add_argument("--since", default=None, help="只处理该 ISO 时间之后的报告")
    parser.add_argument("--batch", type=int, default=200)
    parser.add_argument("--limit", type=int, default=None, help="最多处理多少条")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    from inference.dgcommon.config import load_config
    from inference.store.repo import get_repo

    try:
        summary = rebuild(get_repo(load_config()), args.batch, args.since, args.limit, args.dry_run)
    except Exception as exc:  # noqa: BLE001 - 连不上/缺表给出可执行提示
        print("ERROR: 投影重建失败：%s；若提示缺表，请先执行 scripts/migrate_db.py --apply" % exc)
        return 2
    if args.json:
        print(summary)
    else:
        print("dry_run=%s created=%d failed=%d rounds=%d"
              % (bool(args.dry_run), summary["created"], summary["failed"], summary["rounds"]))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())