"""单图/批任务主流程（2.2 / 2.3 节）：解码 -> 双通道 -> 仲裁 -> 证据 -> 落库 -> 响应。

设计要点：
- 深度通道走 GPU 锁（由 channels.deep 内部保证），传统通道跑在线程池，两路逻辑并行；
- 任一通道失败都进入仲裁层降级面（3.3.6），两路都失败才抛 503；
- 证据图与报告落库/落盘；失败写 task.status=failed 并保留 error_code；
- 不伪造任何数值：stub 后端的 note 会透传到 metrics.notes。
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from ..arbiter import arbitrate
from ..dgcommon import imaging
from ..dgcommon.errors import DGError
from ..dgcommon.logging import get_logger
from ..dgcommon.types import DeepEvidence, TraditionalEvidence
from ..events import event_envelope
from ..observe.metrics import METRICS
from .callback import RETRY_DELAYS, check_url, envelope, send_once, send_with_retry
from .router import route_agents
from .scenes import evidence_keys, get_scene

__all__ = [
    "analyze_image",
    "execute_task",
    "run_single",
    "run_multimodal",
    "run_batch",
    "run_upload_pro",
    "build_legacy_response",
    "now_iso",
    "sha256_bytes",
]

TZ = timezone(timedelta(hours=8))
_log = get_logger("pipeline")
_TRAD_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="trad")
_BATCH_TTL = 7 * 24 * 3600


def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_sha256(obj: Dict[str, Any]) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _evidence_digest(items) -> str:
    """证据文件 sha256 集合的规范化哈希（写入证据链叶子）。"""
    digests = sorted(str(i.get("sha256") or "") for i in (items or []))
    return hashlib.sha256(json.dumps(digests, separators=(",", ":")).encode("utf-8")).hexdigest()


def _ext(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _safe_name(filename: str) -> str:
    raw = str(filename or "")
    if ".." in raw or "/" in raw or "\\" in raw:
        raise DGError("path_traversal", "非法文件名（含路径分隔符或 ..）", details={"filename": raw})
    name = os.path.basename(raw)
    if not name or name in (".", ".."):
        raise DGError("path_traversal", "非法文件名", details={"filename": raw})
    return name


def _validate_image(image_bytes: bytes, cfg: Any) -> Tuple[Any, int, int, bool]:
    max_bytes = int(cfg.get("api.max_image_bytes", 10485760))
    if len(image_bytes) > max_bytes:
        raise DGError(
            "image_too_large",
            "图片超过 %d 字节" % max_bytes,
            details={"bytes": len(image_bytes), "limit": max_bytes},
        )
    try:
        bgr, color_converted = imaging.decode_bytes(image_bytes)
    except Exception as exc:  # noqa: BLE001
        raise DGError("invalid_image", "图像解码失败: %s" % exc)
    if bgr is None or getattr(bgr, "size", 0) == 0:
        raise DGError("invalid_image", "图像为空")
    h, w = int(bgr.shape[0]), int(bgr.shape[1])
    max_side = int(cfg.get("deep.max_side", 8192))
    max_pixels = int(cfg.get("deep.max_pixels", 40000000))
    if max(h, w) > max_side or h * w > max_pixels:
        raise DGError(
            "image_too_large",
            "图像尺寸超限：%dx%d" % (w, h),
            details={"width": w, "height": h, "max_side": max_side, "max_pixels": max_pixels},
        )
    return bgr, h, w, bool(color_converted)


def _run_deep(bgr: Any, cfg: Any) -> Tuple[Optional[DeepEvidence], Optional[str]]:
    try:
        from ..channels.deep import get_channel

        channel = get_channel(cfg)
        if not getattr(channel, "available", False):
            return None, "deep_channel_unavailable"
        return channel.infer(bgr), None
    except DGError as exc:
        _log.warning("deep channel unavailable: %s", exc)
        return None, exc.code
    except Exception as exc:  # noqa: BLE001
        _log.exception("deep channel failed: %s", exc)
        return None, "deep_failed"


def _run_deep_locked(bgr: Any, cfg: Any, cache: Any = None) -> Tuple[Optional[DeepEvidence], Optional[str]]:
    """deep 前向：deep.cross_process_lock=true 时先抢 dg:lock:gpu（需 Redis）。

    拿不到锁视为深度通道不可用（降级到传统通道/503），绝不并发进 GPU。
    缓存异常时按“锁不可用即跳过跨进程互斥”处理，不阻塞主流程。
    """
    if not bool(cfg.get("deep.cross_process_lock", False)):
        return _run_deep(bgr, cfg)
    if cache is None:
        from ..store.redis_store import get_cache

        cache = get_cache(cfg)
    timeout_s = float(cfg.get("deep.gpu_lock_timeout_s", 30))
    try:
        acquired = bool(cache.gpu_lock(timeout_s=timeout_s))
    except Exception as exc:  # noqa: BLE001
        if bool(cfg.get("deep.lock_fail_closed", True)):
            # 锁后端故障时宁可不进 GPU，也不并发（Phase B：fail-closed）
            _log.warning("gpu_lock unavailable (fail-closed -> deep degraded): %s", exc)
            METRICS.inc("dg_gpu_lock_unavailable_total")
            return None, "gpu_lock_unavailable"
        _log.warning("gpu_lock unavailable (skip cross-process lock): %s", exc)
        return _run_deep(bgr, cfg)
    if not acquired:
        _log.warning("gpu_lock busy (%.1fs 超时)，深度通道降级", timeout_s)
        return None, "gpu_lock_timeout"
    try:
        return _run_deep(bgr, cfg)
    finally:
        try:
            cache.gpu_unlock()
        except Exception as exc:  # noqa: BLE001
            _log.warning("gpu_unlock failed: %s", exc)


def _run_trad(bgr: Any, cfg: Any, timing: Dict[str, float]) -> Tuple[Optional[TraditionalEvidence], Optional[str]]:
    try:
        from ..channels.traditional import analyze

        t0 = time.perf_counter()
        ev = analyze(bgr, cfg, timing)
        timing["trad_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        if ev is None:
            return None, "traditional_returned_none"
        if ev.status != "ok":
            return ev, ev.status
        return ev, None
    except Exception as exc:  # noqa: BLE001
        _log.exception("traditional channel failed: %s", exc)
        return None, "traditional_failed"


def _run_craf_channels(bgr: Any, cfg: Any, timing: Dict[str, float],
                       scene_name: str = "") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """CRAF 三通道（K6 的 Q → 稀疏 → 按计划稠密 → 可选生成判据族）；返回 (中间证据, 错误码)。"""
    try:
        from .craf import material_from_scene, run_channels

        t0 = time.perf_counter()
        ev = run_channels(bgr, cfg, timing, material=material_from_scene(scene_name))
        timing["craf_channels_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        return ev, None
    except Exception as exc:  # noqa: BLE001
        _log.exception("craf channels failed: %s", exc)
        return None, "craf_failed"


def analyze_image(
    image_bytes: bytes,
    filename: str,
    cfg: Any,
    scene_name: str = "free",
    task_id: Optional[str] = None,
    cache: Any = None,
    save_evidence: bool = True,
) -> Dict[str, Any]:
    """执行 2.2 节第 4-9 步，返回内存产物（不落库）。

    save_evidence=False 供视频帧抽样复用（只取结论，不写六件套 PNG 到磁盘）。
    """
    t_start = time.perf_counter()
    task_id = task_id or str(uuid.uuid4())
    scene = get_scene(scene_name, cfg)

    bgr, h, w, color_converted = _validate_image(image_bytes, cfg)
    timings: Dict[str, float] = {"pre_ms": round((time.perf_counter() - t_start) * 1000.0, 3)}

    deep: Optional[DeepEvidence] = None
    deep_err: Optional[str] = None
    trad: Optional[TraditionalEvidence] = None
    trad_err: Optional[str] = None
    craf_ev: Optional[Dict[str, Any]] = None
    craf_extra: Dict[str, Any] = {}

    # CRAF 只在真实传统后端（cv2）下接管；stub/unavailable 一律走 legacy，
    # 否则 stub 模式的既有契约（trad_mask/trad_lines/固定 mask）会被真实 SIFT 破坏
    from ..channels.traditional import backend_kind as _trad_backend

    use_craf = (bool(cfg.get("craf.enabled", True))
                and bool(scene.get("traditional", True))
                and bool(cfg.get("traditional.enabled", True))
                and _trad_backend(cfg) == "cv2")
    fut = None
    if use_craf:
        fut = _TRAD_POOL.submit(_run_craf_channels, bgr, cfg, timings, scene["name"])
    elif bool(scene.get("traditional", True)) and bool(cfg.get("traditional.enabled", True)):
        fut = _TRAD_POOL.submit(_run_trad, bgr, cfg, timings)
    else:
        trad_err = "scene_disabled"

    if bool(cfg.get("deep.enabled", True)):
        deep, deep_err = _run_deep_locked(bgr, cfg, cache)
    else:
        deep_err = "scene_disabled"

    if fut is not None:
        try:
            payload, err = fut.result(timeout=float(cfg.get("app.request_timeout_s", 120)))
        except Exception as exc:  # noqa: BLE001
            _log.warning("traditional join failed: %s", exc)
            payload, err = None, "traditional_timeout"
        if use_craf:
            craf_ev, trad_err = payload, err
        else:
            trad, trad_err = payload, err
    if use_craf and craf_ev is None:
        trad = None

    if deep is not None:
        timings["pre_ms"] = round(float(deep.timings.get("pre", timings.get("pre_ms", 0.0))), 3)
        timings["deep_ms"] = round(float(deep.timings.get("deep", 0.0)), 3)
    else:
        timings["deep_ms"] = 0.0

    arb: Optional[Any] = None
    if use_craf and craf_ev is not None:
        try:
            from .craf import arbitrate as craf_arbitrate

            t_arb = time.perf_counter()
            arb, trad, craf_extra = craf_arbitrate(craf_ev, deep, cfg, scene["name"], (h, w), timings)
            timings["arb_ms"] = round((time.perf_counter() - t_arb) * 1000.0, 3)
        except Exception as exc:  # noqa: BLE001
            _log.warning("craf arbitration failed, fallback to legacy: %s", exc)
            craf_ev, craf_extra = None, {}
            if trad is None:
                from ..channels.traditional import analyze as _trad_analyze

                try:
                    trad = _trad_analyze(bgr, cfg, timings)
                except Exception as exc2:  # noqa: BLE001
                    _log.warning("legacy traditional fallback failed: %s", exc2)
                    trad, trad_err = None, "traditional_failed"

    if arb is None:
        if deep is None and (trad is None or trad.status != "ok"):
            raise DGError(
                "detector_unavailable",
                "深度与传统两路均不可用",
                details={"deep": deep_err, "traditional": trad_err},
            )
        arb = arbitrate(deep, trad, cfg, image_shape=(h, w))
        timings["arb_ms"] = round(float(arb.timings.get("arb_ms", 0.0)), 3)
    if bool(getattr(arb, "degraded", False)):
        METRICS.inc("dg_detect_degraded_total",
                    reason=str(getattr(arb, "degraded_reason", None) or "unknown"))

    # 证据出图（B-E1）
    t_evi = time.perf_counter()
    from ..evidence import boxes as box_mod

    boxes = box_mod.boxes_from_mask(arb.final_mask, cfg, score_map=arb.p_final)
    saved: Dict[str, Any] = {}
    if save_evidence:
        from ..evidence import files as file_mod
        from ..evidence import render as render_mod

        images_raw = render_mod.compose(bgr, deep, trad, arb.p_final, cfg)
        # 场景只决定"要哪些"，通道是否可用决定"有没有"：单路降级时不合成另一路的图
        if deep is None:
            images_raw = {k: v for k, v in images_raw.items() if not k.startswith("deep_")}
        if trad is None or trad.status != "ok":
            images_raw = {k: v for k, v in images_raw.items() if not k.startswith("trad_")}
        wanted = evidence_keys(scene)
        images_sel = {k: v for k, v in images_raw.items() if k in wanted}
        saved = file_mod.save(task_id, images_sel, cfg)
    timings["evi_ms"] = round((time.perf_counter() - t_evi) * 1000.0, 3)
    timings["total_ms"] = round((time.perf_counter() - t_start) * 1000.0, 3)

    backend = "unavailable"
    device = "cpu"
    if deep is not None:
        device = str(deep.device)
        backend = "torch" if deep.model_ver else "stub"
    notes = []
    if deep is not None:
        notes.extend(deep.notes)
    if trad is not None:
        notes.extend(trad.notes)
    if color_converted:
        notes.append("color_converted=true")

    metrics = dict(arb.metrics())
    metrics.update(
        {
            "device": device,
            "backend": backend,
            "pair_count": int(trad.pair_count) if trad is not None else 0,
            "cluster_count": int(trad.cluster_count) if trad is not None else 0,
            "cluster_area_ratio": round(float(trad.cluster_area_ratio), 6) if trad is not None else 0.0,
            "pixel_cov_deep": round(float(deep.pixel_cov_deep), 6) if deep is not None else 0.0,
            "peak": round(float(deep.peak), 6) if deep is not None else 0.0,
            "max_score": round(float(deep.max_score), 6) if deep is not None else 0.0,
            "traditional_status": trad.status if trad is not None else (trad_err or "unavailable"),
            "deep_status": "ok" if deep is not None else (deep_err or "unavailable"),
            "notes": notes,
            "aspect_preserved": bool(deep.aspect_preserved) if deep is not None else False,
            "calibrated": False,
            "decision": arb.decision,
            "craf_mode": "unified" if craf_extra else "legacy",
        }
    )
    if craf_extra:
        # 既有契约键 trad_ms 必须保留（统一通道用它承载稀疏通道耗时）
        timings.setdefault("trad_ms", round(float(timings.get("craf_channels_ms", 0.0)), 3))
        metrics["craf_sources"] = list(craf_extra.get("sources") or [])
        metrics["craf_source_scores"] = dict(craf_extra.get("source_scores") or {})
        metrics["craf_plan"] = dict(craf_extra.get("plan") or {})
        # AIGC/整幅生成判据族：报告里必须能看到"哪些判据说了话、是否只上报、哪些因材料类型被跳过"
        if craf_extra.get("generated") is not None:
            metrics["craf_material"] = craf_extra.get("material")
            metrics["craf_generated"] = list(craf_extra.get("generated") or [])
            metrics["craf_generated_report_only"] = list(craf_extra.get("generated_report_only") or [])

    result = {
        "task_id": task_id,
        "batch_id": None,
        "content_type": "image",
        "scene": scene["name"],
        "status": "done",
        "result": arb.verdict,
        "verdict": arb.verdict,
        "is_tampered": bool(arb.is_tampered),
        "confidence": float(arb.confidence),
        "tampered_ratio": round(float(arb.tampered_ratio), 6),
        "max_score": round(float(deep.max_score), 6) if deep is not None else 0.0,
        "metrics": metrics,
        "evidence": {
            "images": saved,
            "boxes": boxes,
            "timings": {k: round(float(v), 3) for k, v in timings.items()},
        },
        "rationale": list(arb.rationale),
        "agents": route_agents("image"),
        "traditional": trad.to_dict() if trad is not None else {
            "status": trad_err or "unavailable",
            "pair_count": 0,
            "cluster_count": 0,
            "fallback": False,
            "trend_mode": "affine_hypothesis",
            "keypoint_count": 0,
        },
        "deep": deep.to_dict() if deep is not None else {"status": deep_err or "unavailable"},
        "degraded": bool(arb.degraded),
        "degraded_reason": arb.degraded_reason,
        "craf": craf_extra,
        "created_at": now_iso(),
        "filename": _safe_name(filename),
        "image": {"w": int(w), "h": int(h)},
        "file_sha256": sha256_bytes(image_bytes),
        "file_bytes": len(image_bytes),
        "report_id": None,
        "_arb": arb,
        "_scene": scene,
        "_timings": timings,
    }
    return result


def _persist_result(data: Dict[str, Any], tenant_id: str, api_key_id: Optional[str], repo: Any, cfg: Any,
                    request_id: Optional[str] = None) -> Dict[str, Any]:
    """写 report、evidence_file、chain，更新 task。返回补全后的 data（chain 带 request_id）。"""
    arb = data.pop("_arb")
    scene = data.pop("_scene")
    timings = data.pop("_timings", {})
    task_id = data["task_id"]
    report_id = str(uuid.uuid4())
    chain = [
        {"step": "ingest", "at": data["created_at"], "sha256": data["file_sha256"],
         "request_id": request_id},
        {
            "step": "detect",
            "at": now_iso(),
            "model_ver": (data.get("deep") or {}).get("model_ver", {}),
            "device": data["metrics"].get("device"),
            "backend": data["metrics"].get("backend"),
            "request_id": request_id,
        },
        {
            "step": "arbiter",
            "at": now_iso(),
            "s1": arb.s1,
            "s2": arb.s2,
            "w": arb.w,
            "stage": arb.stage,
            "branch": arb.branch,
            "request_id": request_id,
        },
    ]
    report_json = dict(data)
    report_json["report_id"] = report_id
    report_json["request_id"] = request_id
    report_json["scene_config"] = {k: scene.get(k) for k in ("name", "label", "report_template", "hash_chain")}
    report_sha = _json_sha256(report_json)
    chain.append({"step": "report", "at": now_iso(), "report_sha256": report_sha, "request_id": request_id})

    row = {
        "report_id": report_id,
        "task_id": task_id,
        "verdict": data["verdict"],
        "confidence": float(data["confidence"]),
        "is_tampered": 1 if data["is_tampered"] else 0,
        "tampered_ratio": float(data["tampered_ratio"]),
        "report_json": report_json,
        "report_sha256": report_sha,
        "chain_json": chain,
        "created_at": now_iso(),
    }
    items = []
    for kind, meta in (data.get("evidence", {}).get("images") or {}).items():
        path = os.path.join(cfg.get("app.evidence_dir"), task_id, kind + ".png")
        items.append(
            {
                "task_id": task_id,
                "kind": kind,
                "path": path,
                "bytes": int(meta.get("bytes", 0)),
                "sha256": meta.get("sha256", ""),
            }
        )
        with contextlib.suppress(OSError):
            with open(path, "rb") as fh:
                _object_put(cfg, "dg-evidence", "%s/%s.png" % (task_id, kind), fh.read())

    # P0：报告 + 证据文件 + 任务状态 + outbox 同事务提交，异常整体回滚，不留半成品。
    # P1：证据链叶子与检查点同事务写入。
    from ..ledger import ledger

    ledger_meta = {}
    try:
        with repo.transaction():
            repo.create_report(row)
            repo.add_evidence_files(task_id, items)
            repo.update_task(
                task_id,
                status="done",
                metrics_json=data["metrics"],
                evidence_json=data["evidence"],
                finished_at=now_iso(),
            )
            repo.outbox_add(
                "run.finished",
                event_envelope("run.finished", tenant_id,
                               {"task_id": task_id, "report_id": report_id,
                                "report_sha256": report_sha, "verdict": data.get("verdict")}),
                tenant_id=tenant_id,
            )
            ledger_meta = ledger.append(repo, {
                "task_id": task_id, "tenant_id": tenant_id,
                "report_sha256": report_sha, "evidence_sha256": _evidence_digest(items),
            })
            repo.add_report_projection({
                "report_id": report_id, "tenant_id": tenant_id, "task_id": task_id,
                "verdict": data["verdict"], "confidence": float(data["confidence"]),
                "is_tampered": 1 if data["is_tampered"] else 0,
                "ledger_seq": ledger_meta.get("seq"),
            })
        data["ledger"] = ledger_meta
        METRICS.inc("dg_detect_total", content_type="image", verdict=str(data.get("verdict")))
        METRICS.inc("dg_task_total", content_type="image", status="done")
    except Exception as exc:  # noqa: BLE001
        _log.exception("persist result failed: %s", exc)

    data["report_id"] = report_id
    data["chain_json"] = chain
    data["report_sha256"] = report_sha
    data["scene_config"] = {k: scene.get(k) for k in ("name", "label", "report_template", "hash_chain")}
    data["tenant_id"] = tenant_id
    data["api_key_id"] = api_key_id
    data["timings"] = timings
    return data


def _result_cache_enabled(cfg: Any) -> bool:
    return bool(cfg.get("app.result_cache_enabled", False))


def _model_ver_key(cfg: Any) -> str:
    """缓存键的模型版本段：优先 registry.status 的 model_ver，取不到退回后端/权重组合。"""
    try:
        from ..channels import registry

        info = registry.status(cfg).get("deep") or {}
        model_ver = info.get("model_ver")
        if isinstance(model_ver, dict) and model_ver:
            return json.dumps(model_ver, ensure_ascii=False, sort_keys=True)
        if isinstance(model_ver, str) and model_ver:
            return model_ver
    except Exception as exc:  # noqa: BLE001
        _log.warning("registry.status failed for cache key: %s", exc)
    return "backend=%s|fusion=%s|weights=%s/%s" % (
        cfg.get("deep.backend", "auto"),
        cfg.get("deep.fusion_enabled", True),
        cfg.get("deep.weights.mvssnet", 0.7),
        cfg.get("deep.weights.resfcn", 0.3),
    )


def _cached_report(cache: Any, cache_key: str, tenant_id: str, repo: Any) -> Optional[Dict[str, Any]]:
    """dg:res 命中：取回报表里的 report_json；租户不一致/报表缺失按未命中。"""
    try:
        hit = cache.cache_get(cache_key)
    except Exception as exc:  # noqa: BLE001
        _log.warning("result cache get failed: %s", exc)
        return None
    if not isinstance(hit, dict) or not hit.get("report_id"):
        return None
    if str(hit.get("tenant_id", "")) != str(tenant_id):
        return None
    try:
        row = repo.get_report(str(hit["report_id"]))
    except Exception as exc:  # noqa: BLE001
        _log.warning("cached report lookup failed: %s", exc)
        return None
    report = dict((row or {}).get("report_json") or {})
    if not report:
        return None
    report["cached"] = True
    return report


def _store_result_cache(cache: Any, cfg: Any, cache_key: str, data: Dict[str, Any], tenant_id: str, scene: str) -> None:
    try:
        cache.cache_set(
            cache_key,
            {
                "task_id": data.get("task_id"),
                "report_id": data.get("report_id"),
                "tenant_id": tenant_id,
                "scene": scene,
                "created_at": data.get("created_at"),
            },
            ttl=int(cfg.get("app.result_cache_ttl_s", 7 * 24 * 3600)),
        )
    except Exception as exc:  # noqa: BLE001
        _log.warning("result cache set failed: %s", exc)


def run_single(
    image_bytes: bytes,
    filename: str,
    tenant_id: str,
    api_key_id: Optional[str],
    scene: str,
    repo: Any,
    cache: Any,
    cfg: Any,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """同步单图（2.2 节）：建任务 -> analyze -> 落库 -> 返回 data。"""
    task_id = str(uuid.uuid4())
    created = now_iso()
    digest = sha256_bytes(image_bytes)
    cache_key = None
    if _result_cache_enabled(cfg):
        cache_key = "res:%s:%s:%s" % (digest, scene, _model_ver_key(cfg))
        cached = _cached_report(cache, cache_key, tenant_id, repo)
        if cached is not None:
            return cached
    upload_dir = os.path.join(cfg.get("app.upload_dir"), task_id)
    os.makedirs(upload_dir, exist_ok=True)
    safe_name = _safe_name(filename)
    file_path = os.path.join(upload_dir, safe_name)
    with open(file_path, "wb") as fh:
        fh.write(image_bytes)
    _object_put(cfg, "dg-upload", "%s/%s" % (task_id, safe_name), image_bytes)

    task_row = {
        "task_id": task_id,
        "batch_id": None,
        "tenant_id": tenant_id,
        "content_type": "image",
        "scene": scene,
        "status": "running",
        "sha256": digest,
        "file_path": file_path,
        "file_bytes": len(image_bytes),
        "created_at": created,
        "started_at": created,
    }
    try:
        repo.create_task(task_row)
    except Exception as exc:  # noqa: BLE001
        _log.exception("create_task failed: %s", exc)

    try:
        data = analyze_image(image_bytes, safe_name, cfg, scene, task_id=task_id, cache=cache)
        data["created_at"] = created
        _attach_provenance(data, image_bytes, safe_name)
        data = _persist_result(data, tenant_id, api_key_id, repo, cfg, request_id=request_id)
        if cache_key:
            _store_result_cache(cache, cfg, cache_key, data, tenant_id, scene)
        return data
    except DGError as exc:
        _safe_update_task(repo, task_id, "failed", exc.code)
        raise
    except Exception as exc:  # noqa: BLE001
        _log.exception("run_single failed: %s", exc)
        _safe_update_task(repo, task_id, "failed", "internal_error")
        raise DGError("internal_error", str(exc))


def run_single_async(
    image_bytes: bytes,
    filename: str,
    tenant_id: str,
    api_key_id: Optional[str],
    scene: str,
    repo: Any,
    cache: Any,
    cfg: Any,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """异步单图（架构补齐）：校验/落盘/建任务/入队后立即返回，检测由 worker 执行。"""
    _validate_image(image_bytes, cfg)
    task_id = str(uuid.uuid4())
    created = now_iso()
    digest = sha256_bytes(image_bytes)
    upload_dir = os.path.join(cfg.get("app.upload_dir"), task_id)
    os.makedirs(upload_dir, exist_ok=True)
    safe_name = _safe_name(filename)
    file_path = os.path.join(upload_dir, safe_name)
    with open(file_path, "wb") as fh:
        fh.write(image_bytes)
    _object_put(cfg, "dg-upload", "%s/%s" % (task_id, safe_name), image_bytes)
    repo.create_task({
        "task_id": task_id, "batch_id": None, "tenant_id": tenant_id,
        "content_type": "image", "scene": scene, "status": "pending",
        "sha256": digest, "file_path": file_path, "file_bytes": len(image_bytes),
        "created_at": created,
    })
    cache.enqueue_task(task_id)
    return {"task_id": task_id, "status": "pending", "sha256": digest,
            "file_bytes": len(image_bytes), "created_at": created,
            "poll": {"task": "/v1/task/%s" % task_id, "after_ms": 2000}}


def _attach_provenance(data: Dict[str, Any], blob: bytes, filename: str) -> Dict[str, Any]:
    """内容溯源证据：来源线索 + 感知哈希，挂到 data 与 metrics（供 /v1/trace 比对）。"""
    try:
        from ..evidence import provenance

        prov = provenance.extract(blob, filename)
    except Exception as exc:  # noqa: BLE001 - 溯源是附加证据，失败不阻断主流程
        _log.warning("provenance extract failed: %s", exc)
        return data
    data["provenance"] = prov
    metrics = data.setdefault("metrics", {})
    if isinstance(metrics, dict):
        metrics["provenance"] = {"sha256": prov["file"]["sha256"], "phash64": prov["fingerprint"].get("phash64")}
    return data


def _object_put(cfg: Any, bucket: str, key: str, data: bytes) -> None:
    """上传件/证据图双写对象桶；本地兜底（driver=local）时不重复写，失败不阻断主流程。"""
    try:
        from ..store import objects as objects_mod

        store = objects_mod.get_objects(cfg)
        if getattr(store, "driver", "local") == "local":
            return
        store.put_bytes(bucket, key, data)
    except Exception as exc:  # noqa: BLE001 - 对象桶是附加副本，失败只记日志
        _log.warning("object put failed (%s/%s): %s", bucket, key, exc)


def _object_get(cfg: Any, bucket: str, key: str) -> Optional[bytes]:
    """跨主机读上传件：本机文件缺失时从对象桶取；未启用 minio（local 兜底）返回 None。"""
    try:
        from ..store import objects as objects_mod

        store = objects_mod.get_objects(cfg)
        if getattr(store, "driver", "local") == "local":
            return None
        return store.get_bytes(bucket, key)
    except Exception as exc:  # noqa: BLE001 - 取不到按文件缺失处理
        _log.warning("object get failed (%s/%s): %s", bucket, key, exc)
        return None


def _safe_update_task(repo: Any, task_id: str, status: str, error_code: Optional[str],
                      content_type: str = "image") -> None:
    try:
        repo.update_task(task_id, status=status, error_code=error_code, finished_at=now_iso())
    except Exception:  # noqa: BLE001
        pass
    if status in ("failed", "done"):
        METRICS.inc("dg_task_total", content_type=str(content_type or "image"), status=status)


def _persist_multimodal(
    data: Dict[str, Any],
    tenant_id: str,
    api_key_id: Optional[str],
    repo: Any,
    cfg: Any,
    scene_name: str,
    file_path: str,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """多模态结果落库（报告 + 存证链 + evidence_file 原始件），与图像报告同形。"""
    task_id = data["task_id"]
    scene = get_scene(scene_name or "free", cfg)
    report_id = str(uuid.uuid4())
    metrics = data.get("metrics") or {}
    content_type = str(data.get("content_type") or "")
    chain = [
        {"step": "ingest", "at": data["created_at"], "sha256": data.get("file_sha256", ""),
         "content_type": content_type, "filename": data.get("filename"),
         "bytes": int(data.get("file_bytes") or 0), "request_id": request_id},
        {"step": "detect", "at": now_iso(), "modality": content_type,
         "method": metrics.get("method"), "backend": metrics.get("backend"), "model_ver": {},
         "request_id": request_id},
    ]
    report_json = dict(data)
    report_json["report_id"] = report_id
    report_json["request_id"] = request_id
    scene_config = {k: scene.get(k) for k in ("name", "label", "report_template", "hash_chain")}
    report_json["scene_config"] = scene_config
    report_sha = _json_sha256(report_json)
    chain.append({"step": "report", "at": now_iso(), "report_sha256": report_sha, "request_id": request_id})

    from ..ledger import ledger

    ledger_meta = {}
    try:
        with repo.transaction():
            repo.create_report(
                {
                    "report_id": report_id,
                    "task_id": task_id,
                    "verdict": data["verdict"],
                    "confidence": float(data["confidence"]),
                    "is_tampered": 1 if data["is_tampered"] else 0,
                    "tampered_ratio": float(data["tampered_ratio"]),
                    "report_json": report_json,
                    "report_sha256": report_sha,
                    "chain_json": chain,
                    "created_at": now_iso(),
                }
            )
            repo.add_evidence_files(
                task_id,
                [{"kind": "upload", "path": file_path,
                  "bytes": int(data.get("file_bytes") or 0), "sha256": data.get("file_sha256", "")}],
            )
            repo.update_task(
                task_id,
                status="done",
                metrics_json=data["metrics"],
                evidence_json=data["evidence"],
                finished_at=now_iso(),
            )
            repo.outbox_add(
                "run.finished",
                event_envelope("run.finished", tenant_id,
                               {"task_id": task_id, "report_id": report_id,
                                "report_sha256": report_sha, "verdict": data.get("verdict")}),
                tenant_id=tenant_id,
            )
            ledger_meta = ledger.append(repo, {
                "task_id": task_id, "tenant_id": tenant_id,
                "report_sha256": report_sha, "evidence_sha256": str(data.get("file_sha256") or ""),
            })
            repo.add_report_projection({
                "report_id": report_id, "tenant_id": tenant_id, "task_id": task_id,
                "verdict": data["verdict"], "confidence": float(data["confidence"]),
                "is_tampered": 1 if data["is_tampered"] else 0,
                "ledger_seq": ledger_meta.get("seq"),
            })
        METRICS.inc("dg_detect_total", content_type=content_type or "unknown",
                    verdict=str(data.get("verdict")))
        METRICS.inc("dg_task_total", content_type=content_type or "unknown", status="done")
    except Exception as exc:  # noqa: BLE001
        _log.exception("multimodal persist failed: %s", exc)

    return {
        "report_id": report_id,
        "chain_json": chain,
        "report_sha256": report_sha,
        "scene_config": scene_config,
        "tenant_id": tenant_id,
        "api_key_id": api_key_id,
        "timings": data["evidence"]["timings"],
        "ledger": ledger_meta,
    }


def run_multimodal(
    content_type: str,
    payload: Any,
    filename: str,
    blob: bytes,
    tenant_id: str,
    api_key_id: Optional[str],
    scene_name: str,
    repo: Any,
    cfg: Any,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """多模态同步检测（A 线基线智能体）：建任务 -> analyze -> 报告/存证落库。"""
    from ..agents import analyze

    ct = str(content_type or "").lower()
    task_id = str(uuid.uuid4())
    created = now_iso()
    raw = bytes(blob or b"")
    digest = sha256_bytes(raw)
    scene = get_scene(scene_name or "free", cfg)
    safe_name = _safe_name(filename or (ct + ".bin"))
    upload_dir = os.path.join(cfg.get("app.upload_dir"), task_id)
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, safe_name)
    with open(file_path, "wb") as fh:
        fh.write(raw)
    _object_put(cfg, "dg-upload", "%s/%s" % (task_id, safe_name), raw)

    task_row = {
        "task_id": task_id,
        "batch_id": None,
        "tenant_id": tenant_id,
        "content_type": ct,
        "scene": scene["name"],
        "status": "running",
        "sha256": digest,
        "file_path": file_path,
        "file_bytes": len(raw),
        "created_at": created,
        "started_at": created,
    }
    try:
        repo.create_task(task_row)
    except Exception as exc:  # noqa: BLE001
        _log.exception("multimodal create_task failed: %s", exc)

    try:
        if bool(cfg.get("orchestrator.planning.enabled", True)):
            from . import scheduler

            data = scheduler.run_material(ct, payload, cfg)
        else:  # 关闭调度中枢：退回 M2 的模态分发（逐字节旧行为）
            data = analyze(ct, payload, cfg)
        data["task_id"] = task_id
        data["created_at"] = created
        data["scene"] = scene["name"]
        data["filename"] = safe_name
        data["file_sha256"] = digest
        data["file_bytes"] = len(raw)
        data["persisted"] = True
        _attach_provenance(data, raw, safe_name)
        data.update(_persist_multimodal(data, tenant_id, api_key_id, repo, cfg, scene_name,
                                        file_path, request_id=request_id))
        return data
    except DGError as exc:
        _safe_update_task(repo, task_id, "failed", exc.code, content_type=ct)
        raise
    except Exception as exc:  # noqa: BLE001
        _log.exception("run_multimodal failed: %s", exc)
        _safe_update_task(repo, task_id, "failed", "internal_error", content_type=ct)
        raise DGError("internal_error", str(exc))


def execute_task(task_row: Dict[str, Any], cfg: Any, repo: Any, cache: Any) -> Dict[str, Any]:
    """worker 消费已入队任务：本机 file_path 优先，缺失时从对象桶取回（跨主机 API/worker）。"""
    task_id = task_row["task_id"]
    file_path = task_row.get("file_path") or ""
    filename = os.path.basename(file_path) or ("%s.bin" % task_id)
    image_bytes = None
    if file_path and os.path.exists(file_path):
        with open(file_path, "rb") as fh:
            image_bytes = fh.read()
    if image_bytes is None:
        image_bytes = _object_get(cfg, "dg-upload", "%s/%s" % (task_id, filename))
    if image_bytes is None:
        _safe_update_task(repo, task_id, "failed", "file_missing")
        raise DGError("invalid_image", "任务文件不存在: %s" % file_path)
    _safe_update_task(repo, task_id, "running", None)
    try:
        repo.update_task(task_id, started_at=now_iso())
    except Exception:  # noqa: BLE001
        pass
    data = analyze_image(image_bytes, os.path.basename(file_path), cfg, task_row.get("scene", "free"),
                         task_id=task_id, cache=cache)
    _attach_provenance(data, image_bytes, os.path.basename(file_path))
    data["batch_id"] = task_row.get("batch_id")
    data["created_at"] = task_row.get("created_at") or now_iso()
    return _persist_result(data, task_row.get("tenant_id", ""), task_row.get("api_key_id"), repo, cfg)


def run_batch(
    files: List[bytes],
    filenames: List[str],
    tenant_id: str,
    api_key_id: Optional[str],
    scene: str,
    callback_url: Optional[str],
    repo: Any,
    cache: Any,
    cfg: Any,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """批任务（2.3 节）：校验 -> 落盘 -> 建任务 -> 入队 -> 202。"""
    max_files = int(cfg.get("api.max_batch_files", 50))
    if len(files) > max_files:
        raise DGError(
            "batch_too_large",
            "单批最多 %d 个文件" % max_files,
            details={"count": len(files), "limit": max_files},
        )
    if not files:
        raise DGError("invalid_request", "未收到文件")
    if callback_url:
        check_url(callback_url)
    from ..dgcommon.config import instance_count, requires_shared

    if (instance_count(cfg) > 1 and requires_shared(cfg)
            and str(getattr(cache, "driver", "")) != "redis"):
        raise DGError(
            "detector_unavailable",
            "多实例下任务队列必须使用 Redis（cache.driver=%s）" % getattr(cache, "driver", "unknown"),
            details={"instances": instance_count(cfg)},
        )
    batch_id = str(uuid.uuid4())
    created = now_iso()
    task_ids: List[str] = []
    task_meta: List[Dict[str, Any]] = []
    total = sum(len(b) for b in files)
    if total > int(cfg.get("server.max_content_length", 524288000)):
        raise DGError("payload_too_large", "批量总大小超过 500 MB", details={"bytes": total})

    for idx, (blob, name) in enumerate(zip(files, filenames)):
        safe_name = _safe_name(name or ("file_%d" % idx))
        task_id = str(uuid.uuid4())
        upload_dir = os.path.join(cfg.get("app.upload_dir"), batch_id)
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, "%s_%s" % (task_id, safe_name))
        with open(file_path, "wb") as fh:
            fh.write(blob)
        _object_put(cfg, "dg-upload", "%s/%s" % (task_id, os.path.basename(file_path)), blob)
        row = {
            "task_id": task_id,
            "batch_id": batch_id,
            "tenant_id": tenant_id,
            "content_type": "image",
            "scene": scene,
            "status": "pending",
            "sha256": sha256_bytes(blob),
            "file_path": file_path,
            "file_bytes": len(blob),
            "created_at": created,
        }
        repo.create_task(row)
        task_ids.append(task_id)
        task_meta.append({"task_id": task_id, "filename": safe_name, "file_bytes": len(blob), "sha256": row["sha256"]})
        try:
            cache.enqueue_task(task_id)
        except Exception as exc:  # noqa: BLE001
            _log.warning("enqueue failed task=%s: %s", task_id, exc)

    registered = False
    if callback_url:
        try:
            cache.set_json(
                "batch:%s" % batch_id,
                {
                    "batch_id": batch_id,
                    "task_ids": task_ids,
                    "callback_url": callback_url,
                    "tenant_id": tenant_id,
                    "created_at": created,
                },
                ttl=_BATCH_TTL,
            )
            registered = True
        except Exception as exc:  # noqa: BLE001
            _log.warning("callback registration failed: %s", exc)

    return {
        "batch_id": batch_id,
        "task_ids": task_ids,
        "callback_registered": registered,
        "count": len(task_ids),
        "status": "pending",
        "created_at": created,
        "items": task_meta,
    }


CALLBACK_MAX_ATTEMPTS = len(RETRY_DELAYS) + 1  # 首次 + 1s/10s/60s


def pump_callbacks(cache: Any, repo: Any, cfg: Any, now: Optional[float] = None) -> Dict[str, Any]:
    """消费 dg:cb:retry 到期批次：单次投递，失败按 1s/10s/60s 续排，最多 4 次尝试。"""
    now_ts = time.time() if now is None else float(now)
    summary = {"drained": 0, "delivered": 0, "failed": 0, "pending": 0}
    try:
        due = cache.callback_due(now_ts)
    except Exception as exc:  # noqa: BLE001
        _log.warning("callback_due failed: %s", exc)
        return summary
    secret = str(cfg.get("api.webhook_secret", ""))
    timeout = float(cfg.get("api.callback_timeout_s", 5))
    for batch_id in due:
        summary["drained"] += 1
        key = "batch:%s" % batch_id
        try:
            meta = cache.get_json(key) or {}
        except Exception as exc:  # noqa: BLE001
            _log.warning("callback meta read failed batch=%s: %s", batch_id, exc)
            continue
        url = meta.get("callback_url")
        if not url:
            continue
        try:
            rows = repo.list_batch_tasks(batch_id)
        except Exception:  # noqa: BLE001
            rows = []
        statuses = [r.get("status") for r in rows]
        if not statuses or any(s in ("pending", "running") for s in statuses):
            summary["pending"] += 1
            cache.callback_schedule(batch_id, now_ts + max(1.0, RETRY_DELAYS[0]))
            continue
        status = "done" if all(s == "done" for s in statuses) else "partial_failed"
        payload = envelope(batch_id, meta.get("task_ids", []), status, now_iso())
        attempts = int(meta.get("callback_attempts", 0)) + 1
        result = send_once(url, payload, secret, timeout=timeout)
        meta["callback_attempts"] = attempts
        if result.get("ok"):
            meta["callback_status"] = "delivered"
            summary["delivered"] += 1
            METRICS.inc("dg_callback_total", status="delivered")
        elif attempts < CALLBACK_MAX_ATTEMPTS:
            meta["callback_status"] = "retrying"
            cache.callback_schedule(batch_id, now_ts + RETRY_DELAYS[attempts - 1])
            METRICS.inc("dg_callback_total", status="retrying")
        else:
            meta["callback_status"] = "failed"
            summary["failed"] += 1
            METRICS.inc("dg_callback_total", status="failed")
        meta["callback_updated_at"] = now_iso()
        try:
            cache.set_json(key, meta, ttl=_BATCH_TTL)
        except Exception as exc:  # noqa: BLE001
            _log.warning("callback meta write failed batch=%s: %s", batch_id, exc)
    return summary


def maybe_notify_batch(batch_id: str, repo: Any, cache: Any, cfg: Any) -> Optional[Dict[str, Any]]:
    """批任务全部结束后投递回调（worker 调用）。

    app.callback_retry_enabled=true（默认）：登记 dg:cb:retry 后由 pump_callbacks 投递/续投；
    false：同步 send_with_retry（1s/10s/60s），不写重试队列。
    """
    try:
        meta = cache.get_json("batch:%s" % batch_id)
    except Exception:  # noqa: BLE001
        meta = None
    if not meta or not meta.get("callback_url"):
        return None
    if bool(cfg.get("app.callback_retry_enabled", True)):
        try:
            cache.callback_schedule(batch_id, time.time())
        except Exception as exc:  # noqa: BLE001
            _log.warning("callback schedule failed batch=%s: %s", batch_id, exc)
            return None
        summary = pump_callbacks(cache, repo, cfg)
        return {"batch_id": batch_id, "delivery": summary}
    try:
        rows = repo.list_batch_tasks(batch_id)
    except Exception:  # noqa: BLE001
        rows = []
    statuses = [r.get("status") for r in rows]
    if not statuses or any(s in ("pending", "running") for s in statuses):
        return None
    status = "done" if all(s == "done" for s in statuses) else "partial_failed"
    result = send_with_retry(
        meta["callback_url"],
        envelope(batch_id, meta.get("task_ids", []), status, now_iso()),
        str(cfg.get("api.webhook_secret", "")),
        timeout=float(cfg.get("api.callback_timeout_s", 5)),
    )
    return {"batch_id": batch_id, "status": status, "delivery": result}


def run_upload_pro(image_bytes: bytes, filename: str, cfg: Any, scene: str = "free") -> Dict[str, Any]:
    """B03 3.5 的 /upload_pro：一次请求返回双通道证据与仲裁结论（不落库，无租户）。"""
    task_id = str(uuid.uuid4())
    data = analyze_image(image_bytes, filename, cfg, scene, task_id=task_id)
    data.pop("_arb", None)
    data.pop("_scene", None)
    data.pop("_timings", None)
    data["report_id"] = None
    data["chain_json"] = []
    return data


def build_legacy_response(seg_url: str, backend: str, timings: Dict[str, float]) -> Dict[str, Any]:
    """/upload 的响应体：**只含 url**（现行契约，不得加字段）。"""
    return {"url": seg_url}
