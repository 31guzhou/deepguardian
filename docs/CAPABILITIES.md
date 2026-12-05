# DG 能力清单（Phase E：人工评审一次，scripts/audit_capabilities.py 自动校验挂载点）

判定只有三态：**mounted**（有路由/调用点且有测试）、**experimental**（代码存在但未接入主流程或未实跑，禁止对外宣称已用）、
**unsupported**（明确未实现，接口返回 501 或文档标规划）。禁止把目标态写成现状。

| 能力 | 广告状态 | 运行挂载点 | schema | 测试 | 判定 |
|---|---|---|---|---|---|
| image 检测/批任务/报告/异议/密钥/统计/日志 | 已实现 | /v1/detect/image、/v1/detect/batch、/v1/task、/v1/report、/v1/objection、/v1/keys、/v1/stats、/v1/logs | task.content_type 含 image | test_api_compat / smoke / e2e | mounted |
| video 检测 | 已实现（基线） | /v1/detect/video → /internal/detect/video → run_multimodal | content_type 含 video | test_multimodal / smoke | mounted |
| audio 检测 | 已实现（基线） | /v1/detect/audio → /internal/detect/audio | content_type 含 audio | test_multimodal / e2e | mounted |
| text 检测 | 已实现（基线） | /v1/detect/text → /internal/detect/text | content_type 含 text | test_multimodal | mounted |
| deepfake 检测 | 已实现（基线） | /v1/detect/deepfake → /internal/detect/deepfake | content_type 含 deepfake（V2 修复） | test_multimodal | mounted |
| 多模态落库（task/report/evidence/3 步链） | 已实现 | pipeline.run_multimodal / _persist_multimodal | evidence_file.kind VARCHAR(32)（V2） | test_multimodal / smoke | mounted |
| 调度中枢（材料分解→计划→预算内执行：重试/降级/截断/升级，轨迹记账） | 已实现（编排层，不是检测能力） | `orchestrator/scheduler.run_material`（video/audio/text/deepfake；image 仍由 CRAF 内部编排）；开关 `orchestrator.planning.enabled` | 响应 `data.orchestration`（计划+逐步轨迹+预算） | test_scheduler（16 项） | mounted（只编排既有基线，不提升精度；超时为协作式，不能抢占推理） |
| 跨模态仲裁（证据族记账 + Platt 标定归一 + 冲突策略） | 引擎已实现，运行态 **report_only** | `arbiter/crossmodal.arbitrate` + `arbiter/calib_cross`；开关 `crossmodal.mode` | 响应 `data.cross_modal`；标定表目录 `calib/crossmodal`（含 provenance README） | test_crossmodal（14 项） | **experimental**（已入库 2 张合成标定表 → av+temporal 可算 fused_p/agree/conflict；真实数据未标定、`adjudicate` 未上真材料；禁止宣称“跨模态交叉验证已实现”） |
| 独立证据族·人脸伪造 ViT（face_vit） | 已实现（模型在仓库外，MIT） | `channels/independent/face.py`；deepfake 端点与视频路径接入；开关 `independent.enabled` | 响应 `data.independent`；标定表 `calib/crossmodal/face_vit.json`（公开集 n=200，AUC .998） | test_independent（6 项） | experimental（图像级二分类、不做时序；标定集可能与训练集重叠，只解决跨源可比） |
| 独立证据族·音频伪造 wav2vec2（audio_ssl） | 已实现（Apache-2.0） | `channels/independent/audio_model.py`；音频端点与视频音轨接入 | 同上 | test_independent（5 项） | experimental（仅 16 kHz 语音；WaveFake 域外 AUC 0.50 → **标定被拒、未发布表**，保持 report_only） |
| 独立证据族·视频时序一致性 RAFT（video_temporal） | 已实现（BSD-3 系） | `channels/independent/video_temporal.py`；视频路径接入 | 同上；标定表 `calib/crossmodal/video_temporal.json`（合成协议 n=160） | test_independent（4 项） | experimental（复用光流模型、**不是伪造检测模型**；合成协议已标定，真实视频未评估） |
| 生产配置门禁 | 已实现（Phase A） | prodcheck.py + create_app + --check-prod + gateway validateConfig | — | test_prod_gate | mounted |
| 租户隔离 | 已实现（Phase C） | api/access.py + repo 归属 | 5 条 FK | test_tenant_isolation | mounted |
| schema 迁移 | 已实现（Phase C） | scripts/migrate_db.py + migrations/ | schema_migrations | test_migrations | mounted |
| 多实例预算折算/降级语义 | 已实现（Phase B） | config helpers + MemoryCache + quota + worker 断言 | — | test_multi_instance | mounted |
| readiness | 已实现（Phase B） | /readyz（Flask + 网关） | — | test_multi_instance / e2e | mounted |
| 指标与 request_id 贯穿 | 已实现（Phase D） | /metrics + observe/* + chain request_id | — | test_observe | mounted |
| 前端同源托管（web/dist 由网关 :8080 出页面 + /v1 反代） | 已实现（Phase F） | gateway/src/static_web.js + server.js/express_app.js；DG_WEB_DIST | — | gateway/test/static.test.js（8 项）+ web/scripts/verify_dist.mjs | mounted |
| 真实 GPU 双模型前向（torch 2.11.0+cu128 / cuda / sm_120） | 已实现（2026-11-29 本机实跑） | .venv + channels/deep.py TorchChannel；pipeline 端到端 | — | bench/eval_channels.py 真实重生成 channels.csv（ACCEPTANCE §12） | mounted（阈值仍未标定） |
| MinIO/S3 两桶（store/objects.py） | 已接线（S3 协议实跑） | `get_objects` 注入 app；pipeline `_object_put` 双写 dg-upload/dg-evidence；`store.minio.enabled=true` | bucket 配置 | test_store / test_provenance（对象写接线）/ 本机 S3 实跑（上传件+6 证据图字节级回读） | mounted（客户端 minio-py；服务端本机为 SeaweedFS S3 网关，**MinIO 服务端本身未跑**） |
| 真 Express 4 实现 | **experimental** | gateway/src/express_app.js 未跑（无 npm registry） | — | 仅 node --check | experimental（默认零依赖 server.js） |
| ONNX/CPU 优化 | **unsupported** | 0 代码 | — | — | unsupported（文档只能写“规划”，不得写已实现） |
| CHFM 约束拼接检测（+PatchMatch，CRAF K5-C） | **experimental** | `inference/channels/dense/channel.analyze`；主流程开关 `dense.enabled=false`（未进主流程） | DenseEvidence（dgcommon.types） | test_dense_channel（8 项）；var/k5_struct.py 结构化合成图 P=0.84/R=0.37 | experimental（有代码有单测，**未进主流程、未标定、未做消融**，禁止对外宣称已用） |
| 点密度＋先验密度聚类（Prior-DBSCAN，CRAF K3） | **experimental** | `inference/channels/traditional/kernels/prior_dbscan.py`（plan 可达，craf.enabled=true 时进稀疏通道） | KernelResult（dgcommon.types） | test_k3_prior_dbscan（4 项） | experimental（进主流程但仅合成/4 图实跑，**阈值未标定**） |
| CRAF 稀疏内核 K1（VCS 谱聚类，P1） | **experimental** | `kernels/spectral_k.py`（复用既有 tendency/spectral/ransac/zncc） | KernelResult | test_craf_channels / test_traditional | experimental（进主流程；4 图 K1 F1 0.089/0.195/0.023/0.000，无统计效力） |
| CRAF 稀疏内核 K4（RDC+RLHF+方向距离，P2） | **experimental** | `kernels/rdc.py` + `filters.py` | KernelResult | test_craf_channels | experimental（进主流程；4 图仅 1 图检出 F1 0.010） |
| CRAF 三通道 N 源仲裁 + 移除联合判据 + 证据图谱 | **experimental** | `arbiter/nsource.py` + `orchestrator/craf.py`；两源委托 B03（逐位一致有单测） | ArbiterResult.extras.evidence_graph | test_nsource（9 项）/ test_craf_arbitration（5 项） | experimental（三源尚未齐：K6 未落地） |
| CRAF 路由 R0-R8 / 条件项 Q 门控 | **experimental** | `orchestrator/routing.py`；Q 不可信时 R2-R8 全部不生效 | RoutingPlan | test_craf_routing（9 项） | experimental（Q 已由 K6 产出，R7/R8 实测可触发；阈值待标定） |
| K2 对侧约束密度聚类（MP-DBSCAN，CRAF K2，P5） | **experimental** | `kernels/mpdbscan.py`（plan 可达） | KernelResult | test_k2_mpdbscan（3 项） | experimental（进主流程；4 图拼接样例把 K1 的 0.023 抬到并集 0.220，无统计效力） |
| K6 块级通道 + 条件项 Q（P4） | **experimental** | `inference/channels/blocks/channel.analyze` + `dgcommon/quality.estimate_dct_prior`（主流程 blocks.enabled=true 时进块级源） | BlockEvidence / QualityPrior | test_blocks（13 项）/ test_quality（9 项）；JPEG90 → qf 91.1 | experimental（Q 已可触发路由 R7/R8；阈值未标定、confidence 口径待重标） |
| AIGC/整幅生成判据族（L1–L5，G1–G5） | **experimental** | `inference/channels/generated/*`（5 判据，纯 numpy）；`arbiter/nsource` 的 `gen:*` 源通路；`agents/av_sync`（L4-lite/model）；`api/v1.py::detect_aigc`（M3 证据端点） | PredicateOut / SourceEvidence(kind=gen:*) | test_generated_contract（9）/ test_generated_predicates（13）/ test_generated_wiring（7）/ test_generated_e2e（8）/ test_av_sync（12）/ test_aigc_endpoint（7） | experimental（判据全部 `fuse_weight: null`=report_only；GenImage 真实数据 **7 生成器 × 200/类** 已实测 + 标定表 n=200；`spectral` 为**单向 GAN 判据**（低分=无意见，不等于真实）；G5 为代理版；L4-model 仅合成 A/V 训练；真 AE/DIRE 与真视频未做） |
| 检测重放（同输入重跑比对） | 已实现（证据级） | `inference/replay.py`；`POST /v1/admin/replay/{task_id}`；`scripts/replay_run.py` | report_json 语义字段 + audit_log(method=REPLAY) | test_replay（6 项）；真库重放 reproduced | mounted（比对语义字段，不复算含时间戳的 report_sha256；输入缺失/无报告=INCONCLUSIVE） |
| WORM 证据对象（写一次 + object-lock） | 已实现（可配置，默认关） | `store/objects.py`（`store.worm`、`store.minio.object_lock_days`）；`scripts/check_worm.py` | — | test_objects_worm（7 项）；默认关闭时演练 SKIP | mounted（SeaweedFS S3 未验证 object-lock，生产需真 MinIO/S3 桶开 object-lock） |
| 治理面（operator 跨租户审计/总览 + 密钥轮换） | 已实现 | `api/admin.py`、`auth/guard.ROLE_ORDER`、`scripts/rotate_key.py`、`keys/index.json` 索引 | audit_log 跨租户查询；bundle.pubkeys | test_admin_api（7 项）/ test_rotate_key（4 项） | mounted（KMS/私钥托管未做） |
| 业务域判别（业务材料验证集） | **unsupported** | 0 代码；`scene` 是请求参数不是判别结果 | — | — | unsupported（96.1%/Kappa 0.86 无代码与数据产出路径） |
| PDF 导出 | **unsupported** | 返回 501 not_implemented（X-16） | — | test_api_compat | unsupported |
| 自定义算法上传 | **unsupported** | 返回 501（X-09） | — | test_api_compat | unsupported |
| Redis/MySQL 真持久化 | 已实现（2026-12-05 本机实跑） | repo/redis_store 完整路径 | 7 表 + 迁移 | 本机 MySQL 8.0.43 + Redis 8.12 实跑；进程重启后报告仍可读 | mounted（Windows 原生二进制，无 Docker；MinIO 见下一行） |
| 内容溯源（来源线索 + 内容指纹 + 跨提交比对） | 已实现（evidence 级） | `evidence/provenance.py`；pipeline `_attach_provenance`；`POST /v1/trace`；报告 json/html 与报告页展示 | task.metrics_json.provenance（phash/sha）+ 报告 data.provenance | test_provenance（7 项）/ test_objection_flow（trace 用例） | **experimental**（C2PA 仅探测存在**未验签**；EXIF/XMP 可被剥离或伪造；phash 仅本租户近期比对，不等于传播链；不得据此判真伪） |
| 异议处理闭环（列表/详情/处置/回复） | 已实现 | `api/v1.py`（GET /v1/objections、GET/POST /v1/objection/:id）；gateway routes；web 异议页接真接口 | objection.status ENUM + reply/handled_at | test_objection_flow（4 项）/ test_store / test_tenant_isolation | mounted（pending→processing→completed 有状态机，completed 必须带 reply，处置需 admin） |

## 自动校验

    python scripts/audit_capabilities.py          # exit 0 = 无“广告但未挂载”
    python scripts/audit_capabilities.py --json   # 机器可读矩阵

脚本检查：router.CAPABILITIES 的每个模态都有 /v1 与 /internal 路由、schema 枚举、测试覆盖；
实验开关（minio/result_cache/cross_process_lock/callback_retry）有配置键与调用点或已在本表登记；
本文件必须显式登记 MinIO/S3、Express、ONNX 三态。

## 目标态设计（不改变上表判定）

以下文档描述目标态设计，**不构成已实现声明**；上表三态以代码与实跑为准，不因设计文档而变更：

- `docs/TECH_V2_UNIFIED.md`：统一取证引擎技术描述（CRAF 框架、六内核、条件项与仲裁融合）。
- `docs/CRAF_DESIGN.md`：工程规格（模块划分、数据结构、函数签名、参数来源表、路由规则、评测协议）。
- 六篇论文的逐篇审读（创新点/参数/公开代码核查/可复现性）：`D:/all/2-DG/论文/论文技术审读_六篇.md`。
