# DG verification record (auto-generated)

Generated at: 2026-12-05 17:22:43
Python: D:\work\dg-fix-p0\.venv\Scripts\python.exe
Node: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe

## 1 compileall

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe -m compileall -q inference scripts bench

    EXIT: 0

    


## 2 unittest (arbiter/metrics/channels/evidence/store/auth/api)

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe -m unittest discover -s inference/tests -t .

    EXIT: 0

    
python.exe : ..........................C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\uni    
ttest\case.py:589: ResourceWarning: unclosed file <_io.BufferedReader name='D:\\all\\2-DG\\ImageTampering\\ImageTamperi    
ng\\static/detect.html'>    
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
losed file <_io.BufferedReader name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg-test-5m7aw4y_\\uploads/seg_a.png'>    
  if method() is not None:    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
load pretrain success    
----------use sobel-------------    
----------use constrain-------------    
load pretrain success    
2026-12-05 17:22:54,136 WARNING dg.callback callback failed url=https://example.com/hook error=boom    
...........................................................................................    
Loading weights:   0%|          | 0/215 [00:00<?, ?it/s]    
Loading weights: 100%|██████████| 215/215 [00:00<00:00, 30644.49it/s]    
2026-12-05 17:22:58,813 WARNING dg.consumer reclaimed 1 in-flight event(s) from previous run    
2026-12-05 17:22:58,829 WARNING dg.consumer reclaimed 1 in-flight event(s) from previous run    
2026-12-05 17:22:58,847 INFO dg.consumer consumer peers alive (1); skip wip reclaim    
2026-12-05 17:22:58,883 WARNING dg.consumer event 87dd9e03266b40ce9809816540e4f09c failed -> dead: down    
2026-12-05 17:22:58,999 WARNING dg.consumer event 496eb9f33b1742b685a926a149306008 failed -> dead: down    
2026-12-05 17:22:59,017 WARNING dg.consumer event 65f4d35d5d634c348a1cc08d0759e8ca failed -> dead: boom    
2026-12-05 17:22:59,035 WARNING dg.consumer event 0b6bd3079d6044a78cfc825e41863480 failed -> retry round 1 in 1s: down    
OK: av_sync 已标定（n=60, p 端点=[0.033, 1.000], 指纹=6ec26fe8f695）→ C:\Users\admin\AppData\Local\Temp\dg-xm-b8ap987e\calib\av_sync.json    
目录：C:\Users\admin\AppData\Local\Temp\dg-xm-b8ap987e\calib（min_n=50）    
  image_channel  未标定          n=0        
  video_frames   未标定          n=0        
  face_vit       未标定          n=0        
  av_sync        已标定          n=60   unit-test    
  audio_dup      未标定          n=0        
  audio_ssl      未标定          n=0        
  video_temporal 未标定          n=0        
  text_dup       未标定          n=0        
说明：未标定的源在跨模态仲裁里只能 report_only；报告中不得写成已标定。    
2026-12-05 17:23:05,638 INFO dg.sequencer checkpoint tree_size=2 root=c1671b95c4accea3    
applied V1 (0 statements)    
applied V2 (1 statements)    
applied V10 (1 statements)    
2026-12-05 17:23:05,868 WARNING dg.pipeline gpu_lock unavailable (fail-closed -> deep degraded): redis connection refused    
2026-12-05 17:23:05,895 WARNING dg.pipeline gpu_lock unavailable (skip cross-process lock): redis connection refused    
2026-12-05 17:23:05,941 WARNING dg.quota quota_incr unavailable (fail-open): redis connection refused    
2026-12-05 17:23:06,039 WARNING dg.app app.instances=2 但 require_shared_store=false：限流/配额/队列为进程内状态，多副本会按副本数放大预算    
.......................................................s...........s...............................................s...    
.......................................................................................................................    
...............    
Loading weights:   0%|          | 0/215 [00:00<?, ?it/s]    
Loading weights: 100%|██████████| 215/215 [00:00<00:00, 21499.51it/s]    
..    
Loading weights:   0%|          | 0/200 [00:00<?, ?it/s]    
Loading weights:  20%|█▉        | 39/200 [00:00<00:00, 377.72it/s]    
Loading weights:  38%|███▊      | 77/200 [00:00<00:00, 314.75it/s]    
Loading weights:  55%|█████▌    | 110/200 [00:00<00:00, 315.48it/s]    
Loading weights: 100%|██████████| 200/200 [00:00<00:00, 540.97it/s]    
2026-12-05 17:23:08,615 WARNING dg.relay publish run.finished failed: bus down    
2026-12-05 17:23:08,616 WARNING dg.worker task dead 46a3e412-c9b5-4d82-acaa-ad9a83a326bd code=invalid_image attempts=1    
2026-12-05 17:23:08,616 WARNING dg.worker reclaim abandoned task b75e98cb-a9df-45ea-8b31-c23f20094bbe status=pending    
2026-12-05 17:23:08,616 WARNING dg.worker task retry b75e98cb-a9df-45ea-8b31-c23f20094bbe code=lease_expired attempts=1/3    
2026-12-05 17:23:08,669 WARNING dg.pipeline gpu_lock busy (30.0s 超时)，深度通道降级    
.........sssss.........................................................................................................    
................................s........D:\work\dg-fix-p0\inference\tests\test_tenant_isolation.py:142: ResourceWarnin    
g: unclosed file <_io.BufferedReader name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg-test-40uvn54u\\evidence\\a78ae45c    
-b568-4145-8716-b537e2e2f445\\deep_mask.png'>    
  self.assertEqual(self.client.get(url, headers={"X-Api-Key": self.key_a}).status_code, 200)    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
2026-12-05 17:23:11,928 INFO dg.worker worker started (concurrency=1)    
2026-12-05 17:23:11,928 INFO dg.worker worker stopped (graceful)    
........s.....................................    
----------------------------------------------------------------------    
Ran 580 tests in 25.290s    
    
OK (skipped=10)

## 2b bench unit tests

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe -m unittest discover -s bench/tests -t .

    EXIT: 0

    
python.exe : .......sss..............D:\work\dg-fix-p0\bench\tests\test_synth_gen.py:39: ResourceWarning: unclosed file    
 <_io.TextIOWrapper name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg-synth-dzjhj0ml\\qa\\manifest.json' mode='r' encodi    
ng='utf-8'>    
At D:\work\dg-fix-p0\scripts\verify_all.ps1:27 char:10    
+   $out = & $cmd @argList 2>&1 | Out-String    
+          ~~~~~~~~~~~~~~~~~~~~    
    + CategoryInfo          : NotSpecified: (.......sss........coding='utf-8'>:String) [], RemoteException    
    + FullyQualifiedErrorId : NativeCommandError    
     
  a = json.load(open(a_sum["manifest"], encoding="utf-8"))    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
D:\work\dg-fix-p0\bench\tests\test_synth_gen.py:40: ResourceWarning: unclosed file <_io.TextIOWrapper name='C:\\Users\\    
admin\\AppData\\Local\\Temp\\dg-synth-dzjhj0ml\\qa\\manifest.json' mode='r' encoding='utf-8'>    
  b = json.load(open(b_sum["manifest"], encoding="utf-8"))    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
.    
----------------------------------------------------------------------    
Ran 25 tests in 21.552s    
    
OK (skipped=3)    
待核查：测试    
已写出 C:\Users\admin\AppData\Local\Temp\dg-stage-k79biyug\scan.json（status=待核查，rows=[]，无指标数值）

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
Loading weights: 100%|██████████| 215/215 [00:00<00:00, 39489.20it/s]    
PASS 音频 WAV 200 且有方法名    
PASS 音频结果已落库（report/chain）    
PASS 音频报告可取回    
PASS 文本重复段检出    
PASS 文本结果已落库    
    
Loading weights:   0%|          | 0/200 [00:00<?, ?it/s]    
Loading weights:  10%|█         | 20/200 [00:00<00:00, 198.31it/s]    
Loading weights:  21%|██        | 42/200 [00:00<00:00, 207.34it/s]    
Loading weights:  32%|███▎      | 65/200 [00:00<00:00, 210.28it/s]    
Loading weights: 100%|██████████| 200/200 [00:00<00:00, 492.42it/s]    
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

    
✔ 路由表恰好 39 条且与方案 4.2 期望表逐条一致 (3.3567ms)    
✔ 每条路由字段完整，kind 仅取 5 种合法值 (0.3425ms)    
✔ match 解析 /v1/task/:id 并映射为 /internal/task/:id (0.3781ms)    
✔ match 解析 /v1/report/:id（format 查询串不影响匹配） (0.2503ms)    
✔ match 解析 /evidence/:task/:file 两段参数（静态证据代理） (0.2808ms)    
✔ 参数值做 URI 编码，避免注入路径分隔符 (0.1127ms)    
✔ 四模态检测全部转 internal（2026-11-29 起 audio/text 不再恒 501） (0.3128ms)    
✔ 未知 /v1/* 路径为 404 not_found (0.3375ms)    
✔ 方法不匹配时同样 404（不返回 405，符号表无 method_not_allowed） (0.2522ms)    
✔ match 支持大小写方法名、重复斜杠与尾斜杠归一 (0.1484ms)    
✔ 路由表只读，外部无法篡改 (1.4242ms)    
✔ isApiPath 只覆盖 /v1 前缀 (0.0956ms)    
✔ buildError 统一错误体：code=HTTP 状态、message 符号名、request_id、data=null (0.3853ms)    
✔ sendError 输出 JSON 错误体并带 X-Request-Id (0.221ms)    
✔ checkContentLength：超过上限 413，等于上限与缺失/非法不拦 (0.1428ms)    
✔ guardPath 拦截 .. / %2e%2e / 反斜杠 / NUL 字节（400 path_traversal） (0.1428ms)    
✔ guardPath 放行合法路径并做规范化（合并斜杠/去尾斜杠/保留查询串外的路径） (0.1197ms)    
✔ 令牌桶：burst=20 放行 20 次，第 21 次拒绝并给出 retry_after (0.1821ms)    
✔ 令牌桶：按 DG_RATE_PER_MIN 匀速补充（60/min -> 每秒 1 个） (0.0852ms)    
✔ 令牌桶：不同 key 互相独立，补充不超过容量上限 (0.0713ms)    
✔ clientKey 优先 api key 并只保留哈希前缀（不落明文） (0.6455ms)    
✔ readBody：正常读完返回 Buffer (2.1704ms)    
✔ readBody：超过上限立即返回 413（不把超大体收进内存） (0.4713ms)    
✔ 身份头不在转发白名单 (0.1171ms)    
✔ pickForwardHeaders 丢弃客户端伪造的身份头 (0.1963ms)    
✔ 内部令牌只由网关注入，客户端同名头被覆盖 (0.0929ms)    
✔ 转发头白名单仍是 5 项且不含配额捷径 (0.0519ms)    
✔ /v1/detect/* 仍全部走 internal（Phase B 后路由数 39，新增异步单图/报告列表/证据包/治理面） (0.4429ms)    
✔ 治理面路由走直通代理（operator 鉴权在 Flask） (0.1988ms)    
✔ dev 默认配置通过门禁 (0.119ms)    
✔ 非法 DG_ENV 直接失败（G-01） (0.0788ms)    
✔ prod 默认开发令牌失败（G-02） (0.0478ms)    
✔ prod 未显式设置内部令牌失败（G-02） (0.0844ms)    
✔ prod 未显式设置推理地址失败（G-03） (0.0528ms)    
✔ 多实例限流按副本数折算（ceil(limit/instances)） (0.073ms)    
✔ prod 安全配置通过 (0.0721ms)    
✔ render 输出 # HELP / # TYPE / 标签与计数 (0.248ms)    
✔ 标签值转义且不含 tenant/api_key 维度 (0.0776ms)    
✔ reset 清空计数 (0.0929ms)    
✔ GET / 返回 dist/index.html (21.5632ms)    
✔ hash 资源带 immutable 长缓存 (1.3865ms)    
✔ 前端路由（无扩展名）回 SPA 入口 (1.9685ms)    
✔ 缺失的带扩展名文件不掩盖 404 (1.0426ms)    
✔ /v1 业务路径不被静态层接管（仍是 not_found） (0.8099ms)    
✔ 非 GET/HEAD 不托管静态 (0.7037ms)    
✔ 保留前缀判定：/healthz、/evidence/ 不进静态层 (0.1113ms)    
✔ dist 目录不存在时静态层关闭 (0.1166ms)    
ℹ tests 47    
ℹ suites 0    
ℹ pass 47    
ℹ fail 0    
ℹ cancelled 0    
ℹ skipped 0    
ℹ todo 0    
ℹ duration_ms 188.3913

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
Tp_D_CRN_M_N_pla00035_pla00033_10997.jpg f1= 0.08855901951451689 iou= 0.046331024822970975 pairs= 13 clusters= 1 area= 0.6468 ms= 521.7    
Tp_D_CRN_S_N_nat00033_cha00086_11502.jpg f1= 0.0 iou= 0.0 pairs= 4 clusters= 0 area= 0.0 ms= 432.2    
Tp_S_NNN_S_O_pla00077_pla00077_11212.jpg f1= 0.0024344837462408706 iou= 0.0012187253566563912 pairs= 18 clusters= 2 area= 0.0932 ms= 525.9    
Tp_S_NRN_S_N_pla00005_pla00005_10937.jpg f1= 0.0 iou= 0.0 pairs= 10 clusters= 1 area= 0.0095 ms= 555.1    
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
entry=assets/index-B3HGOXz9.js    
assets files=16    
same-origin=yes (相对路径 /v1)    
结果：PASS（web/dist 可同源托管）

## 10 schema readiness (14 tables, V1-V7 applied)

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/check_schema.py

    EXIT: 0

    
结果：OK（迁移 7 个，表 14 张）

## 10b evidence ledger audit (roots/signature/subtree snapshots)

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/check_ledger.py

    EXIT: 0

    
ledger: heads=9 checked=[32, 67, 100, 133, 167, 203, 238, 270, 308] problems=0 warnings=0    
PASS check_ledger

## 10c WORM drill (SKIP when store.worm=false)

    CMD: D:\work\dg-fix-p0\.venv\Scripts\python.exe scripts/check_worm.py

    EXIT: 0

    
worm: driver=local enabled=False    
SKIP drill (store.worm=false)    
PASS check_worm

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
CONCURRENCY_LATENCY wall_ms=2880 p50=1918 p95=2691 (后端以服务端 /healthz 为准，非固定 stub)    
    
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
