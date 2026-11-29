# AIGC / 整幅生成判据族（generated）

> 状态：**M0（契约与接线骨架）已落地，判据 0 个**；M1/M2/M3 依次填入。
> 口径与 `docs/CAPABILITIES.md` 一致：**已落地 ≠ 已标定**；未标定判据只能 `report_only`。

## 1. 边界

本族只做**证据**，不做结论：

- 判据产出 `PredicateOut`（空间后验 `soft` + 自有尺度 `score_raw` + 适用范围 `applicable_to`）；
- 结论仍归 `arbiter.nsource`；判据不得 import `arbiter` / `orchestrator`（避免环形依赖）；
- `generated.enabled=false`（默认）时，主流程逐字节保持既有行为，由
  `inference/tests/golden/generated_parity.json` + `TestGeneratedParity` 锁定。

## 2. 三态与"能不能进融合"

| 态 | 含义 | 允许 |
|---|---|---|
| `planned` | 只有契约与配置位 | 只在 `status()` 里出现 |
| `report_only` | 判据能跑，但无标定表 | 写进报告字段；**不得**作为证据源进 `fuse_n` |
| `fuse` | 有标定表且 `fuse_weight` 给出数值 | 作为 `SourceEvidence` 参与 N 源仲裁 |

判据分与既有源**量纲不可比**（频谱峰的相对显著性 vs 像素覆盖率），所以：

- 归一化一律走 `calib.to_p()`（经验 CDF，p = 该分高于标定集多少比例的真样本）；
- 标定表与 `applicable_to` 绑定，适用范围变了必须重标（`to_p` 会直接拒绝）；
- **没有任何自动兜底**：缺表就返 `None`，调用方不得把它当 0.5 或 0 用。

## 3. 判据清单

| 名 | 级别 | 针对 | 适用范围 | 预期（单判据 AUC） | 边界 |
|---|---|---|---|---|---|
| `compress_history` | L1 | 真实成像链路的多级压缩 vs 整幅生成的干净单次压缩 | any | 0.65–0.75 | 与 K6 块通道同源，须去相关 |
| `spectral` | L2 | GAN 上采样棋盘伪影（径向平均谱周期峰）；**单向判据**：低分=无意见 | generated_image | GAN 0.68–1.00 | 实测对扩散模型**完全反向**（Midjourney/Wukong 0.000，SD15 0.013），见 §12 |
| `noise` | L2/L3 | 噪声场与内容解耦（NPR-lite：高通残差局部方差的邻域一致性） | any | 0.60–0.72 | 重压缩转发后退化 |
| `layout` | L3 | 整页替换 / 贴结论行 / 改金额（表格线周期、行高列宽方差、笔画宽度） | document | 0.75–0.88 | 只对版式材料成立 |
| `recon_error` | L2′ | 重建误差（AEROBLADE/DIRE 类） | generated_image | 0.85+ | 需权重与 GPU；M3，默认关 |

四级跨模态（唇音同步 / 时序一致性）**不在本族**：它在 `inference/agents/` 侧，走 A/V 配对路径，
见 `docs/MULTIMODAL.md`；两条路径共用本族的"证据只上报、归一化后才可比"口径。

## 4. 与仲裁的接线（M1）

`arbiter.nsource.arbitrate_sources` 目前**只认 `kind ∈ {dense, sparse, block}`**，其它 kind 会被
`for s in [dense, block, sparse]` 静默忽略。因此 M1 必须：

1. 判据 → `SourceEvidence(kind="gen:<name>", soft=..., score=..., density=...)`；
2. 求和循环里追加**已标定**的生成源，权重取自 `generated.predicates.<name>.fuse_weight`；
3. 两源 `dense+sparse` 的 B03 分支**不动**（金标准：`_two_source_b03` 逐位一致有单测）；
4. 只有生成源的输入要能被仲裁（不允许 `raise "没有任何可用证据源"`）。

这四条都改在同一个函数里，所以 §1 的 parity golden 是硬门槛。

## 5. 里程碑

| 阶段 | 交付 | 验收 |
|---|---|---|
| **M0** | 契约 `base.py` / 归一化 `calib.py` / 注册表 `__init__.py` / 配置位 / parity golden | 9 项契约测试绿；parity 一致 |
| **M1** | `compress_history` + `spectral` + `noise` + nsource 接入 + 判据单测 | 三判据出 soft/score；未标定不改结论（有断言） |
| **M2** | `layout` + 文档集 + 标定表 + 分组指标 | ≥2 判据 `fuse`；`layout` 在结构化单据 AUC ≥0.75 |
| **M3** | `recon_error`；可选 `/detect/aigc` 端点 | 视 GPU/权重许可 |

## 6. 已知未做（不得当作已实现）

- 判据实现（0 个）、标定表（0 个）、评测集（0 张）——M1 起补齐；
- 未接 `router.CAPABILITIES`：`agi`/AIGC 不作为独立 content_type（M1 只做图像链内部证据源，零接口变更）；
- 句柄式"五级流水"尚未对齐：本族按**判据**组织（可按需增删），不按固定五级顺序串联；
  文档里凡"五级流水已部署"的表述在 M1 前一律不成立（`CAPABILITIES.md` 现为 `unsupported`）。
## 7. 当前实测（M1 后，自建合成集 n=72，**不是结论**）

集：scripts/gen_synth_dataset.py，seed=20261129，6 类 × 12 张，D:\data\generated\synthetic。

| 判据 | AUC | fake 均值 | real 均值 | 读法 |
|---|---|---|---|---|
| compress_history | 0.812 | 0.584 | 0.331 | 方向成立：无编码网格的整幅生成/重写件明显偏高 |
| spectral | 0.578 | 0.250 | 0.002 | 只在 gan_grid 上打到 1.000（其余类 0.00）→ **对 GAN 伪影有效，对非 GAN 样本几乎不响应**，属预期 |
| 
oise | 0.605 | 0.614 | 0.634 | **方向在自建集上未成立**（real 略高），M2 必须用 GenImage/业务材料重标，否则只能 report_only |

口径纪律：
- 自建集只验证**管线与方向**，不能作为对外指标；对外必须给 GenImage（跨生成器）与业务材料两组；
- 
oise 方向不成立这件事要保留在文档里（判据衰减/参数自定的代价），不许在汇报里挑好的说；
- 三判据全部 
eport_only（use_weight: null），未进融合，故上述数字不改变任何既有结论。

## 8. M2/M3 全判据评测与标定管线（n=240 自建集，seed=20261129）

两个新脚本（都在 `scripts/`）：

- `eval_generated.py`：AUC / F1@0.5 / F1@FPR5 / threshold@FPR5，**并且按伪造类别分别算 AUC**（池化 AUC 会被类别异质掩盖，不作为对外口径）；
- `calibrate_generated.py`：只用 **label=0 的真实样本**算经验 CDF → `<calib_dir>/<pred>.json`，`--provisional` 标记临时标定。

分判据 × 分伪造类别 AUC（每类 40 张 vs 真实池 80 张）：

| 伪造类别 | compress_history | spectral | noise | layout | recon_error |
|---|---|---|---|---|---|
| doc_local（局部重绘） | **1.000** | 0.000 | 0.825 | 0.825 | 0.300 |
| doc_swap（整行替换） | **1.000** | 0.000 | 0.838 | 0.825 | 0.300 |
| doc_whole（整幅生成） | **1.000** | 0.000 | 0.825 | 0.825 | 0.300 |
| gan_grid（GAN 伪影） | 0.000 | **1.000** | 0.275 | 0.647 | — |

读法与纪律：

- **compress_history 对"文档类生成/重写"是满分，对 GAN 网格图是反向的（0.000）**——因为棋盘图有强 8 周期结构，被判成"有编码网格"。两者不该同时靠一条判据，正好说明"判据族 + 分组标定"是必需的；
- **spectral 只在 gan_grid 上有效（1.000），其余全 0.000** —— 与"仅 GAN 期生成器"的设计一致，也是判据衰减最直接的证据；
- `noise`/`layout` 在文档类上 0.82-0.84，但真实侧也有高分（假阳性），必须靠 FPR@5% 阈值压；
- `recon_error`（代理版）在文档类上 **0.300，方向反了**——代理（JPEG 往返 PSNR）对"已经模糊过的生成文档"不成立，如实记录，**M3 才谈真 AE/DIRE**；
- 目前**没有任何判据进入融合**（`fuse_weight: null`），所以这些数字不改变任何既有结论。

FPR@5% 阈值（自建集 real 池）：compress_history 0.707、spectral 0.010、noise 0.877、layout 1.000；
这条数字只用于自建集，**不能搬到业务材料**（分布不同）。

## 9. GenImage 真实数据首轮结果（2026-11-30，validation 分片 0，每类 80）

数据：`Tiny-GenImage` validation 分片 0（413 MB，大小校验通过）；真图 80 张（sha256 去重），
7 个生成器各 80 张（**SD14 在本分片内无样本**）。
清单 `D:\data\manifests\genimage_subset_80.csv`；结果 `results_genimage_80.csv` /
`results_genimage_80_by_generator.csv`。

**每个伪造类别 vs 真实池的 AUC**（这才是可用口径；池化 AUC 会被类别异质掩盖）：

| 生成器 | 类型 | compress_history | spectral | noise | recon_error |
|---|---|---|---|---|---|
| BigGAN | GAN | 0.882 | **1.000** | 0.713 | 0.538 |
| VQDM | 扩散 | 0.837 | 0.834 | 0.440 | 0.607 |
| ADM | 扩散 | 0.778 | 0.818 | 0.386 | 0.707 |
| GLIDE | 扩散 | 0.647 | 0.658 | 0.235 | 0.870 |
| Midjourney | 商业 | 0.843 | **0.000** | 0.148 | 0.893 |
| Wukong | 扩散（中文） | 0.703 | **0.000** | 0.261 | 0.631 |
| SD15 | 扩散 | 0.667 | **0.025** | 0.308 | 0.603 |

**结论（本项目的核心实证）**

1. **判据衰减被量出来了**：`spectral` 在纯 GAN（BigGAN）上 **AUC=1.000**，到 Midjourney / Wukong 掉到
   **0.000**，SD15 仅 0.025。不是实现问题，是"频谱周期指纹只对 GAN 上采样伪影成立"的直接后果——
   文档里"单一判据会随生成器迭代失效"从口号变成了可复核的表。
2. `compress_history` 在 7 个生成器上 0.647–0.882，**最稳**；但它衡量的是"编码史"而不是"生成痕迹"，
   业务材料若统一重存为 PNG 会失效（必须按材料分组标定）。
3. `recon_error`（JPEG 往返代理）在 Midjourney 0.893 / GLIDE 0.870，明显好于自建集上的 0.300（反向）：
   该代理在自然图像上成立、在"已被模糊的文档"上不成立——**两个域不能共用一条判据**。
4. `noise` 在真实数据上 **0.148–0.713，多数 <0.5**：方向性失败。**M2 结论：该判据在自然图像上不可用**，
   需重做或降级为"仅文档域"。
5. **`layout` 是文档判据，不得用于自然图像**（`applicable_to=document`）。首轮评测缺门控，
   把文档判据用在 GenImage 上；2026-11-30 已加门控（`analyze_all(material=...)` +
   `craf.material_from_scene`：financial/ticket→document，其余→natural），重跑后该列正确显示 n/a，
   同时 `spectral`/`recon_error` 在文档材料上会被跳过。

真实侧标定（n=80，去重前 640 条）：`calib/genimage/{compress_history,spectral,noise,layout,recon_error}.json`。
注意 `spectral` 真样本 q90=0.000——"FPR 5% 阈值"在该判据上会塌到 0，需要更大的真样本量才能定阈。

**样本量限制（必须随数字一起说）**：每类 80、仅 1 个分片、SD14 缺；AUC 的 95% 置信区间约 ±0.06。
补齐：续下 validation 分片 1–3（`D:\work\scripts\dl_chunks.py`，分块续传）后
重跑 `D:\work\scripts\run_genimage_eval.ps1 -PerClass 150`。

## 10. 加量复跑与 holdout 独立验证（2026-11-30）

分片 0+1 到货后按 **每类 150** 重建子集（2250 行，8 生成器 × 150 假 + 150 真去重母本），
并**只用分片 1** 另建 60/类子集做 **holdout**（分片 1 未参与 v2 参数设定）。

### 10.1 全量（分片 0+1，150/类）分组 AUC

| 判据 | ADM | BigGAN | GLIDE | Midjourney | SD15 | VQDM | Wukong |
|---|---|---|---|---|---|---|---|
| `compress_history` | 0.814 | 0.903 | 0.667 | 0.864 | 0.710 | 0.843 | 0.738 |
| `spectral` | 0.803 | **1.000** | 0.684 | **0.000** | **0.013** | 0.844 | **0.000** |
| `noise`（v2） | 0.735 | 0.780 | 0.904 | 0.652 | 0.786 | 0.619 | 0.626 |
| `recon_error` | 0.687 | 0.571 | 0.873 | 0.894 | 0.661 | 0.628 | 0.608 |

池化 AUC：compress_history 0.791 / spectral 0.478 / noise 0.729 / recon_error 0.703（`layout` 门控为 n/a）。

### 10.2 holdout（仅分片 1，60/类）

| 判据 | ADM | BigGAN | GLIDE | Midjourney | SD15 | VQDM | Wukong |
|---|---|---|---|---|---|---|---|
| `compress_history` | 0.883 | 0.948 | 0.736 | 0.894 | 0.790 | 0.919 | 0.803 |
| `spectral` | 0.850 | **1.000** | 0.765 | **0.000** | **0.000** | 0.850 | **0.000** |
| `noise`（v2） | 0.691 | 0.752 | 0.943 | 0.705 | 0.819 | 0.522 | 0.654 |
| `recon_error` | 0.698 | 0.652 | 0.896 | 0.912 | 0.762 | 0.696 | 0.614 |

### 10.3 结论

1. **判据衰减在 holdout 上复现**：`spectral` 仍是"BigGAN 1.000 / Midjourney·Wukong 0.000 / SD15 0.000"，
   与调参样本无关——这条不是拟合出来的。
2. **`noise` v2 通过独立验证**：holdout 0.522–0.943（v1 在同一数据上 0.148–0.713），
   说明"只看残差自相关、用大区间避免饱和"的选择是对的；但仍属启发式，未标定。
3. `compress_history` 与 `recon_error` 的排序在两个样本上稳定（±0.05 内），可作主证据；
   `spectral` 只在 GAN 期成立，不得单独用于结论。
4. **SD14 仍在缺**（分片 0–1 均无 SD14 样本），需分片 2–3；表中不出 SD14 列即为如实呈现。

**标定更新**：真实侧去重后 n=150，`calib/genimage/*.json` 已重算；
`spectral` 真样本 q90 仍为 0.000（真图几乎不产生谱峰），意味着该判据的 FPR 5% 阈值落在 0，
**不能直接用**，需要专门的真样本集或改用 p 值阈值。

**口径**：分组 AUC 是唯一可对外口径；池化 AUC 只在"混合伪造类型"的业务场景才成立。
样本量：150/类、2 个分片、SD14 缺；AUC 置信区间约 ±0.04。

## 11. 分片 2 到货复核与 SD14 缺样本的实测结论（2026-11-30）

### 11.1 SD14 到底有没有

对分片 0–2 逐行统计 `(generator, label)`（`pyarrow` 只读两列）：

| 分片 | 行数 | 真图(label=0) | 假图分布 |
|---|---|---|---|
| validation-00000 | 1750 | 875 | 生成器 1,2,3,4,6,7,8 各 **125** |
| validation-00001 | 1750 | 875 | 同上 |
| validation-00002 | 1750 | 875 | 同上 |

**结论：本镜像的 validation 分片里 generation id=5（SD14）一条样本都没有**——
不是采样没抽到，是整个 split 不含该类（每分片固定 875 真 + 7×125 假）。
数据集卡片虽列出 9 个类（Real + 8 生成器），但该 split 实际只提供 7 个生成器。

补 SD14 的两条路都不划算，已记录为**数据限制**而非实现缺陷：
1. 下 train 分片（另有 14 个、约 6.4 GB；按当前镜像速率约 9 小时）——本轮不做；
2. 换源（`jzousz/GenImage` 的 SD14 目录是 37 GB 分卷 zip）——不做。

因此所有表格**不设 SD14 列**；对外引用时必须说明"7/8 生成器"。

### 11.2 三分片复核（每类 150，子集 2100 行）

| 判据 | ADM | BigGAN | GLIDE | Midjourney | SD15 | VQDM | Wukong |
|---|---|---|---|---|---|---|---|
| `compress_history` | 0.814 | 0.903 | 0.667 | 0.864 | 0.710 | 0.843 | 0.738 |
| `spectral` | 0.803 | **1.000** | 0.684 | **0.000** | **0.013** | 0.844 | **0.000** |
| `noise`（v2） | 0.735 | 0.780 | 0.904 | 0.652 | 0.786 | 0.619 | 0.626 |
| `recon_error` | 0.687 | 0.571 | 0.873 | 0.894 | 0.661 | 0.628 | 0.608 |

池化：compress_history 0.791 / spectral 0.478 / noise 0.729 / recon_error 0.703。

数字与 §10.1（两分片）**逐位相同**——因为抽样是按行序确定性前缀，第三个分片只补充了池子、
没有改变已经抽到的样本。这本身是一次一致性校验：子集构造是确定性的。

真实侧标定重算（去重后 n=150，`min-n=100`）：`calib/genimage/*.json` 五张表齐全。
`spectral` 真样本 q90 仍为 0.000（真图几乎无周期谱峰），该判据的 5% FPR 阈值不可直接使用。

### 11.3 当前可对外/不可对外

- 可对外：**分组 AUC 与"判据衰减"结论**（两个独立样本上一致，7 个生成器），但必须附样本量与"7/8 生成器"说明；
- 不可对外：任何阈值型指标（准确率/漏判率/误报率）——判据仍全部 `report_only`，未进融合；
- `layout` 属文档判据，自然图像评测中恒为 n/a（材料门控，非缺失）。

---

## 12. `spectral` 处置定稿：保留，但改成**单向 GAN 判据**（2026-11-30）

三个候选里，①"删掉"会丢掉唯一在 GAN 上打满的信号（BigGAN 1.000）；②"按生成器分表"运行期不可行——推断时不知道生成器族。所以取 ③ 的具体化：**单向 + 显式弃权**。

### 12.1 依据：原始分数的分位数（150/类，2100 行，numpy 直方统计）

| 组 | q50 | q90 | q95 | q99 | max |
|---|---|---|---|---|---|
| 真实（1050） | 0.000 | 0.000 | 0.000 | 0.009 | 0.065 |
| GAN 假（ADM） | 0.046 | 0.113 | — | 0.167 | — |
| GAN 假（BigGAN） | 0.343 | 0.416 | — | 0.478 | — |
| GAN 假（GLIDE） | 0.040 | 0.128 | — | 0.188 | — |
| GAN 假（VQDM） | 0.064 | 0.127 | — | 0.176 | — |
| 扩散假（Midjourney / Wukong） | 0.000 | 0.000 | — | 0.000 | 0.000 |
| 扩散假（SD15） | 0.000 | 0.000 | — | 0.015 | — |

- 真实图像 **95% 的分数恰好为 0**（真图的谱峰低于平滑趋势，残差为负 → 被截到 0）
- GAN 假分数整体抬高（0.01–0.48），扩散假与真图同样落在 0
- 后果：**任何两阈值都不可用**（阈值取真图 q95 = 0 → 所有真图算阳性）；而**排序判别**（AUC）对 GAN 完美
- 这正是 §11 里"阈值型指标不可对外"的根因：不是分数没信息，是**截断把两侧压在同一格**

### 12.2 改动（本次）

| 项 | 旧 | 新 | 理由 |
|---|---|---|---|
| `generated.predicates.spectral.peak_k` | 1.0 | **0.15** | 实测尺度（真图 q99=0.009，GAN 假 q50=0.04–0.34）；旧值把全体压到 0–0.48 导致 F1@0.5=0 |
| `meta.one_sided` / `meta.family` | — | `True` / `gan_upsampling` | 报告能读到"这是单向判据" |
| `meta.abstained` | — | 分数为 0 时 `True` | 低分=**本判据无意见**，不得读成"真实" |
| `notes` | "对扩散预期无效" | "实测对 GAN 有效、对扩散无效（AUC≈0）" | 结论已实测，不是预期 |

不改的：仍 `report_only`（`fuse_weight: null`）、`applicable_to=generated_image`、材料门控不变、不参与融合。

### 12.3 结论口径

- 可以说："频谱判据能识别 GAN 上采样周期伪影（BigGAN 1.000 / VQDM 0.844 / ADM 0.803 / GLIDE 0.684），对扩散模型无效"
- 不可以说："低频谱分 ⇒ 图像真实"（真图与扩散假同为 0，该判据没有否定能力）
- 标定表 `calib/genimage/spectral.json` 真样本 q90 仍为 0：**它的位置只用于报告分位，不用于定阈**

---

## 13. M3 `/v1/detect/aigc` 端点（已落地）

| 项 | 内容 |
|---|---|
| 路由 | `POST /v1/detect/aigc`（`inference/api/v1.py::detect_aigc`） |
| 鉴权 | 与其它 v1 路由一致（`X-Api-Key`），无 key → 401；审计记 200 |
| 入参 | `file` / `files`（多文件，上限 `api.max_batch_files`）；`material` = `auto`/`natural`/`document`（`auto` 缺省时由 `scene` 映射，`financial`/`ticket`→document）；`scene` |
| 出参 | `enabled` / `report_only: true` / `material` / `capabilities`（逐判据状态）/ `images[{filename, material, elapsed_ms, timings, evidence[]}]` / `note` |
| 证据字段 | 复用 `PredicateOut.to_dict()`（`score_raw` / `score_p` / `status` / `meta` / `notes`） |
| **不给结论** | 响应无 `verdict` / `is_generated` 字段（测试有断言）；不建任务、不存证、不走 CRAF/仲裁 |
| 关闭时 | `generated.enabled=false` → **200 + `enabled: false` + 空证据**，不报错（与"默认关闭"的设计一致） |
| 错误 | 未上传 400；扩展名不支持 → `unsupported_media`；`material=video` 之类 400；图片解码失败 400 |
| 测试 | `inference/tests/test_aigc_endpoint.py` 7 项（关闭态/证据无结论/单向标记/材料门控/scene 映射/非法 material/鉴权） |

**为什么不做成"独立判别端点"**：一旦它自己给结论，就得自带阈值——而五判据全部 `report_only`、无标定阈值，给了就是伪指标。所以这个端点只回答"这几个判据看到了什么"，结论仍留在 `/detect/image` 的仲裁链里。
