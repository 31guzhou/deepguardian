"""端到端冒烟（无 torch/cv2 时走 stub）：验证四个现行路由 + /upload_pro + /v1 全链。

用法（在 D:\\all\\2-DG\\DG 下）：
    python scripts/smoke.py            # 全部检查，PASS/FAIL 逐条打印
    python scripts/smoke.py --dump     # 额外打印一条完整 JSON

注意：本脚本用 stub 后端，指标不是真实推理结果（待核查）；它只验证契约与链路。
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile
import traceback
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

RESULTS: List[Tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  [" + detail + "]") if detail and not cond else ""))
    return bool(cond)


def _png_bytes(w: int = 384, h: int = 256) -> bytes:
    import numpy as np
    from PIL import Image

    rgb = np.zeros((h, w, 3), dtype=np.uint8)
    rgb[:, :, 0] = np.linspace(40, 200, w, dtype=np.uint8)[None, :]
    rgb[:, :, 1] = np.linspace(30, 160, h, dtype=np.uint8)[:, None]
    rgb[80:170, 150:270] = (40, 190, 90)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def _wav_bytes(seconds: float = 2.0) -> bytes:
    import wave

    import numpy as np

    rng = np.random.default_rng(41)
    x = rng.normal(0, 0.2, size=int(16000 * seconds))
    x = x / max(1e-9, float(np.max(np.abs(x)))) * 0.9
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes((x * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def _client():
    from inference.app import create_app
    from inference.dgcommon.config import load_config

    tmp = tempfile.mkdtemp(prefix="dg-smoke-")
    cfg = load_config()
    cfg.with_override("app.data_dir", tmp)
    cfg.with_override("app.upload_dir", os.path.join(tmp, "uploads"))
    cfg.with_override("app.evidence_dir", os.path.join(tmp, "evidence"))
    cfg.with_override("store.driver", "memory")
    cfg.with_override("store.redis.enabled", False)
    cfg.with_override("store.minio.enabled", False)
    cfg.with_override("store.local_fallback", True)
    cfg.with_override("deep.backend", "stub")
    cfg.with_override("deep.allow_stub", True)
    cfg.with_override("traditional.backend", "stub")
    cfg.with_override("traditional.allow_stub", True)
    app = create_app(cfg)
    app.config["TESTING"] = True
    return app.test_client(), cfg


def _json(resp) -> Dict[str, Any]:
    try:
        return json.loads(resp.data.decode("utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", action="store_true")
    args = parser.parse_args(argv)

    client, cfg = _client()
    key = str(cfg.get("api.default_key"))
    png = _png_bytes()

    # 1. health & legacy
    r = client.get("/test")
    check("/test 原契约", r.status_code == 200 and _json(r).get("message") == "后端运行正常", str(r.status_code))

    r = client.get("/healthz")
    body = _json(r)
    check("/healthz 可用", r.status_code == 200 and "checks" in body, str(r.status_code))

    # 2. /upload + /uploads
    r = client.post("/upload", data={"file": (io.BytesIO(png), "smoke.png"), "type": "image"}, content_type="multipart/form-data")
    up = _json(r)
    check("/upload 只回 url", r.status_code == 200 and list(up.keys()) == ["url"], str(up)[:200])
    seg_url = up.get("url", "")
    r2 = client.get(seg_url) if seg_url else None
    check("/uploads 可访问 seg PNG", bool(r2) and r2.status_code == 200 and r2.data[:4] == b"\x89PNG", str(getattr(r2, "status_code", None)))

    # 3. /upload_pro（B03 3.5）
    r = client.post("/upload_pro", data={"file": (io.BytesIO(png), "smoke.png"), "scene": "free"}, content_type="multipart/form-data")
    pro = _json(r)
    data = pro.get("data") or {}
    check("/upload_pro code=0", r.status_code == 200 and pro.get("code") == 0, str(pro)[:300])
    check("六个证据图齐全", set((data.get("evidence") or {}).get("images", {}).keys()) == {
        "original", "deep_mask", "deep_heatmap", "deep_overlay", "trad_mask", "trad_lines"
    }, str((data.get("evidence") or {}).get("images", {}).keys()))
    metrics = data.get("metrics") or {}
    check("仲裁 metrics 完整", all(k in metrics for k in ("s1", "s2", "w", "stage", "branch", "tampered_ratio", "calibrated")), str(metrics)[:300])
    check("rationale 4 类", len(data.get("rationale") or []) >= 3, str(len(data.get("rationale") or [])))
    check("两个通道都标注 backend", (data.get("deep") or {}).get("device") is not None and metrics.get("backend") in ("stub", "torch"), str(metrics.get("backend")))
    check("stub 明确标注待核查", any("stub" in str(n) for n in (metrics.get("notes") or [])), str(metrics.get("notes"))[:200])
    img0 = (data.get("evidence") or {}).get("images", {}).get("deep_mask") or {}
    if img0.get("url"):
        rr = client.get(img0["url"])
        check("/evidence 证据图可访问", rr.status_code == 200 and rr.data[:4] == b"\x89PNG", str(rr.status_code))
    if args.dump:
        print(json.dumps(data, ensure_ascii=False, indent=2)[:6000])

    # 4. /v1 全链
    hdr = {"X-Api-Key": key}
    r = client.post("/v1/detect/image", data={"file": (io.BytesIO(png), "smoke.png"), "scene": "free"}, headers=hdr, content_type="multipart/form-data")
    v1 = _json(r)
    vd = v1.get("data") or {}
    check("/v1/detect/image 200", r.status_code == 200 and v1.get("code") == 0, str(v1)[:300])
    check("响应含 report_id 与 task_id", bool(vd.get("report_id")) and bool(vd.get("task_id")), str(list(vd.keys()))[:200])
    task_id = vd.get("task_id")
    report_id = vd.get("report_id")

    if task_id:
        r = client.get("/v1/task/" + task_id, headers=hdr)
        check("/v1/task 可查", r.status_code == 200 and (_json(r).get("data") or {}).get("status") == "done", str(r.status_code))
    if report_id:
        r = client.get("/v1/report/" + report_id, headers=hdr)
        rep = (_json(r).get("data") or {})
        chain = rep.get("chain_json") or []
        check("/v1/report 链 4 步", r.status_code == 200 and [c.get("step") for c in chain] == ["ingest", "detect", "arbiter", "report"], str(chain)[:300])
        r = client.get("/v1/report/%s?format=html" % report_id, headers=hdr)
        check("/v1/report?format=html", r.status_code == 200 and b"DG" in r.data, str(r.status_code))
        r = client.get("/v1/report/%s?format=pdf" % report_id, headers=hdr)
        check("PDF 未实现返回 501", r.status_code == 501, str(r.status_code))

    r = client.post("/v1/objection", json={"report_id": report_id, "contact_method": "email", "contact_info": "a@b.c", "reason": "对结论有异议"}, headers=hdr)
    check("/v1/objection 201", r.status_code == 201, str(r.status_code))

    r = client.get("/v1/agent/capabilities", headers=hdr)
    caps = (_json(r).get("data") or {})
    ctypes = caps.get("content_types") or {}
    check("capabilities 五模态如实",
          all((ctypes.get(name) or {}).get("status") == "implemented"
              for name in ("image", "video", "audio", "text", "deepfake"))
          and (ctypes.get("audio") or {}).get("maturity") == "baseline_uncalibrated",
          str(ctypes.get("image"))[:200])

    # 5. 错误码
    r = client.post("/v1/detect/image", data={"file": (io.BytesIO(png), "a.png")}, content_type="multipart/form-data")
    check("无 key 401", r.status_code == 401, str(r.status_code))
    r = client.post("/v1/detect/image", data={"file": (io.BytesIO(png), "a.png")}, headers={"X-Api-Key": "dgk_wrong"}, content_type="multipart/form-data")
    check("错误 key 401", r.status_code == 401, str(r.status_code))
    r = client.post("/v1/detect/image", data={"file": (io.BytesIO(png), "a.mp4")}, headers=hdr, content_type="multipart/form-data")
    check("错误扩展名 415", r.status_code == 415, str(r.status_code))
    r = client.post("/v1/detect/image", data={"file": (io.BytesIO(b"not-an-image"), "bad.jpg")}, headers=hdr, content_type="multipart/form-data")
    check("坏图 422", r.status_code == 422, str(r.status_code))
    r = client.post("/v1/detect/audio", data={"file": (io.BytesIO(b"x"), "a.mp3")}, headers=hdr, content_type="multipart/form-data")
    check("音频非 WAV 415", r.status_code == 415, str(r.status_code))

    # 多模态基线（2026-11-29 起实现）：只验契约与链路，不断言准确率
    r = client.post("/v1/detect/audio", data={"file": (io.BytesIO(_wav_bytes()), "a.wav")}, headers=hdr, content_type="multipart/form-data")
    ad = _json(r).get("data") or {}
    check("音频 WAV 200 且有方法名", r.status_code == 200 and bool(ad.get("metrics", {}).get("method")), str(r.status_code))
    check("音频结果已落库（report/chain）",
          bool(ad.get("persisted")) and bool(ad.get("report_id"))
          and [c.get("step") for c in ad.get("chain_json", [])] == ["ingest", "detect", "report"],
          str(ad.get("report_id")))
    if ad.get("report_id"):
        rr = client.get("/v1/report/" + str(ad["report_id"]), headers=hdr)
        check("音频报告可取回", rr.status_code == 200 and (_json(rr).get("data") or {}).get("report", {}).get("content_type") == "audio", str(rr.status_code))
    dup_text = ("明鉴秋毫系统对图像篡改区域进行像素级定位并输出可复核的证据链。" * 2)
    r = client.post("/v1/detect/text", json={"text": dup_text}, headers=hdr)
    td = _json(r).get("data") or {}
    check("文本重复段检出", r.status_code == 200 and td.get("verdict") != "real", str(td.get("verdict")))
    check("文本结果已落库", bool(td.get("persisted")) and bool(td.get("report_id")), str(td.get("report_id")))
    r = client.post("/v1/detect/deepfake", data={"file": (io.BytesIO(png), "face.png")}, headers=hdr, content_type="multipart/form-data")
    fd = _json(r).get("data") or {}
    check("deepfake 200 且标未标定", r.status_code == 200 and fd.get("metrics", {}).get("calibrated") is False, str(r.status_code))
    check("deepfake 结果已落库", bool(fd.get("persisted")) and bool(fd.get("report_id")), str(fd.get("report_id")))
    r = client.post("/v1/detect/batch", data={"files": [(io.BytesIO(png), "f%d.png" % i) for i in range(51)]}, headers=hdr, content_type="multipart/form-data")
    check("51 文件 422", r.status_code == 422, str(r.status_code))
    r = client.get("/v1/task/not-exist", headers=hdr)
    check("不存在任务 404", r.status_code == 404, str(r.status_code))

    # 6. 鉴权 / 配额 / 标题登录
    r = client.post("/v1/auth/login", json={"username": "admin", "password": "wrong"})
    check("错误口令 401", r.status_code == 401, str(r.status_code))
    r = client.post("/v1/auth/login", json={"username": str(cfg.get("api.admin_user")), "password": str(cfg.get("api.admin_password"))})
    tok = (_json(r).get("data") or {}).get("token")
    check("登录成功发 JWT", r.status_code == 200 and bool(tok), str(r.status_code))
    r = client.post("/v1/keys", json={"role": "viewer"}, headers=hdr)
    keydata = _json(r).get("data") or {}
    check("创建 viewer 密钥", r.status_code == 201 and keydata.get("api_key", "").startswith("dgk_"), str(r.status_code))
    if keydata.get("api_key"):
        r = client.get("/v1/keys", headers={"X-Api-Key": keydata["api_key"]})
        check("viewer 越权 403", r.status_code == 403, str(r.status_code))
    r = client.get("/v1/stats", headers=hdr)
    check("/v1/stats 可查", r.status_code == 200, str(r.status_code))
    r = client.get("/v1/logs", headers=hdr)
    check("/v1/logs 可查", r.status_code == 200, str(r.status_code))

    # 7. 批量 2 文件入队（内存队列）
    r = client.post("/v1/detect/batch", data={"files": [(io.BytesIO(png), "b1.png"), (io.BytesIO(png), "b2.png")]}, headers=hdr, content_type="multipart/form-data")
    bd = _json(r).get("data") or {}
    check("批量 202 + 2 个 task", r.status_code == 202 and len(bd.get("task_ids") or []) == 2, str(bd)[:300])

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print("\n==== %d/%d checks passed ====" % (passed, total))
    if passed != total:
        print("FAILED:")
        for name, ok, detail in RESULTS:
            if not ok:
                print(" - %s :: %s" % (name, detail))
        return 1
    print("提示：本轮使用 stub 后端，指标不是真实推理结果（待核查）。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        raise SystemExit(2)
