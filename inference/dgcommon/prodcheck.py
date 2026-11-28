"""生产配置门禁（Phase A）：app.env=prod 时任一 fail 都会阻止进程启动。

规则 A-01..A-13 对应《43_DG生产化加固实施方案》§5.2；A-14（网关侧）在 gateway/src/config.js。
输出只暴露规则 id / 配置路径 / 粗粒度状态，绝不打印 secret 原文。
"""
from __future__ import annotations

from typing import Any, Dict, List

__all__ = ["check_prod_config", "format_failures", "rule_ids"]

_DEV_SECRET_MARKERS = ("dev-change-me", "dev-secret")
_DEV_INTERNAL_TOKENS = ("dg-internal-dev-token",)
_VALID_ENVS = ("dev", "prod")


def _check(rule_id: str, ok: bool, message: str, actual: Any) -> Dict[str, Any]:
    return {"id": rule_id, "ok": bool(ok), "message": message, "actual": actual}


def _secret_state(value: Any) -> str:
    """只返回粗粒度状态，避免把 secret 写进日志/JSON。"""
    text = str(value or "")
    if not text:
        return "empty"
    if any(marker in text for marker in _DEV_SECRET_MARKERS):
        return "dev-default"
    return "custom"


def _flag(value: Any) -> bool:
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _rules(cfg: Any) -> List[Dict[str, Any]]:
    env = str(cfg.get("app.env", "dev") or "dev").strip().lower()
    default_key = str(cfg.get("api.default_key", "") or "")
    internal_token = str(cfg.get("app.internal_token", "") or "")
    secret_states = {name: _secret_state(cfg.get("api." + name, ""))
                     for name in ("jwt_secret", "webhook_secret", "admin_password")}
    deep_stub = _flag(cfg.get("deep.allow_stub", False))
    trad_stub = _flag(cfg.get("traditional.allow_stub", False))
    deep_backend = str(cfg.get("deep.backend", "auto") or "auto").lower()
    trad_backend = str(cfg.get("traditional.backend", "auto") or "auto").lower()
    return [
        _check("A-01", env in _VALID_ENVS, "app.env 必须是 dev|prod（防拼错静默绕过）", env),
        _check("A-02", not default_key or not default_key.startswith("dgk_dev_"),
               "api.default_key 不得为开发默认 key", _secret_state(default_key)),
        _check("A-03", bool(internal_token) and internal_token not in _DEV_INTERNAL_TOKENS,
               "app.internal_token 不得为空或开发默认值",
               "empty" if not internal_token else ("dev-default" if internal_token in _DEV_INTERNAL_TOKENS else "custom")),
        _check("A-04", all(state == "custom" for state in secret_states.values()),
               "api.jwt_secret / webhook_secret / admin_password 不得为空或开发默认", secret_states),
        _check("A-05", _flag(cfg.get("app.public_evidence", 1)) is False,
               "app.public_evidence 必须为 0（证据图不得默认公开）",
               str(cfg.get("app.public_evidence", 1))),
        _check("A-06", (not deep_stub and deep_backend != "stub") and (not trad_stub and trad_backend != "stub"),
               "深度/传统通道禁止 stub 结果上生产",
               {"deep_allow_stub": deep_stub, "deep_backend": deep_backend,
                "traditional_allow_stub": trad_stub, "traditional_backend": trad_backend}),
        _check("A-07", str(cfg.get("store.driver", "auto") or "auto").lower() == "mysql",
               "store.driver 必须为 mysql（不允许 auto/memory）", str(cfg.get("store.driver", "auto"))),
        _check("A-08", bool(cfg.get("store.redis.enabled", False)),
               "store.redis.enabled 必须为 true", bool(cfg.get("store.redis.enabled", False))),
        _check("A-09", not bool(cfg.get("store.local_fallback", True)),
               "store.local_fallback 必须为 false", bool(cfg.get("store.local_fallback", True))),
        _check("A-10", not bool(cfg.get("store.minio.enabled", False)),
               "store.minio.enabled 本轮必须为 false（两桶未接线）",
               bool(cfg.get("store.minio.enabled", False))),
        _check("A-11", bool(cfg.get("deep.cross_process_lock", False)),
               "deep.cross_process_lock 必须为 true（单卡 GPU 跨进程互斥）",
               bool(cfg.get("deep.cross_process_lock", False))),
        _check("A-12", bool(cfg.get("app.fail_fast_assets", False)) and bool(cfg.get("app.health_strict", False)),
               "app.fail_fast_assets 与 app.health_strict 必须为 true",
               {"fail_fast_assets": bool(cfg.get("app.fail_fast_assets", False)),
                "health_strict": bool(cfg.get("app.health_strict", False))}),
        _check("A-13", not bool(cfg.get("server.debug", False)),
               "server.debug 必须为 false", bool(cfg.get("server.debug", False))),
    ]


def check_prod_config(cfg: Any, force_prod: bool = False) -> Dict[str, Any]:
    """评估生产门禁。

    - env=prod 或 force_prod=True：违规即 fail；
    - env=dev：prod 规则降级为 warn（开发流程不变），但 env 拼错仍是 fail；
    - 返回 {env, prod, ok, failed:[id], warned:[id], results:[...]}。
    """
    env = str(cfg.get("app.env", "dev") or "dev").strip().lower()
    prod = bool(force_prod) or env == "prod"
    unknown_env = env not in _VALID_ENVS
    results: List[Dict[str, Any]] = []
    for item in _rules(cfg):
        if item["ok"]:
            level = "ok"
        elif prod or unknown_env or item["id"] == "A-01":
            level = "fail"
        else:
            level = "warn"
        results.append(dict(item, level=level))
    failed = [row["id"] for row in results if row["level"] == "fail"]
    warned = [row["id"] for row in results if row["level"] == "warn"]
    return {
        "env": env,
        "prod": prod,
        "ok": not failed,
        "failed": failed,
        "warned": warned,
        "results": results,
    }


def format_failures(result: Dict[str, Any]) -> str:
    """把 fail 规则渲染成多行文本（只含 id/message/actual 粗粒度值）。"""
    lines = []
    for row in result.get("results", []):
        if row.get("level") != "fail":
            continue
        lines.append("%s: %s (actual=%s)" % (row["id"], row["message"], row.get("actual")))
    return "\n".join(lines)


def rule_ids() -> List[str]:
    """规则 id 清单（测试/文档对照用）。"""
    return ["A-%02d" % index for index in range(1, 14)]
