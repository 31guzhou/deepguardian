# 多模态基线智能体（video / audio / text / deepfake）

> 2026-11-29 起 A 线四模态不再是 501：各自有一个**可复现的基线智能体**。
> 全部阈值未标定（每个响应 `metrics.calibrated=false`），输出是**证据强度**，不是准确率结论。
> 代码：`inference/agents/{video,audio,text,deepfake}.py`；入口：`inference/api/multimodal.py`。

## 1. 能力与边界

| 模态 | 方法（metrics.method） | 输入 | 真实能力边界 |
|---|---|---|---|
| video | frame_sampling+image_channel | mp4/avi/mov/mkv/webm | 按 1fps 最多抽 6 帧，逐帧走图像双通道+仲裁；“任一帧 fake 即 fake”。**不是视频级模型**，不覆盖时序拼接/帧率异常；X-14 帧抽样参数未定；经调度中枢时，证据弱且预算够会升级到 2fps/12 帧再算一遍（只加帧密度，不换方法） |
| audio | wav_stft_dup_splice | **仅 WAV PCM**（8/16/32 位） | 幅度谱帧间相似矩阵找重复段（copy-move）+ 能量突变稳健 z 找拼接；不覆盖重录、AI 语音；mp3 需先转 WAV（本机无 ffmpeg） |
| text | ngram_duplicate_span | JSON `{"text": ...}` 或 form `text` | 字符 n-gram 找远端重复片段（复制粘贴型）；**不检测 AI 改写/事实错误** |
| deepfake | skin_face_forensics | jpg/png 等 | 肤色阈值找“人脸候选”，对候选区算高通残差比、8×8 块效应、色度高频占比；**不是 deepfake 模型**，cv2 5.1 wheel 未带 Haar 级联，未做人脸对齐/身份一致性 |

共同约定：

- 响应与图像 `data` 段同形（`verdict/is_tampered/confidence/tampered_ratio/metrics/evidence/rationale/agents`）；
- 非图像模态的 `s1/s2/divergence/w` 固定为 0、`stage=not_applicable`（不是检测分，避免与 B 线仲裁混淆）；
- **落库与图像同形**（2026-11-29 起）：接口调用由 `pipeline.run_multimodal` 写 `task` + `report` +
  `evidence_file(kind=upload)`，返回 `persisted=true`、`report_id`、`report_sha256`、`chain_json`；
  存证链 3 步：`ingest`（原始件 sha256）→ `detect`（modality/method/backend）→ `report`（报告 sha256）。
  直接调用 `agents.analyze` 的单元测试仍是 `persisted=false`（智能体本身不落库）；
- `confidence` 是启发式证据强度（0-100），**未校准**；
- 出错一律走统一错误码：415（扩展名/格式不支持）、400（缺参数/过短）、413（超体积）、422（解码失败）。

## 2. 配置（DG/config/config.yaml 的 multimodal 段）

    multimodal:
      video: {max_frames: 6, sample_fps: 1.0}
      audio: {frame: 1024, hop: 64, max_seconds: 8.0, dup_threshold: 0.90,
              splice_z: 8.0, min_lag_s: 0.10, max_lag_s: 5.0, min_hits: 5}
      text: {ngram: 8, span_min: 40, span_review: 20, dup_ratio: 0.30}
      deepfake: {min_face_px: 48, hf_tolerance: 0.5, block_tolerance: 0.35, chroma_tolerance: 0.6}

**所有值都是待标定初值**，不得写进准确率结论；标定需要外部数据集（视频/音频/文本/人脸各一套），
按 41 号方案 §7.5 的口径做，未做前只能在文档里标“待核查”。

## 3. 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | /v1/detect/video | multipart `file` + 可选 `scene` |
| POST | /v1/detect/audio | multipart `file`（仅 .wav） |
| POST | /v1/detect/text | JSON `{"text": "..."}` 或 form `text`；≤10000 字符 |
| POST | /v1/detect/deepfake | multipart `file`（图片） |

响应关键字段（四个模态一致）：`task_id / report_id / persisted=true / report_sha256 / chain_json(3 步) /
verdict / is_tampered / confidence / tampered_ratio / metrics{method,backend,calibrated=false,...} /
evidence{images:{},boxes,timings} / rationale / filename / file_sha256 / file_bytes`；
经调度中枢（§7）时额外带 `orchestration{plan_sha256,budget_ms,elapsed_ms,cooperative_timeout,steps[...]}`；
视频另带 `cross_modal{status,mode,families,calibrated,fused_p,conflict,human_review,notes}`（§8）；
deepfake/audio 另带 `independent{kind,status,score,metrics,notes}`（§10，模型不可用时 status=unavailable，不静默降级）。
之后可 `GET /v1/task/{task_id}`、`GET /v1/report/{report_id}?format=json|html`，与图像报告同一套接口。

网关与内网：`/v1/detect/{video,audio,text,deepfake}` 全部 `proxy_internal` 到
`/internal/detect/{...}`（2026-11-29 起 audio/text 不再在网关恒 501）。

## 4. 验收命令

    cd D:/DG
    python -m unittest inference.tests.test_multimodal -v
    python scripts/smoke.py          # 40/40（含四模态落库与报告取回）
    python -m unittest inference.tests.test_capabilities_guard -v
    node web/scripts/verify_no_fake.mjs   # 前端四模态接线与假历史清零

## 5. 已知未做（明确列出，不得当作已实现）

- 四模态**报告为基线报告**：已写 task/report/存证链，但没有图像那样的六件套证据图；`evidence.images={}`，
  deepfake 只有人脸候选框（`evidence.boxes`）。报告模板/证据图未定。
- 未做外部数据集标定：没有视频/音频/文本/人脸各一套标注集，`calibrated=false`，不得写准确率。
- video 只做帧抽样，不做视频级模型/时序分析；X-14 帧抽样参数未定（现取 1fps / 最多 6 帧，受 120s 超时约束）。
- audio 只支持 WAV；mp3/aac 需要 ffmpeg 或外部转码；只分析前 8 秒（`multimodal.audio.max_seconds`）。
- text 只测重复段，不测 AI 生成、同义改写、事实性。
- deepfake 无模型、无人脸检测器（cv2 wheel 无 Haar xml），只用肤色候选 + 经典取证；**误报率高**。
- 前端仅做到**源码级接线**（free/judicial/report/api_doc 四页调用真实接口，no-fake 校验通过）；
  2026-11-29（Phase F）已跑通 tsc/vite build，dist 由网关同源托管；**浏览器点击验证仍未做**，覆盖回原仓库后需重跑构建（web/README.md 第 8 节）。
- 未接 MinIO 两桶：上传件仍写 `app.upload_dir`，证据仍写 `app.evidence_dir`；
  `store/objects.py` 只有单元测试，未进 pipeline（无 MinIO 服务可验证）。
- **调度中枢不是智能体**：§7 实现的是编排、预算、重试/降级/截断/升级与记账，是工程能力；
  五路检测仍是基线，调度不改变任一通道的精度，也不产生新的检测方法。
- **跨模态仲裁没有真实标定集**：§8 的引擎、族记账与冲突策略已实现并有单测，但仓库里**没有**任何
  `var/calib/crossmodal` 标定表，所以生产状态恒为 `report_only`（不产出裁决）；测试里的表由合成分数建，
  只锁机制、不代表真实分位含义。对外不得宣称“跨模态交叉验证已实现”。

## 6. L4 跨模态一致性（唇音同步 / 时序）

入口 `inference/agents/av_sync.py`，两条后端以 `av.backend` 切换。

| 后端 | 状态 | 做法 | 依赖 |
|---|---|---|---|
| `lite` | **已实现** | 口部 ROI（肤色人脸框下 1/3）平均亮度序列 × 音频短时能量包络做归一化互相关（±4 帧对齐搜索）；低相关 = 可疑。辅助证据：静音段占比（无人声时向 0 收缩） | 无模型、无新依赖；视频解码需 cv2，音轨抽取需 ffmpeg |
| `model` | **已实现（合成训练，未用真实视频）** | torch 小 MLP：8 维证据（互相关 / 对齐偏移 / 静音结构 / 两路包络形态）→ 同步概率；权重 `av.model.weights`，由 `scripts/train_av_sync.py` 在**自建合成 A/V**（含平移/拉伸/重排/无关/近静音五类难负样本）上训练。权重缺失时自动降级 lite 并在 notes 注明 | torch + 权重（自产，无外部下载） |

**为什么口部信号用"平均亮度"而不是帧差**：帧差能量与音频振幅相位差 90°，互相关会系统性变差；
开口度（ROI 平均亮度）与语音能量同相，才对齐得上。帧差另存 `metrics.motion` 作辅助。

**已知边界（不得当作已实现）**：

- 无音轨 / 无人脸 / 几乎无人声 → `undetermined`，不给倾向结论；
- 音乐、旁白、多人对话会让"低相关"产生假阳性 → 默认 `report_only`（§8：无标定表即不入融合）；
- 阈值与 `av.lite.*` 全部自定，未标定；
- **`model` 后端只在自建合成 A/V 上训练（val AUC 0.996 / acc 0.988，n=160）**，没有用真实视频训练过；
  真实视频（`D:\data\FakeTT_DATA_OPENSOURCE`）需 ffmpeg 解码，待 M3；对外只能说"有可切换的学习后端"，
  不能说"已在真实深伪视频上验证"；
- **时间轴口径**：视频 12 fps 与音频包络窗率（sr/hop）不同，`features()` 会先按视频时长裁音频再重采样到帧数；
  训练与推理必须共用同一 `features()`，否则权重失效（这条已由 `test_features_shape_and_names` + 重训验证）。

## 7. 调度中枢（编排层，不是检测能力）

入口 `inference/orchestrator/scheduler.py`（`pipeline.run_multimodal` 在
`orchestrator.planning.enabled=true` 时调用；默认 true，关掉即退回 M2 的纯模态分发）。

它回答四个分发器不回答的问题：

| 问题 | 决策 | 轨迹字段 |
|---|---|---|
| 材料由几部分组成 | video = 解码抽样 + 逐帧图像检测 + 音视频一致性（有音轨才加）；其余模态单步 | `steps[].sid/agent/depends_on` |
| 先跑什么 | 按依赖顺序；缺失依赖的步骤直接 skipped | `steps[].status=skipped` + `reason` |
| 超时/失败怎么办 | 协作式超时（步边界检查，**不能抢占模型推理**）；仅对 `internal_error/detector_unavailable/timeout/resource_busy/callback_failed` 重试（默认 1 次） | `attempts`、`status∈ok|failed|skipped|truncated|timeout|degraded` |
| 预算不够砍谁 | 剩余 < `min_step_ms`(200) 即截断；不硬跑 | `truncated`、`budget_ms/elapsed_ms` |
| 证据弱要不要升级 | 只在 video、且首轮 verdict≠fake、剩余预算 ≥ 预估+`escalate_margin_ms` 时，按 2fps/12 帧重跑一遍再聚合（**只加帧密度，不换方法**） | `escalated`、`escalation_reason` |

边界（不得写反）：

- 升级不适用于图像：图像上采样已由 CRAF R0 在内部做，重复"高分辨率重跑"不加证据；
- 计划是纯数据（`plan_sha256` 落响应），执行只认一个回调，可替换、可单测；
- 调度**不提升**任何通道的精度：它只是把"先跑什么、跑多久、失败怎么办"写进可复核的轨迹。

## 8. 跨模态仲裁（报告态引擎）

入口 `inference/arbiter/crossmodal.py` + 标定门槛 `arbiter/calib_cross.py`。
它与 `arbiter/nsource.py`（图像通道内部、像素坐标上的证据级仲裁）是**两套东西**，不可互换、不可混说。

三条规则：

1. **同族只算一次**：族 `image`（图像通道 / 视频帧 / 人脸候选——后两者是派生，标记 `independent=false`）、
   `av`（唇音同步 lite）、`audio`、`text`；同族多源取最大值，不求和。
2. **未标定不入融合**：`calib_cross.to_p` 找不到表、或缺 `dataset_sha256/source` 指纹、或
   `applicable_to` 不匹配时返回 None，该源只上报；**独立且已标定的族不足 2 个**时
   `status=report_only`，`fused_p=null`，不产出裁决。
3. **冲突不强行合并**：两族都标定且 p 差值 ≥ `theta_conflict`(0.35) → `status=conflict`、
   `human_review=true`，两方证据并列；只有 `crossmodal.mode=adjudicate` 且满足 1/2 条时
   `applied=true`（给裁决建议），否则永远 `applied=false`（不覆盖单路结论）。

`status` 取值：`single_source`（只有一个族）/ `report_only`（标定族不足）/ `undetermined`（无分数）/
`agree` / `conflict`。`fused_p = 1 - Π(1-p_i)`，只对已标定族计算。

**现状（必须照实说）**：已入库两张标定表（`av_sync`、`video_temporal`，都是**合成协议**，见 §10.4），
所以带音轨视频可以算出 `fused_p` 并给出 agree/conflict；但人脸/音频的真实数据表还没落（下载未完成），
`image_channel` 无标注集；建表门槛（每类 ≥50、必须带标定集指纹）已实现并拒绝手写表冒充标定。

## 9. 已知未做（跨模态相关的部分）

- 真实跨模态标定集（带音轨、含换脸/换声音频的视频）未采集 → 目前只有合成协议标定（§10.4），
  真实分布上的 EER/AUC 未评估；
- `crossmodal.mode=adjudicate` 未在真实材料上跑过，只在单测与合成 A/V 冒烟里验证行为（分歧转人工 / 一致给建议）；
- 人脸/音频两路用公开数据集标定的流程已写好（`scripts/calibrate_independent.py`），但本次会话里
  公开数据分片下载未完成（镜像连接被拒），表里暂时只有合成协议的两张（av_sync / video_temporal）。

## 10. 独立证据族（真跨模态交叉验证的模型层）

入口 `inference/channels/independent/`；权重**不入库**（`D:\data\models`），下载脚本
`scripts/fetch_independent_models.py`（`--check` 只看状态）。

### 10.1 人脸伪造（`face_vit`，family=face）

| 项 | 值 |
|---|---|
| 模型 | agasta/virtus（ViT-base-patch16-224 二分类，MIT 许可）；id2label 0=Real, 1=Fake |
| 输入 | 人脸裁剪（肤色候选**只用于裁剪**，不取图像通道任何分数）；无人脸 → `undetermined`（不跑模型、不猜） |
| 输出 | `p_fake`（softmax class 1）；`metrics.face/box_norm` |
| 边界 | 图像级二分类：不做时序、不做身份一致性；对低分辨率/侧脸/遮挡会退化 |

### 10.2 音频伪造（`audio_ssl`，family=audio）

| 项 | 值 |
|---|---|
| 模型 | WWWxp/wav2vec2_spoof_dection1（wav2vec2-base 序列分类，Apache-2.0）；id2label 0=bonafide, 1=spoof |
| 输入 | WAV PCM（8/16/32 位，多声道取均值）→ 重采样 16 kHz，默认截断 20 s；短于 1 s → `undetermined` |
| 输出 | `p_spoof`；`metrics.seconds/sr` |
| 边界 | 只判合成语音；不判断环境音/音乐；非 WAV 一律 415 |

### 10.3 视频时序一致性（`video_temporal`，family=temporal）

| 项 | 值 |
|---|---|
| 模型 | torchvision RAFT-large（C_T_SKHT_V2，BSD-3 系），权重 21 MB |
| 做法 | 连续帧 → 前向/后向光流 → 反向采样残差 + 前后向一致误差；`score = 0.5·clip(res/τr)+0.5·clip(cons/τc)` |
| 输出 | `metrics.residual_mean/consistency_mean/pairs` |
| 边界 | **不是伪造检测模型**；只覆盖帧间时序异常（换帧/插帧/抖动/拼接），不覆盖帧内抠改；阈值自定、由合成协议标定 |

### 10.4 标定（Platt：p = P(篡改|分)）

- 表格式：`{"kind":"platt", "a","b","applicable_to","n","meta":{"dataset_sha256","source","n_real","n_fake"}}`；
- 门槛：每类 ≥50、必须带标定集指纹与来源；缺指纹的表读回即"未标定"；
- **可分性前置检查**：标定集上 AUC ≤ 0.6 说明该模型在此分布不可分（域外/退化）→ **拒绝建表并清除旧表**
  （发布 a≈0 的"标定"比不标定更误导）；
- 已入库表（`calib/crossmodal/`，见其 README.md）：
  - `face_vit`：公开人脸集 face_test_00（Fake 5492 / Real 5413，抽 100/类），**真实数据**，AUC 0.998 / EER 3.0%；
    注意该公开集可能与 Virtus 训练集重叠，此表只解决"跨源可比"，不代表泛化精度；
  - `av_sync`：合成 A/V 协议 av_sync_synthetic_v1，n=160，AUC 0.994；
  - `video_temporal`：合成时序协议 temporal_synthetic_v1，n=160，AUC 1.000（合成集容易，不代表真实视频）；
- **被拒的源**：`audio_ssl` 在 WaveFake 测试集（ASVspoof 域外）上 AUC 0.502 → 不可分，**未建表**，
  保持 report_only（该模型只在 ASVspoof2019 上训练过，跨域需换模型或域内数据）；
- 未入库（待数据）：`image_channel`（缺像素级篡改标注集）、`video_frames`（同上）；
- 重标命令：`python scripts/calibrate_independent.py --face-parquet ... --audio-parquet ... --av-synthetic 80 --temporal-synthetic 80`

## 11. 真交叉验证现状（不得写反）

- **能做的**：视频材料现在最多有 4 个证据族（image 帧 / av 同步 / temporal 时序 / audio 音频模型），
  其中 av 与 temporal 已标定 → `cross_modal.status ∈ agree/conflict`，`fused_p` 按 `1-Π(1-p_i)` 计算；
  两族分歧 ≥0.35 → `human_review=true`（`scripts/smoke_independent.py` 可复现）。
  图像/人脸材料：`face_vit` 已用公开数据标定，但 `image_channel` 未标定 → 只有 1 个已标定族，
  仍然 `report_only`（单图材料不强行裁决）。
- **不能说的**：
  - 不能说"交叉验证已实现"：temporal 与 av 的标定来自**合成协议**，真实视频上泛化未评估；
    face_vit 的标定集与模型训练集可能重叠；
  - 不能说"结果由跨模态仲裁裁决"：`crossmodal.mode=report_only`，裁决不覆盖单路结论（`applied=false`）；
  - 不能说 image 族已标定：`image_channel` 没有篡改标注集，仍是 report_only；
  - 不能说音频模型可用：它在 ASVspoof 之外的 WaveFake 数据上 AUC 0.50（域外退化），**未标定、不发布表**。
- **下一步（按顺序）**：①用真实带音轨视频重标 av_sync；②换一个跨域音频伪造模型（或在域内采数据）；
  ③`image_channel` 需要 CASIA 类像素级标注集；④真实材料上 A/B 评估 `adjudicate` 的误判代价。
