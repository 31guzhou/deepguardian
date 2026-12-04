"""worker 优雅停机（P6-5）：收到停止信号后不再取任务，在飞任务跑完退出。"""
from __future__ import annotations

import threading
import unittest

from inference.dgcommon.config import load_config
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo
from inference.worker import run_forever


class GracefulShutdownTest(unittest.TestCase):
    def test_run_forever_returns_when_stopped(self):
        stop = threading.Event()
        stop.set()
        # 空队列 + 已置位的停止信号：应立即返回，不进入 BRPOP 长等待。
        run_forever(load_config(), MemoryRepo(), MemoryCache(), stop_event=stop)
        self.assertTrue(stop.is_set())


if __name__ == "__main__":
    unittest.main()