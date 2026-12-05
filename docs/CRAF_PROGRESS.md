# CRAF 实施进度与断点（可恢复工作台账）

> **这是唯一权威的进度台账。** 任何 agent（主/子）在中断、失败、换会话后，**先读本文件再动手**。
> 规则：每完成一个任务就改一次状态；状态只用 `未开始 / 进行中 / 已完成 / 阻塞`。
> 子代理必须额外维护 `D:/DG/var/ckpt/<agent-name>.md`（模板见 §5），失败也不丢上下文。

> 仓库级协作约定见 `D:/DG/AGENTS.md`（断点可恢复是硬要求）。

## 1. 断点恢复协议

1. 读 §2 任务板，找 `进行中/阻塞` 行；
2. 跑该行的"验证命令"确认当前真实状态（**不要相信状态列，用命令复核**）；
3. 从"断点/下一步"一列继续；完成后更新状态列与"最近验证"列；
4. 任何与原设计不一致的实现，写进 `docs/CRAF_DESIGN.md §11`，不要只写在代码里。

## 2. 任务板

| # | 任务 | 状态 | 产出（绝对路径） | 验证命令 | 断点/下一步 |
|---|---|---|---|---|---|
| T0 | 契约与配置（types/config/sift 双向归一化） | 已完成 | `inference/dgcommon/types.py`、`config/config.yaml`、`inference/channels/traditional/sift.py` | `python -m unittest inference.tests.test_traditional` | — |
| T1 | 内核基座 + P2 算子 | 已完成 | `inference/channels/traditional/kernels/{base,density,locate,filters}.py`（filters 在上一级） | `python -m unittest inference.tests.test_craf_channels` | — |
| T2 | 统一前置（prepare/run_all/fuse） | 已完成 | `inference/channels/traditional/unified.py` | 同上 | — |
| T3 | K1 谱聚类内核 | 已完成 | `kernels/spectral_k.py` | `test_craf_channels` | — |
| T4 | K4 RDC 内核 | 已完成 | `kernels/rdc.py` | `test_craf_channels` | — |
| T5 | K3 先验密度内核 | 已完成 | `kernels/prior_dbscan.py` | `python -m unittest inference.tests.test_k3_prior_dbscan` | — |
| T6 | K2 对侧约束内核 | 已完成 | `kernels/mpdbscan.py` | `python -m unittest inference.tests.test_k2_mpdbscan` | — |
| T7 | K5 稠密通道（CHFM+PatchMatch+DLF） | 已完成 | `inference/channels/dense/{chfm,patchmatch,dlf,channel}.py` | `python -m unittest inference.tests.test_dense_channel` | 边界见 §4-B1 |
| T8 | K6 块级通道 + 条件项 Q | 已完成 | `inference/channels/blocks/{dct,diffuse,channel}.py`、`inference/dgcommon/quality.py`、`inference/tests/test_{quality,blocks}.py` | `python -m unittest inference.tests.test_quality inference.tests.test_blocks`（17 项 OK）；`python var/smoke_blocks.py`（22ms） | 已修复 dct.block_posterior 的 (nb,)↔(ny,nx) 广播缺陷 |
| T9 | 路由 R0-R8 + 证据图谱 + 三通道装配 | 已完成 | `inference/orchestrator/{routing,craf}.py` | `python -m unittest inference.tests.test_craf_{routing,arbitration,pipeline}`；`python var/smoke_e2e4.py` | R7 已实测触发（qf≈90 → dense 接入 → 三源仲裁） |
| T10 | N 源仲裁 + 移除联合判据 | 已完成 | `inference/arbiter/nsource.py` | `python -m unittest inference.tests.test_nsource` | — |
| T11 | pipeline 接线（legacy/unified 单分支） | 已完成 | `inference/orchestrator/pipeline.py` | `python -m unittest inference.tests.test_craf_pipeline inference.tests.test_api_compat` | — |
| T12 | 4 图内核级评测脚本 | 已完成 | `bench/eval_craf_kernels.py` | `python bench/eval_craf_kernels.py` | K2 在拼接样例把 0.023→0.220 |
| T13 | 可控合成集生成器 | 已完成 | `bench/synth_gen.py`（子代理交付，根 agent 补细节层） | `python -m unittest bench.tests.test_synth_gen`（5 项 OK）；`python -m bench.synth_gen --quick` | **已知限制**：程序化底图即使补了 σ=8 细节层，SIFT/稀疏内核仍偏弱 → 像素指标评测改用 `gen_eval_set.py` 的真实底图集 |
| T14 | 消融执行器 + 真实消融开关 | 已完成 | `bench/ablation.py`、`bench/gen_eval_set.py`、config 的 `craf.drop_kernels/disable_*/force_two_source`、`arbiter.removal.enabled` | `python -m bench.ablation --set-dir var/evalset/realA --out bench/results/ablation_realA.csv` | 下一步：跑全矩阵并把结论写入 RESULTS（进行中） |
| T15 | CAPABILITIES 三态收口（K2/K6 行） | 已完成 | `docs/CAPABILITIES.md`、`scripts/audit_capabilities.py` | `python scripts/audit_capabilities.py` → PASS | K2/K6 已改 experimental（有代码+单测+实跑） |
| T18 | 消融矩阵实跑（12 构件 × 3 条件） | 已完成 | `bench/results/ablation_realA.csv`、`bench/RESULTS.md` | 见 RESULTS 的复跑命令 | 结论：K2/K6/N源 稳定正贡献；K5/Q 在 clean 下为负；multi_region 无样本 |
| T19 | 断点可恢复机制（仓库级） | 已完成 | `AGENTS.md`、`docs/CRAF_PROGRESS.md`、`var/ckpt/` | 人工约定 | 后续 agent 必须先读台账再动手 |
| T17 | 性能预算实测（1080p/4K，UFE ≤8s） | 已完成 | `var/perf_budget.py`（开发期脚本） | `python var/perf_budget.py`：1080p 1.26s / 4K 2.85s（unified，deep 关） | 4K 上 K6 占 1.33s，可后续降采样估计 Q |
| T16 | 全量回归 + 提交 | 已完成 | 提交 `30ba4da`（realB/GPU/e2e）、`588e2d4`（敏感性） | `python -m unittest discover -s inference/tests -t .`（325 OK, skip 4）、`-s bench/tests`（22 OK, skip 3）、audit PASS、check_docs PASS | 后续改动继续跑四道门禁 |
| T20 | 评测集扩展（multi_region / removal / 三次压缩） | 已完成 | `bench/gen_eval_set.py`、`bench/ablation.py`（新增 removal 条件）、`var/evalset/realB` | `python -m bench.gen_eval_set --out var/evalset --set realB --bases <4 张大图> --max-side 1200` → 104 张；条件样本数 clean 36 / strong_compress 28 / multi_region 24 / removal 24 | 3 种移除补全（inpaint/clone/diffuse）+ 2~3 区域 + 3 次压缩 |
| T21 | 真 GPU 三源端到端（首次） | 已完成 | `bench/RESULTS.md`「真 GPU 三源端到端（首次）」、`var/gpu3/` | `python var/gpu3/run_gpu3.py`（真实 torch/cuda） | 5/5 图 deep.status=ok、sources=dense,sparse,block；VRAM 增量 274.3MB、deep_ms 均值 74.7ms；`dense.enabled=false` 仍会命中 K5-OFF（R7 被覆盖） |
| T22 | HTTP 端口级 smoke（craf 字段 + legacy 契约） | 已完成 | `scripts/http_e2e.py`（27→35 项）、`var/http_probe_craf.json`、`var/ckpt/http-smoke.md` | 起 8081（真实 torch/cv2）+8080 后 `python scripts/http_e2e.py` → **35/35 PASS** | 真实图经网关：craf_mode=unified、sources=dense,sparse,block、scores dense .418/sparse .801/block .380、**evidence_graph 未被裁剪（10 nodes/7 edges）**、六件套与 trad_ms 完好 → B6 只剩前端视图 |
| T23 | 阈值敏感性扫描（OFAT，不做标定） | 已完成 | `bench/sensitivity.py`、`bench/results/sensitivity_realB.csv`、`bench/RESULTS.md` | `python -m bench.sensitivity --set-dir var/evalset/realB --out bench/results/sensitivity_realB.csv` → 12 轴点 × 104 张 | 结论：min_pairs_density 12→20/30 用 removal(−0.038/−0.074) 换 clean(+0.015/+0.025)；min_confidence 0.3~0.9 像素上全平（Q-GATE 触发也改不了 mask）；block_weight 0.3~0.5 全平、0.8 跨 τ 后全降 → B9 确认；**阈值仍全部待标定** |
| T24 | v2.1 演进纪律（forward-only + 弃用双坐标） | 已完成 | `docs/MIGRATION_POLICY.md`、`scripts/check_migrations.py`、`inference/tests/test_migration_policy.py`、`var/research/{source-analysis/04-evolution-and-worker-semantics.md,backend-iteration-v2.1.md}` | `python scripts/check_migrations.py` → 0；`python -m unittest inference.tests.test_migration_policy` → 4 OK | P4-2/P5/P6/P7 见 T25 |
| T25 | v2.1 P4-2/P5/P6/P7（flag/异步契约/事件闭环/信任锚/迁移） | 已完成 | `inference/flags.py`、`inference/events.py`、`inference/consumer.py`、`scripts/{rebuild_projection,replay_events,check_schema,publish_pubkey}.py`、`V7__event_delivery.sql`、`docs/{FLAGS,TRUST}.md` | `unittest discover` 523 OK(skipped=5)；`check_schema` 0（7 迁移/14 表）；relay/sequencer `--once` 0；`dg_verify --trusted-key` VERIFIED | 见 T26（P1 缺口已补）与 `docs/HANDOVER.md` |
| T26 | v2.2 P1 架构补齐（跨主机异步/事件可观测与出站灰度/消费者在飞队列+多副本安全/ledger_seq 回填/脚本同步/真库回归） | 已完成 | `inference/orchestrator/pipeline.py`（`_object_get`）、`inference/{relay,consumer,store/redis_store,store/repo,observe/metrics,app,flags}.py`、`scripts/{rebuild_projection,replay_outbox,start_all.ps1,verify_all.ps1}`、`inference/tests/{test_object_fallback,test_mysql_live,test_consumer,test_projection_rebuild,test_p0_core,test_flags,test_replay_outbox}.py`、`deploy/docker-compose*.yml` | `unittest discover` **547 OK(skipped=8)**；`DG_TEST_MYSQL=1` 真库 3 项 OK；bench 25 OK/3；gateway 46/46；compile/audit/check_migrations/check_docs/check_schema 全 0 | 未做：总线保留默认策略/消费位点（已有人工重发脚本）、长退避重试队列、前端复验页（前端主仓）、LICENSE 选择。见 HANDOVER §3 |
| T27 | v2.2 收尾（延迟重试/位点与保留开关/webhook 演练/DB 分权/信任锚/前端复验页） | 已完成 | `inference/store/redis_store.py`（retry/cursor/events_max）、`inference/consumer.py`（`_claim_next`/延迟重试）、`scripts/webhook_sink.py`、`scripts/db_roles.sql`（已执行）、`keys/{dg_ed25519.pub.pem,SHA256SUMS}`、`docs/TRUST.md`、`web/src/pages/p-verify/`、`inference/tests/{test_consumer,test_webhook_sink}.py` | 547 OK(skipped=8)；webhook 真投递演练（首投 + 5s 重试）成功；`dg_verify --trusted-key keys/...` VERIFIED；DB 角色探针全过 | 未做：生产 sink 接入、指纹对外发布动作、`web/dist` 重建（app 仓库 build_web.ps1）、LICENSE 选择。见 HANDOVER §3 |
| T28 | v2.3 证明平面加固（写者门/检查点幂等/分层快照审计/多公钥轮换） | 已完成 | `inference/store/repo.py`（`writer_lock`）、`inference/ledger/{ledger,signing}.py`、`scripts/{check_ledger,rotate_key}.py`、`inference/tests/{test_ledger,test_ledger_bundle,test_mysql_live,test_rotate_key}.py` | 556 OK(skipped=10)；真库 5 OK（跨连接抢锁/幂等）；`check_ledger` 共享库 PASS（1 检查点/32 叶）；多公钥 bundle 轮换后仍 VERIFIED | 未做：KMS/私钥托管；轮换工具未在生产执行（需先发布新指纹） |
| T29 | v2.3 治理面（operator 角色/跨租户审计与总览） | 已完成 | `inference/api/admin.py`、`inference/auth/guard.py`（ROLE_ORDER）、`inference/store/repo.py`（跨租户查询）、`gateway/src/routes.js`、`inference/tests/test_admin_api.py` | 566 OK(skipped=10)；gateway 47/47（39 路由）；editor 403/匿名 401 | 未做：KMS、跨租户写操作（有意不做） |
| T30 | v2.3 检测重放（同输入重跑比对） | 已完成 | `inference/replay.py`、`scripts/replay_run.py`、`POST /v1/admin/replay/{task_id}`、`dg_run_replay_match_total`、`inference/tests/test_replay.py` | 580 OK；真库真实 run（deep torch）reproduced；报告被改写→diverged | 未做：逐位复现（report_sha256 含时间戳，不参与比对） |
| T31 | v2.3 WORM（写一次 + MinIO 保留期 + 演练） | 已完成 | `inference/store/objects.py`、`config/config.yaml`（`store.worm`/`object_lock_days`）、`scripts/check_worm.py`、`inference/tests/test_objects_worm.py` | 580 OK；worm 开启四步探针 PASS，默认关 SKIP | 未做：SeaweedFS object-lock 验证（需真 MinIO/S3） |
| T32 | 合入主线前端 v2（37 提交） | 已完成 | 冲突解：`README.md`、`docs/WORKLOG.md`（重名拆分→`docs/BACKEND_WORKLOG.md`）、`gateway/test/{proxy,routes}.test.js`（路由 39→40）、`web/{index.html,src/router/index.tsx,src/services/api.ts}`、`web/dist`（按主线策略删库内产物）；`gateway/src/routes.js` 取并集（+`/v1/client-error`） | 合并后实跑：inference **580 OK(skipped=10)**、bench 25 OK(skipped=3)、gateway **47/47（40 路由）**、compile/audit/check_migrations/check_schema/check_docs 全 0、`tsc -b` + `vite build` + vitest 55 通过 + eslint 0；`check_docs` PASS | 已复跑真实服务 `verify_all`（14 段 + 第 12 段 http e2e 35/35 全 EXIT 0）；主线已 `--ff-only` 快进到 `4cd860b`（`D:\DG` 重建 dist + `check_docs` PASS）；未做：push 远端（`origin/main` 落后 36，未推送）；`HANDOFF.md`/`NOTES.md` 与本树 `HANDOVER.md` 并存（各管一侧） |

## 3. 最近验证基线（改动后必须重新跑并更新本行）

> 2026-12-05 合入主线前端 v2 后：inference **580** OK（skipped=10）/ bench 25 / gateway **47/47**（40 路由）/ compile/audit/check_migrations/check_docs/check_schema 全 0；`web` 改仓库内构建（`tsc -b && vite build`，dist 不入库），vitest 55 通过、eslint 0、no-fake 9/9；合并冲突按"文档重名拆分/路由取并集"处理。/ compile/audit/check_migrations/check_docs/check_schema 全 0；
> 写者门 + 检查点幂等、`check_ledger` 共享库 PASS、operator 治理面（审计/总览）、检测重放（真库 run reproduced）、
> WORM 四步探针（默认关时 SKIP）、多公钥 bundle/轮换脚本、`replay_run`/`check_worm`/`rotate_key` 新脚本。
> 2026-12-05 v2.2 收尾：inference **547** OK（skipped=8）；事件延迟重试（dg:events:retry 5/10/20s→死信）、消费位点（dg:events:cursor）、保留开关 store.redis.events_max（默认无界）；webhook 端到端演练（本地 sink + HMAC，首投与 5s 重试均成功）；DB 角色 dg_app/dg_ro/dg_ops 已执行并探针验证；信任锚入库（keys/ + SHA256SUMS）；前端复验页代码交付（dist 待重建）。
> 2026-12-05 v2.2 P1 架构补齐：inference **547** OK（skipped=8）/ bench 25 OK（skipped=3）/ gateway 46/46 /
> compile/audit/check_migrations/check_docs/check_schema 全 0；`DG_TEST_MYSQL=1` 真库回归 3 项 OK（事务回滚/14 表/投影）；
> 新增：跨主机对象回退（`_object_get`，批任务也写桶）、`dg_events_depth`/`dg_events_dead_depth`/`dg_outbox_pending`、
> 事件出站灰度（relay 侧 `event_consumer`，未命中留 outbox 不丢）+ 消费者 `dg:events:wip` 崩溃回队 + 多副本心跳门控、投影 `ledger_seq` 回填、
> `start_all` 接 check_schema/sequencer/consumer、`verify_all` 12 段（+schema 就绪 +迁移 lint）、compose 补 sequencer/consumer（profile=events）。
> 2026-12-05 v2.1 执行（P4-2/P5/P6/P7）：inference **523** OK（skipped=5）/
> 交接文档：`docs/HANDOVER.md`（现状/未做/回滚/下一步）；工作日志：`docs/BACKEND_WORKLOG.md`（append-only）。
> `check_schema.py` 0（迁移 7 个 / 表 14 张）/ relay、sequencer `--once` 0 / `demo_proof.py` 0 /
> `dg_verify --trusted-key` VERIFIED；V3–V7 已在共享 `dg` 库应用（迁移前备份 `var/db_backup_pre_v3/restore.sql`）。
> 新增：flags（async_default 默认关）、事件信封 v1、webhook 消费者（幂等表/死信/重放）、worker SIGTERM 优雅停机、
> 投影重建脚本、schema 启动前置、公钥信任锚（`docs/TRUST.md`）。
> 2026-12-05 v2.1 演进纪律（源码拆解 + 政策落地）：inference **497** OK（skipped=5，新增 4 项迁移门禁自检）/
> `scripts/check_migrations.py` exit 0 / bench 25 OK（skipped=3）/ audit PASS / check_docs PASS；
> 新增 `docs/MIGRATION_POLICY.md`（forward-only、三版本删列、弃用双坐标）与 v2.1 迭代方案（`var/research/`，不入库）；
> 计划：P4-2 flag 灰度 → P5 默认异步（依赖前端）→ P6 事件消费者/优雅停机 → P7 迁移窗口/信任锚。
> 2026-12-05 架构补齐：inference **493** OK（skipped=5）/ bench 25 OK（skipped=3）/ audit PASS / check_docs PASS；
> 提交 `a4d1f13 / 4c6b1a4 / 9971a99`：异步单图 202、sequencer 独立进程、worker 内 outbox relay；
> 对照表见 `docs/ARCHITECTURE_DELTA.md`（目标 vs 现状，含未做项）。
> 2026-12-05 后端 P2 收口：inference **489** OK（skipped=5）/ bench 25 OK（skipped=3）/ audit PASS / check_docs PASS；
> 提交 `5868ab1..5b1e389`：批量检查点 + `log_subtree`、报告投影 + `/v1/reports`、DB 角色、死信/检查点指标；
> `scripts/demo_proof.py` 演示"离线复验 + 篡改必失败"。
> 2026-12-05 后端 P1 收口：inference **487** OK（skipped=5）/ bench 25 OK（skipped=3）/ audit PASS / check_docs PASS；
> 提交 `a7fd324..c20f4c6`（11 步）：V3 迁移、事务/outbox/幂等、租约队列、worker 看门狗、pipeline 单事务、API 幂等、
> V4 证据链（Merkle + Ed25519 + bundle + `dg_verify.py`）。
> 2026-12-01 收口复核：inference **409** OK（skipped=5）/ bench **25** OK（skipped=3）/ audit PASS；
> check_docs 在 README、ACCEPTANCE、API.md 同步计数与 `/v1/detect/aigc` 后 PASS（本轮只改文档）。
> 2026-11-29 收口（提交 `588e2d4`）：inference 325 OK / bench 22 OK / audit PASS / check_docs PASS
> （bench 20→22：新增多区域/移除生成用例与敏感性脚本用例）。评测集 realB 104 张、消融 480 行、敏感性 12 轴点。


| 门禁 | 命令 | 期望 |
|---|---|---|
| inference 单测 | `python -m unittest discover -s inference/tests -t .` | 580 tests OK（skipped=10；含 MySQL 真库 5 项，默认 skip） |
| bench 单测 | `python -m unittest discover -s bench/tests -t .` | 25 tests OK（skipped=3） |
| 能力审计 | `python scripts/audit_capabilities.py` | exit 0，PASS |
| 文档漂移 | `set DG_NODE=<bundled node> & python scripts/check_docs.py` | exit 0，PASS（无 DG_NODE 会 FileNotFoundError，属环境问题） |
| MySQL 真库回归 | `set DG_TEST_MYSQL=1 & python -m unittest inference.tests.test_mysql_live` | 3 tests OK（事务回滚/14 表/投影；无 MySQL 时整类 skip） |
| CRAF 4 图 | `python bench/eval_craf_kernels.py` | K1 0.089/0.195/0.023/0.000；all4 0.089/0.195/0.220/0.010 |

## 4. 已知缺陷 / 风险（复核时优先看）

- **B6（已闭环，2026-12-01 复核）** 前端证据图谱视图：报告页已消费 `craf.evidence_graph`
  （`web/src/pages/p-report_detail/index.tsx` 取 `report.craf.evidence_graph` 并渲染 `<EvidenceGraph>`），
  legacy 两源报告无图时有空态文案。复核发现的其他前端缺陷见 `README.md §11`。

- **B1** K5 适用边界：复制位移 < `dense.post.min_dist`(50px) 或块数过少时不报（论文阈值决定，非 bug）；工作图只缩不放。
- **B2** K3 密集点性能：4800 点约 3.2s，超 2s 预算（未做加速路径）。
- **B3**（已处理）Q 置信度口径：`quality.min_confidence` 0.5→0.4 重标（confidence 是自定显著度公式，JPEG90 实测 0.45~0.48 而 qf 准确 88~91）；重标后 R7 实测可触发。**仍需正式标定**（ROC 定阈值），当前值标"待标定"。
- **B4** 三源仲裁的 block 源权重固定 0.4（`arbiter.block_weight`，待标定）。
- **B5** 104 图/realB 仍无统计效力（4 张底图、无负样本）：任何指标只能写"开发期回归"，禁止写成准确率结论。
- **B7** 移除类像素级定位弱：realB removal baseline F1 0.0741 / IoU 0.0350；inpaint/diffuse 补全在 0.8MP 底图上几乎定位不到，
  clone 可被自相似证据抓到 → K6 的 diffuse 项/块后验需针对"补全类"重标定（当前只是发现，未修）。
- **B8** N 源融合无法单独消融：矩阵里 `N_source（退回两源）` 行与 `去掉 K6` 行逐位一致，
  因为退回两源等于去掉块级源；需要新增"三源都在、只换融合公式"的开关才能分离其增益。
- **B9** `arbiter.block_weight` 的标定区间无效：权重只与 `arbiter.tau_weight`(0.5) 比较（w<τ 锚定 / w≥τ 直接并集），
  0.3~0.5 全在锚定侧所以结果必然相同、0.8 跨 τ 后全条件下降（已由 `bench/results/sensitivity_realB.csv` 实测确认）
  → 该轴是二值旋钮，标定对象应是 τ 与 w 的比值。

## 5. 子代理断点卡片模板（每个子代理必须写 `D:/DG/var/ckpt/<name>.md`）

```
# <agent-name> 断点
## 目标（原文一句话）
## 已写文件（绝对路径 + 是否 py_compile 通过）
## 已跑命令与真实输出（逐字贴关键行）
## 已完成 / 未完成（下一步第一件事）
## 自定值、偏离、风险
## 恢复提示词（下次直接复制给新子代理）
```

> 写入时机：**每写完一个文件、每跑完一次测试就更新**，不要等最后一次性写。这样 agent 中途失败也不丢进度。
