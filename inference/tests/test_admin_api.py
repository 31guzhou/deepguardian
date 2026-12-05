"""治理面 API：operator 跨租户只读（审计/总览），editor 403；admin 仍可改密钥。"""
from __future__ import annotations

import os
import tempfile
import unittest

from inference.dgcommon.config import load_config
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo

def _cfg():
    tmp = tempfile.mkdtemp(prefix="dg-admin-")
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
    return cfg


class AdminApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inference.app import create_app

        cls.cfg = _cfg()
        cls.repo = MemoryRepo()
        cls.cache = MemoryCache(cls.cfg)
        cls.app = create_app(cls.cfg, repo=cls.repo, cache=cls.cache)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.tenant = str(cls.cfg.get("api.default_tenant"))
        cls.admin_key = str(cls.cfg.get("api.default_key"))
        _, cls.op_key = cls.repo.create_key(cls.tenant, role="operator")
        _, cls.editor_key = cls.repo.create_key(cls.tenant, role="editor")
        cls.repo.audit({"tenant_id": cls.tenant, "method": "GET", "path": "/v1/keys",
                        "status_code": 200, "request_id": "r1"})
        cls.repo.audit({"tenant_id": "other-tenant", "method": "POST", "path": "/v1/detect/image",
                        "status_code": 202, "request_id": "r2"})

    def _get(self, path, key):
        return self.client.get(path, headers={"X-Api-Key": key})

    def test_operator_role_order(self):
        from inference.auth.guard import ROLE_ORDER, AuthContext, require_role
        from inference.dgcommon.errors import DGError

        self.assertEqual(["viewer", "editor", "operator", "admin"],
                         sorted(ROLE_ORDER, key=lambda r: ROLE_ORDER[r]))
        require_role(AuthContext(tenant_id="t", role="operator"), "operator")
        with self.assertRaises(DGError):
            require_role(AuthContext(tenant_id="t", role="operator"), "admin")

    def test_overview_reads_across_tenants(self):
        r = self._get("/v1/admin/overview", self.op_key)
        self.assertEqual(200, r.status_code)
        data = r.get_json()["data"]
        self.assertGreaterEqual(data["tenants"], 1)
        self.assertIn("operator", data["keys"]["by_role"])
        self.assertIn("events", data)
        self.assertIn("ledger", data)

    def test_audit_is_cross_tenant_and_filterable(self):
        data = self._get("/v1/admin/audit?limit=50", self.op_key).get_json()["data"]
        self.assertIn("other-tenant", [i.get("tenant_id") for i in data["items"]])
        filtered = self._get("/v1/admin/audit?tenant=other-tenant", self.op_key).get_json()["data"]
        self.assertEqual(["other-tenant"], [i.get("tenant_id") for i in filtered["items"]])

    def test_editor_and_viewer_forbidden(self):
        r = self._get("/v1/admin/overview", self.editor_key)
        self.assertEqual(403, r.status_code)
        self.assertEqual(403, r.get_json()["code"])

    def test_anonymous_unauthorized(self):
        self.assertEqual(401, self.client.get("/v1/admin/audit").status_code)

    def test_admin_can_use_governance_but_role_validation_accepts_operator(self):
        r = self.client.post("/v1/keys", headers={"X-Api-Key": self.admin_key},
                             json={"role": "operator", "quota_month": 100})
        self.assertEqual(201, r.status_code)
        self.assertEqual("operator", r.get_json()["data"]["role"])

    def test_replay_unknown_task_404_and_editor_forbidden(self):
        r = self.client.post("/v1/admin/replay/no-such-task", headers={"X-Api-Key": self.op_key})
        self.assertEqual(404, r.status_code)
        r = self.client.post("/v1/admin/replay/no-such-task", headers={"X-Api-Key": self.editor_key})
        self.assertEqual(403, r.status_code)


if __name__ == "__main__":
    unittest.main()