"""回调重试（41 §4.8）：1s/10s/60s、4 次尝试、单次投递不 sleep。"""
from __future__ import annotations

import unittest
from unittest import mock

from inference.orchestrator import callback


def _resp(status=200):
    class R:
        pass

    r = R()
    r.status = status
    return r


class Ctx:
    def __init__(self, status=200):
        self.status = status

    def __enter__(self):
        return _resp(self.status)

    def __exit__(self, *exc):
        return False


class TestSendWithRetry(unittest.TestCase):
    def test_four_attempts_and_delays(self):
        sleeps = []
        calls = []

        def fake_urlopen(req, timeout=0):
            calls.append(req.full_url)
            if len(calls) < 4:
                raise OSError("connection refused")
            return Ctx(200)

        with mock.patch.object(callback.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(callback, "check_url", side_effect=lambda url: url):
            result = callback.send_with_retry(
                "https://example.com/hook", {"event": "batch.finished"}, "secret", sleeper=sleeps.append
            )
        self.assertTrue(result["ok"])
        self.assertEqual(result["attempts"], 4)
        self.assertEqual(sleeps, [1.0, 10.0, 60.0])

    def test_all_fail_returns_false_and_three_delays(self):
        sleeps = []
        calls = []

        def fake_urlopen(req, timeout=0):
            calls.append(1)
            raise OSError("boom")

        with mock.patch.object(callback.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(callback, "check_url", side_effect=lambda url: url):
            result = callback.send_with_retry(
                "https://example.com/hook", {"event": "batch.finished"}, "secret", sleeper=sleeps.append
            )
        self.assertFalse(result["ok"])
        self.assertEqual(result["attempts"], 4)
        self.assertEqual(sleeps, [1.0, 10.0, 60.0])
        self.assertEqual(len(calls), 4, "首次 + 3 次重试 = 4 次尝试")

    def test_send_once_does_not_sleep(self):
        with mock.patch.object(callback.urllib.request, "urlopen", side_effect=OSError("x")):
            result = callback.send_once("https://example.com/hook", {"event": "batch.finished"}, "s")
        self.assertFalse(result["ok"])
        self.assertEqual(result["attempts"], 1)


if __name__ == "__main__":
    unittest.main()
