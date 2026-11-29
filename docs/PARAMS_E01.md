# E01（TSVCS 论文）参数取证与落地状态

> 目的：把 E01 可读参数逐条落进 `D:/DG/config/config.yaml`，并标明哪些是原文确定值、哪些是假设实现/待核查。
> 来源：`D:/all/2-DG/_技术梳理/E_技术要点/E01_2025-02-10_TSVCS论文.md` 第 62、67–68 行；`D:/all/2-DG/_梳理输出/E0_总览_TSVCS论文版本谱.md` 第 46–52 行。

## 1. 口径纠偏：不是“12 维”

复核结论里出现的“12 维 VCS 倾向向量”与原文冲突：E0 第 49 行写明“取两端各最近 **w=12** 个邻点……重复 **τ=500** 次；用 **T_s=5 像素**生成 0/1 倾向向量（每个匹配对对应一个 **500 维** 0/1 向量）”。
因此唯一取舍：**w=12 是近邻点数，倾向向量是 τ=500 维**。代码按 500 维实现（`traditional.tendency.k=500`），不实现“12 维向量”。

## 2. 参数表

| 参数 | 值 | 语义 | 代码位置 | 状态 |
|---|---|---|---|---|
| L | 13 | SIFT 关键点灰度分层数 | `traditional.gray_levels`、`sift.bin_layers` | 原文确定 |
| ω1 / ω2 | 10 / 30 | 层重叠 / 层宽（a_i=(i-1)(ω2-ω1)、b_i=min(a_i+ω2,255)） | `traditional.layer_overlap/layer_step`、`sift.bin_layers(overlap,step)` | 原文确定（P1 式(2)；`layer_style=paper` 时启用，CRAF K1/K2/K4 共用） |
| 对比度阈值 | 0.1 | SIFT contrastThreshold | `traditional.contrast_threshold` | 原文确定（P1 p.4 §3.1；0.01 为早期待标定值，已校正） |
| G2NN 比值 | 0.5 | 层内 G2NN 停止阈值 | `traditional.r_ratio` | 原文确定 |
| w | 12 | 近邻点数 | `traditional.tendency.neighbors` | 原文确定（采样策略为假设实现） |
| D_dis | 200 | 采样距离约束（像素） | `traditional.tendency.sample_distance` | 原文确定（距离度量假设为源端欧氏距离） |
| τ | 500 | 循环次数 = 倾向向量维数 | `traditional.tendency.k` | 原文确定 |
| T_s | 5 | 像素残差阈值 | `traditional.tendency.t_res` | 原文确定 |
| 稀疏度阈值 Φ | **0.05** | 1 占比低于 Φ 判为误匹配（P1 式：Φ_λ<0.05 剔除） | `traditional.tendency.rho` | **JVCI 2026 终版原值**（0.5 为早期版本，2026-11-29 已校正） |
| α | 5 | 谱聚类预设簇数 | `traditional.spectral.alpha` | 原文确定 |
| σ | 0.2 | 高斯核尺度 | `traditional.spectral.sigma` | 原文确定 |
| ZNCC 窗口 | 5×5 | 定位阶段 NCC 窗口 | `traditional.zncc.window` | 原文确定 |
| T_zncc | 0.55 | ZNCC 命中阈值 | `traditional.zncc.threshold` | 原文确定 |
| ξ | 20 | 可疑区半径系数 r_l = ξ·σ_l | `traditional.zncc.sigma_factor` | 原文确定（σ_l 取值口径为假设） |
| s | 3000/max(M,N)（max>3000 时），否则 1 | 尺度标准化 | `traditional.s_std` | 原文确定（E0 第 47 行） |
| T_e | 20 | 簇合并相似仿射阈值 | 未接线（`spectral.merge.t_*` 仍为待标定值） | 原文数值确定，单位/比较方式**待核查** |

## 3. 假设实现与待核查项（不得当成原文结论）

1. **近邻采样**：原文只写“取两端各最近 w=12 个邻点，以 D_dis=200 约束采样；随机 3 对估仿射”。本实现取“随机锚点 → 源端距离 ≤ D_dis 的对 → 抽 w 个”，用 MAD 稳健最小二乘而非 3 对精确解，属于可复现的工程近似；与原文逐字不一致时以原文可读部分为准重做。
2. **可疑区**：r_l = ξ·σ_l 的 σ_l 取关键点尺度（`MatchPair.src_scale`，SIFT `size`）；无 cv2/stub 路径无尺度时按 1.0 处理。圆盘并集后仅保留区外命中像素为“可疑区内”，属假设实现。
3. **T_e=20**：原文只说“簇间用 T_e=20 判相似仿射变换并合并”，未给比较的量纲；现值 `merge.t_t/t_r/t_s` 保持待标定，未按 20 硬改。
4. **s 公式细节 / 公式(14)(17) 细节**：原文文本不可读，标“待核查”，不写死。
   （2026-11-29 起，对比度阈值 0.1 与层重叠 ω1=10/ω2=30 已从 CRAF 论文精读结果补全，不再"待核查"。）

## 4. 2026-11-29 口径校正（CRAF 落地时，来源：JVCI 2026 终版 PDF 文本层）

| 项 | 旧值 | 新值 | 依据 |
|---|---|---|---|
| 稀疏度阈值 Φ | 0.5 | 0.05 | P1 正文 "If Φ_λ<0.05, then the matching … is removed" |
| SIFT 对比度阈值 | 0.01（待标定） | 0.1 | P1 p.4 §3.1 |
| 灰度分层 | 等宽 256/13（无重叠） | ω1=10 重叠 / ω2=30 层宽（stride 20） | P1 p.4 式(2)-(3) |
| 尺度归一化 | 只缩不放 | 双向（长边归一到 S_std，上采样带像素预算） | P1 §3.1 "normalize the image scale to obtain sufficient keypoints" |

> legacy 通道与 CRAF 通道共用上述参数；**因此 2026-11-29 之后的指标不得与之前记录直接比较**（参数族变了，不是代码路径变了）。

## 4. 验收命令

```powershell
python -c "from inference.dgcommon.config import load_config; c=load_config(); print(c.get('traditional.tendency.k'), c.get('traditional.tendency.neighbors'), c.get('traditional.zncc.window'))"
python -m unittest inference.tests.test_traditional -v
```

期望：打印 `500 12 5`；传统通道单测全绿（含倾向位串长度=500、可疑区 ⊆ bbox 用例）。
