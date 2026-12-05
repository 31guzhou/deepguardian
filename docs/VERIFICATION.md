# DG verification record (auto-generated)

Generated at: 2026-12-05 16:08:02
Python: D:\work\dg-fix-p0\.venv\Scripts\python.exe
Node: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe

## 1 compileall

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe -m compileall -q inference scripts bench

    EXIT: 0

    


## 2 unittest (arbiter/metrics/channels/evidence/store/auth/api)

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe -m unittest discover -s inference/tests -t .

    EXIT: 0

    
python.exe : ...................C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\unittest\c    
ase.py:589: ResourceWarning: unclosed file <_io.BufferedReader name='D:\\all\\2-DG\\ImageTampering\\ImageTampering\\sta    
tic/detect.html'>    
At D:\work\dg-fix-p0\scripts\verify_all.ps1:27 char:10    
+   $out = & $cmd @argList 2>&1 | Out-String    
+          ~~~~~~~~~~~~~~~~~~~~    
    + CategoryInfo          : NotSpecified: (..................c/detect.html'>:String) [], RemoteException    
    + FullyQualifiedErrorId : NativeCommandError    
     
  if method() is not None:    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
..D:\work\dg-fix-p0\.venv\Lib\site-packages\torch\serialization.py:1713: DeprecationWarning: Python 3.14 will, by defau    
lt, filter extracted tar archives and reject files or modify their metadata. Use the filter argument to control this be    
havior.    
  tar.extract("storages", path=tmpdir)    
D:\work\dg-fix-p0\.venv\Lib\site-packages\torch\serialization.py:1745: DeprecationWarning: Python 3.14 will, by default    
, filter extracted tar archives and reject files or modify their metadata. Use the filter argument to control this beha    
vior.    
  tar.extract("tensors", path=tmpdir)    
C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\unittest\case.py:589: ResourceWarning: unc    
losed file <_io.BufferedReader name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg-test-3g5q2qsr\\uploads/seg_a.png'>    
  if method() is not None:    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
load pretrain success    
----------use sobel-------------    
----------use constrain-------------    
load pretrain success    
2026-12-05 16:08:10,792 WARNING dg.callback callback failed url=https://example.com/hook error=boom    
...........................................................................................    
Loading weights:   0%|          | 0/215 [00:00<?, ?it/s]    
Loading weights: 100%|██████████| 215/215 [00:00<00:00, 42970.33it/s]    
2026-12-05 16:08:13,397 WARNING dg.consumer reclaimed 1 in-flight event(s) from previous run    
2026-12-05 16:08:13,412 WARNING dg.consumer reclaimed 1 in-flight event(s) from previous run    
2026-12-05 16:08:13,429 INFO dg.consumer consumer peers alive (1); skip wip reclaim    
2026-12-05 16:08:13,461 WARNING dg.consumer event 15f96874a1cf4074b1afe70c539d6ded failed -> dead: down    
2026-12-05 16:08:13,575 WARNING dg.consumer event 4ce3e632cda84952b79c0b13c9abc307 failed -> dead: down    
2026-12-05 16:08:13,591 WARNING dg.consumer event 9be0bf8302ab45ed878e683caa4cf625 failed -> dead: boom    
2026-12-05 16:08:13,607 WARNING dg.consumer event c50b2e3cc6b74a0c83cbcaa68584a865 failed -> retry round 1 in 1s: down    
OK: av_sync 已标定（n=60, p 端点=[0.033, 1.000], 指纹=6ec26fe8f695）→ C:\Users\admin\AppData\Local\Temp\dg-xm-de2nieoi\calib\av_sync.json    
目录：C:\Users\admin\AppData\Local\Temp\dg-xm-de2nieoi\calib（min_n=50）    
  image_channel  未标定          n=0        
  video_frames   未标定          n=0        
  face_vit       未标定          n=0        
  av_sync        已标定          n=60   unit-test    
  audio_dup      未标定          n=0        
  audio_ssl      未标定          n=0        
  video_temporal 未标定          n=0        
  text_dup       未标定          n=0        
说明：未标定的源在跨模态仲裁里只能 report_only；报告中不得写成已标定。    
2026-12-05 16:08:19,713 INFO dg.sequencer checkpoint tree_size=2 root=c1671b95c4accea3    
applied V1 (0 statements)    
applied V2 (1 statements)    
applied V10 (1 statements)    
2026-12-05 16:08:19,898 WARNING dg.pipeline gpu_lock unavailable (fail-closed -> deep degraded): redis connection refused    
2026-12-05 16:08:19,926 WARNING dg.pipeline gpu_lock unavailable (skip cross-process lock): redis connection refused    
2026-12-05 16:08:19,971 WARNING dg.quota quota_incr unavailable (fail-open): redis connection refused    
2026-12-05 16:08:20,062 WARNING dg.app app.instances=2 但 require_shared_store=false：限流/配额/队列为进程内状态，多副本会按副本数放大预算    
.......................................................s...........s...............................................s...    
.......................................................................................................................    
........    
Loading weights:   0%|          | 0/215 [00:00<?, ?it/s]    
Loading weights: 100%|██████████| 215/215 [00:00<00:00, 23882.40it/s]    
..    
Loading weights:   0%|          | 0/200 [00:00<?, ?it/s]    
Loading weights:  20%|█▉        | 39/200 [00:00<00:00, 360.65it/s]    
Loading weights:  38%|███▊      | 76/200 [00:00<00:00, 342.50it/s]    
Loading weights: 100%|██████████| 200/200 [00:00<00:00, 752.77it/s]    
2026-12-05 16:08:21,935 WARNING dg.relay publish run.finished failed: bus down    
2026-12-05 16:08:21,935 WARNING dg.worker task dead cb326205-f1ce-4157-a1cc-a1ea5ab07c5a code=invalid_image attempts=1    
2026-12-05 16:08:21,935 WARNING dg.worker reclaim abandoned task 9128a6e3-ea85-4b7c-88c0-b53d3da60949 status=pending    
2026-12-05 16:08:21,935 WARNING dg.worker task retry 9128a6e3-ea85-4b7c-88c0-b53d3da60949 code=lease_expired attempts=1/3    
2026-12-05 16:08:21,983 WARNING dg.pipeline gpu_lock busy (30.0s 超时)，深度通道降级    
.........sss...........................................................................................................    
.............s........D:\work\dg-fix-p0\inference\tests\test_tenant_isolation.py:142: ResourceWarning: unclosed file <_    
io.BufferedReader name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg-test-as5pg36i\\evidence\\3a084019-80f4-409d-9955-32c    
e3661b08a\\deep_mask.png'>    
  self.assertEqual(self.client.get(url, headers={"X-Api-Key": self.key_a}).status_code, 200)    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
2026-12-05 16:08:24,936 INFO dg.worker worker started (concurrency=1)    
2026-12-05 16:08:24,936 INFO dg.worker worker stopped (graceful)    
........s.....................................    
----------------------------------------------------------------------    
Ran 547 tests in 20.407s    
    
OK (skipped=8)

## 2b bench unit tests

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe -m unittest discover -s bench/tests -t .

    EXIT: 0

    
python.exe : .......sss..............D:\work\dg-fix-p0\bench\tests\test_synth_gen.py:39: ResourceWarning: unclosed file    
 <_io.TextIOWrapper name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg-synth-gzgkztuk\\qa\\manifest.json' mode='r' encodi    
ng='utf-8'>    
At D:\work\dg-fix-p0\scripts\verify_all.ps1:27 char:10    
+   $out = & $cmd @argList 2>&1 | Out-String    
+          ~~~~~~~~~~~~~~~~~~~~    
    + CategoryInfo          : NotSpecified: (.......sss........coding='utf-8'>:String) [], RemoteException    
    + FullyQualifiedErrorId : NativeCommandError    
     
  a = json.load(open(a_sum["manifest"], encoding="utf-8"))    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
D:\work\dg-fix-p0\bench\tests\test_synth_gen.py:40: ResourceWarning: unclosed file <_io.TextIOWrapper name='C:\\Users\\    
admin\\AppData\\Local\\Temp\\dg-synth-gzgkztuk\\qa\\manifest.json' mode='r' encoding='utf-8'>    
  b = json.load(open(b_sum["manifest"], encoding="utf-8"))    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
.    
----------------------------------------------------------------------    
Ran 25 tests in 21.493s    
    
OK (skipped=3)    
待核查：测试    
已写出 C:\Users\admin\AppData\Local\Temp\dg-stage-mlmkt7gk\scan.json（status=待核查，rows=[]，无指标数值）

## 3 contract smoke (stub backend)

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/smoke.py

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
python.exe :     
At D:\work\dg-fix-p0\scripts\verify_all.ps1:27 char:10    
+   $out = & $cmd @argList 2>&1 | Out-String    
+          ~~~~~~~~~~~~~~~~~~~~    
    + CategoryInfo          : NotSpecified: (:String) [], RemoteException    
    + FullyQualifiedErrorId : NativeCommandError    
     
Loading weights:   0%|          | 0/215 [00:00<?, ?it/s]    
Loading weights: 100%|██████████| 215/215 [00:00<00:00, 38524.24it/s]    
PASS 音频 WAV 200 且有方法名    
PASS 音频结果已落库（report/chain）    
PASS 音频报告可取回    
PASS 文本重复段检出    
PASS 文本结果已落库    
    
Loading weights:   0%|          | 0/200 [00:00<?, ?it/s]    
Loading weights:  24%|██▍       | 49/200 [00:00<00:00, 450.38it/s]    
Loading weights:  48%|████▊     | 95/200 [00:00<00:00, 407.84it/s]    
Loading weights: 100%|██████████| 200/200 [00:00<00:00, 829.69it/s]    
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

    
✔ 路由表恰好 36 条且与方案 4.2 期望表逐条一致 (2.5172ms)    
✔ 每条路由字段完整，kind 仅取 5 种合法值 (0.2634ms)    
✔ match 解析 /v1/task/:id 并映射为 /internal/task/:id (0.972ms)    
✔ match 解析 /v1/report/:id（format 查询串不影响匹配） (0.2355ms)    
✔ match 解析 /evidence/:task/:file 两段参数（静态证据代理） (0.2452ms)    
✔ 参数值做 URI 编码，避免注入路径分隔符 (0.1054ms)    
✔ 四模态检测全部转 internal（2026-11-29 起 audio/text 不再恒 501） (0.2793ms)    
✔ 未知 /v1/* 路径为 404 not_found (0.2638ms)    
✔ 方法不匹配时同样 404（不返回 405，符号表无 method_not_allowed） (0.2054ms)    
✔ match 支持大小写方法名、重复斜杠与尾斜杠归一 (0.1579ms)    
✔ 路由表只读，外部无法篡改 (1.1207ms)    
✔ isApiPath 只覆盖 /v1 前缀 (0.0867ms)    
✔ buildError 统一错误体：code=HTTP 状态、message 符号名、request_id、data=null (0.9356ms)    
✔ sendError 输出 JSON 错误体并带 X-Request-Id (0.6499ms)    
✔ checkContentLength：超过上限 413，等于上限与缺失/非法不拦 (0.1454ms)    
✔ guardPath 拦截 .. / %2e%2e / 反斜杠 / NUL 字节（400 path_traversal） (0.148ms)    
✔ guardPath 放行合法路径并做规范化（合并斜杠/去尾斜杠/保留查询串外的路径） (0.1185ms)    
✔ 令牌桶：burst=20 放行 20 次，第 21 次拒绝并给出 retry_after (0.1803ms)    
✔ 令牌桶：按 DG_RATE_PER_MIN 匀速补充（60/min -> 每秒 1 个） (0.0769ms)    
✔ 令牌桶：不同 key 互相独立，补充不超过容量上限 (0.0675ms)    
✔ clientKey 优先 api key 并只保留哈希前缀（不落明文） (2.0684ms)    
✔ readBody：正常读完返回 Buffer (1.2479ms)    
✔ readBody：超过上限立即返回 413（不把超大体收进内存） (0.3912ms)    
✔ 身份头不在转发白名单 (0.1023ms)    
✔ pickForwardHeaders 丢弃客户端伪造的身份头 (0.1594ms)    
✔ 内部令牌只由网关注入，客户端同名头被覆盖 (0.0709ms)    
✔ 转发头白名单仍是 5 项且不含配额捷径 (0.0475ms)    
✔ /v1/detect/* 仍全部走 internal（Phase B 后路由数 36，新增异步单图/报告列表/证据包） (0.1817ms)    
✔ dev 默认配置通过门禁 (0.1704ms)    
✔ 非法 DG_ENV 直接失败（G-01） (0.069ms)    
✔ prod 默认开发令牌失败（G-02） (0.0922ms)    
✔ prod 未显式设置内部令牌失败（G-02） (0.044ms)    
✔ prod 未显式设置推理地址失败（G-03） (0.0337ms)    
✔ 多实例限流按副本数折算（ceil(limit/instances)） (0.0977ms)    
✔ prod 安全配置通过 (0.0673ms)    
✔ render 输出 # HELP / # TYPE / 标签与计数 (0.6289ms)    
✔ 标签值转义且不含 tenant/api_key 维度 (0.102ms)    
✔ reset 清空计数 (0.0515ms)    
✔ GET / 返回 dist/index.html (35.9834ms)    
✔ hash 资源带 immutable 长缓存 (1.5547ms)    
✔ 前端路由（无扩展名）回 SPA 入口 (1.8787ms)    
✔ 缺失的带扩展名文件不掩盖 404 (0.963ms)    
✔ /v1 业务路径不被静态层接管（仍是 not_found） (0.7027ms)    
✔ 非 GET/HEAD 不托管静态 (0.6986ms)    
✔ 保留前缀判定：/healthz、/evidence/ 不进静态层 (0.1006ms)    
✔ dist 目录不存在时静态层关闭 (0.1017ms)    
ℹ tests 46    
ℹ suites 0    
ℹ pass 46    
ℹ fail 0    
ℹ cancelled 0    
ℹ skipped 0    
ℹ todo 0    
ℹ duration_ms 200.0165

## 5 frontend no-fake-data check

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe web/scripts/verify_no_fake.mjs

    EXIT: 0

    
verify_no_fake: 扫描 D:\work\dg-fix-p0\web\src    
扫描文件数: 38（.ts/.tsx/.js/.jsx）    
    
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

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/measure_trad_baseline.py

    EXIT: 0

    
traditional backend: {"backend": "cv2", "available": true, "backend_setting": "auto", "cv2": true, "allow_stub": false, "enabled": true, "timing_keys": ["sift", "match", "tendency", "spectral", "ransac", "zncc"], "detail"    
Tp_D_CRN_M_N_pla00035_pla00033_10997.jpg f1= 0.08855901951451689 iou= 0.046331024822970975 pairs= 13 clusters= 1 area= 0.6468 ms= 501.6    
Tp_D_CRN_S_N_nat00033_cha00086_11502.jpg f1= 0.0 iou= 0.0 pairs= 4 clusters= 0 area= 0.0 ms= 412.0    
Tp_S_NNN_S_O_pla00077_pla00077_11212.jpg f1= 0.0024344837462408706 iou= 0.0012187253566563912 pairs= 18 clusters= 2 area= 0.0932 ms= 500.2    
Tp_S_NRN_S_N_pla00005_pla00005_10937.jpg f1= 0.0 iou= 0.0 pairs= 10 clusters= 1 area= 0.0095 ms= 514.0    
written D:\work\dg-fix-p0\bench\results\trad_baseline_real_cv2.csv 4 rows    
macro_f1 0.022748 n 4

## 7 capability mount audit

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/audit_capabilities.py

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

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/check_docs.py

    EXIT: 0

    
结果：PASS（文档与实跑一致）

## 9 frontend build artifacts (web/dist same-origin)

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe web/scripts/verify_dist.mjs

    EXIT: 0

    
index.html bytes=397    
entry=assets/index-Bu9vFSfe.js    
assets files=16    
same-origin=yes (相对路径 /v1)    
结果：PASS（web/dist 可同源托管）

## 10 schema readiness (14 tables, V1-V7 applied)

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/check_schema.py

    EXIT: 0

    
结果：OK（迁移 7 个，表 14 张）

## 11 migration forward-only lint

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/check_migrations.py

    EXIT: 0

    
结果：PASS（forward-only，破坏性变更均有 contract 标记）

## 12 http e2e via gateway (live 8081/8080)

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/http_e2e.py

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
CONCURRENCY_LATENCY wall_ms=3002 p50=2036 p95=2870 (后端以服务端 /healthz 为准，非固定 stub)    
    
==== 35/35 HTTP checks passed ====

## Pending verification (not measurable on this machine)

- real MVSS-Net+ResFCN forward: MEASURED in .venv (torch 2.11.0+cu128, RTX 5060 sm_120): warmup 1597 ms, deep 48 ms, warm end-to-end 386 ms (ACCEPTANCE section 12)
- concurrency: 8-way real run 8/8 HTTP 200, wall 2751.7 ms, P50 2382.7 / P95 2748.4 ms (single-GPU lock serialization); no sustained/soak test
- SIFT/G2NN/spectral/RANSAC/ZNCC real path: cv2 installed, real run recorded in bench/RESULTS.md
- MySQL/Redis/object store: REAL local runs - MySQL 8.0.43 (V1-V7 applied, 14 tables), Redis 8.12, SeaweedFS 4.56 S3 (:8333, dg-upload/dg-evidence)
- MySQL live regression: DG_TEST_MYSQL=1 python -m unittest inference.tests.test_mysql_live -> 3 OK (transaction rollback + 14 tables + projection read model)
- cross-host async: object-store fallback covered by unit test (local file -> dg-upload); API/worker on different hosts NOT end-to-end tested
- event bus: relay/consumer/flag/wip covered by unit tests; real webhook sink drill NOT done; Redis flush still loses already-published events
- frontend tsc/vite build: DONE (web/dist built with VITE_API_BASE_URL=same-origin; node_modules reused from the app repo via junction); browser click-through still not automated
- real Express 4 runtime: express not installed; zero-dependency server.js serves dist + proxies /v1
- three-channel 4-GT recompute: DONE - bench/results/channels.csv regenerated with real torch+cv2 (deep_only macro F1 0.6802, trad_only 0.0981, fused 0.7462; n=4, no statistical power)
- multimodal audio/video/text/deepfake: synthetic-data contract tests pass; external-dataset calibration NOT done
- multimodal external calibration (labeled sets): NOT done; thresholds stay pending
- multimodal task/report persistence + frontend wiring: implemented; smoke 40/40 + no-fake 9/9; tsc/vite DONE, browser click-through still pending
- MinIO two-bucket wiring: SeaweedFS S3 verified for put/get both buckets; official MinIO binary and cross-host replica NOT verified
- production config gate / tenant isolation / schema migrations / multi-instance semantics / metrics / readyz: unit+smoke+real-MySQL verified; Docker runs still pending
- http_e2e (35 checks incl P0-0 bypass, readyz, metrics, CRAF fields/evidence_graph, legacy contract): PASS in section 12 when 8081/8080 are live; skipped otherwise
- gateway Docker images / docker-compose.app.yml: delivered, not built (no Docker/registry here)
- pg/prod deployment scale-out: compose lists services; k8s/Flux out of scope
