import io, json, sys, time, urllib.request, urllib.error, wave
sys.path.insert(0, ".")
import numpy as np
from PIL import Image
from inference.dgcommon.config import load_config

cfg = load_config()
KEY = str(cfg.get("api.default_key"))
BASE = "http://127.0.0.1:8080"
results = []

def req(method, path, body=None, headers=None, ctype=None):
    h = dict(headers or {})
    if ctype:
        h["Content-Type"] = ctype
    r = urllib.request.Request(BASE + path, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)

def multipart(fields, files):
    boundary = "----DGBoundary7f3a"
    out = io.BytesIO()
    for k, v in fields.items():
        out.write(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, k, v)).encode())
    items = files.items() if hasattr(files, "items") else files
    for k, (name, blob, mime) in items:
        out.write(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n" % (boundary, k, name, mime)).encode())
        out.write(blob)
        out.write(b"\r\n")
    out.write(("--%s--\r\n" % boundary).encode())
    return out.getvalue(), "multipart/form-data; boundary=" + boundary

rgb = np.zeros((240, 320, 3), np.uint8)
rgb[:, :, 0] = np.linspace(20, 200, 320, dtype=np.uint8)[None, :]
rgb[60:150, 90:220] = (30, 180, 80)
buf = io.BytesIO(); Image.fromarray(rgb).save(buf, format="PNG"); png = buf.getvalue()

# CRAF 夹具：确定性 copymove（同一 48x48 patch 复制到两处，位移 >= 50px），三源可同时命中
_rng_cm = np.random.default_rng(20261129)
_patch_cm = _rng_cm.integers(0, 255, size=(48, 48, 3), dtype=np.uint8)
_cm_rgb = np.full((240, 320, 3), 128, np.uint8)
_cm_rgb[20:68, 30:78] = _patch_cm
_cm_rgb[140:188, 210:258] = _patch_cm
buf = io.BytesIO(); Image.fromarray(_cm_rgb).save(buf, format="PNG"); cm_png = buf.getvalue()

rng = np.random.default_rng(51)
wave_x = rng.normal(0, 0.2, size=32000)
wave_x = wave_x / max(1e-9, float(np.max(np.abs(wave_x)))) * 0.9
wbuf = io.BytesIO()
with wave.open(wbuf, "wb") as wf:
    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(16000)
    wf.writeframes((wave_x * 32767).astype(np.int16).tobytes())
wav = wbuf.getvalue()

def check(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(info)[:160] + "]") if not cond else ""))

s, b, _ = req("GET", "/healthz")
h = json.loads(b)
check("gateway /healthz 200 且上游可达", s == 200 and h.get("inference", {}).get("reachable") is True, b[:200])
check("gateway healthz 聚合字段", "gateway" in h and "inference" in h, str(h)[:200])

s, b, _ = req("GET", "/readyz")
r = json.loads(b) if b else {}
check("gateway /readyz 200 且 ready", s == 200 and r.get("status") == "ready", b[:200])

body, ct = multipart({"scene": "judicial"}, {"file": ("e2e.png", png, "image/png")})
s, b, _ = req("POST", "/v1/detect/image", body, {"X-Api-Key": KEY}, ct)
d = json.loads(b) if b else {}
data = d.get("data") or {}
check("网关转发 /v1/detect/image 200", s == 200 and d.get("code") == 0, b[:300])
check("返回 report_id/task_id", bool(data.get("report_id")) and bool(data.get("task_id")), str(data.keys())[:200])
task_id, report_id = data.get("task_id"), data.get("report_id")

if task_id:
    s, b, _ = req("GET", "/v1/task/" + task_id, headers={"X-Api-Key": KEY})
    check("任务状态 done", s == 200 and (json.loads(b)["data"]["status"] == "done"), b[:200])
if report_id:
    s, b, _ = req("GET", "/v1/report/" + report_id + "?format=json", headers={"X-Api-Key": KEY})
    rep = json.loads(b)["data"]
    check("报告链 4 步", [c["step"] for c in rep["chain_json"]] == ["ingest", "detect", "arbiter", "report"], str(rep.get("chain_json"))[:200])
    s, b, _ = req("GET", "/v1/report/" + report_id + "?format=html", headers={"X-Api-Key": KEY})
    check("报告 HTML 200", s == 200 and b[:15].lower().startswith(b"<!doctype html"), s)

# ---- Phase D：网关 /metrics（须在若干转发请求之后才会有计数） ----
s, b, _ = req("GET", "/metrics")
check("gateway /metrics 返回 Prometheus 文本", s == 200 and b"dg_gateway_http_requests_total" in b, b[:120])

imgs = (data.get("evidence") or {}).get("images") or {}
if imgs:
    url = imgs["deep_mask"]["url"]
    s, b, hdr = req("GET", url)
    check("证据图经网关可访问", s == 200 and b[:4] == b"\x89PNG", s)
    check("证据图尺寸字段", imgs["deep_mask"].get("w") == 320 and imgs["deep_mask"].get("h") == 240, str(imgs["deep_mask"]))

# ---- CRAF 字段与 legacy 契约（端口级；此前只有函数级单测） ----
craf = data.get("craf")
mdict = data.get("metrics") or {}
timings = (data.get("evidence") or {}).get("timings") or {}
trad = data.get("traditional") or {}
check("CRAF 字段可见且 craf_mode=unified", isinstance(craf, dict) and mdict.get("craf_mode") == "unified", str(mdict.get("craf_mode")))
check("CRAF sources 与 source_scores 一致", bool(mdict.get("craf_sources")) and set(mdict["craf_sources"]) <= set(mdict.get("craf_source_scores") or {}), str(mdict.get("craf_sources"))[:160])
graph = (craf or {}).get("evidence_graph") or {}
check("CRAF evidence_graph nodes/edges 非空", len(graph.get("nodes") or []) >= 3 and len(graph.get("edges") or []) >= 1, str(len(graph.get("nodes") or [])) + "/" + str(len(graph.get("edges") or [])))
check("legacy 传统六件套键齐全", all(k in trad for k in ("status", "pair_count", "cluster_count", "fallback", "trend_mode", "keypoint_count")), str(sorted(trad.keys()))[:200])
check("legacy evidence.timings.trad_ms 与 metrics.pair_count 存在", isinstance(timings.get("trad_ms"), (int, float)) and "pair_count" in mdict, str(timings.get("trad_ms")))
check("degraded/degraded_reason 字段存在", "degraded" in data and "degraded_reason" in data, str(data.get("degraded_reason"))[:160])

body, ct = multipart({"scene": "judicial"}, {"file": ("craf.png", cm_png, "image/png")})
s, b, _ = req("POST", "/v1/detect/image", body, {"X-Api-Key": KEY}, ct)
cd = json.loads(b) if b else {}
cm = cd.get("data") or {}
cm_metrics = cm.get("metrics") or {}
cm_sources = set(cm_metrics.get("craf_sources") or [])
cm_scores = cm_metrics.get("craf_source_scores") or {}
check("CRAF 三源分数与 craf_plan 齐全（copymove 夹具）",
      s == 200 and cd.get("code") == 0 and cm_sources == {"dense", "sparse", "block"}
      and all(isinstance(cm_scores.get(k), (int, float)) for k in ("dense", "sparse", "block"))
      and bool((cm_metrics.get("craf_plan") or {}).get("kernels")),
      str(cm_metrics.get("craf_sources"))[:160] + " " + str(cm_scores)[:160])
cm_trad = cm.get("traditional") or {}
cm_tim = (cm.get("evidence") or {}).get("timings") or {}
check("CRAF unified 下 legacy 契约不破（copymove：status/pair/簇/trad_ms/非降级/metrics.pair_count）",
      cm_trad.get("status") == "ok" and int(cm_trad.get("pair_count") or 0) > 0
      and int(cm_trad.get("cluster_count") or 0) > 0 and cm.get("degraded") is False
      and float(cm_tim.get("trad_ms") or 0) > 0
      and cm_metrics.get("pair_count") == cm_trad.get("pair_count"),
      str(cm_trad)[:200])

body, ct = multipart({}, {"file": ("a.wav", wav, "audio/wav")})
s, b, _ = req("POST", "/v1/detect/audio", body, {"X-Api-Key": KEY}, ct)
ad = json.loads(b)["data"] if s == 200 else {}
check("audio 经网关 200（WAV 基线）", s == 200 and ad.get("content_type") == "audio", s)
check("audio 经网关已落库", bool(ad.get("persisted")) and bool(ad.get("report_id")), str(ad.get("report_id")))
if ad.get("report_id"):
    s, b, _ = req("GET", "/v1/report/" + str(ad["report_id"]) + "?format=json", headers={"X-Api-Key": KEY})
    rep = json.loads(b)["data"] if s == 200 else {}
    check("audio 报告链 3 步", [c.get("step") for c in rep.get("chain_json", [])] == ["ingest", "detect", "report"], str(rep.get("chain_json"))[:200])
    s, b, _ = req("GET", "/v1/task/" + str(ad.get("task_id")), headers={"X-Api-Key": KEY})
    check("audio 任务 done 且带报告", s == 200 and json.loads(b)["data"].get("report_id") == ad.get("report_id"), s)
s, b, _ = req("POST", "/v1/detect/image", b"x", {"Content-Type": "multipart/form-data; boundary=x"})
check("无 key 401", s == 401, s)

# ---- P0-0 旁路回归：只带 X-Tenant-Id 不得通过鉴权 ----
body, ct = multipart({}, {"file": ("bypass.png", png, "image/png")})
s, b, _ = req("POST", "/v1/detect/image", body, {"X-Tenant-Id": "00000000-0000-0000-0000-000000000001"}, ct)
check("仅 X-Tenant-Id 401（P0-0 旁路已封）", s == 401, s)
s, b, _ = req("GET", "/v1/task/not-exist", headers={"X-Tenant-Id": "00000000-0000-0000-0000-000000000001"})
check("仅 X-Tenant-Id 查任务 401（P0-0）", s == 401, s)

body, ct = multipart({"type": "image"}, {"file": ("legacy.png", png, "image/png")})
s, b, hdr = req("POST", "/upload", body, None, ct)
up = json.loads(b) if b else {}
check("/upload 兼容层只回 url", s == 200 and list(up.keys()) == ["url"], b[:200])
if up.get("url"):
    s2, b2, _ = req("GET", up["url"])
    check("/uploads 经网关可访问", s2 == 200 and b2[:4] == b"\x89PNG", s2)

files = {}
body, ct = multipart({"scene": "free"}, {"files": ("b1.png", png, "image/png")})
s, b, _ = req("POST", "/v1/detect/batch", body, {"X-Api-Key": KEY}, ct)
bd = json.loads(b)["data"] if s == 202 else {}
check("批量 202", s == 202 and len(bd.get("task_ids", [])) == 1, b[:200])

s, b, _ = req("GET", "/v1/agent/capabilities", headers={"X-Api-Key": KEY})
caps = json.loads(b)["data"]
check("capabilities 五模态 implemented",
      s == 200 and all(caps["content_types"][n]["status"] == "implemented"
                       for n in ("image", "video", "audio", "text", "deepfake")), s)

s, b, _ = req("GET", "/v1/stats", headers={"X-Api-Key": KEY})
check("/v1/stats 200", s == 200, s)


# ---- P5: objection through gateway ----
if report_id:
    payload = json.dumps({"report_id": report_id, "contact_method": "email", "contact_info": "a@b.c", "reason": "对结论有异议，申请复核"}).encode()
    s, b, _ = req("POST", "/v1/objection", payload, {"X-Api-Key": KEY, "Content-Type": "application/json"})
    check("/v1/objection 经网关 201", s == 201, b[:200])

# ---- P5: 50-file batch accepted ----
files = [("files", ("f%02d.png" % i, png, "image/png")) for i in range(50)]
body, ct = multipart({"scene": "free"}, files)
s, b, _ = req("POST", "/v1/detect/batch", body, {"X-Api-Key": KEY}, ct)
bd = json.loads(b)["data"] if s == 202 else {}
check("50 文件批量 202 且 task_ids=50", s == 202 and len(bd.get("task_ids", [])) == 50, str(s) + " " + str(len(bd.get("task_ids", []))))

# ---- P0/P7: 20 次 /upload 稳定 + 8 并发 detect（stub 后端，耗时仅证明链路） ----
import threading, statistics
ok_upload = 0
for i in range(20):
    body, ct = multipart({"type": "image"}, {"file": ("u%02d.png" % i, png, "image/png")})
    s, b, _ = req("POST", "/upload", body, None, ct)
    if s == 200 and b[:1] == b"{":
        ok_upload += 1
check("/upload 连续 20 次全部 200", ok_upload == 20, str(ok_upload))

lat = []
lock = threading.Lock()
def one(i):
    body, ct = multipart({"scene": "free"}, {"file": ("c%d.png" % i, png, "image/png")})
    t0 = time.time()
    s, b, _ = req("POST", "/v1/detect/image", body, {"X-Api-Key": KEY}, ct)
    dt = (time.time() - t0) * 1000
    with lock:
        lat.append((s, dt))

import time
threads = [threading.Thread(target=one, args=(i,)) for i in range(8)]
t0 = time.time()
for t in threads: t.start()
for t in threads: t.join()
wall = (time.time() - t0) * 1000
codes = [c for c, _ in lat]
times = sorted(d for _, d in lat)
p50 = statistics.median(times)
p95 = times[max(0, int(len(times) * 0.95) - 1)]
check("8 并发全部 200（服务端实际后端）", len(lat) == 8 and all(c == 200 for c in codes), str(codes))
print("CONCURRENCY_LATENCY wall_ms=%.0f p50=%.0f p95=%.0f (后端以服务端 /healthz 为准，非固定 stub)" % (wall, p50, p95))

passed = sum(1 for _, ok, _ in results if ok)
print("\n==== %d/%d HTTP checks passed ====" % (passed, len(results)))
for n, ok, info in results:
    if not ok:
        print("FAILED:", n, info)
sys.exit(0 if passed == len(results) else 1)