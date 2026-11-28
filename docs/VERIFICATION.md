# DG verification record (auto-generated)

Generated at: 2026-11-29 05:07:55
Python: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe
Node: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe

## 1 compileall

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe -m compileall -q inference scripts bench

    EXIT: 0

    


## 2 unittest (arbiter/metrics/channels/evidence/store/auth/api)

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe -m unittest discover -s inference/tests -t .

    EXIT: 0

    
python.exe : ........C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\unittest\case.py:589:    
 ResourceWarning: unclosed file <_io.BufferedReader name='D:\\all\\2-DG\\ImageTampering\\ImageTampering\\static/detect.    
html'>    
At D:\DG\scripts\verify_all.ps1:24 char:10    
+   $out = & $cmd @argList 2>&1 | Out-String    
+          ~~~~~~~~~~~~~~~~~~~~    
    + CategoryInfo          : NotSpecified: (........C:\User...c/detect.html'>:String) [], RemoteException    
    + FullyQualifiedErrorId : NativeCommandError    
     
  if method() is not None:    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
..C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\unittest\case.py:589: ResourceWarning: u    
nclosed file <_io.BufferedReader name='C:\\Users\\admin\\AppData\\Local\\Temp\\dg-test-td9yb9v8\\uploads/seg_a.png'>    
  if method() is not None:    
ResourceWarning: Enable tracemalloc to get the object allocation traceback    
2026-11-29 05:07:58,128 WARNING dg.callback callback failed url=https://example.com/hook error=boom    
2026-11-29 05:07:58,653 WARNING dg.pipeline gpu_lock busy (30.0s 超时)，深度通道降级    
.......................................................................................................................    
............................s.....s.................................    
----------------------------------------------------------------------    
Ran 197 tests in 3.339s    
    
OK (skipped=2)

## 2b bench unit tests

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe -m unittest discover -s bench/tests -t .

    EXIT: 0

    
python.exe : .......sss.....    
At D:\DG\scripts\verify_all.ps1:24 char:10    
+   $out = & $cmd @argList 2>&1 | Out-String    
+          ~~~~~~~~~~~~~~~~~~~~    
    + CategoryInfo          : NotSpecified: (.......sss.....:String) [], RemoteException    
    + FullyQualifiedErrorId : NativeCommandError    
     
----------------------------------------------------------------------    
Ran 15 tests in 0.211s    
    
OK (skipped=3)    
待核查：测试    
已写出 C:\Users\admin\AppData\Local\Temp\dg-stage-qfbqghgk\scan.json（status=待核查，rows=[]，无指标数值）

## 3 contract smoke (stub backend)

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe scripts/smoke.py

    EXIT: 0

    
PASS /test 原契约    
PASS /healthz 可用    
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

    
✔ 路由表恰好 27 条且与方案 4.2 期望表逐条一致 (4.7597ms)    
✔ 每条路由字段完整，kind 仅取 5 种合法值 (0.2162ms)    
✔ match 解析 /v1/task/:id 并映射为 /internal/task/:id (0.3073ms)    
✔ match 解析 /v1/report/:id（format 查询串不影响匹配） (0.1892ms)    
✔ match 解析 /evidence/:task/:file 两段参数（静态证据代理） (0.7281ms)    
✔ 参数值做 URI 编码，避免注入路径分隔符 (0.1214ms)    
✔ 四模态检测全部转 internal（2026-11-29 起 audio/text 不再恒 501） (0.2563ms)    
✔ 未知 /v1/* 路径为 404 not_found (0.2051ms)    
✔ 方法不匹配时同样 404（不返回 405，符号表无 method_not_allowed） (0.1484ms)    
✔ match 支持大小写方法名、重复斜杠与尾斜杠归一 (0.2129ms)    
✔ 路由表只读，外部无法篡改 (1.9325ms)    
✔ isApiPath 只覆盖 /v1 前缀 (0.1454ms)    
✔ buildError 统一错误体：code=HTTP 状态、message 符号名、request_id、data=null (0.3274ms)    
✔ sendError 输出 JSON 错误体并带 X-Request-Id (0.2133ms)    
✔ checkContentLength：超过上限 413，等于上限与缺失/非法不拦 (0.1292ms)    
✔ guardPath 拦截 .. / %2e%2e / 反斜杠 / NUL 字节（400 path_traversal） (0.1576ms)    
✔ guardPath 放行合法路径并做规范化（合并斜杠/去尾斜杠/保留查询串外的路径） (0.1115ms)    
✔ 令牌桶：burst=20 放行 20 次，第 21 次拒绝并给出 retry_after (0.1781ms)    
✔ 令牌桶：按 DG_RATE_PER_MIN 匀速补充（60/min -> 每秒 1 个） (0.0906ms)    
✔ 令牌桶：不同 key 互相独立，补充不超过容量上限 (0.067ms)    
✔ clientKey 优先 api key 并只保留哈希前缀（不落明文） (0.4259ms)    
✔ readBody：正常读完返回 Buffer (1.6741ms)    
✔ readBody：超过上限立即返回 413（不把超大体收进内存） (0.3077ms)    
ℹ tests 23    
ℹ suites 0    
ℹ pass 23    
ℹ fail 0    
ℹ cancelled 0    
ℹ skipped 0    
ℹ todo 0    
ℹ duration_ms 97.4582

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

    CMD: C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe scripts/measure_trad_baseline.py

    EXIT: 0

    
traditional backend: {"backend": "cv2", "available": true, "backend_setting": "auto", "cv2": true, "allow_stub": false, "enabled": true, "timing_keys": ["sift", "match", "tendency", "spectral", "ransac", "zncc"], "detail"    
Tp_D_CRN_M_N_pla00035_pla00033_10997.jpg f1= 0.09001418813170096 iou= 0.04712819727370195 pairs= 11 clusters= 1 area= 0.6584 ms= 192.5    
Tp_D_CRN_S_N_nat00033_cha00086_11502.jpg f1= 0.3022344593879064 iou= 0.1780189620758483 pairs= 3 clusters= 1 area= 0.1598 ms= 93.9    
Tp_S_NNN_S_O_pla00077_pla00077_11212.jpg f1= 0.0 iou= 0.0 pairs= 2 clusters= 1 area= 0.0011 ms= 183.5    
Tp_S_NRN_S_N_pla00005_pla00005_10937.jpg f1= 0.0 iou= 0.0 pairs= 0 clusters= 0 area= 0.0 ms= 117.1    
written D:\DG\bench\results\trad_baseline_real_cv2.csv 4 rows    
macro_f1 0.098062 n 4

## Pending verification (not measurable on this machine)

- real MVSS-Net+ResFCN forward, 8GB GPU serialization, P50/P95: no torch/CUDA here
- SIFT/G2NN/spectral/RANSAC/ZNCC real path: cv2 installed, real run recorded in bench/RESULTS.md
- MySQL/Redis/MinIO persistence: no services here, memory fallback verified only
- real Express 4 runtime, frontend tsc/vite build: no npm registry here
- three-channel 4-GT recompute (deep_only/fused): needs torch; trad_only real baseline recorded
- multimodal audio/video/text/deepfake: synthetic-data contract tests pass; external-dataset calibration NOT done
- multimodal external calibration (labeled sets): NOT done; thresholds stay pending
- multimodal task/report persistence + frontend wiring: implemented; smoke 40/40 + no-fake 9/9; tsc/vite/browser still pending
- MinIO two-bucket wiring: store/objects.py unit-tested only; pipeline still uses local dirs (no MinIO service here)
