"""队列 worker（4.1 节 worker 进程）：消费 Redis 列表 dg:q:task，执行批任务。

P0 可靠性：
- 出队即登记租约（dg:wip zset，score=到期时间）；
- 执行期间后台心跳续租（默认 20s），避免长任务被误回收；
- 失败按 attempts/max_attempts 重试，超预算进 dead + 死信队列；
- _drain 里的看门狗回收过期租约（worker 崩溃后任务自动回队）。

用法：
    python -m inference.worker --once        # 处理 1 个任务后退出（联调/测试）
    python -m inference.worker --concurrency 1
GPU 并发固定为 1（8 GB 显存约束，B03 3.5）。
"""
from __future__ import annotations

import argparse
import signal
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from .dgcommon.config import load_config
from .dgcommon.errors import DGError
from .dgcommon.logging import get_logger, setup_logging
from .orchestrator.pipeline import execute_task, maybe_notify_batch, now_iso, pump_callbacks

__all__ = ["main", "run_once", "run_forever"]

_log = get_logger("worker")
TZ = timezone(timedelta(hours=8))
_STOP = threading.Event()


def _install_stop_handlers() -> None:
    """SIGTERM/SIGINT = 优雅停机：不再取新任务，在飞任务跑完并 ack 后退出。"""
    def _stop(signum, frame):  # noqa: ARG001
        _log.info("signal %s received, stopping after current task", signum)
        _STOP.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _stop)
        except (ValueError, OSError):  # 非主线程/受限环境
            _log.warning("cannot install handler for signal %s", sig)


def _iso_after(seconds: int) -> str:
    return (datetime.now(TZ) + timedelta(seconds=max(1, int(seconds)))).isoformat(timespec="milliseconds")


class _Heartbeat:
    """执行期间续租：DB lease_until + Redis wip 同步续期。"""

    def __init__(self, repo: Any, cache: Any, task_id: str, lease: int) -> None:
        self.repo, self.cache = repo, cache
        self.task_id, self.lease = str(task_id), max(15, int(lease or 60))
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="dg-heartbeat", daemon=True)

    def _run(self) -> None:
        while not self._stop.wait(max(5, self.lease // 3)):
            try:
                self.repo.update_task(self.task_id, lease_until=_iso_after(self.lease))
                self.cache.heartbeat_task(self.task_id, self.lease)
            except Exception as exc:  # noqa: BLE001 - 心跳失败不中断任务
                _log.warning("heartbeat %s failed: %s", self.task_id, exc)

    def start(self) -> "_Heartbeat":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()


def _claim(repo: Any, task_id: str, lease: int) -> None:
    try:
        repo.update_task(task_id, status="running", lease_until=_iso_after(lease))
    except Exception as exc:  # noqa: BLE001
        _log.warning("claim %s failed: %s", task_id, exc)


def _attempts_left(task_row: Any) -> tuple:
    attempts = int((task_row or {}).get("attempts") or 0) + 1
    budget = int((task_row or {}).get("max_attempts") or 3)
    return attempts, budget


def _retry_or_dead(repo: Any, cache: Any, task_row: Any, task_id: str, code: str) -> None:
    """失败：未超预算回队重试；超预算置 dead 并写死信。"""
    attempts, budget = _attempts_left(task_row)
    try:
        if attempts >= budget:
            repo.update_task(task_id, status="dead", error_code=code, attempts=attempts,
                             lease_until=None, finished_at=now_iso())
            cache.dead_letter(task_id, code, {"attempts": attempts})
            _log.warning("task dead %s code=%s attempts=%s", task_id, code, attempts)
        else:
            repo.update_task(task_id, status="pending", error_code=code, attempts=attempts, lease_until=None)
            cache.enqueue_task(task_id)
            _log.warning("task retry %s code=%s attempts=%s/%s", task_id, code, attempts, budget)
    except Exception as exc:  # noqa: BLE001
        _log.warning("retry bookkeeping failed %s: %s", task_id, exc)
    finally:
        cache.ack_task(task_id)


def _reclaim(cfg: Any, repo: Any, cache: Any) -> None:
    """看门狗：回收租约过期任务（worker 崩溃/被 kill），按重试预算决定回队或死信。"""
    try:
        expired = cache.reclaim_due()
    except Exception as exc:  # noqa: BLE001
        _log.warning("reclaim_due failed: %s", exc)
        return
    for task_id in expired or []:
        row = repo.get_task(task_id)
        if not row:
            continue
        if str(row.get("status")) not in ("running", "pending"):
            continue
        _log.warning("reclaim abandoned task %s status=%s", task_id, row.get("status"))
        _retry_or_dead(repo, cache, row, task_id, "lease_expired")


def run_once(cfg: Any, repo: Any, cache: Any, timeout: int = 5) -> bool:
    """取一个任务并执行；无任务返回 False。"""
    lease = int(cfg.get("app.lease_seconds", 60) or 60)
    task_id = None
    try:
        task_id = cache.dequeue_task(timeout=timeout, lease=lease)
    except Exception as exc:  # noqa: BLE001
        _log.warning("dequeue failed: %s", exc)
        return False
    if not task_id:
        return False
    row = repo.get_task(task_id)
    if not row:
        _log.warning("task %s not found, skipped", task_id)
        cache.ack_task(task_id)
        return True
    if str(row.get("status")) in ("done", "dead"):
        _log.info("task %s already %s, skipped", task_id, row.get("status"))
        cache.ack_task(task_id)
        return True

    _claim(repo, task_id, lease)
    beat = _Heartbeat(repo, cache, task_id, lease).start()
    try:
        data = execute_task(row, cfg, repo, cache)
        _log.info("task done %s verdict=%s", task_id, data.get("verdict"))
        cache.ack_task(task_id)
    except DGError as exc:
        _log.warning("task failed %s: %s", task_id, exc)
        _retry_or_dead(repo, cache, row, task_id, exc.code)
    except Exception as exc:  # noqa: BLE001
        _log.exception("task crashed %s: %s", task_id, exc)
        _retry_or_dead(repo, cache, row, task_id, "internal_error")
    finally:
        beat.stop()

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
    """看门狗回收 + outbox relay + 投递 dg:cb:retry 到期批次（失败不抛出，worker 不退出）。"""
    _reclaim(cfg, repo, cache)
    try:
        from .relay import relay_once

        summary = relay_once(repo, cache)
        if summary.get("due"):
            _log.info("outbox due=%s published=%s failed=%s",
                      summary["due"], summary["published"], summary["failed"])
    except Exception as exc:  # noqa: BLE001
        _log.warning("outbox relay failed: %s", exc)
    try:
        summary = pump_callbacks(cache, repo, cfg)
        if summary.get("drained"):
            _log.info("callbacks drained=%s delivered=%s failed=%s pending=%s",
                      summary["drained"], summary["delivered"], summary["failed"], summary["pending"])
    except Exception as exc:  # noqa: BLE001
        _log.warning("pump_callbacks failed: %s", exc)


def run_forever(cfg: Any, repo: Any, cache: Any, stop_event: threading.Event = None) -> None:
    stop = stop_event or _STOP
    _log.info("worker started (concurrency=1)")
    while not stop.is_set():
        try:
            worked = run_once(cfg, repo, cache, timeout=5)
        except KeyboardInterrupt:
            stop.set()
            break
        if not worked:
            _drain(cfg, repo, cache)
            stop.wait(0.2)
    _log.info("worker stopped (graceful)")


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
    _install_stop_handlers()
    run_forever(cfg, repo, cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())