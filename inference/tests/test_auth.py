"""鉴权单测（CONTRACT 4.10；方案 4.7）：api_key 哈希、JWT 签发/校验/过期/篡改、guard 401/403、配额与限流 429。

不依赖 MySQL / Redis：仓库用 MemoryRepo、缓存用 MemoryCache；真实依赖联调未跑（待核查）。
"""
from __future__ import annotations

import unittest

from inference.auth import guard, jwt_auth, quota
from inference.auth.guard import AuthContext, require_role
from inference.auth.keys import generate_key, hash_key, verify_key
from inference.dgcommon.config import load_config
from inference.dgcommon.errors import DGError
from inference.store.redis_store import MemoryCache
from inference.store.repo import MemoryRepo

SECRET = "dg-test-secret"


def make_cfg(pairs=()):
    cfg = load_config()
    for path, value in pairs:
        cfg.with_override(path, value)
    return cfg


class KeysTest(unittest.TestCase):
    def test_generate_key_format(self):
        plaintext, prefix, digest = generate_key()
        self.assertTrue(plaintext.startswith("dgk_"))
        self.assertEqual(len(plaintext), 4 + 32)
        self.assertEqual(prefix, plaintext[:8])
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertEqual(digest, hash_key(plaintext))
        other, _, _ = generate_key()
        self.assertNotEqual(other, plaintext)

    def test_verify_key(self):
        plaintext, _, digest = generate_key()
        self.assertTrue(verify_key(plaintext, digest))
        self.assertFalse(verify_key(plaintext + "0", digest))
        self.assertFalse(verify_key("", digest))
        self.assertFalse(verify_key(plaintext, ""))
        self.assertEqual(hash_key("abc"), hash_key("abc"))


class JwtTest(unittest.TestCase):
    def test_issue_and_verify(self):
        token = jwt_auth.issue_jwt("tenant-1", SECRET, ttl_hours=8,
                                   extra={"role": "admin", "username": "admin"})
        self.assertEqual(len(token.split(".")), 3)
        payload = jwt_auth.verify_jwt(token, SECRET)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["sub"], "tenant-1")
        self.assertEqual(payload["role"], "admin")
        self.assertEqual(payload["username"], "admin")
        self.assertGreater(payload["exp"], payload["iat"])
        self.assertAlmostEqual(payload["exp"] - payload["iat"], 8 * 3600, delta=5)

    def test_default_role_and_username(self):
        payload = jwt_auth.verify_jwt(jwt_auth.issue_jwt("t2", SECRET), SECRET)
        self.assertEqual(payload["role"], "editor")
        self.assertEqual(payload["username"], "")

    def test_expired(self):
        token = jwt_auth.issue_jwt("tenant-1", SECRET, ttl_hours=-1)
        self.assertIsNone(jwt_auth.verify_jwt(token, SECRET))
        payload = jwt_auth.verify_jwt(token, SECRET, allow_expired=True)  # refresh 复用
        self.assertIsNotNone(payload)
        self.assertEqual(payload["sub"], "tenant-1")

    def test_tampered(self):
        token = jwt_auth.issue_jwt("tenant-1", SECRET)
        header, payload, signature = token.split(".")
        forged = header + "." + payload[:-2] + ("AA" if payload[-2:] != "AA" else "BB") + "." + signature
        self.assertIsNone(jwt_auth.verify_jwt(forged, SECRET))
        self.assertIsNone(jwt_auth.verify_jwt(token, SECRET + "x"))  # 错误密钥
        self.assertIsNone(jwt_auth.verify_jwt("not-a-jwt", SECRET))
        self.assertIsNone(jwt_auth.verify_jwt("", SECRET))
        self.assertIsNone(jwt_auth.verify_jwt(token, ""))

    def test_decode_bearer(self):
        self.assertEqual(jwt_auth.decode_bearer("Bearer abc.def.ghi"), "abc.def.ghi")
        self.assertEqual(jwt_auth.decode_bearer("bearer  abc "), "abc")
        self.assertIsNone(jwt_auth.decode_bearer("Basic abc"))
        self.assertIsNone(jwt_auth.decode_bearer("Bearer"))
        self.assertIsNone(jwt_auth.decode_bearer(""))
        self.assertIsNone(jwt_auth.decode_bearer(None))


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()
        self.cfg = make_cfg([("api.jwt_secret", SECRET)])
        self.tenant = "22222222-2222-2222-2222-222222222222"
        self.repo.ensure_default_tenant(self.tenant, "dgk_guardtest_000000000000000000000000")
        self.key = "dgk_guardtest_000000000000000000000000"
        row, plaintext = self.repo.create_key(self.tenant, role="editor", quota=1000)
        self.editor_key = plaintext
        self.editor_row = row

    def test_api_key_auth(self):
        ctx = guard.authenticate({"X-Api-Key": self.key}, self.repo, self.cfg)
        self.assertEqual(ctx.tenant_id, self.tenant)
        self.assertEqual(ctx.role, "admin")
        self.assertEqual(ctx.key_prefix, "dgk_guar")
        self.assertEqual(ctx.quota_month, 1000000)
        self.assertIsNotNone(ctx.api_key_id)

        editor = guard.authenticate({"x-api-key": self.editor_key}, self.repo, self.cfg)
        self.assertEqual(editor.role, "editor")
        self.assertEqual(editor.api_key_id, self.editor_row["api_key_id"])

    def test_missing_key_raises_401(self):
        with self.assertRaises(DGError) as raised:
            guard.authenticate({}, self.repo, self.cfg)
        self.assertEqual(raised.exception.code, "unauthorized")
        self.assertEqual(raised.exception.status, 401)

    def test_wrong_key_raises_401(self):
        with self.assertRaises(DGError) as raised:
            guard.authenticate({"X-Api-Key": "dgk_wrong___000000000000000000000000"}, self.repo, self.cfg)
        self.assertEqual(raised.exception.code, "unauthorized")
        self.assertEqual(raised.exception.status, 401)

    def test_disabled_key_raises_401(self):
        self.repo.update_key(self.editor_row["api_key_id"], status="disabled")
        with self.assertRaises(DGError) as raised:
            guard.authenticate({"X-Api-Key": self.editor_key}, self.repo, self.cfg)
        self.assertEqual(raised.exception.status, 401)

    def test_bearer_jwt_auth(self):
        token = jwt_auth.issue_jwt(self.tenant, SECRET, ttl_hours=1,
                                   extra={"role": "admin", "username": "admin"})
        ctx = guard.authenticate({"Authorization": "Bearer " + token}, self.repo, self.cfg)
        self.assertEqual(ctx.tenant_id, self.tenant)
        self.assertIsNone(ctx.api_key_id)  # JWT 路径无 key，跳过配额
        self.assertEqual(ctx.role, "admin")
        self.assertIsNone(ctx.quota_month)

    def test_bad_bearer_raises_401(self):
        for header in ("Bearer bad.token.here", "Bearer " + jwt_auth.issue_jwt(self.tenant, SECRET + "x")):
            with self.assertRaises(DGError) as raised:
                guard.authenticate({"Authorization": header}, self.repo, self.cfg)
            self.assertEqual(raised.exception.status, 401)

    def test_optional_key_returns_anonymous(self):
        ctx = guard.authenticate({}, self.repo, self.cfg, require_key=False)
        self.assertEqual(ctx.tenant_id, "")
        self.assertIsNone(ctx.api_key_id)
        self.assertEqual(ctx.role, "viewer")

    def test_api_key_wins_over_bearer(self):
        token = jwt_auth.issue_jwt("other-tenant", SECRET, extra={"role": "viewer"})
        ctx = guard.authenticate({"X-Api-Key": self.key, "Authorization": "Bearer " + token},
                                 self.repo, self.cfg)
        self.assertEqual(ctx.tenant_id, self.tenant)

    def test_require_role(self):
        viewer = AuthContext(tenant_id="t", role="viewer")
        editor = AuthContext(tenant_id="t", role="editor")
        admin = AuthContext(tenant_id="t", role="admin")
        require_role(viewer, "viewer")
        require_role(editor, "editor")
        require_role(admin, "admin")
        with self.assertRaises(DGError) as raised:
            require_role(viewer, "editor")
        self.assertEqual(raised.exception.code, "forbidden")
        self.assertEqual(raised.exception.status, 403)
        with self.assertRaises(DGError) as raised2:
            require_role(editor, "admin")
        self.assertEqual(raised2.exception.status, 403)
        with self.assertRaises(DGError):
            require_role(AuthContext(tenant_id="t", role="unknown"), "viewer")


class QuotaTest(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()
        self.cache = MemoryCache()
        self.tenant = "33333333-3333-3333-3333-333333333333"
        self.row2 = None

    def _ctx(self, row, quota=1000):
        return AuthContext(tenant_id=self.tenant, api_key_id=row["api_key_id"], role="editor",
                           key_prefix=row["key_prefix"], quota_month=quota)

    def test_quota_exceeded_429(self):
        row, _ = self.repo.create_key(self.tenant, role="editor", quota=2)
        ctx = self._ctx(row, quota=2)
        cfg = make_cfg([("api.rate_per_min", 60)])
        first = quota.check_and_incr(self.cache, self.repo, ctx, cfg)
        self.assertEqual(first["used"], 1)
        self.assertFalse(first["skipped"])
        self.assertEqual(first["limit"], 2)
        quota.check_and_incr(self.cache, self.repo, ctx, cfg)
        with self.assertRaises(DGError) as raised:
            quota.check_and_incr(self.cache, self.repo, ctx, cfg)
        self.assertEqual(raised.exception.code, "quota_exceeded")
        self.assertEqual(raised.exception.status, 429)
        self.assertGreater(raised.exception.details.get("retry_after", 0), 0)
        self.assertEqual(raised.exception.details.get("limit"), 2)

    def test_rate_limited_429(self):
        row, _ = self.repo.create_key(self.tenant, role="editor", quota=1000)
        ctx = self._ctx(row)
        cfg = make_cfg([("api.rate_per_min", 2)])
        quota.check_and_incr(self.cache, self.repo, ctx, cfg)
        quota.check_and_incr(self.cache, self.repo, ctx, cfg)
        with self.assertRaises(DGError) as raised:
            quota.check_and_incr(self.cache, self.repo, ctx, cfg)
        self.assertEqual(raised.exception.code, "rate_limited")
        self.assertEqual(raised.exception.status, 429)
        self.assertEqual(raised.exception.details.get("retry_after"), 60)

    def test_jwt_ctx_skips_quota(self):
        ctx = AuthContext(tenant_id=self.tenant, api_key_id=None, role="admin")
        result = quota.check_and_incr(self.cache, self.repo, ctx, make_cfg())
        self.assertTrue(result["skipped"])
        self.assertIsNone(result["used"])
        self.assertEqual(self.cache.quota_get(self.tenant), 0)  # 未计数

    def test_current_month(self):
        self.assertRegex(quota.current_month(), r"^\d{6}$")


if __name__ == "__main__":
    unittest.main()
