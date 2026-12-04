"""健康检查（P0）：/healthz 存活聚合，/readyz 就绪判定。

- /healthz 恒 200（status/degraded 在体里区分，health_strict 不再改 HTTP 码），供网关聚合与联调；
- /readyz 检查 store/cache/channels/资产/生产门禁，任一失败返回 503，供容器 healthcheck 与摘流。
"""
from __future__ import annotations

from typing import Any, Dict, List

from flask import Blueprint, current_app, jsonify

__all__ = ["health_bp"]

health_bp = Blueprint("health", __name__)


def _flag(value: Any) -> bool:
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _collect(cfg: Any, repo: Any, cache: Any) -> Dict[str, Any]:
    """聚合通道/存储/缓存/资产/生产门禁状态（healthz 与 readyz 共用）。"""
    report: Dict[str, Any] = {"status": "ok", "checks": {}, "version": "1.0.0"}
    degraded = False
    try:
        from ..channels import registry

        st = registry.status(cfg)
        report["checks"]["channels"] = st
        for name, item in st.items():
            if not isinstance(item, dict):
                continue  # any_available 等汇总布尔值跳过
            if not item.get("available", False):
                degraded = True
    except Exception as exc:  # noqa: BLE001
        report["checks"]["channels"] = {"available": False, "detail": str(exc)}
        degraded = True

    try:
        report["checks"]["store"] = repo.health()
        if not report["checks"]["store"].get("ok", True):
            degraded = True
    except Exception as exc:  # noqa: BLE001
        report["checks"]["store"] = {"ok": False, "detail": str(exc)}
        degraded = True

    try:
        report["checks"]["cache"] = cache.health()
    except Exception as exc:  # noqa: BLE001
        report["checks"]["cache"] = {"ok": False, "detail": str(exc)}

    try:
        objects = current_app.config.get("DG_OBJECTS")
        if objects is not None:
            report["checks"]["objects"] = objects.health()
    except Exception as exc:  # noqa: BLE001
        report["checks"]["objects"] = {"ok": False, "detail": str(exc)}

    try:
        from ..assets.legacy import check_assets

        assets = check_assets(cfg)
        raw_weights = assets.get("weights") or []
        if isinstance(raw_weights, dict):
            weights = raw_weights
        else:  # legacy.check_assets 返回 list[{name,path,exists,bytes,...}]
            weights = {str(w.get("name")): w for w in raw_weights if isinstance(w, dict)}
        report["checks"]["legacy_assets"] = {
            "ok": bool(assets.get("ok", all(v.get("exists", False) for v in weights.values()))),
            "weights": weights,
            "total_weight_bytes": assets.get("weights_total_bytes", assets.get("total_weight_bytes")),
            "samples": assets.get("samples", []),
            "note": assets.get("note"),
        }
    except Exception as exc:  # noqa: BLE001
        report["checks"]["legacy_assets"] = {"ok": False, "detail": str(exc)}
        degraded = True

    prod = current_app.config.get("DG_PROD_CHECK") or {}
    report["prod_checks"] = {
        "env": prod.get("env", "dev"),
        "ok": bool(prod.get("ok", True)),
        "failed": list(prod.get("failed") or []),
    }

    report["degraded"] = degraded
    report["status"] = "degraded" if degraded else "ok"
    report["strict"] = bool(cfg.get("app.health_strict", False))
    return report


def _assets_required(cfg: Any) -> bool:
    """深度通道走真实后端时才要求权重资产；stub 联调不阻塞就绪。"""
    backend = str(cfg.get("deep.backend", "auto") or "auto").lower()
    return not (backend == "stub" or _flag(cfg.get("deep.allow_stub", False)))


@health_bp.route("/healthz")
def healthz():
    cfg = current_app.config["DG_CFG"]
    report = _collect(cfg, current_app.config["DG_REPO"], current_app.config["DG_CACHE"])
    # 存活探针恒 200：降级只体现在 status/degraded；严格判定交给 /readyz
    return jsonify(report), 200


@health_bp.route("/readyz")
def readyz():
    cfg = current_app.config["DG_CFG"]
    report = _collect(cfg, current_app.config["DG_REPO"], current_app.config["DG_CACHE"])
    checks = report.get("checks") or {}
    failures: List[str] = []
    if not (checks.get("store") or {}).get("ok", True):
        failures.append("store")
    cache_check = checks.get("cache") or {}
    if not cache_check.get("ok", True):
        # 开发态内存兜底（driver=memory）不算未就绪；多实例要求共享存储时必须 Redis 正常
        from ..dgcommon.config import requires_shared

        if str(cache_check.get("driver") or "") != "memory" or requires_shared(cfg):
            failures.append("cache")
    if not (checks.get("channels") or {}).get("any_available", False):
        failures.append("channels")
    prod = report.get("prod_checks") or {}
    if not prod.get("ok", True):
        failures.append("prod_checks")
    if _assets_required(cfg) and not (checks.get("legacy_assets") or {}).get("ok", False):
        failures.append("legacy_assets")
    body = {
        "status": "ready" if not failures else "not_ready",
        "checks": failures,
        "degraded": bool(report.get("degraded")),
        "env": prod.get("env", "dev"),
        "version": report.get("version"),
    }
    return jsonify(body), 200 if not failures else 503
