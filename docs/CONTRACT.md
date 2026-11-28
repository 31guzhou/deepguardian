# DG 实现契约（所有子任务必须逐条遵守）

本文是 DG 目录内代码的唯一接口约定。凡与 _技术梳理/41_B线与A线代码补齐技术方案.md
冲突处，以方案文档为准（本文只是把方案落成可编码的签名）。**禁止改动**：
- D:\\all\\2-DG\\ImageTampering 与 D:\\all\\2-DG\\app 下的任何文件
- _技术梳理、_梳理输出 下任何已有 MD
- DG 内不属于自己写入范围的文件

## 1. 目录归属（写入范围）

    D:/DG/
      config/                 [lead] 已完成
      docs/                   [lead] CONTRACT.md / DEPLOY.md
      inference/
        requirements.txt      [D]
        app.py wsgi.py        [D] Flask 入口
        worker.py             [D] 队列消费
        dgcommon/             [lead] config/types/errors/response/logging/imaging
        arbiter/              [lead] A1-A5
        metrics/              [lead] 指标封装
        channels/deep.py      [B] 深度通道 + 注册表
        channels/registry.py  [B]
        channels/traditional/ [A] T1-T6
        assets/legacy.py      [B] 现行资产桥（import 原仓库，不复制）
        evidence/             [B] 六件套渲染 + 保存 + boxes
        store/                [C] MySQL/Redis/MinIO + 内存兜底 + 7 表 SQL
        auth/                 [C] api_key/JWT/配额/限流
        api/                  [D] legacy/v1/internal/health 路由
        orchestrator/         [D] 模态路由 + 场景配置 + pipeline
        tests/                各包作者写自己模块的 test_*.py（unittest）
      gateway/                [E] Express 网关
      bench/                  [F] 三脚本 + RESULTS.md + results/
      web/                    [F] 4 组件 + 页面接真补丁 + 说明

## 2. 环境与依赖纪律

- Python 3.12；本机已有 numpy、PyYAML、Pillow；**没有** cv2、torch、flask、pymysql、redis、minio、pytest。
- 因此：torch/cv2/flask/pymysql/redis/minio **一律在函数内部延迟 import**，模块顶层只允许
  numpy / 标准库 / dgcommon / 本包纯 Python 模块。验收会执行
  "python -c import 每个模块"，顶层 import 重依赖即失败。
- 测试统一用标准库 unittest（pytest 兼容写法也可，但必须能用
  python -m unittest discover -s inference/tests -t . 跑通）。缺 cv2/torch 的用例
  用 unittest.skipUnless(...) 并在结果里标注"待核查"。
- 不得编造数值：任何指标、耗时、准确率若未实跑，写 None 或字符串 "待核查"，
  并在输出/文档中显式标注。不得把方案里的示例数字（如 0.941、1165ms）当实测值。

## 3. 数据结构（dgcommon/types.py，已定稿）

MatchPair 字段：pair_id, layer, src_xy, dst_xy, dist, ratio, tendency_bits,
n_hits, sparsity_count, cluster_id, inlier, zncc, zncc_side, src_scale, dst_scale
（后两者为 E01 ξ=20 可疑区半径用的关键点尺度，无 SIFT 时为 None）。
Cluster 字段：cluster_id, pair_ids, affine[6]=[a,b,tx,c,d,ty], bbox=[x,y,w,h] 像素,
mask_area, area_ratio, zncc_side, merged_from, fallback, dropped, inlier_count, zncc_peak。
DeepEvidence：soft(float32[H][W] 0-1), deep_mask(uint8 0/255), peak, pixel_cov_deep,
max_score, is_tampered, confidence, device, degraded, aspect_preserved, color_converted,
timings, notes, images{name:ndarray}, model_ver, shape。
TraditionalEvidence：pairs, clusters, pair_count, cluster_count, cluster_area_ratio,
match_density, trad_mask(uint8 HxW，簇索引 0-7；当前实现写索引图，前端按索引叠层，不做彩色渲染),
status(ok/insufficient/failed),
fallback, insufficient_keypoints, timings, notes, keypoint_count, pair_count_raw,
pixel_total, image_shape。
ArbiterResult：s1,s2,divergence,w,stage,branch,need_review,p_final(float32),final_mask(bool),
tampered_ratio,is_tampered,confidence,verdict,rationale,degraded,degraded_reason,operator,
decision,timings,extras。

图像约定：内部一律 BGR uint8（沿用 cv2 习惯）；证据落盘前转 RGB 再写 PNG。
坐标约定：全部原图坐标系（T1 内部缩放后必须回投）。

## 4. 模块函数签名（必须逐字一致）

### 4.1 channels/deep.py  [B]
    class DeepChannel:
        available: bool
        device: str            # "cuda" | "cpu"
        warmup_ms: float
        model_ver: dict        # {"mvssnet": "<sha256 前8位>", "resfcn": "..."}
        def infer(self, image_bgr: np.ndarray) -> DeepEvidence

    def build_channel(cfg) -> DeepChannel      # 加载权重 + 预热，失败抛 DGError("detector_unavailable")
    def get_channel(cfg=None) -> DeepChannel   # 进程内单例
    def reset_channel() -> None                # 测试用
    def health() -> dict                       # {"available": bool, "device": str, "warmup_ms": float, "model_ver": {...}, "detail": str}

要求：0.7/0.3 融合、单次 resize 回投、peak=max(soft)、pixel_cov_deep=mean(deep_mask>0)、
max_score=peak、is_tampered=(peak>=0.5 and pixel_cov>=0.001)、confidence 映射按 3.1.1；
CUDA OOM 降级 CPU 并标 degraded；aspect_preserved=false 写入 notes；
timings 含 pre/deep 两键；images 至少含 deep_mask/deep_heatmap/deep_overlay（可调 evidence 模块）。

### 4.2 channels/registry.py  [B]
    def status() -> dict      # 各通道就绪情况，供 /healthz 与 capabilities

### 4.3 channels/traditional/__init__.py  [A]
    def analyze(image_bgr: np.ndarray, cfg, timings: dict | None = None) -> TraditionalEvidence
    # 六环节全部内部实现；异常内部捕获，返回 status="failed" 的 TraditionalEvidence，不向上抛

子模块：sift.py(T1) g2nn.py(T2) tendency.py(T3) spectral.py(T4) ransac.py(T5)
zncc.py(T5) evidence.py(T6 掩膜/线图/pair_count/cluster_area_ratio)
tests/test_traditional.py

### 4.4 evidence/render.py  [B]
    def compose(original_bgr, deep: DeepEvidence, trad: TraditionalEvidence | None,
                p_final, cfg) -> dict[str, np.ndarray]
    # 键固定：original, deep_mask, deep_heatmap, deep_overlay, trad_mask, trad_lines
    # 每张图尺寸 == 原图 (H,W)；无传统通道时不返回 trad_* 键
    def heatmap(soft, cfg) -> np.ndarray
    def overlay(original_bgr, mask, cfg) -> np.ndarray

### 4.5 evidence/boxes.py  [B]
    def boxes_from_mask(mask_bool, cfg) -> list[dict]   # [{x,y,w,h,score}] 归一化 0-1
    # min_area_ratio=cfg evidence.box_min_area_ratio, max=cfg evidence.box_max

### 4.6 evidence/store.py  [B]
    def save(task_id, images: dict, cfg) -> dict[str, dict]
    # 写 <data_dir>/evidence/<task_id>/<name>.png，返回 {name: {url, w, h, bytes, sha256}}
    # url 形如 /evidence/<task_id>/<name>.png（网关静态代理）

### 4.7 assets/legacy.py  [B]
    def legacy_root(cfg) -> Path              # 解析并校验，缺失抛 DGError("detector_unavailable")
    def add_to_sys_path(cfg) -> Path          # sys.path 前置原仓库根
    def import_legacy(module: str, cfg)      # "models.mvssnet" / "models.resfcn" / "common.tools"
    def weight_path(cfg, name: str) -> Path   # pre_model/mvssnet_casia.pt 等，含 sha256 计算
    def check_assets(cfg) -> dict             # 1.57GB 四权重是否存在及大小，逐项给 ok/缺失
    # 不复制、不修改原仓库；只读访问

### 4.8 store/repo.py  [C]
    class Repo: 统一接口，MemoryRepo 与 MySQLRepo 同签名
        create_tenant(name, plan) -> dict
        ensure_default_tenant(tenant_id, key)   # 开发用，幂等
        create_key(tenant_id, role, quota) -> (dict, plaintext_key)
        find_key(prefix) -> dict | None ; get_key(api_key_id) -> dict | None
        list_keys(tenant_id) -> list
        create_task(task_row) -> dict ; update_task(task_id, **fields) ; get_task(task_id)
        list_tasks(tenant_id, limit, status=None) -> list
        create_report(row) -> dict ; get_report(report_id) ; get_report_by_task(task_id)
        add_evidence_files(task_id, items) ; list_evidence(task_id)
        add_objection(row) -> dict ; list_objections(report_id)
        audit(entry) ; list_audit(tenant_id, limit) ; stats(tenant_id, days) -> dict
        health() -> dict   # {"driver": "mysql"|"memory", "ok": bool, "detail": str}
    def get_repo(cfg=None) -> Repo   # 进程内单例；MySQL 不可用且 local_fallback 时返回 MemoryRepo 并标 degraded

### 4.9 store/redis_store.py  [C]
    class Cache: 六键语义（dg:quota / dg:q:task / dg:res / dg:cb:retry / dg:lock:gpu / dg:rl）
        quota_get/incr(tenant, n) ; enqueue_task(task_id) ; dequeue_task(timeout) ; cache_get/set(key, val, ttl)
        callback_schedule(batch_id, when_ts) ; callback_due(now_ts) ; gpu_lock()/unlock() ; rate_hit(key, limit, window)
    def get_cache(cfg=None) -> Cache   # Redis 不可用时回退 MemoryCache（不阻塞主流程），health() 标明
    # 接线状态（2026-11-29 补齐；开关均在 config/config.yaml）：
    #   dg:res       -> app.result_cache_enabled（默认 false；同租户+同图+同 scene+同 model_ver 复用报告）
    #   dg:cb:retry  -> app.callback_retry_enabled（默认 true；worker.pump_callbacks 按 1s/10s/60s 续投）
    #   dg:lock:gpu  -> deep.cross_process_lock（默认 false；需 Redis，抢不到锁降级深度通道）

### 4.10 auth/  [C]
    keys.py: hash_key(plain) -> sha256hex ; generate_key() -> ("dgk_"+32hex, prefix, hash)
    jwt_auth.py: issue_jwt(sub, secret, ttl_hours) ; verify_jwt(token, secret) -> dict ; decode_bearer(header)
    guard.py: AuthContext dataclass(tenant_id, api_key_id, role, key_prefix)
             authenticate(headers, repo, cfg) -> AuthContext  # 先 X-Api-Key 再 Bearer
             require_role(ctx, "admin") -> None  # 越权抛 DGError("forbidden")
    quota.py: check_and_incr(cache, repo, ctx, cfg) -> dict  # 超额抛 DGError("quota_exceeded") + retry_after
              # 降级（Phase B）：多实例无共享存储/计数异常 -> fail-open，dict.degraded=quota_unavailable
              #                 限流后端异常 -> 本地分钟桶，limit 按 instances 折算
    dgcommon/config.py: instance_count(cfg) / requires_shared(cfg) / shared_store_error(cfg, cache, repo)

### 4.11 orchestrator/pipeline.py  [D]
    def run_single(image_bytes: bytes, filename: str, tenant_id: str, api_key_id: str | None,
                   scene: str, repo, cache, cfg, request_id: str) -> dict   # 完整 data 段（4.12）
    def run_batch(files: list[bytes], filenames, tenant_id, api_key_id, scene, callback_url,
                  repo, cache, cfg, request_id) -> dict  # {batch_id, task_ids, callback_registered}
    def build_legacy_response(seg_url: str, backend: str, timings: dict) -> dict   # /upload 兼容：{"url": ...}
    # pipeline 负责：sha256 -> 解码校验 -> 深/传统两通道（传统在线程池）-> 仲裁 -> 证据 -> 落库 -> 组响应

### 4.12 路由 [D]
    app.py: create_app(cfg=None) -> Flask app；注册 legacy + /v1 + /internal + /healthz + /evidence
    main() 支持 --check-assets（资产门，缺资产 exit 2）；app.fail_fast_assets=true 时启动期同样阻断
    /healthz：app.health_strict=false 恒 200（status 字段区分），true 时降级 503
    api/legacy.py: /upload /uploads/<path:filename> /detect /test /upload_pro（原四路由行为逐字保留）
    api/v1.py: 对外 REST（经网关转发，也支持直连；鉴权只认 X-Api-Key 或 Authorization: Bearer，不认 X-Internal-Token）
    api/health.py: /healthz 存活恒 200；/readyz 就绪（store/cache/channels/资产/prod_checks），未就绪 503
    api/internal.py: /internal/detect/image|batch|video|audio|text|deepfake|task/<id>|report/<id>|capabilities
    api/access.py（2026-11-29 Phase C）：任务/报告可见性统一入口——
      visible_task/visible_report：不存在 404（孤儿报告也按不存在），跨租户 403，admin 跨租户放行；
      v1 的任务/报告/异议与 internal 的任务/报告全部走它，不再就地手工比较 tenant_id。
    api/health.py: /healthz 聚合 deep/store/cache/legacy 状态
    worker.py: BRPOP 队列 -> 执行任务 -> 写状态 -> 回调（HMAC-SHA256）

### 4.13 gateway  [E]
    Express 4 + multer 暂存 + http-proxy 转发；端口 8080；对 /upload_pro 等旧路由直通；
    网关只做体积上限（413）、路径穿越（400）、每 key 令牌桶（429）与代理转发；
    api_key/JWT 校验与月度配额在 Flask 单点执行（deps.authenticate/quota），避免双份扣减；
    身份边界（P0-0）：转发白名单仅 Content-Type/Content-Length/X-Api-Key/Authorization/X-Request-Id；
    X-Tenant-Id/X-Api-Key-Id/X-DG-Quota-Consumed 只能由网关内部派生，客户端自填一律剥离；
    Flask /internal 一律就地认证，若仍带 X-Tenant-Id 必须与认证租户一致（否则 403）；/evidence 走静态代理；
    包内 npm test 用 node --test（node 24 自带），不依赖外网安装依赖时仍要能
    "node --check" 全部源码通过。

### 4.14 bench  [F]
    eval_channels.py / scan_arbiter.py / synthetic.py：
    参数 --config/--out/--limit；无 cv2/torch 时打印"待核查：缺少 cv2/torch"并以退出码 0 结束
    （不伪造 CSV）；有依赖时逐图写 CSV 列见方案 7.2 第 7 条。
    RESULTS.md 只追加，首行写"暂无实测数据（待核查）"。

### 4.15 web  [F]
    web/src/components/{EvidenceGrid,ImageLayer,BoxOverlay,MetricPanel}.tsx
    web/src/services/api.ts（VITE_API_BASE_URL + X-Api-Key + 统一错误；detectImage/Batch/Video/Audio/
      Text/Deepfake 六个检测方法）
    web/src/pages/ 下为"接真后的整页文件"（从原仓库复制后改，仅放 D:/DG/web，不改原仓库）
    web/README.md 写：如何把 D:/DG/web/src 覆盖回 app 仓库（逐文件清单）
    web/scripts/verify_no_fake.mjs 校验：检测路径 Math.random=0、[98.5, 1.2, 0.3]=0、
    api.deepguardian.com=0、四模态 501 文案=0、自由检测页假历史=0。node 可直接跑。

### 4.16 agents/ 与 api/multimodal.py  [A，2026-11-29 新增]
    agents.analyze(content_type: str, payload, cfg) -> dict
        # content_type: video | audio | text | deepfake（image 仍走 pipeline.run_single）
        # payload: video/audio/deepfake = {bytes, filename, scene?}；text = str
    agents.video.detect(payload, cfg) -> dict       # 1fps 最多 6 帧，逐帧 pipeline.analyze_image(save_evidence=False)
    agents.audio.detect(payload, cfg) -> dict       # WAV PCM；STFT 相似矩阵找重复段 + 能量突变找拼接
    agents.text.detect(text, cfg) -> dict           # 字符 n-gram 远端重复片段
    agents.deepfake.detect(payload, cfg) -> dict    # 肤色人脸候选 + 高通/块效应/色度高取证
    api/multimodal.parse(content_type: str) -> dict   # 扩展名/体积/文本长度校验；/v1 与 /internal 共用
    pipeline.run_multimodal(content_type, payload, filename, blob, tenant_id, api_key_id,
                            scene, repo, cfg) -> dict
        # 建 task（content_type=模态）-> agents.analyze -> 写 report/chain/evidence_file(kind=upload)
        # data 段与 §6 同形；非图像模态 s1/s2/divergence/w=0、stage=not_applicable；
        # 接口调用返回 persisted=true、report_id、report_sha256；存证链 3 步 ingest->detect->report；
        # metrics.calibrated=false，方法名在 metrics.method。
        # 直接调 agents.analyze 仍是 persisted=false（智能体本身不落库）。
        # 阈值与帧抽样参数未标定，见 docs/MULTIMODAL.md。

## 5. 错误与响应

成功 {"code":0,"message":"ok","request_id":uuid,"data":{...}}
失败 {"code":<HTTP 状态>,"message":"<符号名>","request_id":uuid,"data":null,"details":{...}}
符号名固定 15 个（见 dgcommon/errors.py ERROR_SPEC）：invalid_request invalid_image
image_too_large unsupported_media payload_too_large batch_too_large unauthorized
forbidden not_found not_implemented quota_exceeded rate_limited detector_unavailable
internal_error path_traversal。

## 6. /v1/detect/image data 段（4.12 逐字段）

    task_id, batch_id, content_type="image", scene, status="done",
    result="fake|real|suspicious|undetermined", verdict 同 result,
    is_tampered bool, confidence 0-100 一位小数, tampered_ratio 6 位,
    max_score, metrics{calibrated,device,s1,s2,divergence,w,stage,branch,need_review,
    pair_count,cluster_count,cluster_area_ratio,pixel_cov_deep,peak,...},
    evidence{images{6 键:{url,w,h}}, boxes[], timings{pre_ms,deep_ms,trad_ms,arb_ms,evi_ms,total_ms}},
    rationale[], report_id, created_at ISO8601+08:00, agents[],
    traditional{status,pair_count,cluster_count,fallback,trend_mode,keypoint_count},
    degraded, degraded_reason
无 compatibility 段；/upload 仍只回 {"url": ...}（§4.11），/upload_pro 与 /v1 直接返回本节的 data 段。
结果缓存 dg:res 命中时，data 为首次生成该报告的完整内容并多一个 "cached": true，task_id/report_id 指向首次任务。

## 7. 启动与验证（lead 负责）

    python -m compileall D:/DG/inference
    python -m unittest discover -s D:/DG/inference/tests -t DG
    python D:/DG/scripts/smoke.py            # 无 torch/cv2 时走 stub，验证路由与 JSON
    node --check D:/DG/gateway/src/*.js
    node D:/DG/web/scripts/verify_no_fake.mjs

## 8. 子任务交付格式

完成后回报：文件清单（路径 + 行数 + 一句话职责）、契约偏差（若有，写明原因）、
未实跑项与"待核查"清单、自测命令与结果。

## 9. stub 后端（仅联调，必须标待核查）

交付时本机无 torch（cv2 已在后期安装，真实传统通道可跑），为让 api、pipeline、前端联调可跑通，两个通道各留一个 stub：

- deep.backend = auto | torch | stub。auto：torch 可用走 torch；不可用且 allow_stub=true 走 stub；
  否则 available=false，infer 抛 DGError("detector_unavailable")。
- traditional.backend = auto | cv2 | stub。规则同上。
- stub 输出必须：①确定性（同一输入两次完全一致）；②notes 里写 "stub_backend=true, 非真实推理（待核查）"；
  ③deep.peak/pixel_cov_deep 与 soft 自洽；④traditional.pairs/clusters 自洽（pair_count 与
  pairs 长度一致，trad_mask 与 clusters 的 area_ratio 一致）。
- 对外响应 evidence/metrics 里带 backend 字段（"torch"/"stub"），报告页与 README 明确说明。

### 9.1 传统通道内部拆分（便于无 cv2 测试）

    sift.py      extract(image_bgr, cfg, work_w=None) -> (keypoints, scale)   # 需 cv2
                 bin_layers(gray, kps, levels) -> None                       # 纯 numpy
    g2nn.py      knn_pairs(descriptors, k, cfg) -> list[(i,j,dist,ratio)]    # 纯 numpy（暴力 kNN）
                 select_g2nn(seq, r_ratio, exclude_self=True) -> list[int]
    tendency.py  affine_hypotheses(pairs, k, rng) / build_bits(...) / filter(...)
    spectral.py  similarity(pairs, sigma) / cluster(pairs, cfg) / merge_clusters(...)
    ransac.py    estimate(cluster, pairs) → affine/inliers（需 cv2，可 numpy 兜底 DLT）
    zncc.py      window_ncc(src, dst, affine, ...) 需 cv2；score_cluster 纯 numpy 可测
    evidence.py  render_mask(clusters, shape) / render_lines(original, pairs, clusters)
                 pure numpy/cv2 lazy
- 任何 cv2 缺失只影响"提取/渲染"细节，纯几何函数必须可测。

