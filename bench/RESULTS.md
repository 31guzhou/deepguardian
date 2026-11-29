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




