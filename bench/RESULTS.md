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
