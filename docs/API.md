# DG 接口文档（对应方案 4.4 / 4.12）

> 两版"六类接口"清单（A18 2.4.3 与 A23 2.3）取并集，逐条标实现状态；不引用不存在的 api.deepguardian.com。
> 所有响应为统一包裹：成功 {code:0,message:"ok",request_id,data}；失败 {code:<HTTP 状态>,message:<符号名>,request_id,data:null,details}。

## 1. 现行资产路由（P0，行为不变，无鉴权）

### POST /upload
- 表单：file（必填）、type（image|video，默认 image）
- 返回：{"url": "/uploads/seg_<stem>.png"}（**仅此一个字段**，现行契约）
- 单文件上限：500 MB（MAX_CONTENT_LENGTH）；扩展名 jpg/jpeg/png/bmp
- 视频返回 400；异常返回 {"error": "..."}（沿用原风格）

### GET /uploads/<filename>
直出上传目录文件（含 seg_*.png）。

### GET /detect
原 static/detect.html（只读取自原仓库；缺失则 404 JSON）。

### GET /test
{"message": "后端运行正常"}（逐字保留）。

## 2. B 线单请求双通道

### POST /upload_pro（X-Api-Key 可选）
- 表单：file、scene（free|judicial|financial|ticket）
- 返回 data 同 §4.12：task_id/result/metrics/evidence（六件套）/rationale/traditional/deep
- 不落库、无 report_id；用于 B03 3.5 的演示动线

## 3. 对外 REST（网关 :8080 或 Flask :8081 直连）

| 方法 | 路径 | 鉴权 | 状态 | 说明 |
|---|---|---|---|---|
| POST | /v1/detect/image | X-Api-Key 或 Bearer | 已实现 | 单图同步；≤10 MB；响应带 `Deprecation`/`Sunset`/`Link`（后继端点 async）；`DG_FLAGS` 的 `async_default` 命中时改回 202 |
| POST | /v1/detect/image/async | 同上 | 已实现（架构补齐） | 202 + task_id + `Location: /v1/task/{id}` + `Retry-After: 1`；校验/落盘/建任务/入队后立即返回，检测由 worker 执行；支持 Idempotency-Key |
| POST | /v1/detect/batch | 同上 | 已实现 | ≤50 文件、总 ≤500 MB；202 + batch_id/task_ids |
| POST | /v1/detect/video | 同上 | 已实现（基线） | 1fps 最多 6 帧复用图像通道；X-14 未标定；已落库（task/report/链 3 步） |
| POST | /v1/detect/audio | 同上 | 已实现（基线） | 仅 WAV PCM；重复段/拼接启发式；未标定；已落库 |
| POST | /v1/detect/text | 同上 | 已实现（基线） | 重复段检测（复制粘贴型）；>10000 字符先 400；未标定；已落库 |
| POST | /v1/detect/deepfake | 同上 | 已实现（基线） | 肤色人脸候选 + 经典取证；无 deepfake 模型；未标定；已落库 |
| POST | /v1/detect/aigc | 同上 | 已实现（实验，只产证据） | AIGC 判据族证据端点（M3）：不跑仲裁/不建任务/不存证，只回判据证据；未标定判据 report_only，低分不等于真实 |
| GET | /v1/task/{task_id} | 同上 | 已实现 | 状态/耗时/metrics/evidence/report_id |
| GET | /v1/tasks | 同上 | 已实现 | 司法页任务列表（submitTime/completeTime 字段） |
| GET | /v1/report/{report_id}?format=json|html|pdf | 同上 | JSON/HTML 已实现，PDF 501 | 报告 + 存证链 |
| GET | /v1/reports?limit=&verdict= | 同上 | 已实现（P2） | 报告投影列表（不解析 report_json）；limit≤200 |
| GET | /v1/bundles/{task_id} | 同上 | 已实现（P1） | 证据包：manifest + leaf + Merkle 路径 + Ed25519 检查点 + 公钥（自包含，可离线复验；`pubkeys` 含 active+retired，轮换后旧包仍可验） |
| POST | /v1/bundles/{task_id}/verify | 同上 | 已实现（P1） | 在线复验 → {status: VERIFIED\|VERIFIED_WITH_WARNINGS\|FAILED, reasons[]}；离线用 `scripts/dg_verify.py` |
| GET | /v1/agent/capabilities | 同上 | 已实现 | 五模态均 implemented + maturity=baseline_uncalibrated；跨模态融合权重未给定 |
| POST | /v1/objection | 同上 | 已实现 | {report_id, contact_method, contact_info, reason} → 201 |
| GET | /v1/objections?report_id=&status=&limit= | 同上 | 已实现（2026-12-05） | 按租户异议列表（经 report→task 归属过滤）；参数均可选 |
| GET | /v1/objection/{objection_id} | 同上 | 已实现（2026-12-05） | 单条；跨租户 403、不存在 404 |
| POST | /v1/objection/{objection_id} | admin | 已实现（2026-12-05） | 处置 {status: processing\|completed, reply}；pending→processing→completed，completed 必须给 reply，非法流转 409 |
| POST | /v1/trace | 同上 | 已实现（2026-12-05，证据级） | multipart file → 来源线索（EXIF/XMP/AI 标记、C2PA 仅探测存在**未验签**）+ phash64 + 本租户同 sha/近似件；不判真伪 |
| POST | /v1/client-error | 无（匿名） | 已实现（2026-12-05） | 前端口径阻断/渲染 fallback 回报；`{kind, claim, path}` 各截断，只写固定字段 warning 日志，202，不落库 |
| GET | /v1/stats?range=30d | admin | 已实现 | series[]/success_rate/avg_latency_ms；无数据为空 |
| GET | /v1/logs?limit=100 | admin | 已实现 | 审计日志 |
| GET | /v1/keys | admin | 已实现 | 列表：api_key_id/key_prefix/role/quota_month/status/created_at |
| POST | /v1/keys | admin | 已实现 | 201；明文只回一次（服务端只存 sha256） |
| GET | /v1/keys/{id} | admin | 已实现（2026-11-29 补齐） | 单条安全字段，不返回 key_hash；未知 id 404 |
| POST | /v1/keys/{id} | admin | 已实现（2026-11-29 补齐） | 更新 status/role/quota_month；非法值 400 |
| DELETE | /v1/keys/{id} | admin | 已实现 | 置 status=disabled（不物理删除） |
| GET | /v1/admin/overview | operator | 已实现（2026-12-05 治理面） | 跨租户只读总览：租户/密钥/任务/outbox/事件队列/证据链头 |
| GET | /v1/admin/audit?tenant=&since=&limit= | operator | 已实现（2026-12-05 治理面） | 跨租户审计查询（时间倒序；tenant/since 可选，limit≤500） |
| POST | /v1/admin/replay/{task_id} | operator | 已实现（2026-12-05 检测重放） | 同输入重跑比对 → `{status: reproduced\|diverged\|inconclusive}`；200/409/202，结果记 audit_log(method=REPLAY) |
| POST | /v1/auth/login、/v1/auth/refresh | 无 | 已实现 | HS256 JWT，8 小时 |
| GET | /healthz | 无 | 已实现 | 存活：通道/存储/缓存/现行资产/prod_checks；恒 200 |
| GET | /readyz | 无 | 已实现（Phase B） | 就绪：store/cache/channels/资产/生产门禁；未就绪 503 |
| GET | /metrics | 无 | 已实现（Phase D，内网 8081） | 零依赖 Prometheus 文本；标签无 tenant/key，路径用模板 |
| GET | /evidence/{task_id}/{file} | 开发态公开/生产签名 | 已实现 | 六件套 PNG |

> **证据包与复验（P1）**：`bundle` 自包含，第三方只凭该 JSON 与公钥即可复验，不依赖库；
> 校验 leaf 哈希、Merkle 路径、checkpoint 大小、Ed25519 签名与 manifest 一致性。
> 离线命令：`python scripts/dg_verify.py bundle.json`（0=VERIFIED，2=FAILED）。

## 4. 内网接口（网关 → Flask，X-Internal-Token）

/internal/detect/image、/internal/detect/batch、/internal/detect/{video,audio,text,deepfake}、
/internal/task/{id}、/internal/report/{id}、/internal/capabilities、/internal/capabilities/raw。

## 5. 鉴权与配额

- X-Api-Key: dgk_ + 32 hex；服务端只存 sha256，展示 key_prefix 前 8 位。
- Authorization: Bearer <JWT>（sub=tenant_id，role=viewer/editor/operator/admin，8h）。
- operator 只用于 `/v1/admin/*`（跨租户只读审计/总览 + 按需重放），不能改密钥；改密钥仍需 admin。
- 角色序 viewer < editor < admin：viewer 只能读，editor 可检测，admin 可管密钥/看统计。
- 配额：api_key.quota_month（默认 10000），超限 429 + Retry-After。
- 限流：每 key 每分钟 60 次（可配），超限 429。
- 客户端身份头（X-Tenant-Id/X-Api-Key-Id）不参与鉴权：网关剥离，租户只由 key/JWT 验签结果派生；
  `X-DG-Quota-Consumed: 1` 只在带合法 X-Internal-Token 的内部调用中被承认（P0-0）。
- 租户隔离（Phase C）：`/v1/task`、`/v1/report`、`/v1/objection` 先判存在（不存在/孤儿报告 404），
  再判归属（跨租户 403，admin 可跨租户）；`/evidence` 在 public_evidence=0 时按 key 所属租户校验。

## 6. 错误码（16 个符号名）

| HTTP | message | 触发 |
|---|---|---|
| 400 | invalid_request | 缺字段/参数非法/路径穿越 |
| 401 | unauthorized | 无 key、key 错误、JWT 无效/过期 |
| 403 | forbidden | 角色越权、访问他人任务/报告 |
| 404 | not_found | 任务/报告/密钥/异议/路径不存在 |
| 409 | conflict | 异议状态非法流转（如已完成再转处理中、并发改动） |
| 413 | image_too_large | 图片 >10 MB 或尺寸 >8192/4000 万像素 |
| 413 | payload_too_large | 请求体 >500 MB |
| 415 | unsupported_media | 扩展名/媒体类型不支持 |
| 422 | invalid_image | 图像解码失败 |
| 422 | batch_too_large | 批量 >50 |
| 429 | quota_exceeded | 月度配额用尽 |
| 429 | rate_limited | 每分钟超过限流 |
| 500 | internal_error | 未捕获异常 |
| 501 | not_implemented | PDF 导出（X-16）/自定义算法上传（X-09）；四模态已实现 |
| 503 | detector_unavailable | 深度与传统两路均不可用；/readyz 未就绪同样 503 |
| 400 | path_traversal | 文件名含 .. 或路径分隔符 |

## 6.1 多模态响应差异（video/audio/text/deepfake）

- 与单图同形，额外保证：`persisted=true`、`report_id` 非空、`report_sha256`（64 hex）、
  `chain_json` 恰为 `ingest → detect → report` 三步（图像是四步，多一个 `arbiter`）；
- `metrics.method/backend` 给出方法名；`s1/s2/divergence/w=0`、`stage=not_applicable`（非图像无仲裁）；
- `evidence.images={}`；deepfake 有人脸候选框 `evidence.boxes`（归一化）；
- 请求字段：video/audio/deepfake 用 multipart `file`（+video 可选 `scene`）；text 用 JSON `{"text","scene?"}`；
- 报告可 `GET /v1/report/{report_id}?format=json|html`，任务可 `GET /v1/task/{task_id}` 取回。

## 6.2 CRAF 统一通道的附加字段（2026-11-29 起，向后兼容）

`craf.enabled=true` 且传统后端为 cv2 时，单图响应**新增**（旧字段一个不改）：

- `metrics.craf_mode`：`unified` | `legacy`（后者=今日两通路，行为不变）
- `metrics.craf_sources`：参与仲裁的源 `["dense","sparse","block"]` 的子集
- `metrics.craf_source_scores`：`{源: 证据分}`
- `metrics.craf_plan`：路由快照 `{kernels, dense, upscale, blocks, filters, weights_hint, reasons[{rule,why}]}`
- `craf`：`{plan, quality, sources, source_scores, sparse, dense, block, kernels[], evidence_graph{nodes,edges}}`
  - `quality`：编码史先验 `{q1[15], qf_est, double_compressed, blockiness, confidence, status}`
  - `kernels[]`：每个跑过的稀疏内核 `{kernel_id, status, pair_count, cluster_count, params_used, notes, timings}`（**含实参快照，可复现**）
  - `evidence_graph.nodes[]`：`{id, kind(quality|routing|kernel|evidence|verdict), label, value, source}`；`edges[]`：`{from,to,why}`

> 三通道证据源、条件项 Q 与 N 源仲裁的语义见 `docs/CRAF_DESIGN.md`；示例数值仍为示例，不是实测。

## 7. 单图响应示例（字段即契约，数值为示例）

    {
      "code": 0, "message": "ok", "request_id": "uuid",
      "data": {
        "task_id": "uuid", "batch_id": null, "content_type": "image", "scene": "free",
        "status": "done", "result": "fake", "verdict": "fake",
        "is_tampered": true, "confidence": 87.4, "tampered_ratio": 0.0312,
        "max_score": 0.941, "metrics": {"calibrated": false, "device": "cuda", "s1": 0.612,
        "s2": 0.284, "divergence": 0.328, "w": 0.416, "stage": "weighted_disagreement",
        "branch": "fusion_need_review", "need_review": true, "pair_count": 18,
        "cluster_count": 2, "cluster_area_ratio": 0.021, "pixel_cov_deep": 0.019, "peak": 0.941},
        "evidence": {"images": {"original": {"url": "/evidence/<task>/original.png", "w": 384, "h": 256}, "...": {}},
        "boxes": [{"x": 0.31, "y": 0.22, "w": 0.18, "h": 0.25, "score": 0.91}],
        "timings": {"pre_ms": 12, "deep_ms": 148, "trad_ms": 903, "arb_ms": 3, "evi_ms": 61, "total_ms": 1165}},
        "rationale": [{"code": "R-WEIGHT", "text": "匹配对 18 个，权重取 0.42（区间 0.15-0.80）", "inputs": {}}],
        "report_id": "uuid", "created_at": "2026-12-01T10:00:00+08:00", "agents": ["image"]
      }
    }
