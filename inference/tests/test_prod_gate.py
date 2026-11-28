"""生产配置门禁单测（Phase A / 43 §5.4）：dev 只 warn，prod 违规阻止启动。"""
from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest

from inference.dgcommon.config import load_config
from inference.dgcommon.prodcheck import check_prod_config, format_failures, rule_ids


def _cfg(**overrides):
    tmp = tempfile.mkdtemp(prefix="dg-test-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("app.upload_dir", os.path.join(tmp, "uploads"))
    cfg.with_override("app.evidence_dir", os.path.join(tmp, "evidence"))
    cfg.with_override("store.driver", "memory")
    cfg.with_override("store.redis.enabled", False)
    cfg.with_override("store.minio.enabled", False)
    cfg.with_override("deep.backend", "stub")
    cfg.with_override("deep.allow_stub", True)
    cfg.with_override("traditional.backend", "stub")
    cfg.with_override("traditional.allow_stub", True)
    for key, value in overrides.items():
        cfg.with_override(key, value)
    return cfg


SAFE_PROD = {
    "app.env": "prod",
    "app.internal_token": "prod-internal-token-please-change",
    "app.public_evidence": 0,
    "app.fail_fast_assets": True,
    "app.health_strict": True,
    "api.default_key": "",
    "api.jwt_secret": "prod-jwt-secret",
    "api.webhook_secret": "prod-webhook-secret",
    "api.admin_password": "prod-admin-password",
    "deep.backend": "torch",
    "deep.allow_stub": False,
    "deep.cross_process_lock": True,
    "traditional.backend": "cv2",
    "traditional.allow_stub": False,
    "store.driver": "mysql",
    "store.redis.enabled": True,
    "store.local_fallback": False,
    "store.minio.enabled": False,
    "server.debug": False,
}


def _safe_prod_cfg():
    return _cfg(**SAFE_PROD)


class TestProdGate(unittest.TestCase):
    def test_rule_ids(self):
        self.assertEqual(rule_ids(), ["A-%02d" % i for i in range(1, 14)])

    def test_dev_config_only_warns(self):
        # _cfg() 已关 redis/minio（测试环境无服务），故 A-08 告警、A-10 通过
        result = check_prod_config(_cfg())
        self.assertTrue(result["ok"])
        self.assertEqual(result["failed"], [])
        for rule in ("A-02", "A-03", "A-04", "A-05", "A-06", "A-07", "A-08", "A-09", "A-11", "A-12"):
            self.assertIn(rule, result["warned"])
        self.assertNotIn("A-10", result["warned"])

    def test_prod_default_config_fails(self):
        cfg = _cfg()
        cfg.with_override("app.env", "prod")
        result = check_prod_config(cfg)
        self.assertFalse(result["ok"])
        # _cfg() 下 redis 关闭 -> A-08 fail、minio 关闭 -> A-10 pass、debug=false -> A-13 pass
        self.assertEqual(
            result["failed"],
            ["A-02", "A-03", "A-04", "A-05", "A-06", "A-07", "A-08", "A-09", "A-11", "A-12"],
        )

    def test_prod_minio_enabled_fails(self):
        cfg = _cfg()
        cfg.with_override("app.env", "prod")
        cfg.with_override("store.minio.enabled", True)
        self.assertIn("A-10", check_prod_config(cfg)["failed"])

    def test_safe_prod_config_passes(self):
        result = check_prod_config(_safe_prod_cfg())
        self.assertTrue(result["ok"], result["failed"])
        self.assertEqual(result["failed"], [])
        self.assertEqual(result["warned"], [])

    def test_unknown_env_is_fail_even_in_dev(self):
        cfg = _cfg()
        cfg.with_override("app.env", "prd")
        result = check_prod_config(cfg)
        self.assertFalse(result["ok"])
        self.assertIn("A-01", result["failed"])

    def test_force_prod_treats_dev_config_as_fail(self):
        result = check_prod_config(_cfg(), force_prod=True)
        self.assertFalse(result["ok"])
        self.assertIn("A-02", result["failed"])

    def test_check_prod_gate_exit_codes(self):
        from inference.app import _check_prod_gate

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            dev_code = _check_prod_gate(_cfg())
            safe_code = _check_prod_gate(_safe_prod_cfg())
        self.assertEqual(dev_code, 2)
        self.assertEqual(safe_code, 0)
        self.assertIn('"failed"', buffer.getvalue())

    def test_create_app_prod_unsafe_raises(self):
        from inference.app import create_app

        cfg = _cfg()
        cfg.with_override("app.env", "prod")
        with self.assertRaises(RuntimeError) as caught:
            create_app(cfg)
        self.assertIn("生产配置门禁未通过", str(caught.exception))
        self.assertIn("A-02", str(caught.exception))

    def test_format_failures_hides_secret_values(self):
        cfg = _cfg()
        cfg.with_override("app.env", "prod")
        text = format_failures(check_prod_config(cfg))
        self.assertIn("A-02", text)
        self.assertNotIn("dgk_dev_", text)
        self.assertNotIn("dev-change-me", text)
        self.assertNotIn("dg-jwt-dev-secret", text)

    def test_healthz_reports_prod_checks(self):
        from inference.app import create_app

        app = create_app(_cfg())
        app.config["TESTING"] = True
        body = app.test_client().get("/healthz").get_json()
        self.assertEqual(body["prod_checks"], {"env": "dev", "ok": True, "failed": []})


if __name__ == "__main__":
    unittest.main()
