"""调度中枢测试：计划分解、依赖、重试、降级、截断、协作式超时、升级判定。

全部用假执行器（不跑检测），锁定"决策与记账"；视频端到端只在 test_multimodal 的合成视频上做一次。
"""
from __future__ import annotations

import os
import tempfile
import time
import unittest

import numpy as np

from inference.dgcommon.config import load_config
from inference.dgcommon.errors import DGError
from inference.orchestrator import scheduler


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-sched-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("app.upload_dir", os.path.join(tmp, "uploads"))
    cfg.with_override("app.evidence_dir", os.path.join(tmp, "evidence"))
    cfg.with_override("store.driver", "memory")
    cfg.with_override("store.redis.enabled", False)
    cfg.with_override("deep.backend", "stub")
    cfg.with_override("deep.allow_stub", True)
    cfg.with_override("traditional.backend", "stub")
    cfg.with_override("traditional.allow_stub", True)
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


class TestDevise(unittest.TestCase):
    def test_video_plan_has_dependency_and_escalation(self):
        plan = scheduler.devise("video", _cfg())
        ids = [s.sid for s in plan.steps]
        self.assertEqual(ids[:1], ["decode"])
        self.assertIn("frames_image", ids)
        self.assertEqual(plan.deps_of("frames_image"), ("decode",))
        self.assertTrue(plan.escalation)
        self.assertTrue(plan.reasons)

    def test_av_step_only_when_enabled(self):
        on = scheduler.devise("video", _cfg())
        self.assertIn("av_sync", [s.sid for s in on.steps])
        cfg = _cfg()
        cfg.with_override("av.enabled", False)
        off = scheduler.devise("video", cfg)
        self.assertNotIn("av_sync", [s.sid for s in off.steps])

    def test_single_part_plan(self):
        for ct in ("audio", "text", "deepfake"):
            plan = scheduler.devise(ct, _cfg())
            self.assertEqual([s.sid for s in plan.steps], ["agent"], ct)
            self.assertIsNone(plan.escalation, ct)

    def test_image_rejected(self):
        with self.assertRaises(DGError) as ctx:
            scheduler.devise("image", _cfg())
        self.assertEqual(ctx.exception.code, "unsupported_media")


class TestExecute(unittest.TestCase):
    def test_dependency_skip_when_decode_aborts(self):
        plan = scheduler.devise("video", _cfg())
        plan.budget_ms = 100000

        def run_step(step, ctx, timeout):
            raise DGError("unsupported_media", "解码失败")

        results, trace = scheduler.execute(plan, run_step)
        self.assertEqual(results, {})
        first = trace["steps"][0]
        self.assertEqual(first["status"], "failed")
        self.assertIn("frames_image", [s["sid"] for s in trace["steps"]])
        frames = [s for s in trace["steps"] if s["sid"] == "frames_image"][0]
        self.assertEqual(frames["status"], "skipped")
        self.assertTrue(trace["degraded"])

    def test_degrade_keeps_going(self):
        plan = scheduler.devise("video", _cfg())
        plan.budget_ms = 100000

        def run_step(step, ctx, timeout):
            if step.sid == "decode":
                return {"frames": 1}
            raise DGError("internal_error", "帧检测崩了")  # 非 TRANSIENT? internal_error 属 TRANSIENT

        results, trace = scheduler.execute(plan, run_step)
        frames = [s for s in trace["steps"] if s["sid"] == "frames_image"][-1]
        self.assertIn(frames["status"], ("degraded", "skipped"))
        self.assertIn("decode", results)

    def test_retry_then_ok(self):
        plan = scheduler.devise("text", _cfg())
        plan.budget_ms = 100000
        calls = {"n": 0}

        def run_step(step, ctx, timeout):
            calls["n"] += 1
            if calls["n"] == 1:
                raise DGError("internal_error", "第一次失败")
            return {"verdict": "real"}

        results, trace = scheduler.execute(plan, run_step)
        self.assertEqual(trace["steps"][-1]["status"], "ok")
        self.assertEqual(trace["steps"][-1]["attempts"], 2)
        self.assertIn("agent", results)

    def test_non_transient_fails_once(self):
        plan = scheduler.devise("text", _cfg())
        plan.budget_ms = 100000
        calls = {"n": 0}

        def run_step(step, ctx, timeout):
            calls["n"] += 1
            raise DGError("invalid_request", "参数错")

        _results, trace = scheduler.execute(plan, run_step)
        self.assertEqual(calls["n"], 1)
        self.assertEqual(trace["steps"][-1]["status"], "failed")

    def test_budget_truncation(self):
        plan = scheduler.devise("video", _cfg())
        plan.budget_ms = 100  # < min_step_ms(200) → 第一步即截断
        results, trace = scheduler.execute(plan, lambda s, c, t: {"frames": 1}, {"cfg": _cfg()})
        self.assertEqual(results, {})
        self.assertTrue(trace["truncated"])

    def test_cooperative_timeout(self):
        plan = scheduler.devise("text", _cfg())
        plan.steps[0].timeout_ms = 50
        plan.budget_ms = 100000

        def slow(step, ctx, timeout):
            time.sleep(0.12)
            return {"verdict": "fake"}

        results, trace = scheduler.execute(plan, slow)
        self.assertEqual(results, {})
        self.assertEqual(trace["steps"][-1]["status"], "timeout")


class TestEscalation(unittest.TestCase):
    def test_budget_gate(self):
        cfg = _cfg()
        rich = scheduler.devise_escalation("video", cfg, 60000.0, "verdict=real")
        self.assertIsNotNone(rich)
        poor = scheduler.devise_escalation("video", cfg, 100.0, "verdict=real")
        self.assertIsNone(poor)

    def test_only_video(self):
        for ct in ("audio", "text", "image"):
            self.assertIsNone(scheduler.devise_escalation(ct, _cfg(), 60000.0, "x"))

    def test_disabled(self):
        cfg = _cfg()
        cfg.with_override("orchestrator.planning.escalate", False)
        self.assertIsNone(scheduler.devise_escalation("video", cfg, 60000.0, "verdict=real"))


class TestRunMaterial(unittest.TestCase):
    def _avi(self, frames: int = 8, size=(64, 48), fps: float = 10.0) -> bytes:
        import cv2

        path = os.path.join(tempfile.mkdtemp(prefix="dg-vid-"), "synthetic.avi")
        writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
        try:
            rng = np.random.default_rng(11)
            for _ in range(frames):
                writer.write(rng.integers(0, 255, size=(size[1], size[0], 3), dtype=np.uint8))
        finally:
            writer.release()
        with open(path, "rb") as fh:
            blob = fh.read()
        os.remove(path)
        return blob

    def test_video_material_has_plan_and_crossmodal(self):
        cfg = _cfg()
        blob = self._avi()
        data = scheduler.run_material("video", {"bytes": blob, "filename": "s.avi", "scene": "free"}, cfg)
        self.assertEqual(data["content_type"], "video")
        trace = data["orchestration"]
        self.assertEqual(trace["mode"], "planned")
        self.assertTrue(trace["cooperative_timeout"])
        self.assertTrue(any(s["sid"] == "decode" and s["status"] == "ok" for s in trace["steps"]))
        self.assertGreaterEqual(data["metrics"]["sampled_frames"], 1)
        cross = data["cross_modal"]
        self.assertIn(cross["status"], ("single_source", "report_only", "undetermined", "agree", "conflict"))
        self.assertFalse(cross["calibrated"])
        self.assertFalse(data["metrics"]["calibrated"])

    def test_text_material_has_single_step_plan(self):
        cfg = _cfg()
        data = scheduler.run_material("text", {"text": "普通说明文字，不含重复内容。" * 2}, cfg)
        self.assertEqual([s["sid"] for s in data["orchestration"]["steps"]], ["agent"])
        self.assertEqual(data["cross_modal"]["status"], "single_source")

    def test_broken_video_raises(self):
        with self.assertRaises(DGError) as ctx:
            scheduler.run_material("video", {"bytes": b"not-a-video", "filename": "a.avi"}, _cfg())
        self.assertEqual(ctx.exception.code, "unsupported_media")


if __name__ == "__main__":
    unittest.main()
