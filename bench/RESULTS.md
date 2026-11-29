暂无实测数据（待核查）

# DG bench 结果记录（B-M1 / B-M2）

## 规则（append-only）

- 本文件**只允许追加**，不得删改已写记录；一行一次运行。
- 实测数据一律由 `D:/DG/bench` 下脚本生成，禁止手写/推算任何指标数字。
- 本机无 torch 时 deep_only/fused 只输出"待核查"占位；无 cv2 时 trad_only 同样只输出占位。
  本机已装 cv2 5.1.0，trad_only 有真实 4 行（见下方实测记录）；记录行备注必须写清依赖状态，不得留空。
- 表格列固定：数据集 / 版本 / 日期 / 脚本 / 备注。

| 数据集 | 版本 | 日期 | 脚本 | 备注 |
|---|---|---|---|---|
| （暂无实测行） | — | — | — | 暂无实测数据（待核查） |

## 三条复跑命令（DG 根目录下执行）

```bash
# 1) 三通道像素指标（4 组 GT；无依赖时只写待核查占位，exit 0）
python bench/eval_channels.py --config config/config.yaml --out bench/results

# 2) 仲裁网格扫描：2 算子族 × 21 权重 × 10 阈值 = 420 组（证据只算一次，缓存复用于 bench/results/cache）
python bench/scan_arbiter.py --config config/config.yaml --out bench/results

# 3) 三级合成金标准：每级 10 张，共 30 张（--evaluate 复用三通道流程）
python bench/synthetic.py --config config/config.yaml --out bench/results --limit 10 --evaluate
```

## 口径备注

- 指标：`inference/metrics/pixel.py` 的 `pixel_prf` + `aggregate_pixel`；micro 与 macro 同时输出。
- 4 组样例图只能作**基线**，不足以支撑准确率/F1 结论（方案 7.2 第 9 条）。
- 扫描只给阈值敏感性平台，不是调参结论；默认 0.50 只是初值（方案 7.3）。
## 实测记录（append-only，逐次追加）

| 数据集 | 版本 | 日期 | 脚本 | 备注 |
|---|---|---|---|---|
| 4 组 GT 样例（data_example） | DG 1.0.0 / opencv 5.1.0 真实 SIFT / 无 torch（深度通道未参与） | 2026-11-29 | D:/DG/scripts/measure_trad_baseline.py | 仅 trad_only 真实基线；参数为方案初值、未标定；f1=0.0828/0.1505/0/0，macro=0.0583；4 图无统计效力，**不得作为准确率结论** |
| 4 组 GT 样例（stub 双通道） | DG 1.0.0 / deep=stub / trad=stub | 2026-11-29 | bench/eval_channels.py --backend stub | 仅验证流程可跑，backend=stub；数字不代表真实推理（待核查） |
| 4 组 GT 样例（data_example，E01 参数族） | DG 1.0.0 / opencv 5.1.0 真实 SIFT / 无 torch | 2026-11-29 | D:/DG/scripts/measure_trad_baseline.py | E01：τ=500、w=12、D_dis=200、Ts=5、ρ=0.5、σ=0.2、α=5、ZNCC 5×5/0.55、ξ=20、s_std=3000；f1=0.0900/0.3022/0/0，macro=0.0981；4 图无统计效力，**不得当准确率结论**，也不得称"提升"（参数族同时改变） |
| （对照）旧初值参数 | DG 1.0.0 / opencv 5.1.0 / 无 torch | 2026-11-29 | 旧配置副本 → trad_baseline_real_cv2_legacy_params.csv | 旧参数存档：f1=0.0828/0.1505/0/0，macro=0.0583；只用于改动前后对照，不作效果结论 |

### 2026-11-29 真实 cv2 trad_only 基线细节

- 输出：bench/results/trad_baseline_real_cv2.csv（4 行，逐图）
- 环境：opencv-python-headless 5.1.0、numpy 2.3.5、python 3.12.14；torch 未安装 → deep_only/fused 未计算（待核查）
- 逐图：pairs 11/3/1/0，clusters 1/1/1/0，cluster_area_ratio 0.841/0.397/0.005/0，ms 257/180/65/60
- 结论：六环节在真实图上跑通且可复现；F1 低是因为 S_std、R_ratio、Z_thr、谱聚类合并阈值等均为**未标定初值**
  （方案 3.6 参数表已列标定步骤），不能解读为算法效果；4 图亦无统计效力（X-10）。

### 2026-11-29 E01 参数族 rerun（同 4 图，仅换参数）

- 输出：bench/results/trad_baseline_real_cv2.csv（4 行，逐图）；旧参数结果保留为
  bench/results/trad_baseline_real_cv2_legacy_params.csv。
- 参数：见 `docs/PARAMS_E01.md`（τ=500 倾向向量、w=12 近邻、D_dis=200、Ts=5、ρ=0.5、
  σ=0.2、α=5、ZNCC 5×5/0.55、ξ=20、s_std=3000）。
- 逐图：pairs 11/3/2/0，clusters 1/1/1/0，area 0.658/0.160/0.001/0，ms 240/121/183/154，
  f1=0.0900/0.3022/0/0，macro=0.0981。
- 口径：这次改动同时换了 9 个参数，**差值不能归因到单一参数，也不构成“效果提升”结论**；
  4 图无统计效力（X-10），要下结论必须按 41 §7.2/§7.3 扩到外部数据集。

### 2026-11-29 CRAF 统一引擎：内核级 4 图基线（K1/K2/K3/K4/K5）

- 脚本：`D:/DG/var/real_eval.py`（开发期回归脚本，非正式 bench 执行器）；数据：data_example 4 张 256×384
- 口径：paper 参数（contrast 0.1、Φ=0.05、S_std=3000 双向归一化、paper 重叠分层）；deep 通道未参与；
  指标 = 像素级 F1（掩膜 vs GT），`calibrated=false`
- 逐图 F1（K1 / K2 / K3 / K4 / K1+K3 / 四内核并集 / K5）：

| 图 | K1 | K2 | K3 | K4 | K1+K3 | 四内核并集 | K5 | prep ms | kp/pairs |
|---|---|---|---|---|---|---|---|---|---|
| Tp_D_CRN_M_N_pla00035 | 0.089 | 0.071 | 0.000 | 0.000 | 0.089 | 0.089 | 0.000 | 369 | 648/30 |
| Tp_D_CRN_S_N_nat00033 | 0.195 | 0.000 | 0.000 | 0.000 | 0.195 | 0.195 | 0.000 | 381 | 483/5 |
| Tp_S_NNN_S_O_pla00077 | 0.023 | 0.429 | 0.000 | 0.000 | 0.023 | **0.220** | 0.000 | 406 | 1617/31 |
| Tp_S_NRN_S_N_pla00005 | 0.000 | 0.000 | 0.010 | 0.000 | 0.010 | 0.010 | 0.000 | 396 | 1387/41 |

- 可读的唯一结论：**K2 在拼接样例（S 类）上把 K1 的 0.023 抬到并集 0.220**；K3 在另一图上补出 0.010。
  这是"每个内核有不同作用面"的第一个真实证据，但**4 图无统计效力（X-10），不得当准确率结论**，
  也不得与旧 trad_only 记录（0.09/0.30/0/0）比较——参数族与尺度归一化同时变了（CRAF_DESIGN §11.2）。
- K5 在 4 图上全 0：分辨率 384×256、复制位移接近 min_dist=50 下限，属 P6 的适用边界（见 CRAF_DESIGN §11.4）。

### 2026-11-29 CRAF 三通道端到端 + 消融预览（4 图，**无统计效力，仅回归**）

- 脚本：`D:/DG/var/smoke_e2e4.py` / `var/abl_preview.py`（开发期）；条件：deep 通道关闭，只跑 CRAF（稀疏+块级+稠密），blocks.enabled=true
- 端到端：4 图全部 `mode=unified`，稀疏+块级两源稳定；Q 产出 `status=ok`、`qf_est≈88.4~90.5`（对 JPEG90 量级判断正确），
  R7 因此触发 → 稠密通道接入 → 有 3 图变成**三源**（dense+sparse+block）仲裁；耗时 383~738 ms/图（blocks 21~22ms、dense 38~49ms）
- 消融预览（最终框级 F1，macro）：

| 配置 | 逐图 F1 | macro | 均值耗时 |
|---|---|---|---|
| dense 开（Q 可信→R7 生效） | 0.099 / 0.000 / 0.183 / 0.000 | 0.0705 | 641 ms |
| dense 关 | 0.099 / 0.000 / 0.205 / 0.000 | 0.0760 | 578 ms |
| dense 开但 Q 门控关闭（min_confidence=0.99） | 0.099 / 0.000 / 0.205 / 0.000 | 0.0760 | 558 ms |

- 诚实结论：在这 4 张 256×384 样例上 **K5 稠密通道没有增益**（拼接样例 0.205→0.183，被稠密软图的误检稀释）。
  原因是 K5 的适用边界（复制位移 ≥ `min_dist`=50px、块数足够）在这些样例上不成立。
  **这是负面结果，照写；K5 的价值必须用可控合成集（`bench/synth_gen.py`，位移可设 60~120px）证明，不得用这 4 图下结论。**
- Q 门控：`quality.min_confidence` 0.5→0.4（**重标**，非放宽）：confidence 是本项目自定显著度公式，JPEG90 实测 0.45~0.48
  而 qf 准确（88~91）；0.5 会让 Q 永远不可用、自适应调制形同虚设。该值仍标"待标定"。

### 2026-11-29 CRAF 性能预算实测（deep 关闭，隔离传统/块级/稠密侧）

- 脚本：`D:/DG/var/perf_budget.py`；图：程序化合成（含平移复制区），JPEG QF=88
- 结果（单图墙钟，CPU；无 GPU 深度通道）：

| 分辨率 | 模式 | total | 其中 blocks | 其中 CRAF 通道 | 其中仲裁 |
|---|---|---|---|---|---|
| 1920×1080 | unified | 1262 ms | 510 ms | 1177 ms | 48 ms |
| 1920×1080 | legacy | 559 ms | — | — | 21 ms |
| 3840×2160 | unified | 2848 ms | 1332 ms | 2494 ms | 305 ms |
| 3840×2160 | legacy | 1273 ms | — | — | 90 ms |

- 口径：unified 比 legacy 慢，主要成本是 **K6 块级 Q 估计**（1080p 0.51s / 4K 1.33s）与四内核并集；
  仍在 CRAF §7.3 的 UFE ≤ 8s（CPU）预算内；深度通道（GPU ~0.5s）另计。
- 待优化项（不进本次范围）：Q1 搜索对块数线性增长，4K 上可先降采样估计 Q 再回投（需标定，属性能优化）。

### 2026-11-29 CRAF 消融矩阵（真实底图评测集 realA，**24 张，无统计效力，方向性判断**）

- 生成：`python -m bench.gen_eval_set --out var/evalset --set realA --limit 48` → 取前 24 张（4 张真实底图 × 平移/旋转/缩放/翻转 × QF × 面积桶 × 拼接）
- 执行：`python -m bench.ablation --set-dir var/evalset/realA --out bench/results/ablation_realA.csv --limit 24`
  （deep 关闭，只测 CRAF 三通道；dense 强制 enabled 以便 K5 消融非空操作；git 8960849）
- 条件样本：clean n=18、strong_compress n=6、multi_region n=0（本集无多区域样本 → nan）
- **"去掉构件"全部走真实开关**（craf.drop_kernels / disable_routing / disable_q / force_two_source /
  dense.enabled / blocks.enabled / arbiter.removal.enabled），不是改阈值

**clean（n=18）基线 P=0.198 R=0.195 F1=0.196 IoU=0.084；去掉各构件后：**

| 去掉 | P | R | F1 | IoU | 读法 |
|---|---|---|---|---|---|
| K1 | 0.221 | 0.173 | 0.194 | 0.089 | 召回↓精度↑：K1 提供召回，代价是精度 |
| K2 | 0.128 | 0.115 | **0.121** | **0.035** | 全面崩塌：clean 条件下 K2 不可替代 |
| K3 | 0.186 | **0.329** | **0.237** | 0.106 | 召回翻倍但仍偏低精度 → K3 是高召回/低精度构件，clean 下拖 F1 |
| K4 | 0.198 | 0.195 | 0.196 | 0.084 | 本集无变化（K4 的 RLHF/方向过滤在此集未触发差异） |
| K5 | 0.297 | 0.182 | **0.226** | 0.080 | 精度↑召回略↓：clean 下稠密软图稀释了稀疏证据（负面结果） |
| K6 | **0.354** | **0.063** | **0.107** | **0.026** | 召回塌陷：K6 是"与 GT 重叠的那部分证据"的主要来源 |
| Q | 0.257 | 0.189 | 0.217 | 0.084 | Q 打开了 R7→K5，收益为负（链路耦合，非 Q 本身） |
| routing | 0.173 | **0.241** | 0.202 | 0.058 | 固定 K1+K3 反而召回更高、精度更低：路由在 clean 上≈中性 |
| N_source（退回两源） | 0.242 | 0.117 | **0.158** | 0.054 | 三源融合↑0.038：块级源经仲裁真实起作用 |
| dual_factor_weight / removal_joint | — | — | 0.196 | — | 本集无场景矩阵值/无移除类样本 → 无差异（不是"没用"，是未触发） |

**strong_compress（n=6）基线 P=0.069 R=0.138 F1=0.092；去掉后 F1：**

| 去掉 | F1 | 读法 |
|---|---|---|
| K1 | 0.061 | K1 在高压缩下重要（−0.031） |
| K3 | 0.069 | −0.023：K3 方向反转（clean 拖累、强压缩贡献） |
| K5 | 0.074 | −0.018：强压缩下稠密通道转为正贡献 |
| K6 | 0.061 | −0.031：K6 两种条件下都重要 |
| routing | **0.053** | −0.040：路由在强压缩下贡献最大 |
| N_source | 0.061 | −0.031：三源融合在强压缩下也重要 |
| K2 / K4 / Q | 0.092 | 本集无差异 |

**可用结论（只能这么说）**：
1. **K6（块级）、K2（对侧约束）、N 源融合**在这份集上是稳定的正贡献；
2. **K1/K3** 是召回-精度互补对：K1 偏精度、K3 偏召回，强压缩下两者都转为正贡献；
3. **K5 与 Q→R7 的耦合**在 clean 下是负贡献（精度↑但 F1↓），在强压缩下转为正贡献；
   → K5 默认关闭（`dense.enabled=false`）是对的，是否默认开启必须等公开集消融；
4. **不得**把本表写成"提升 X%"：24 张、单一底图来源、无统计效力；multi_region 条件为空。





### 2026-11-29 真 GPU 三源端到端（首次）

- 脚本：`D:/DG/var/gpu3/run_gpu3.py`（开发期脚本，gitignored）；调用路径 `inference.orchestrator.pipeline.run_upload_pro`（与 `/upload_pro` API 同一路径，`analyze_image` 内统一 CRAF 分支）。
- 条件：`.env` 真实后端（DG_DEEP_BACKEND=torch / DG_DEVICE=cuda / DG_TRAD_BACKEND=cv2 / DG_ALLOW_STUB=false），
  cfg.with_override：craf.enabled=true、deep.enabled=true、deep.backend=torch、deep.device=cuda、traditional.backend=cv2、craf.emit_graph=true。
  GPU：NVIDIA GeForce RTX 5060 Laptop GPU（8123.8 MiB）；torch 2.11.0+cu128；权重 4/4 齐（`python -m inference.app --check-assets` → weights=4/4 samples=4 ok=True）。
- warmup（不计入逐图）：deep 首次加载 6999 ms（含内部 zeros 预热 1660 ms）；首图整跑 812 ms。
  deep.model_ver：mvssnet=080bc6c3 / resfcn=3628f46f，device=cuda，backend=torch。
- 主表 = 任务指定 override（dense.enabled 保持 config 默认 false）；图均 <4K（无需 resize，data_example 本即 256×384~384×256，splice 384×320）。

| 图 | 尺寸 | deep_status | sources | craf_mode | 总耗时 ms | deep_ms | VRAM 峰值 MB | 结论 |
|---|---|---|---|---|---|---|---|---|
| Tp_D_CRN_M_N_pla00035_pla00033_10997.jpg | 384×256 | ok | dense,sparse,block | unified | 776.8 | 67.5 | 1037.8 | 三源仲裁；dense=MVSS×ResFCN（K5-C 未跑） |
| Tp_D_CRN_S_N_nat00033_cha00086_11502.jpg | 384×256 | ok | dense,sparse,block | unified | 555.5 | 92.4 | 1037.8 | 三源仲裁；sparse 源得分 0（未贡献） |
| Tp_S_NNN_S_O_pla00077_pla00077_11212.jpg | 256×384 | ok | dense,sparse,block | unified | 889.4 | 75.6 | 1037.8 | 三源仲裁 |
| Tp_S_NRN_S_N_pla00005_pla00005_10937.jpg | 384×256 | ok | dense,sparse,block | unified | 935.9 | 62.3 | 1037.8 | 三源仲裁；R6/R7 同时命中 |
| splice-translate-00-09.png（realA） | 384×320 | ok | dense,sparse,block | unified | 646.7 | 75.6 | 1037.8 | 三源仲裁 |

- 均值（5 图）：总耗时 760.9 ms、deep_ms 74.7 ms、craf_channels 687.8 ms、仲裁 1.5~2.6 ms；
  VRAM 峰值 1037.8 MB（含权重常驻基线 763.5 MB），**深度前向显存增量 274.3 MB（5 图一致，reset_peak 后 max_memory_allocated 增量）**。
  **本表 5 图样本，无统计效力，仅证明真实 GPU 三源链路可跑通，不作准确率/性能结论。**
- 深度通道是否真跑 GPU（本次核心）：**是**。逐图 `metrics.deep_status=ok`、`metrics.backend=torch`、`metrics.device=cuda`，
  `craf.sources` 含 `dense` 且 `source_scores.dense>0`（0.3388~0.4188），5/5 全满足；deep 未降级（degraded=false）。
- 三源是否同时 ok：**是，5/5**（`craf.sources=["dense","sparse","block"]`，sparse/block 均 status=ok，三源仲裁未降级 `craf.plan.degraded_reason=null`）。
  但主表 dense 源只有 MVSS×ResFCN：config `dense.enabled=false` → 路由 R7 已命中（Q status=ok、qf_est=83.0~90.5、confidence 0.408~0.463）却被
  `K5-OFF` 规则覆盖，plan.reasons 原文 `"dense.enabled=false，稠密通道未接入主流程"` → K5-C(CHFM) 未跑（`craf.dense=null`）。
  补跑同一 5 图 + `dense.enabled=true`：K5-C 真跑通（`craf.dense.status=ok`、variant=chfm、dense_ms=35.7~55.9 ms），
  dense 源得分 2 图由 0.4188→0.4592、0.3388→0.4377（noisy-OR 并集生效），其余 3 图不变；三源仍 5/5。
- 延迟与基线对比（c）：docs 的 deep-off 基线是 1080p/4K 合成图（unified 1.26 s / 2.85 s），本批图仅 0.098~0.123 MP，
  且 `craf.plan.upscale=true`（R0 把短边放大到工作预算）→ 总耗时与 1080p 基线同量级但**分辨率与图源都不同，不可直接相减**；
  同 5 图 deep-off 对照（deep.enabled=false，两源 sparse+block）总耗时均值 931.0 ms > deep-on 760.9 ms，差值集中在 craf_channels
  （deep-off 872.8 ms vs deep-on 687.8 ms，即 CPU 侧 K6/Q/稀疏逐轮波动；5 图无统计效力）；深度 GPU 前向与传统通道并行，
  **总耗时增量≈0，隔离成本 deep_ms 均值 74.7 ms**（=历史 docs 里 "GPU ~0.5s 另计" 的实测下限）。
- 附注：splice 图 deep-off 判 real、deep-on(A/B) 判 fake（confidence 99.3），说明 dense 源改变了仲裁证据；单图个例，不作结论。

### 2026-11-29 realB 评测集（多区域 / 移除 / 三次压缩全条件）消融矩阵

- 评测集：`python -m bench.gen_eval_set --out var/evalset --set realB --limit 120 --bases <4 张 720p~1.6K 真实照片> --max-side 1200`
  → **104 张**，4 张真实底图 × 26 种模式；条件样本数 **clean 36 / strong_compress 28 / multi_region 24 / removal 24**。
  此前 realA 的 `multi_region n=0` 与 `recall_removal=nan` 两个空白由此补上。
- 底图不来自 data_example（那 4 张只有 256×384），改为本机真实照片（KEDSGAN 数据目录下的 Twitter/Weibo/FakeTT 图），
  来源路径、尺寸与 sha256 前 8 位记录在 `var/evalset/realB/manifest.json` 的 `bases` 字段，可核对。
- 执行器：`python -m bench.ablation --set-dir var/evalset/realB --out bench/results/ablation_realB.csv`
  （12 构件 × 4 条件 × 10 指标 = 480 行；全部走 config 真实开关；`dense.enabled` 在矩阵内强制开，否则 K5 消融是空操作）。
- **104 张、4 张底图来源、无负样本 → 仍无统计效力**：`image_F1` 不可算，只能作方向性判断，禁止写成准确率。

### 各条件基线（去掉构件前）

| 条件 | n | P | R | F1 | IoU |
|---|---|---|---|---|---|
| clean | 36 | 0.1874 | 0.2115 | 0.1987 | 0.1201 |
| strong_compress | 28 | 0.0813 | 0.1332 | 0.1010 | 0.0622 |
| multi_region | 24 | 0.1297 | 0.1770 | 0.1497 | 0.0715 |
| removal | 24 | 0.0551 | 0.1131 | 0.0741 | 0.0350 |

**clean（n=36）去掉构件后 F1 / ΔF1：**

| 去掉 | P | R | F1 | ΔF1 | IoU |
|---|---|---|---|---|---|
| K1 | 0.2156 | 0.1313 | 0.1632 | -0.0355 | 0.0898 |
| K2 | 0.1853 | 0.1839 | 0.1846 | -0.0141 | 0.0930 |
| K3 | 0.1866 | 0.2096 | 0.1974 | -0.0013 | 0.1189 |
| K4 | 0.1874 | 0.2115 | 0.1987 | +0.0000 | 0.1201 |
| K5 | 0.1678 | 0.1653 | 0.1665 | -0.0322 | 0.1010 |
| K6 | 0.4767 | 0.1450 | 0.2224 | +0.0237 | 0.0755 |
| Q | 0.1873 | 0.2115 | 0.1987 | -0.0000 | 0.1201 |
| routing | 0.1621 | 0.1376 | 0.1489 | -0.0498 | 0.0733 |
| dual_factor_weight | 0.1873 | 0.2115 | 0.1987 | -0.0000 | 0.1201 |
| removal_joint | 0.1874 | 0.2115 | 0.1987 | +0.0000 | 0.1201 |
| N_source | 0.4767 | 0.1450 | 0.2224 | +0.0237 | 0.0755 |

**strong_compress（n=28）去掉构件后 F1 / ΔF1：**

| 去掉 | P | R | F1 | ΔF1 | IoU |
|---|---|---|---|---|---|
| K1 | 0.1239 | 0.0814 | 0.0983 | -0.0027 | 0.0442 |
| K2 | 0.0749 | 0.1060 | 0.0878 | -0.0132 | 0.0475 |
| K3 | 0.0786 | 0.1278 | 0.0973 | -0.0036 | 0.0577 |
| K4 | 0.0813 | 0.1332 | 0.1010 | +0.0000 | 0.0622 |
| K5 | 0.0779 | 0.1201 | 0.0945 | -0.0065 | 0.0549 |
| K6 | 0.2358 | 0.0587 | 0.0940 | -0.0070 | 0.0368 |
| Q | 0.0813 | 0.1332 | 0.1010 | +0.0000 | 0.0622 |
| routing | 0.0705 | 0.0930 | 0.0802 | -0.0208 | 0.0400 |
| dual_factor_weight | 0.0813 | 0.1332 | 0.1010 | +0.0000 | 0.0622 |
| removal_joint | 0.0813 | 0.1332 | 0.1010 | +0.0000 | 0.0622 |
| N_source | 0.2358 | 0.0587 | 0.0940 | -0.0070 | 0.0368 |

**multi_region（n=24）去掉构件后 F1 / ΔF1：**

| 去掉 | P | R | F1 | ΔF1 | IoU |
|---|---|---|---|---|---|
| K1 | 0.1552 | 0.0683 | 0.0949 | -0.0548 | 0.0339 |
| K2 | 0.1217 | 0.1564 | 0.1369 | -0.0128 | 0.0616 |
| K3 | 0.1267 | 0.1718 | 0.1459 | -0.0038 | 0.0657 |
| K4 | 0.1297 | 0.1770 | 0.1497 | +0.0000 | 0.0715 |
| K5 | 0.1367 | 0.1754 | 0.1537 | +0.0040 | 0.0704 |
| K6 | 0.1787 | 0.0939 | 0.1231 | -0.0266 | 0.0369 |
| Q | 0.1298 | 0.1781 | 0.1502 | +0.0005 | 0.0716 |
| routing | 0.1287 | 0.1548 | 0.1405 | -0.0092 | 0.0605 |
| dual_factor_weight | 0.1298 | 0.1781 | 0.1502 | +0.0005 | 0.0716 |
| removal_joint | 0.1297 | 0.1770 | 0.1497 | +0.0000 | 0.0715 |
| N_source | 0.1787 | 0.0939 | 0.1231 | -0.0266 | 0.0369 |

**removal（n=24）去掉构件后 F1 / ΔF1：**

| 去掉 | P | R | F1 | ΔF1 | IoU |
|---|---|---|---|---|---|
| K1 | 0.0108 | 0.0105 | 0.0106 | -0.0635 | 0.0099 |
| K2 | 0.0611 | 0.1058 | 0.0775 | +0.0034 | 0.0332 |
| K3 | 0.0552 | 0.1131 | 0.0742 | +0.0001 | 0.0350 |
| K4 | 0.0551 | 0.1131 | 0.0741 | +0.0000 | 0.0350 |
| K5 | 0.0626 | 0.1129 | 0.0805 | +0.0064 | 0.0347 |
| K6 | 0.0010 | 0.0003 | 0.0004 | -0.0737 | 0.0002 |
| Q | 0.0551 | 0.1131 | 0.0741 | +0.0000 | 0.0350 |
| routing | 0.0713 | 0.1056 | 0.0851 | +0.0110 | 0.0329 |
| dual_factor_weight | 0.0551 | 0.1131 | 0.0741 | +0.0000 | 0.0350 |
| removal_joint | 0.0551 | 0.1131 | 0.0741 | +0.0000 | 0.0350 |
| N_source | 0.0010 | 0.0003 | 0.0004 | -0.0737 | 0.0002 |


**可直接读的结论（方向性，非准确率）：**

1. **K6（块级）是移除类定位的唯一支撑**：去掉 K6 后 removal F1 0.0741→0.0004、IoU 0.0350→0.0002。
   同一张表里 `N_source（退回两源）` 的数值与"去掉 K6"逐位一致——因为本集里退回两源就等于去掉块级源，
   所以 **N 源融合自身的增益无法在这份矩阵里与 K6 分离**，需要另设"三源都在、只换融合公式"的开关才能单独验（已记为缺口 B8）。
2. **K6 在 clean 上净负**：去掉后 F1 +0.0237、IoU 0.1201→0.0755。块级通道在无强压缩的干净图上是假阳来源，
   但在 removal/multi_region 上不可替代 → **不能按单一条件开关 K6**，正确口子是 `arbiter.matrix` 场景矩阵按场景调权（当前矩阵为空，待标定）。
3. **K1（谱聚类）是多区域与移除的召回主力**：去掉 K1 后 multi_region F1 −0.0548、removal −0.0635、clean −0.0355。
4. **K2（对侧约束）在强压缩与多区域下正贡献**（−0.0132 / −0.0128），clean 上 −0.0141。
5. **K5/K3 在本集上幅度很小**：K5 clean −0.0322（正贡献）、multi_region +0.0040、removal +0.0064；K3 各条件 |ΔF1| ≤ 0.0036。
   与 realA 的"K5 在 clean 为负、强压缩转正"方向不完全一致，说明 K5 的默认开关必须等公开集；当前 `dense.enabled=false` 结论保持不变。
6. **K4 / Q / dual_factor_weight / removal_joint 四行为 0**，读法必须是"本集未触发"而不是"没用"：
   K4 未被路由选中（本集 kernels 基本是 K1/K3/K2）；Q 置信度实测约 0.6，`quality.min_confidence` 0.3~0.5 不会翻转 status；
   dual_factor 对三源同乘 `c_factor`，在相对融合中被约掉；`removal_joint` 未置位（块级 peak 够、但 sparse.score/uniform_outside 门槛未满足）。
7. **移除类的像素级定位仍是最弱一环**：baseline F1 0.0741 / IoU 0.0350；inpaint 与 diffuse 补全在 0.8MP 底图上几乎定位不到，
   clone 补全（背景克隆）能被自相似证据抓到——开发期探针（`var/probe_removal3.py`，非本表）在同一方法、720p~1.6K 图上 clone 的 F1 可到 0.28~0.34。
   **这是本轮最需要标定的能力缺口**（记为 B7），不是"没有样本"：三种移除补全都有 GT，样本在 `var/evalset/realB/img/removal-*`。

复跑：

    python -m bench.gen_eval_set --out var/evalset --set realB --max-side 1200 --bases <manifest.json 里 bases 的 4 条路径>
    python -m bench.ablation --set-dir var/evalset/realB --out bench/results/ablation_realB.csv

### 2026-11-29 阈值敏感性（OFAT；**不是标定**）

- 脚本：`bench/sensitivity.py`；执行：`python -m bench.sensitivity --set-dir var/evalset/realB --out bench/results/sensitivity_realB.csv`
  口径 = 一次只动一个轴、其余取 `config/config.yaml` 原值，全部 104 张跑完后按条件聚合（避免消融矩阵那样每条件重跑）。
- CSV：`bench/results/sensitivity_realB.csv`（列 axis/axis_value/condition/metric/value/n/note）。
- **这仍然不是标定**：无负样本、不做 ROC/PR 定点；只回答"阈值往哪边挪、指标怎么变、平台区在哪"。
- 表内 `recall_removal` 恒为 1.0（全部样本都是篡改样本 → 图像级召回无判别力），故不列；
  `latency_ms` 因与消融矩阵并行执行不可比，也不列（数值留在 CSV）。

| 轴 | 取值 | n | __all__ | clean | strong_compress | multi_region | removal |
|---|---|---|---|---|---|---|---|
| （基线） | — | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| routing.min_pairs_density | 8 | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| ↳ Δ vs 基线 | 8 | 104 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| routing.min_pairs_density | 12 | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| ↳ Δ vs 基线 | 12 | 104 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| routing.min_pairs_density | 20 | 104 | 0.1467 | 0.2138 | 0.0977 | 0.1487 | 0.0362 |
| ↳ Δ vs 基线 | 20 | 104 | +0.0032 | +0.0151 | -0.0033 | -0.0010 | -0.0379 |
| routing.min_pairs_density | 30 | 104 | 0.1441 | 0.2236 | 0.1067 | 0.1293 | 0.0004 |
| ↳ Δ vs 基线 | 30 | 104 | +0.0007 | +0.0249 | +0.0058 | -0.0204 | -0.0737 |
| quality.min_confidence | 0.3 | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| ↳ Δ vs 基线 | 0.3 | 104 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| quality.min_confidence | 0.5 | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| ↳ Δ vs 基线 | 0.5 | 104 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| quality.min_confidence | 0.7 | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| ↳ Δ vs 基线 | 0.7 | 104 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| quality.min_confidence | 0.9 | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| ↳ Δ vs 基线 | 0.9 | 104 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| arbiter.block_weight | 0.3 | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| ↳ Δ vs 基线 | 0.3 | 104 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| arbiter.block_weight | 0.5 | 104 | 0.1434 | 0.1987 | 0.1010 | 0.1497 | 0.0741 |
| ↳ Δ vs 基线 | 0.5 | 104 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| arbiter.block_weight | 0.8 | 104 | 0.1037 | 0.1201 | 0.0943 | 0.1315 | 0.0554 |
| ↳ Δ vs 基线 | 0.8 | 104 | -0.0397 | -0.0786 | -0.0067 | -0.0182 | -0.0188 |

**读法（事实，不是推荐值）：**

1. `routing.min_pairs_density`：8 与 12 逐位相同；20 起 clean 回升（ΔF1 +0.0151）但 removal 掉 −0.0379；
   30 时 removal 塌到 0.0004（−0.0737）、multi_region −0.0204。当前 12 是**保移除侧**的选择
   （K1 在小区域只有 17 对时也能进内核，历史上正是为此把 30 降到 12）。要提阈值必须同时按场景调节，
   否则等于用"关掉移除能力"换 clean 的零点几个点精度。
2. `quality.min_confidence`：0.3~0.9 在像素指标上**完全无差异**。0.9 时 Q-GATE 确实触发（plan.reasons 出现 Q-GATE），
   但最终 mask 不变 → 该门限的作用面只在路由的 Q 调制与状态标记。要标定它需要"按压缩条件分层 + 只看 R7 命中子集"
   的评测；当前继续标"待标定"，不能因为平坦就写成"已验证"。
3. `arbiter.block_weight`：0.3~0.5 平坦（都落在 τ=0.5 的锚定侧，融合公式对该幅值不敏感），0.8 跨到"直接并集"侧后
   全条件下降（__all__ −0.0397、clean −0.0786、multi_region −0.0182、removal −0.0188）。
   → 现值 0.4 在正确一侧；**该轴本质是二值旋钮**（相对 τ 的位置），真正该标的是 τ 与 w 的比值，不是 0.3/0.4/0.5 这三点（B9）。

- 本轮结束仍无任何阈值被标定：全部 `calibrated=false`；本表只用于"选初值区间 + 判断哪个旋钮真有效"。
