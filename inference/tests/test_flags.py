"""Feature flag 契约（v2.1 P4-2）：默认关、稳定分流、非法配置不炸。"""
from __future__ import annotations

import os
import unittest
from unittest import mock

from inference import flags


class FlagsTest(unittest.TestCase):
    def setUp(self):
        flags.reset_cache()

    def tearDown(self):
        flags.reset_cache()

    def _env(self, value):
        return mock.patch.dict(os.environ, {"DG_FLAGS": value})

    def test_default_off_when_unset(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DG_FLAGS", None)
            self.assertFalse(flags.enabled("async_default", "t1"))

    def test_on_without_percent_is_full_rollout(self):
        with self._env('{"async_default": {"on": true}}'):
            self.assertTrue(flags.enabled("async_default", "t1"))
            self.assertTrue(flags.enabled("async_default", "t2"))

    def test_percent_zero_and_hundred(self):
        with self._env('{"async_default": {"on": true, "percent": 0}}'):
            self.assertFalse(flags.enabled("async_default", "t1"))
        flags.reset_cache()
        with self._env('{"async_default": {"on": true, "percent": 100}}'):
            self.assertTrue(flags.enabled("async_default", "t1"))

    def test_same_tenant_same_bucket(self):
        with self._env('{"async_default": {"on": true, "percent": 50}}'):
            first = [flags.enabled("async_default", "tenant-%d" % i) for i in range(30)]
        flags.reset_cache()
        with self._env('{"async_default": {"on": true, "percent": 50}}'):
            second = [flags.enabled("async_default", "tenant-%d" % i) for i in range(30)]
        self.assertEqual(first, second)
        self.assertTrue(0 < sum(first) < 30)

    def test_invalid_json_falls_back_to_off(self):
        with self._env("{not json"):
            self.assertFalse(flags.enabled("async_default", "t1"))
            self.assertEqual({}, flags.snapshot())

    def test_unknown_flag_is_ignored(self):
        with self._env('{"typo_flag": {"on": true}}'):
            self.assertFalse(flags.enabled("typo_flag", "t1"))


    def test_explicit_off_beats_default_true(self):
        """event_consumer 用 default=True（保持旧行为）；显式 on=false 仍能一键关。"""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DG_FLAGS", None)
            self.assertTrue(flags.enabled("event_consumer", "t1", default=True))
        with self._env('{"event_consumer": {"on": false}}'):
            self.assertFalse(flags.enabled("event_consumer", "t1", default=True))


if __name__ == "__main__":
    unittest.main()