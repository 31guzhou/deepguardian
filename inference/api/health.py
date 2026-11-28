"""健康检查（P0）：聚合深度/传统/存储/缓存/现行资产。"""
from __future__ import annotations

from flask import Blueprint, jsonify

__all__ = ["health_bp"]

health_bp = Blueprint("health", __name__)


@health_bp.route("/healthz")
def healthz():
    from flask import current_app

    cfg = current_app.config["DG_CFG"]
    repo = current_app.config["DG_REPO"]
    cache = current_app.config["DG_CACHE"]
    report = {"status": "ok", "checks": {}, "version": "1.0.0"}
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
    strict = bool(cfg.get("app.health_strict", False))
    report["strict"] = strict
    # 默认 200（联调/网关按 status 加权）；app.health_strict=true 时降级返回 503（3.1.4）
    code = 503 if (degraded and strict) else 200
    return jsonify(report), code
