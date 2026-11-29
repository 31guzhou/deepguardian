# 多模态基线智能体（video / audio / text / deepfake）

> 2026-11-29 起 A 线四模态不再是 501：各自有一个**可复现的基线智能体**。
> 全部阈值未标定（每个响应 `metrics.calibrated=false`），输出是**证据强度**，不是准确率结论。
> 代码：`inference/agents/{video,audio,text,deepfake}.py`；入口：`inference/api/multimodal.py`。

## 1. 能力与边界

| 模态 | 方法（metrics.method） | 输入 | 真实能力边界 |
|---|---|---|---|
| video | frame_sampling+image_channel | mp4/avi/mov/mkv/webm | 按 1fps 最多抽 6 帧，逐帧走图像双通道+仲裁；“任一帧 fake 即 fake”。**不是视频级模型**，不覆盖时序拼接/帧率异常；X-14 帧抽样参数未定 |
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
evidence{images:{},boxes,timings} / rationale / filename / file_sha256 / file_bytes`。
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
- 音乐、旁白、多人对话会让"低相关"产生假阳性 → `report_only`，未进仲裁；
- 阈值与 `av.lite.*` 全部自定，未标定；
- **`model` 后端只在自建合成 A/V 上训练（val AUC 0.996 / acc 0.988，n=160）**，没有用真实视频训练过；
  真实视频（`D:\data\FakeTT_DATA_OPENSOURCE`）需 ffmpeg 解码，待 M3；对外只能说"有可切换的学习后端"，
  不能说"已在真实深伪视频上验证"；
- **时间轴口径**：视频 12 fps 与音频包络窗率（sr/hop）不同，`features()` 会先按视频时长裁音频再重采样到帧数；
  训练与推理必须共用同一 `features()`，否则权重失效（这条已由 `test_features_shape_and_names` + 重训验证）。
