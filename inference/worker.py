"""队列 worker（4.1 节 worker 进程）：消费 Redis 列表 dg:q:task，执行批任务。

用法：
    python -m inference.worker --once        # 处理 1 个任务后退出（联调/测试）
    python -m inference.worker --concurrency 1
GPU 并发固定为 1（8 GB 显存约束，B03 3.5）。
"""
from __future__ import annotations

import argparse
import time
from typing import Any

from .dgcommon.config import load_config
from .dgcommon.errors import DGError
from .dgcommon.logging import get_logger, setup_logging
from .orchestrator.pipeline import execute_task, maybe_notify_batch, now_iso, pump_callbacks

__all__ = ["main", "run_once", "run_forever"]

_log = get_logger("worker")


def _failed(repo: Any, task_id: str, code: str) -> None:
    try:
        repo.update_task(task_id, status="failed", error_code=code, finished_at=now_iso())
    except Exception as exc:  # noqa: BLE001
        _log.warning("update failed task %s: %s", task_id, exc)


def run_once(cfg: Any, repo: Any, cache: Any, timeout: int = 5) -> bool:
    """取一个任务并执行；无任务返回 False。"""
    task_id = None
    try:
        task_id = cache.dequeue_task(timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        _log.warning("dequeue failed: %s", exc)
        return False
    if not task_id:
        return False
    row = repo.get_task(task_id)
    if not row:
        _log.warning("task %s not found, skipped", task_id)
        return True
    try:
        data = execute_task(row, cfg, repo, cache)
        _log.info("task done %s verdict=%s", task_id, data.get("verdict"))
    except DGError as exc:
        _log.warning("task failed %s: %s", task_id, exc)
        _failed(repo, task_id, exc.code)
    except Exception as exc:  # noqa: BLE001
        _log.exception("task crashed %s: %s", task_id, exc)
        _failed(repo, task_id, "internal_error")
    batch_id = row.get("batch_id")
    if batch_id:
        try:
            result = maybe_notify_batch(batch_id, repo, cache, cfg)
            if result:
                _log.info("batch callback %s delivery=%s", batch_id, result.get("delivery"))
        except Exception as exc:  # noqa: BLE001
            _log.warning("batch callback failed %s: %s", batch_id, exc)
    _drain(cfg, repo, cache)
    return True


def _drain(cfg: Any, repo: Any, cache: Any) -> None:
    """投递 dg:cb:retry 到期批次（失败不抛出，worker 不退出）。"""
    try:
        summary = pump_callbacks(cache, repo, cfg)
        if summary.get("drained"):
            _log.info("callbacks drained=%s delivered=%s failed=%s pending=%s",
                      summary["drained"], summary["delivered"], summary["failed"], summary["pending"])
    except Exception as exc:  # noqa: BLE001
        _log.warning("pump_callbacks failed: %s", exc)


def run_forever(cfg: Any, repo: Any, cache: Any) -> None:
    _log.info("worker started (concurrency=1)")
    while True:
        try:
            worked = run_once(cfg, repo, cache, timeout=5)
        except KeyboardInterrupt:
            _log.info("worker stopped")
            return
        if not worked:
            _drain(cfg, repo, cache)
            time.sleep(0.2)


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser(description="DG 批任务 worker")
    parser.add_argument("--once", action="store_true", help="只处理一个任务")
    parser.add_argument("--concurrency", type=int, default=1, help="worker 并发数（GPU 固定 1）")
    parser.add_argument("--drain-callbacks", action="store_true", help="只投递 dg:cb:retry 到期批次后退出")
    args = parser.parse_args(argv)

    cfg = load_config()
    setup_logging(str(cfg.get("app.log_level", "INFO")))
    from .dgcommon.config import instance_count, requires_shared, shared_store_error
    from .store.redis_store import get_cache
    from .store.repo import get_repo

    repo = get_repo(cfg)
    cache = get_cache(cfg)
    queue_error = shared_store_error(cfg, cache)
    if queue_error:
        print("ERROR: %s；worker 拒绝启动（多实例下队列/GPU 锁必须共享）" % queue_error)
        return 2
    if instance_count(cfg) > 1 and not requires_shared(cfg):
        _log.warning("app.instances=%d 但 require_shared_store=false：worker 队列仅本进程可见", instance_count(cfg))
    if args.drain_callbacks:
        summary = pump_callbacks(cache, repo, cfg)
        print("drained=%d delivered=%d failed=%d pending=%d"
              % (summary["drained"], summary["delivered"], summary["failed"], summary["pending"]))
        return 0
    if args.once:
        handled = run_once(cfg, repo, cache, timeout=1)
        print("processed=1" if handled else "processed=0（队列为空）")
        return 0
    if args.concurrency > 1:
        _log.warning("concurrency=%s 被忽略：GPU 串行化要求 concurrency=1", args.concurrency)
    run_forever(cfg, repo, cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
