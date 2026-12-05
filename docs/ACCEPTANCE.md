# DG 验收记录（方案 6.1 判据逐条）

> 本文件记录本轮在本机的**真实**执行结果；无法实测的一律标"未达成/待核查"，不预填数值。
> **2026-11-29 Phase F 更新**：本机已装 torch 2.11.0+cu128 并跑通真实前向、完成 tsc/vite build 与同源托管；
> 下文 P1/P7/§8/§10 中"无 torch/未构建"是当时历史记录，最新结论与数字见 §12。
> 环境：Windows / Python 3.12.14 / flask 3.1.3 / opencv-python-headless 5.1.0 / numpy 2.3.5 /
> node 24.21 / **无 torch、无 CUDA、无 MySQL/Redis/MinIO 服务、无 npm registry**。

## 0. 结论总表

| 阶段 | 判据（方案 6.1 摘要） | 结论 | 证据 |
|---|---|---|---|
| P0 | /upload 连续 20 次稳定；4 个新字段 | **部分达成** | /upload 20/20 通过（{url} 契约保持，见 4.11）；4 字段在 /upload_pro 与 /v1 响应中实测存在 |
| P1 | 单模型/双模型各跑一次，peak 与 deep_mask 可见，融合开关生效 | **未达成（待核查）** | 本机无 torch；融合开关已实现（deep.fusion_enabled）但真实前向未跑 |
| P2 | 一张图输出匹配线图+簇掩膜+pair_count/cluster_count/cluster_area_ratio | **达成** | 真实 cv2 在 4 组 GT 上跑通（bench/results/trad_baseline_real_cv2.csv） |
| P3 | /upload_pro 六件套+三段判定+依据；三条分支各一例 | **达成** | smoke 40/40（同批断言）：六件套/依据全字段；三段与冲突两分支由 test_three_stages、test_conflict_branches 各一例 |
| P4 | bench/results/channels.csv 产出，4 张逐图一行 | **部分达成** | 三脚本+13 单测通过；channels.csv 目前为待核查占位；trad_only 真实 4 行另存 CSV |
| P5 | curl image→task→report→objection；50 文件批任务入队 | **达成** | http_e2e 35/35（经网关，含四模态落库链、readyz/metrics、P0-0 旁路回归、CRAF 字段/证据图谱与 legacy 契约）；50 文件 202+50 task_ids；8 类错误码各有测试 |
| P6 | Math.random=0、假数组=0、假域名=0、报告哈希与接口一致 | **达成（源码级）** | verify_no_fake 9/9 PASS；报告页渲染 chain_json（未做浏览器验证） |
| P7 | 8 并发无失败；P50/P95 记录；演示动线 2 分钟 | **部分达成** | stub 8 并发 8/8、wall 101ms、P50 93ms、P95 98ms（非真实推理，多次运行有波动）；真实压测未做 |
| P8 | 可选增强（Express 拆分/视频/PDF/OCR） | **部分达成** | 视频已实现基线（帧抽样）；PDF/自定义算法仍 501；Express 双实现代码已交付，真 Express 未跑 |

## 1. 验收命令与真实结果

| # | 命令（DG 根目录） | 结果 |
|---|---|---|
| 1 | python -m compileall -q inference scripts bench | exit 0 |
| 2 | python -m unittest discover -s inference/tests -t . | **580 tests, OK (skipped=10)** |
| 3 | python scripts/smoke.py | **40/40 PASS**（stub 后端 + 多模态合成输入，含四模态落库） |
| 4 | node --test gateway/test/ | **47 tests, 47 pass, 0 fail**（39 原有 + 8 同源托管） |
| 5 | node web/scripts/verify_no_fake.mjs | **9/9 PASS**（9 类假数据/过时口径计数均为 0） |
| 6 | python -m unittest discover -s bench/tests -t . | **25 tests, OK (skipped=3)** |
| 7 | python scripts/http_e2e.py（需先起 8081/8080） | **35/35 PASS** |
| 8 | python scripts/measure_trad_baseline.py | 4 图逐图 F1，E01 参数族 macro 0.0981（未标定，仅基线） |
| 9 | python scripts/check_migrations.py | exit 0 PASS（forward-only；破坏性 DDL 需 `-- dg:contract`） |
| 10 | python scripts/check_schema.py | exit 0 PASS（迁移 7 个 / 表 14 张；V3–V7 已应用） |

## 2. P0 基线稳定化

- **达成部分**：/upload 连续 20 次全部 200（http_e2e 实测）；/uploads/*、/detect、/test 契约保持
  （/test 返回 {"message":"后端运行正常"}）；MAX_CONTENT_LENGTH=500 MB（测试用 1 KB 覆盖验证 413）；
  /healthz 聚合通道/存储/缓存/现行资产；视频上传 400 unsupported_media；CORS 白名单（非通配）。
- **4 字段**：max_score / tampered_ratio / is_tampered / confidence 在 POST /upload_pro 与
  POST /v1/detect/image 响应中全部存在（smoke 断言）；/upload 按 4.11 契约**只回 {url}**，未加字段。
- **判据偏差原因**：方案 P0 判据与 4.11"现行契约不变"存在冲突，本实现选择 4.11（兼容优先），
  4 字段改由新增路由承接。若要求 /upload 也带字段，属破坏兼容的独立变更（X-01 类）。

## 3. P1 深度双模型（未达成，待核查）

- 代码：channels/deep.py 完成 MVSSNet+ResFCN 0.7/0.3、512×512 单次回投、soft/mask/peak/cov、
  CUDA OOM 降级、GPU 锁、预热、deep.fusion_enabled=false 单模型基线开关。
- 未实跑原因：本机无 torch（安装包 >2 GB 且需 CUDA 驱动），build_channel 在 auto+无 torch+
  未开 stub 时按契约抛 detector_unavailable。
- stub 仅验证接口形状（peak∈[0,1]、mask 尺寸、timings 字段），**不作为算法结果**。

## 4. P2 传统通道（达成）

真实 cv2 5.1.0 跑 4 组 GT（scripts/measure_trad_baseline.py，结果落 bench/results/）：

| 图像 | keypoints | pairs | clusters | area_ratio | pixel F1 | ms |
|---|---|---|---|---|---|---|
| Tp_D_CRN_M_N_...10997 | — | 11 | 1 | 0.658 | 0.0900 | 252.9 |
| Tp_D_CRN_S_N_...11502 | — | 3 | 1 | 0.160 | 0.3022 | 126.9 |
| Tp_S_NNN_S_O_...11212 | — | 2 | 1 | 0.001 | 0.0000 | 183.9 |
| Tp_S_NRN_S_N_...10937 | — | 0 | 0 | 0.000 | 0.0000 | 161.9 |

口径：上表为 **E01 参数族**（τ=500、w=12、D_dis=200、Ts=5、ρ=0.5、σ=0.2、α=5、ZNCC 5×5/0.55、ξ=20、
s_std=3000，见 docs/PARAMS_E01.md）下的真实 cv2 结果；旧初值（s_std=1024、k=50 等）结果存档在
bench/results/trad_baseline_real_cv2_legacy_params.csv（macro 0.0583）。参数族同时改变，**差值不构成提升结论**；
六环节真实跑通、可复现，但 F1 仍属未标定期基线，不能解读为算法效果（4 图无统计效力，X-10）。

## 5. P3 仲裁+证据（达成）

- smoke 断言：/upload_pro 返回六件套（original/deep_mask/deep_heatmap/deep_overlay/trad_mask/trad_lines）、
  metrics{s1,s2,w,stage,branch,divergence,tampered_ratio,calibrated}、rationale≥3 条、timings 六键。
- 三条分支：test_three_stages（consistent / weighted_disagreement / conflict 各一例）、
  test_conflict_branches（采信传统 w=1.0 / 采信深度 w=0.0）、test_runner.test_end_to_end_metrics；
  HTTP 端到端覆盖 consistent 路径。
- 融合算子性质：test_fusion 6 项（并集分支、佐证分支、单传统不成判、w≥τ 单调、τ 两侧无断层、
  加权平均被禁止）。

## 6. P4 评测体系（部分达成）

- 三脚本与 13 项单测通过；420 组网格定义（2×21×10）有断言；合成集确定性有 sha256 断言。
- bench/results/channels.csv：因缺 torch 只写了表头+待核查占位（未伪造）。
- 真实可得的部分：bench/results/trad_baseline_real_cv2.csv（4 图 trad_only，真实 cv2）。
- 现行两个指标函数（calculate_img_score/calculate_pixel_f1）由 inference/metrics/legacy.py 只读桥接调用，
  3 项单测验证语义不变（原函数零改动）；新口径 pixel_prf/aggregate_pixel 与之并存。
- 全文见 bench/RESULTS.md（append-only）。

## 7. P5 服务层（达成，存储真链待核查）

- HTTP 经网关 35/35：image→task→report(json/html)→evidence→objection(201)→50 文件批量(202, 50 ids)→
  /upload 兼容层→capabilities→stats；另有 readyz/metrics、P0-0 旁路回归、audio 经网关检测→task done→report 3 步链。
- 错误码 8 类均有测试：401（无/错 key）、403（viewer 越权）、413（1 KB 上限覆盖）、415（错误扩展名）、
  422（坏图/51 文件/GT 尺寸不符）、429（限流/配额各一）、501（PDF/自定义算法）、503（双通道关闭）。
- 图像存证链 4 步：ingest→detect→arbiter→report；四模态存证链 3 步：ingest→detect→report；
  report_sha256 64 位（smoke 断言）。
- **待核查**：MySQL/Redis/MinIO 未连真实服务，MemoryRepo/MemoryCache 已验证；重启不丢、真实 SQL、
  worker 消费需 Redis（本机 MemoryCache 跨进程不可见）。

## 8. P6 前端接真（达成源码级）

- verify_no_fake.mjs 扫描 14 个文件：Math.random=0、[98.5,1.2,0.3]=0、api.deepguardian.com=0、
  a1b2c3d4e5f6=0、RG-20240115=0、司法页 setInterval=0、99.2%=0、四模态 501 文案=0、自由检测页假历史=0
  → 9/9 PASS。
- 4 个组件 + services/api.ts + 7 个接真页面 + 类型文件已交付（D:/DG/web，目标副本，不改原仓库）。
- 2026-11-29 追加：free/judicial/report/api_doc 四页接五个模态（image/deepfake/audio/video/text），
  历史表/报告下载不再用静态假数据或“开发中”占位；esbuild 语法解析 14 文件 0 失败。
- **待核查**：无 npm registry，未执行 tsc/vite 构建、未在浏览器打开（X-05 域名亦未定）。

## 9. P7 集成回归与性能（部分达成）

- stub 后端 8 并发（D:\\DG 位置复验）：8/8 成功，wall 166 ms，P50 135 ms，P95 159 ms（仅证明并发链路与线程模型，非真实推理性能；多次运行有波动）。
- 真实推理 P50/P95、8 GB 显存串行化：无 torch/CUDA，**未达成**。

## 10. P8 可选增强（部分达成）

- 视频/音频/文本/深度伪造：2026-11-29 起为基线实现（非 501）；PDF 导出仍 501（X-16）；
  自定义算法上传仍 501（X-09，已在 p-api_doc 说明）。
- gateway：真 Express 4 实现（express_app.js）已写并通过 node --check，但依赖无法安装 → **未跑**；
  零依赖 server.js 已真实启动并代理。

## 11. 里程碑对应（M0-M7）

| 里程碑 | 对应 | 结论 |
|---|---|---|
| M0 | P0 | 部分（/upload 20/20；4 字段在新路由） |
| M1 | P1 | 未达成（无 torch） |
| M2 | P2 | 达成（真实 cv2） |
| M3 | P3 | 达成（六件套+三分支+依据确定性） |
| M4 | P4 | 部分（脚本齐全；三通道 CSV 待 torch） |
| M5 | P5 | 达成（REST 全链+存证链可复核）；真存储待核查 |
| M6 | P6 | 达成源码级（7 项假数据清零）；浏览器待核查 |
| M7 | P7 | 部分（stub 并发通过；真实性能未测） |

## 12. 复现方式

    cd D:/DG
    python -m unittest discover -s inference/tests -t .
    python scripts/smoke.py
    python -m inference.app                      # :8081
    node gateway/src/index.js                    # :8080
    python scripts/http_e2e.py                   # 23 项 HTTP 验收
    node --test gateway/test/
    node web/scripts/verify_no_fake.mjs
    powershell -ExecutionPolicy Bypass -File scripts/verify_all.ps1
## 13. 2026-11-29 对齐复核缺口补齐（42 号方案落地）

本轮把 42 号方案里“本机可闭环”的条目全部落地（A1–A3c、B1–B4、C1–C6、D1、E1），并跑全量回归。

| 编号 | 内容 | 证据（可复跑） |
|---|---|---|
| A1 | `GET/POST /v1/keys/{id}`；密钥接口不返回 `key_hash` | `test_api_compat.py::TestKeysRoutes`（4 例） |
| A2 | 回调 1s/10s/60s 共 4 次尝试（首次 + 3 次重试） | `test_callback.py`（3 例） |
| A3a | `dg:lock:gpu` 接线（`deep.cross_process_lock`，默认关；抢不到锁降级深度通道） | `test_pipeline_lock.py`（3 例） |
| A3b | `dg:cb:retry` 由 worker 续投（`app.callback_retry_enabled`，默认开）；`--drain-callbacks` | `test_worker_callback.py`（3 例）；`python -m inference.worker --drain-callbacks` 打印 `drained=0` |
| A3c | `dg:res` 结果缓存（`app.result_cache_enabled`，默认关；命中返回首次报告 + `cached=true`） | `test_result_cache.py`（3 例） |
| B1 | 传统不可用时 `w=0.15`（非 0） | `test_arbiter.py` 2 处断言 |
| B2 | `scan.json` 含 `stage_summary`；无数据为 `null` | `bench/tests/test_scan_stage.py`（2 例） |
| B3 | `--check-assets` 缺资产 exit 2；`app.health_strict=true` 时 `/healthz` 降级 503 | `TestHealthStrict`（2 例）；`--check-assets` 实测 0 / 2 |
| B4 | `/v1/stats` 仅 admin（editor 403） | `TestKeysRoutes.test_stats_requires_admin`；http_e2e `/v1/stats` 200 |
| C1–C6 | API.md 密钥路由 5 行、CONTRACT 鉴权/网关/`build_legacy_response`/compatibility/trad_mask、RESULTS 依赖口径 | 旧表述 `Select-String` 0 命中 |
| D1 | E01 参数族进配置（τ=500、w=12、D_dis=200、Ts=5、ρ=0.5、σ=0.2、ZNCC 5×5/0.55、ξ=20、s_std=3000）+ `docs/PARAMS_E01.md`；4 图重跑 | `test_traditional.py::TestE01Params`（5 例）；RESULTS.md E01 行 |
| E1 | 五模态能力守卫（2026-11-29 更新：四模态基线实现后，改为“状态如实 + 不返回 501 + calibrated=false”） | `test_capabilities_guard.py`（3 例） |
| S1/S2 | 41 号方案两处自相矛盾按唯一取舍 Patch：`/upload` 只回 `{url}`（4.11）、Redis 6 键（4.6） | 41 号 §6.1 P0/P5 行已改 |

未闭环（条件依赖或范围外，未伪造数据）：

- **D2 双模型真实前向**：本机无 torch/CUDA，deep 仍为 stub/unavailable（待核查）；权重 4 件 1,573,118,432 B 已核实存在。
- **D3 420 组扫描**：依赖 D2 真实 soft，未跑；`scan.json` 保持 `status=待核查`、`rows=[]`。
- **D4 外部数据集 F1 标定**：无 MICC-F600/FAU/GRIP 数据，未跑；4 图无统计效力（X-10）。
- **多模态外部标定**：video/audio/text/deepfake 均无标注集，未跑；阈值保持"待核查"。
- **E2 C 线 SGLC / E3 `/pro-detect`**：范围外，未实现（仅统一文档口径）。
## 14. 多模态基线智能体（2026-11-29 追加，原 ③ 五智能体槽位）

video/audio/text/deepfake 四个接口从 501 改为基线实现（代码 `inference/agents/`，说明 [MULTIMODAL.md](D:/DG/docs/MULTIMODAL.md)）：

| 模态 | 方法 | 证据 |
|---|---|---|
| video | 1fps 最多 6 帧，逐帧复用图像双通道+仲裁；“任一帧 fake 即 fake” | `test_multimodal.py::TestVideoAgent` + 路由用例 |
| audio | WAV PCM 幅度谱相似矩阵找重复段 + 能量突变找拼接 | `TestAudioAgent` 3 例（复制段命中/纯噪声 real/非 WAV 415） |
| text | 字符 n-gram 远端重复段（复制粘贴型） | `TestTextAgent` 3 例 |
| deepfake | 肤色人脸候选 + 高通/8×8 块效应/色度高取证 | `TestDeepfakeAgent` 2 例（无人脸=undetermined / 有人脸返回 schema） |

口径：

- 四模态 **`calibrated=false`**，`s1/s2/w` 置 0 且 `stage=not_applicable`（不是检测分）；
- **2026-11-29 起接口调用落库**：由 `pipeline.run_multimodal` 写 task/report/evidence_file(kind=upload)，
  返回 `persisted=true`、`report_id`、`report_sha256`、`chain_json`（3 步 ingest→detect→report）；
  `GET /v1/task/{id}`、`GET /v1/report/{id}?format=json|html` 可取回；直接调 `agents.analyze` 不落库（无 persisted 字段）；
- 全部阈值/帧抽样参数未标定（X-14），输出仅为证据强度，**不得写成准确率**；
- smoke 40/40 覆盖四模态接口链路 + 落库/报告取回；http_e2e 35/35 覆盖 audio 经网关落库链 + CRAF 响应字段/legacy 契约；
  网关 40 条路由（audio/text/deepfake 改 proxy_internal，deepfake 新增，readyz 新增；异议闭环 3 条与溯源 1 条于 2026-12-05 补齐；证据包 2 条与报告列表 1 条于 P1/P2 补齐；异步单图 1 条于架构补齐；治理面 3 条（总览/审计/重放）与客户端错误 1 条于 v2.3/前端 v2 合入补齐）；
- 前端四页已接线（no-fake 9/9、esbuild 语法 0 失败），但未 tsc/vite build、未浏览器点击验证；
- 未做：报告证据图模板（非图像无六件套）、外部数据集标定；MinIO 两桶已于 2026-12-05 接线（S3 协议实跑，服务端本机为 SeaweedFS，见 docs/DEPLOY.md §1.1）。

## 12. Phase F：前后端融合与真实 GPU 运行（2026-11-29）

环境：`DG/.venv`（Python 3.12.14）+ torch 2.11.0+cu128 / torchvision 0.26.0+cu128（自包含 CUDA runtime 在 `torch/lib`，无需 CUDA Toolkit）；
GPU NVIDIA GeForce RTX 5060 Laptop（8151 MiB，sm_120，driver 621.40）；cv2 5.1.0；Flask 3.1.3。

| 项 | 真实结果 |
|---|---|
| 深度通道真实前向 | `build_channel` device=cuda，预热 1597.4 ms；model_ver mvssnet=080bc6c3 / resfcn=3628f46f（casia 权重 sha256 前 8 位） |
| 单图深度前向 | 256×384，deep=48.16 ms，peak=0.877789，pixel_cov_deep=0.005341 |
| 端到端（经网关 :8080） | 冷启 9043 ms（含权重加载）；warm 386 ms；存证链 detect 步 backend=torch/device=cuda |
| 四组 GT 全链 | 4/4 判 fake；stage=consistent×2、conflict(w=0)、weighted_disagreement；s1/s2/w=0.354/0.880/0、0.419/0.387/0.15、0.339/0.221/0.15、0.400/0/0.15；pairs=11/3/2/0（与传统通道基线一致） |
| bench/results/channels.csv | 由 `bench/eval_channels.py --backend auto` 真实重生成：deep_only micro F1 0.7375 / macro 0.6802，trad_only macro 0.0981，fused micro 0.7572 / macro 0.7462（n=4，无统计效力） |
| 8 并发（真实推理） | 8/8 HTTP 200；wall 2751.7 ms；P50 2382.7 ms；P95 2748.4 ms；min 841.3 / max 2748.4（单卡 GPU 锁串行） |
| 前端构建 | `tsc -p tsconfig.app.json --noEmit` exit 0；`vite build` 13.90 s / 247 modules；入口 767.61 kB（gzip 191.99 kB）、CSS 126.64 kB |
| 同源托管 | `GET http://127.0.0.1:8080/` → 200（397 B index.html）；`/v1/*` 同端口反代；静态层 8 项单测通过（gateway 47/47） |
| http_e2e | 35/35 PASS（经网关，真实 torch/cv2 后端；含 CRAF 三源/evidence_graph 与 legacy 契约断言） |
| batch | 50 文件 202 + 50 task_ids；本机无 Redis 时任务停在 pending（内存队列不跨进程），接 Redis 才能被 worker 消费 |

本轮新增/修改文件：gateway/src/static_web.js、gateway/test/static.test.js、scripts/start_all.ps1（venv 优先 + 读 .env）、
scripts/verify_all.ps1（venv 优先 + 第 9/10 段）、web/scripts/verify_dist.mjs、web/src/services/api.ts（same-origin 模式）、
deploy/Dockerfile.gateway（COPY web/dist）、deploy/docker-compose.app.yml（DG_WEB_DIST）。

仍未闭环：浏览器点击走查（无浏览器自动化）；真 Express 4 未跑；MySQL/Redis/MinIO 未接；420 组网格扫描未跑；
web/dist 为构建产物（随仓库，改页面后需按 web/README.md 第 8 节重跑）。



