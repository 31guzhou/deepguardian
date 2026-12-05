"""独立 sequencer 进程（架构补齐）：批量出 Merkle 检查点，不在业务写路径上。

多副本安全：checkpoint 走 repo.writer_lock()（MySQL GET_LOCK），同一时刻只有一个写者；
拿不到锁返回 None 跳过本轮（下一轮再试），进程崩溃时连接断开锁自动释放、可安全接管。

用法：
    python -m inference.sequencer --once        # 处理一轮后退出（联调/测试）
    python -m inference.sequencer               # 常驻：每 interval 秒检查一次
"""
from __future__ import annotations

import argparse
import threading
import time
from typing import Any, Optional

from .dgcommon.config import load_config
from .dgcommon.logging import get_logger, setup_logging
from .ledger import ledger

__all__ = ["run_once", "run_forever", "main"]

_log = get_logger("sequencer")


def run_once(repo: Any, batch_size: int = ledger.DEFAULT_BATCH) -> Optional[dict]:
    """待出根叶子数达到 batch_size 时出一次检查点；否则返回 None。"""
    batch_size = max(1, int(batch_size or ledger.DEFAULT_BATCH))
    if ledger.pending(repo) < batch_size:
        return None
    head = ledger.checkpoint(repo)
    if head:
        _log.info("checkpoint tree_size=%s root=%s", head.get("tree_size"), str(head.get("root_hash"))[:16])
    return head


def run_forever(repo: Any, batch_size: int = ledger.DEFAULT_BATCH, interval: float = 2.0,
                stop: Optional[threading.Event] = None) -> None:
    while not (stop is not None and stop.is_set()):
        try:
            run_once(repo, batch_size)
        except Exception as exc:  # noqa: BLE001 - 单轮失败不退出
            _log.warning("checkpoint failed: %s", exc)
        time.sleep(max(0.2, float(interval or 2.0)))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 证据链 sequencer")
    parser.add_argument("--once", action="store_true", help="只处理一轮")
    parser.add_argument("--batch-size", type=int, default=ledger.DEFAULT_BATCH)
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args(argv)

    cfg = load_config()
    setup_logging(str(cfg.get("app.log_level", "INFO")))
    from .store.repo import get_repo

    repo = get_repo(cfg)
    if str(getattr(repo, "driver", "")) == "memory":
        _log.warning("sequencer 运行在 memory 仓库：只对本进程有效（联调/测试用）")
    if args.once:
        try:
            head = run_once(repo, args.batch_size)
        except Exception as exc:  # noqa: BLE001 - 缺表/连不上给出可执行提示
            print("ERROR: sequencer 失败：%s；若提示缺表，请先执行 scripts/migrate_db.py --apply" % exc)
            return 2
        print("checkpoint=%s" % (head.get("tree_size") if head else "none"))
        return 0
    run_forever(repo, args.batch_size, args.interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())