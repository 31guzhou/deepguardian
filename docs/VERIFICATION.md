# DG verification record (auto-generated)

Generated at: 2026-11-29 14:18:33
Python: D:\DG\.venv\Scripts\python.exe
Node: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe

## 1 compileall

    CMD: D:\DG\.venv\Scripts\python.exe -m compileall -q inference scripts bench

    EXIT: 0

    


## 2 unittest (arbiter/metrics/channels/evidence/store/auth/api)

    CMD: D:\DG\.venv\Scripts\python.exe -m unittest discover -s inference/tests -t .

    EXIT: 0

    
python.exe : .........C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\unittest\case.py:589    
: ResourceWarning: unclosed file <_io.BufferedReader name='D:\\all\\2-DG\\ImageTampering\\ImageTampering\\static/detect    
.html'>    
At D:\DG\scripts\verify_all.ps1:27 char:10    
+   $out = & $cmd @argList 2>&1 | Out-String    
+          ~~~~~~~~~~~~~~~~~~~~    
    + CategoryInfo          : NotSpecified: (.........C:\Use...c/detect.html'>:String) [], RemoteException    
    + FullyQualifiedErrorId : NativeCommandError    
     
  if method() is not None:    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
..D:\DG\.venv\Lib\site-packages\torch\serialization.py:1713: DeprecationWarning: Python 3.14 will, by default, filter e    
xtracted tar archives and reject files or modify their metadata. Use the filter argument to control this behavior.    
  tar.extract("storages", path=tmpdir)    
D:\DG\.venv\Lib\site-packages\torch\serialization.py:1745: DeprecationWarning: Python 3.14 will, by default, filter ext    
racted tar archives and reject files or modify their metadata. Use the filter argument to control this behavior.    
  tar.extract("tensors", path=tmpdir)    
C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\unittest\case.py:589: ResourceWarning: unc    
losed file <_io.BufferedReader name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg-test-zbjfg6sz\\uploads/seg_a.png'>    
  if method() is not None:    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
load pretrain success    
----------use sobel-------------    
----------use constrain-------------    
load pretrain success    
2026-11-29 14:18:40,265 WARNING dg.callback callback failed url=https://example.com/hook error=boom    
applied V1 (0 statements)    
applied V2 (1 statements)    
applied V10 (1 statements)    
2026-11-29 14:18:40,554 WARNING dg.pipeline gpu_lock unavailable (fail-closed -> deep degraded): redis connection refused    
2026-11-29 14:18:40,572 WARNING dg.pipeline gpu_lock unavailable (skip cross-process lock): redis connection refused    
2026-11-29 14:18:40,603 WARNING dg.quota quota_incr unavailable (fail-open): redis connection refused    
2026-11-29 14:18:40,657 WARNING dg.app app.instances=2 但 require_shared_store=false：限流/配额/队列为进程内状态，多副本会按副本数放大预算    
2026-11-29 14:18:41,242 WARNING dg.pipeline gpu_lock busy (30.0s 超时)，深度通道降级    
.........................................................................s...........s.................................    
..............................................................................s........D:\DG\inference\tests\test_tenan    
t_isolation.py:142: ResourceWarning: unclosed file <_io.BufferedReader name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg    
-test-mvvzwymi\\evidence\\50700768-6227-438f-a525-3e3b47fb9359\\deep_mask.png'>    
  self.assertEqual(self.client.get(url, headers={"X-Api-Key": self.key_a}).status_code, 200)    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
........s.................................    
----------------------------------------------------------------------    
Ran 259 tests in 8.577s    
    
OK (skipped=4)

## 2b bench unit tests

    CMD: D:\DG\.venv\Scripts\python.exe -m unittest discover -s bench/tests -t .

    EXIT: 0

    
python.exe : .......sss.....    
At D:\DG\scripts\verify_all.ps1:27 char:10    
+   $out = & $cmd @argList 2>&1 | Out-String    
+          ~~~~~~~~~~~~~~~~~~~~    
    + CategoryInfo          : NotSpecified: (.......sss.....:String) [], RemoteException    
    + FullyQualifiedErrorId : NativeCommandError    
     
----------------------------------------------------------------------    
Ran 15 tests in 0.226s    
    
OK (skipped=3)    
待核查：测试    
已写出 C:\Users\admin\AppData\Local\Temp\dg-stage-2n7qxo7b\scan.json（status=待核查，rows=[]，无指标数值）

## 3 contract smoke (stub backend)

    CMD: D:\DG\.venv\Scripts\python.exe scripts/smoke.py

    EXIT: 0

    
PASS /test 原契约    
PASS /healthz 可用    
load pretrain success    
----------use sobel-------------    
----------use constrain-------------    
load pretrain success    
PASS /upload 只回 url    
PASS /uploads 可访问 seg PNG    
PASS /upload_pro code=0    
PASS 六个证据图齐全    
PASS 仲裁 metrics 完整    
PASS rationale 4 类    
PASS 两个通道都标注 backend    
PASS stub 明确标注待核查    
PASS /evidence 证据图可访问    
PASS /v1/detect/image 200    
PASS 响应含 report_id 与 task_id    
PASS /v1/task 可查    
PASS /v1/report 链 4 步    
PASS /v1/report?format=html    
PASS PDF 未实现返回 501    
PASS /v1/objection 201    
PASS capabilities 五模态如实    
PASS 无 key 401    
PASS 错误 key 401    
PASS 错误扩展名 415    
PASS 坏图 422    
PASS 音频非 WAV 415    
PASS 音频 WAV 200 且有方法名    
PASS 音频结果已落库（report/chain）    
PASS 音频报告可取回    
PASS 文本重复段检出    
PASS 文本结果已落库    
PASS deepfake 200 且标未标定    
PASS deepfake 结果已落库    
PASS 51 文件 422    
PASS 不存在任务 404    
PASS 错误口令 401    
PASS 登录成功发 JWT    
PASS 创建 viewer 密钥    
PASS viewer 越权 403    
PASS /v1/stats 可查    
PASS /v1/logs 可查    
PASS 批量 202 + 2 个 task    
    
==== 40/40 checks passed ====    
提示：本轮使用 stub 后端，指标不是真实推理结果（待核查）。

## 4 gateway route/limit tests

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe --test gateway/test/

    EXIT: 0

    
✔ 路由表恰好 32 条且与方案 4.2 期望表逐条一致 (2.4474ms)    
✔ 每条路由字段完整，kind 仅取 5 种合法值 (0.2613ms)    
✔ match 解析 /v1/task/:id 并映射为 /internal/task/:id (0.3919ms)    
✔ match 解析 /v1/report/:id（format 查询串不影响匹配） (0.2196ms)    
✔ match 解析 /evidence/:task/:file 两段参数（静态证据代理） (0.231ms)    
✔ 参数值做 URI 编码，避免注入路径分隔符 (0.1213ms)    
✔ 四模态检测全部转 internal（2026-11-29 起 audio/text 不再恒 501） (0.278ms)    
✔ 未知 /v1/* 路径为 404 not_found (0.2769ms)    
✔ 方法不匹配时同样 404（不返回 405，符号表无 method_not_allowed） (0.1916ms)    
✔ match 支持大小写方法名、重复斜杠与尾斜杠归一 (0.1293ms)    
✔ 路由表只读，外部无法篡改 (1.5664ms)    
✔ isApiPath 只覆盖 /v1 前缀 (0.0989ms)    
✔ buildError 统一错误体：code=HTTP 状态、message 符号名、request_id、data=null (0.4301ms)    
✔ sendError 输出 JSON 错误体并带 X-Request-Id (0.2915ms)    
✔ checkContentLength：超过上限 413，等于上限与缺失/非法不拦 (0.1288ms)    
✔ guardPath 拦截 .. / %2e%2e / 反斜杠 / NUL 字节（400 path_traversal） (0.142ms)    
✔ guardPath 放行合法路径并做规范化（合并斜杠/去尾斜杠/保留查询串外的路径） (0.1109ms)    
✔ 令牌桶：burst=20 放行 20 次，第 21 次拒绝并给出 retry_after (0.1765ms)    
✔ 令牌桶：按 DG_RATE_PER_MIN 匀速补充（60/min -> 每秒 1 个） (0.0797ms)    
✔ 令牌桶：不同 key 互相独立，补充不超过容量上限 (0.0578ms)    
✔ clientKey 优先 api key 并只保留哈希前缀（不落明文） (0.466ms)    
✔ readBody：正常读完返回 Buffer (1.835ms)    
✔ readBody：超过上限立即返回 413（不把超大体收进内存） (0.4091ms)    
✔ 身份头不在转发白名单 (0.0908ms)    
✔ pickForwardHeaders 丢弃客户端伪造的身份头 (0.1569ms)    
✔ 内部令牌只由网关注入，客户端同名头被覆盖 (0.0637ms)    
✔ 转发头白名单仍是 5 项且不含配额捷径 (0.0383ms)    
✔ /v1/detect/* 仍全部走 internal（Phase B 后路由数 28，新增 /readyz） (0.1004ms)    
✔ dev 默认配置通过门禁 (0.0917ms)    
✔ 非法 DG_ENV 直接失败（G-01） (0.0461ms)    
✔ prod 默认开发令牌失败（G-02） (0.0583ms)    
✔ prod 未显式设置内部令牌失败（G-02） (0.0404ms)    
✔ prod 未显式设置推理地址失败（G-03） (0.0417ms)    
✔ 多实例限流按副本数折算（ceil(limit/instances)） (0.0753ms)    
✔ prod 安全配置通过 (0.0684ms)    
✔ render 输出 # HELP / # TYPE / 标签与计数 (0.267ms)    
✔ 标签值转义且不含 tenant/api_key 维度 (0.067ms)    
✔ reset 清空计数 (0.0325ms)    
✔ GET / 返回 dist/index.html (15.0032ms)    
✔ hash 资源带 immutable 长缓存 (1.6903ms)    
✔ 前端路由（无扩展名）回 SPA 入口 (1.1458ms)    
✔ 缺失的带扩展名文件不掩盖 404 (0.9592ms)    
✔ /v1 业务路径不被静态层接管（仍是 not_found） (0.7596ms)    
✔ 非 GET/HEAD 不托管静态 (0.7212ms)    
✔ 保留前缀判定：/healthz、/evidence/ 不进静态层 (0.1068ms)    
✔ dist 目录不存在时静态层关闭 (0.1141ms)    
ℹ tests 46    
ℹ suites 0    
ℹ pass 46    
ℹ fail 0    
ℹ cancelled 0    
ℹ skipped 0    
ℹ todo 0    
ℹ duration_ms 130.2001

## 5 frontend no-fake-data check

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe web/scripts/verify_no_fake.mjs

    EXIT: 0

    
verify_no_fake: 扫描 D:\DG\web\src    
扫描文件数: 14（.ts/.tsx/.js/.jsx）    
    
计数明细：    
  [PASS] Math.random            = 0  —— 检测/证据/进度路径必须为 0（真假、置信度、进度均由接口返回）    
  [PASS] [98.5, 1.2, 0.3]       = 0  —— 假状态统计数组（改为 GET /v1/stats 的 success/failed）    
  [PASS] api.deepguardian.com   = 0  —— 不存在的域名（改为 VITE_API_BASE_URL）    
  [PASS] a1b2c3d4e5f6           = 0  —— 假文件哈希（改为 report.chain_json 的 sha256）    
  [PASS] RG-20240115            = 0  —— 假报告编号（改为 URL report_id + GET /v1/report/{id}）    
  [PASS] setInterval(          （仅指定页） = 0  —— 仅统计 p-judicial_detect 页（假进度已改 XHR onprogress + setTimeout 轮询）    
  [PASS] 99.2%                  = 0  —— 准确率宣称（about_us 已删除）    
  [PASS] 四模态 501 文案             = 0  —— 音频/视频/文本/深度伪造已实装（基线，未校准）；页面不得再写“规划中/暂不支持”（自定义算法/PDF 除外）    
  [PASS] 自由检测页假历史              （仅指定页） = 0  —— 历史表改为 GET /v1/tasks（方案 5.4 之外新清零项）    
    
必须为 0 的检查清单：    
  PASS  Math.random = 0    
  PASS  [98.5, 1.2, 0.3] = 0    
  PASS  api.deepguardian.com = 0    
  PASS  a1b2c3d4e5f6 = 0    
  PASS  RG-20240115 = 0    
  PASS  setInterval(（仅指定页） = 0    
  PASS  99.2% = 0    
  PASS  四模态 501 文案 = 0    
  PASS  自由检测页假历史（仅指定页） = 0    
    
结果: PASS（全部检查为 0）

## 6 bench real-cv2 trad baseline CSV exists

    CMD: D:\DG\.venv\Scripts\python.exe scripts/measure_trad_baseline.py

    EXIT: 0

    
traditional backend: {"backend": "cv2", "available": true, "backend_setting": "auto", "cv2": true, "allow_stub": false, "enabled": true, "timing_keys": ["sift", "match", "tendency", "spectral", "ransac", "zncc"], "detail"    
Tp_D_CRN_M_N_pla00035_pla00033_10997.jpg f1= 0.09001418813170096 iou= 0.04712819727370195 pairs= 11 clusters= 1 area= 0.6584 ms= 213.8    
Tp_D_CRN_S_N_nat00033_cha00086_11502.jpg f1= 0.3022344593879064 iou= 0.1780189620758483 pairs= 3 clusters= 1 area= 0.1598 ms= 102.2    
Tp_S_NNN_S_O_pla00077_pla00077_11212.jpg f1= 0.0 iou= 0.0 pairs= 2 clusters= 1 area= 0.0011 ms= 143.8    
Tp_S_NRN_S_N_pla00005_pla00005_10937.jpg f1= 0.0 iou= 0.0 pairs= 0 clusters= 0 area= 0.0 ms= 126.4    
written D:\DG\bench\results\trad_baseline_real_cv2.csv 4 rows    
macro_f1 0.098062 n 4

## 7 capability mount audit

    CMD: D:\DG\.venv\Scripts\python.exe scripts/audit_capabilities.py

    EXIT: 0

    
模态：image, video, audio, text, deepfake    
capability_matrix  OK    
routes             OK    
schema             OK    
tests              OK    
switches           OK    
registry_doc       OK    
结果：PASS（无广告未挂载）

## 8 docs drift check (live counts + API routes)

    CMD: D:\DG\.venv\Scripts\python.exe scripts/check_docs.py

    EXIT: 0

    
结果：PASS（文档与实跑一致）

## 9 frontend build artifacts (web/dist same-origin)

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe web/scripts/verify_dist.mjs

    EXIT: 0

    
index.html bytes=397    
entry=assets/index-BN8P3Z6M.js    
assets files=10    
same-origin=yes (相对路径 /v1)    
结果：PASS（web/dist 可同源托管）

## 10 http e2e via gateway (live 8081/8080)

    CMD: D:\DG\.venv\Scripts\python.exe scripts/http_e2e.py

    EXIT: 0

    
PASS gateway /healthz 200 且上游可达    
PASS gateway healthz 聚合字段    
PASS gateway /readyz 200 且 ready    
PASS 网关转发 /v1/detect/image 200    
PASS 返回 report_id/task_id    
PASS 任务状态 done    
PASS 报告链 4 步    
PASS 报告 HTML 200    
PASS gateway /metrics 返回 Prometheus 文本    
PASS 证据图经网关可访问    
PASS 证据图尺寸字段    
PASS CRAF 字段可见且 craf_mode=unified    
PASS CRAF sources 与 source_scores 一致    
PASS CRAF evidence_graph nodes/edges 非空    
PASS legacy 传统六件套键齐全    
PASS legacy evidence.timings.trad_ms 与 metrics.pair_count 存在    
PASS degraded/degraded_reason 字段存在    
PASS CRAF 三源分数与 craf_plan 齐全（copymove 夹具）    
PASS CRAF unified 下 legacy 契约不破（copymove：status/pair/簇/trad_ms/非降级/metrics.pair_count）    
PASS audio 经网关 200（WAV 基线）    
PASS audio 经网关已落库    
PASS audio 报告链 3 步    
PASS audio 任务 done 且带报告    
PASS 无 key 401    
PASS 仅 X-Tenant-Id 401（P0-0 旁路已封）    
PASS 仅 X-Tenant-Id 查任务 401（P0-0）    
PASS /upload 兼容层只回 url    
PASS /uploads 经网关可访问    
PASS 批量 202    
PASS capabilities 五模态 implemented    
PASS /v1/stats 200    
PASS /v1/objection 经网关 201    
PASS 50 文件批量 202 且 task_ids=50    
PASS /upload 连续 20 次全部 200    
PASS 8 并发全部 200（服务端实际后端）    
CONCURRENCY_LATENCY wall_ms=3691 p50=2295 p95=3403 (后端以服务端 /healthz 为准，非固定 stub)    
    
==== 35/35 HTTP checks passed ====

## Pending verification (not measurable on this machine)

- real MVSS-Net+ResFCN forward: MEASURED in .venv (torch 2.11.0+cu128, RTX 5060 sm_120): warmup 1597 ms, deep 48 ms, warm end-to-end 386 ms (ACCEPTANCE section 12)
- concurrency: 8-way real run 8/8 HTTP 200, wall 2751.7 ms, P50 2382.7 / P95 2748.4 ms (single-GPU lock serialization); no sustained/soak test
- SIFT/G2NN/spectral/RANSAC/ZNCC real path: cv2 installed, real run recorded in bench/RESULTS.md
- MySQL/Redis/MinIO persistence: no services here, memory fallback verified only
- frontend tsc/vite build: DONE (web/dist built with VITE_API_BASE_URL=same-origin; node_modules reused from the app repo via junction); browser click-through still not automated
- real Express 4 runtime: express not installed; zero-dependency server.js serves dist + proxies /v1
- three-channel 4-GT recompute: DONE - bench/results/channels.csv regenerated with real torch+cv2 (deep_only macro F1 0.6802, trad_only 0.0981, fused 0.7462; n=4, no statistical power)
- multimodal audio/video/text/deepfake: synthetic-data contract tests pass; external-dataset calibration NOT done
- multimodal external calibration (labeled sets): NOT done; thresholds stay pending
- multimodal task/report persistence + frontend wiring: implemented; smoke 40/40 + no-fake 9/9; tsc/vite DONE, browser click-through still pending
- MinIO two-bucket wiring: experimental (CAPABILITIES.md); prod gate A-10 forces store.minio.enabled=false; pipeline uses local dirs
- production config gate / tenant isolation / schema V2 migrations / multi-instance semantics / metrics / readyz: unit+smoke verified; real MySQL/Redis/Docker runs still pending
- http_e2e (35 checks incl P0-0 bypass, readyz, metrics, CRAF fields/evidence_graph, legacy contract): PASS in section 10 when 8081/8080 are live; skipped otherwise
- gateway Docker images / docker-compose.app.yml: delivered, not built (no Docker/registry here)
- pg/prod deployment scale-out: compose lists services; k8s/Flux out of scope
