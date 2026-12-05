"""Flask 推理服务入口（4.1 节 inference 进程，端口 8081）。

职责：/upload 等现行四路由原样保留、/upload_pro（B03 3.5）、/v1 对外 REST、
/internal 网关内网接口、/healthz、/evidence 证据图。
不含任何前端资源构建；CORS 只放行配置内来源（P0 验收项）。
"""
from __future__ import annotations

import json
import os
import sys
import time
from typing import Any

from flask import Flask, Response, g, jsonify, request, send_file

from .api import register_blueprints
from .dgcommon.config import load_config
from .dgcommon.errors import DGError
from .dgcommon.logging import get_logger, setup_logging
from .dgcommon.response import fail_from_error, new_request_id

__all__ = ["create_app"]

_log = get_logger("app")


def _ensure_dirs(cfg: Any) -> None:
    for key in ("app.data_dir", "app.upload_dir", "app.evidence_dir"):
        path = cfg.get(key)
        if path:
            os.makedirs(path, exist_ok=True)


def _assert_shared_store(cfg: Any, repo: Any, cache: Any) -> None:
    """多实例语义（Phase B）：要求共享存储时，内存驱动直接拒绝启动；否则告警。"""
    from .dgcommon.config import instance_count, requires_shared, shared_store_error

    error = shared_store_error(cfg, cache, repo)
    if error:
        raise RuntimeError(error + "；多实例下 Redis/MySQL 必须可用（app.require_shared_store=false 可显式豁免）")
    if instance_count(cfg) > 1 and not requires_shared(cfg):
        _log.warning("app.instances=%d 但 require_shared_store=false：限流/配额/队列为进程内状态，"
                     "多副本会按副本数放大预算", instance_count(cfg))


def _bootstrap(repo: Any, cfg: Any) -> None:
    """开发用默认租户与密钥（幂等）；生产由 init_db / 管理台创建。"""
    try:
        repo.ensure_default_tenant(
            str(cfg.get("api.default_tenant")),
            str(cfg.get("api.default_key")),
        )
    except Exception as exc:  # noqa: BLE001
        _log.warning("bootstrap default tenant failed: %s", exc)


def create_app(cfg: Any = None, repo: Any = None, cache: Any = None) -> Flask:
    cfg = cfg or load_config()
    prod = _check_prod_config(cfg)
    if prod["failed"] and bool(cfg.get("app.production_checks", True)):
        raise RuntimeError(
            "生产配置门禁未通过（app.env=%s）：%s\n%s"
            % (prod["env"], ",".join(prod["failed"]), _format_failures(prod))
        )
    setup_logging(str(cfg.get("app.log_level", "INFO")))
    _ensure_dirs(cfg)

    app = Flask(__name__)
    app.config["DG_CFG"] = cfg
    app.config["DG_PROD_CHECK"] = prod
    app.config["MAX_CONTENT_LENGTH"] = int(cfg.get("server.max_content_length", 524288000))
    app.config["MAX_FORM_MEMORY_SIZE"] = int(cfg.get("server.max_form_memory", 33554432))

    if repo is None:
        from .store.repo import get_repo

        repo = get_repo(cfg)
    if cache is None:
        from .store.redis_store import get_cache

        cache = get_cache(cfg)
    from .store.objects import get_objects

    app.config["DG_REPO"] = repo
    app.config["DG_CACHE"] = cache
    app.config["DG_OBJECTS"] = get_objects(cfg)
    _assert_shared_store(cfg, repo, cache)
    _bootstrap(repo, cfg)

    register_blueprints(app)
    _register_cors(app, cfg)
    _register_errors(app)
    _register_metrics(app, cfg)
    _register_evidence(app, cfg, repo)

    @app.before_request
    def _start_timer():  # noqa: ANN202
        g.dg_start = time.perf_counter()

    @app.after_request
    def _finish(response):  # noqa: ANN001, ANN202
        started = g.get("dg_start")
        if started is not None:
            response.headers["X-DG-Ms"] = str(int((time.perf_counter() - started) * 1000))
        degraded = g.get("dg_degraded")
        if degraded:
            response.headers["X-DG-Degraded"] = str(degraded)
        response.headers["X-Request-Id"] = request.headers.get("X-Request-Id") or new_request_id()
        return response

    return app


def _register_cors(app: Flask, cfg: Any) -> None:
    origins = [str(o) for o in (cfg.get("app.cors_origins") or [])]

    @app.after_request
    def _cors(response):  # noqa: ANN001, ANN202
        origin = request.headers.get("Origin", "")
        if origin and origin in origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = (
                "Content-Type, X-Api-Key, Authorization, X-Request-Id, Idempotency-Key"
            )
            response.headers["Access-Control-Expose-Headers"] = "X-DG-Ms, X-DG-Backend, X-DG-Degraded, X-Request-Id"
        return response

    # Flask 对 OPTIONS 自动返回 Allow；CORS 头由上面的 after_request 补齐。


_GAUGE_AT = {"at": 0.0}
APP_VERSION = "1.0.0"


def _refresh_gauges(cache: Any, repo: Any) -> None:
    """/metrics 渲染前刷新动态 gauge（5s 本地缓存，避免每次抓取都 ping 后端）。"""
    from .observe.metrics import METRICS

    now = time.time()
    if now - _GAUGE_AT["at"] < 5.0:
        return
    _GAUGE_AT["at"] = now
    try:
        METRICS.set_gauge("dg_queue_length", float(cache.queue_len()), queue="task")
    except Exception:  # noqa: BLE001 - 指标渲染不得因后端异常失败
        pass
    # P2：死信深度 / 证据链规模 / 检查点新鲜度
    try:
        METRICS.set_gauge("dg_dead_letter_depth", float(cache.dead_len()))
    except Exception:  # noqa: BLE001
        pass
    # v2.2：事件总线积压与死信（消费不动时的第一信号）
    try:
        METRICS.set_gauge("dg_events_depth", float(cache.events_len()))
        METRICS.set_gauge("dg_events_dead_depth", float(cache.dead_event_len()))
        METRICS.set_gauge("dg_events_retry_depth", float(cache.retry_len()))
    except Exception:  # noqa: BLE001
        pass
    # v2.2：消费位点（最近一次成功投递事件的时间戳）
    try:
        cursor = cache.event_cursor()
        if cursor:
            METRICS.set_gauge("dg_event_cursor_age_seconds",
                              max(0.0, time.time() - float(cursor.get("at") or 0)))
    except Exception:  # noqa: BLE001
        pass
    # v2.2：outbox 未发布数（flag 未命中的租户会在这里积压）
    try:
        METRICS.set_gauge("dg_outbox_pending", float(repo.outbox_pending()))
    except Exception:  # noqa: BLE001
        pass
    try:
        from .store.repo import parse_iso

        METRICS.set_gauge("dg_log_leaves", float(len(repo._all("log_leaf", {}, order=None))))
        heads = repo._all("log_head", {}, order=None)
        if heads:
            latest = max(heads, key=lambda h: int(h.get("tree_size") or 0))
            created = parse_iso(latest.get("created_at"))
            if created is not None:
                METRICS.set_gauge("dg_checkpoint_age_seconds",
                                  max(0.0, time.time() - created.timestamp()))
    except Exception:  # noqa: BLE001
        pass
    # v2.1 P5-4：投影规模与新鲜度（列表读模型的"多旧"）
    try:
        from .store.repo import parse_iso

        projections = repo._all("report_projection", {}, order=None)
        METRICS.set_gauge("dg_report_projection_rows", float(len(projections)))
        stamps = [parse_iso(p.get("created_at")) for p in projections]
        stamps = [s for s in stamps if s is not None]
        if stamps:
            METRICS.set_gauge("dg_projection_age_seconds",
                              max(0.0, time.time() - max(stamps).timestamp()))
    except Exception:  # noqa: BLE001
        pass
    for name, backend in (("dg_cache_up", cache), ("dg_store_up", repo)):
        try:
            ok = bool((backend.health() or {}).get("ok", True))
        except Exception:  # noqa: BLE001
            ok = False
        METRICS.set_gauge(name, 1.0 if ok else 0.0)
    METRICS.set_gauge("dg_build_info", 1.0, version=APP_VERSION)


def _register_metrics(app: Flask, cfg: Any) -> None:
    """HTTP 指标 + GET /metrics（app.metrics_enabled=false 时只装中间件不暴露端点）。"""
    from .observe.middleware import install as install_http_metrics

    install_http_metrics(app)
    if not bool(cfg.get("app.metrics_enabled", True)):
        return

    from .observe.metrics import render_prometheus

    @app.route("/metrics")
    def metrics():  # noqa: ANN202
        _refresh_gauges(app.config["DG_CACHE"], app.config["DG_REPO"])
        return Response(render_prometheus(), mimetype="text/plain; version=0.0.4; charset=utf-8")


def _register_errors(app: Flask) -> None:
    @app.errorhandler(DGError)
    def _dg_error(exc: DGError):  # noqa: ANN202
        return jsonify(fail_from_error(exc, request.headers.get("X-Request-Id"))), exc.status

    @app.errorhandler(413)
    def _too_large(exc):  # noqa: ANN001, ANN202
        err = DGError("payload_too_large", "请求体超过上限（MAX_CONTENT_LENGTH=500MB）")
        return jsonify(fail_from_error(err, request.headers.get("X-Request-Id"))), 413

    @app.errorhandler(404)
    def _not_found(exc):  # noqa: ANN001, ANN202
        if request.path.startswith("/v1") or request.path.startswith("/internal"):
            err = DGError("not_found", "路径不存在: %s" % request.path)
            return jsonify(fail_from_error(err)), 404
        return jsonify({"error": "not found"}), 404

    @app.errorhandler(405)
    def _bad_method(exc):  # noqa: ANN001, ANN202
        return jsonify({"code": 405, "message": "invalid_request", "details": {"detail": "方法不允许"}}), 405

    @app.errorhandler(Exception)
    def _unhandled(exc: Exception):  # noqa: ANN001, ANN202
        _log.exception("unhandled error: %s", exc)
        err = DGError("internal_error", str(exc))
        return jsonify(fail_from_error(err, request.headers.get("X-Request-Id"))), 500


def _register_evidence(app: Flask, cfg: Any, repo: Any) -> None:
    import hashlib
    import hmac

    @app.route("/evidence/<task_id>/<path:filename>")
    def evidence_file(task_id: str, filename: str):
        safe = os.path.basename(filename)
        task_id_safe = os.path.basename(task_id)
        path = os.path.join(str(cfg.get("app.evidence_dir")), task_id_safe, safe)
        if not os.path.exists(path):
            return jsonify({"error": "evidence not found"}), 404
        if not _evidence_allowed(cfg, repo, task_id_safe):
            return jsonify({"error": "forbidden"}), 403
        return send_file(path, mimetype="image/png")


def _evidence_allowed(cfg: Any, repo: Any, task_id: str) -> bool:
    """开发态公开；生产需 X-Api-Key 且任务属于该租户，或 15 分钟签名（?exp&sig）。"""
    import hashlib
    import hmac

    if str(cfg.get("app.public_evidence", 1)) in ("1", "true", "True"):
        return True
    exp = request.args.get("exp")
    sig = request.args.get("sig")
    if exp and sig:
        try:
            if int(exp) < int(time.time()):
                return False
        except ValueError:
            return False
        secret = str(cfg.get("api.jwt_secret", "")).encode()
        raw = ("%s:%s:%s" % (task_id, request.args.get("f", ""), exp)).encode()
        want = hmac.new(secret, raw, hashlib.sha256).hexdigest()
        return hmac.compare_digest(str(sig), want)
    key = request.headers.get("X-Api-Key")
    if not key:
        return False
    try:
        from .auth.keys import hash_key

        prefix = str(key)[:8]
        row = repo.find_key(prefix)
        if not row or not hmac.compare_digest(str(row.get("key_hash")), hash_key(str(key))):
            return False
        task = repo.get_task(task_id)
        return bool(task) and str(task.get("tenant_id")) == str(row.get("tenant_id"))
    except Exception:  # noqa: BLE001
        return False


def _check_prod_config(cfg: Any) -> Any:
    from .dgcommon.prodcheck import check_prod_config

    return check_prod_config(cfg)


def _format_failures(result: Any) -> str:
    from .dgcommon.prodcheck import format_failures

    return format_failures(result)


def _check_prod_gate(cfg: Any) -> int:
    """--check-prod：按“如果上生产”评估当前配置；通过 0，违规 2（与 --check-assets 同风格）。"""
    try:
        from .dgcommon.prodcheck import check_prod_config

        result = check_prod_config(cfg, force_prod=True)
    except Exception as exc:  # noqa: BLE001
        print("prod check failed: %s" % exc)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 2


def _check_assets_gate(cfg: Any) -> int:
    """--check-assets / fail-fast：资产齐返回 0，缺失或不可读返回 2（3.1.4）。"""
    try:
        from .assets.legacy import check_assets

        assets = check_assets(cfg)
    except Exception as exc:  # noqa: BLE001
        print("assets check failed: %s" % exc)
        return 2
    print(
        "legacy_root=%s weights=%s/%s samples=%s ok=%s"
        % (
            assets.get("legacy_root"),
            assets.get("weights_present"),
            assets.get("weights_count"),
            assets.get("sample_count"),
            assets.get("ok"),
        )
    )
    if assets.get("weights_missing"):
        print("missing weights: %s" % ",".join(assets["weights_missing"]))
    return 0 if assets.get("ok") else 2


def main() -> None:
    cfg = load_config()
    if "--check-prod" in sys.argv[1:]:
        raise SystemExit(_check_prod_gate(cfg))
    if "--check-assets" in sys.argv[1:]:
        raise SystemExit(_check_assets_gate(cfg))
    if bool(cfg.get("app.fail_fast_assets", False)) and _check_assets_gate(cfg) != 0:
        raise SystemExit(2)
    app = create_app(cfg)
    host = str(cfg.get("server.inference_host", "127.0.0.1"))
    port = int(cfg.get("server.inference_port", 8081))
    app.run(host=host, port=port, debug=bool(cfg.get("server.debug", False)), threaded=True)


if __name__ == "__main__":
    main()
