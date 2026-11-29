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
| 生产配置门禁 | 已实现（Phase A） | prodcheck.py + create_app + --check-prod + gateway validateConfig | — | test_prod_gate | mounted |
| 租户隔离 | 已实现（Phase C） | api/access.py + repo 归属 | 5 条 FK | test_tenant_isolation | mounted |
| schema 迁移 | 已实现（Phase C） | scripts/migrate_db.py + migrations/ | schema_migrations | test_migrations | mounted |
| 多实例预算折算/降级语义 | 已实现（Phase B） | config helpers + MemoryCache + quota + worker 断言 | — | test_multi_instance | mounted |
| readiness | 已实现（Phase B） | /readyz（Flask + 网关） | — | test_multi_instance / e2e | mounted |
| 指标与 request_id 贯穿 | 已实现（Phase D） | /metrics + observe/* + chain request_id | — | test_observe | mounted |
| 前端同源托管（web/dist 由网关 :8080 出页面 + /v1 反代） | 已实现（Phase F） | gateway/src/static_web.js + server.js/express_app.js；DG_WEB_DIST | — | gateway/test/static.test.js（8 项）+ web/scripts/verify_dist.mjs | mounted |
| 真实 GPU 双模型前向（torch 2.11.0+cu128 / cuda / sm_120） | 已实现（2026-11-29 本机实跑） | .venv + channels/deep.py TorchChannel；pipeline 端到端 | — | bench/eval_channels.py 真实重生成 channels.csv（ACCEPTANCE §12） | mounted（阈值仍未标定） |
| MinIO 两桶（store/objects.py） | **experimental** | 仅单测调用；pipeline 未接入；生产门禁 A-10 强制关闭 store.minio.enabled | bucket 配置存在 | test_store | experimental（禁止生产启用，禁止对外宣称已用） |
| 真 Express 4 实现 | **experimental** | gateway/src/express_app.js 未跑（无 npm registry） | — | 仅 node --check | experimental（默认零依赖 server.js） |
| ONNX/CPU 优化 | **unsupported** | 0 代码 | — | — | unsupported（文档只能写“规划”，不得写已实现） |
| PDF 导出 | **unsupported** | 返回 501 not_implemented（X-16） | — | test_api_compat | unsupported |
| 自定义算法上传 | **unsupported** | 返回 501（X-09） | — | test_api_compat | unsupported |
| Redis/MySQL 真持久化 | 代码完整、未实测 | repo/redis_store 完整路径 | 7 表 + 迁移 | MemoryRepo/MemoryCache | implemented-unverified（本机无服务，标待核查） |

## 自动校验

    python scripts/audit_capabilities.py          # exit 0 = 无“广告但未挂载”
    python scripts/audit_capabilities.py --json   # 机器可读矩阵

脚本检查：router.CAPABILITIES 的每个模态都有 /v1 与 /internal 路由、schema 枚举、测试覆盖；
实验开关（minio/result_cache/cross_process_lock/callback_retry）有配置键与调用点或已在本表登记；
本文件必须显式登记 MinIO/Express/ONNX 三态。