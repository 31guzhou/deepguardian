# CRAF 工程设计：统一取证引擎的实现规格

> 配套文档：`docs/TECH_V2_UNIFIED.md`（技术描述与叙事口径）。本文是可执行的工程规格：模块划分、数据结构、函数签名、参数来源、路由规则、仲裁扩展、评测协议、分阶段交付与验收。
> 约束：本文所有新增模块必须遵守 `docs/CONTRACT.md` §2 依赖纪律（不新增第三方库）与 §3 数据结构定稿（只做向后兼容扩展）。
> 状态纪律：代码未落地的能力在 `docs/CAPABILITIES.md` 中保持 unsupported；落地并通过实跑后才可改 experimental，全部消融完成才可改 mounted。

---

## 1. 模块划分

### 1.1 新增文件（写入范围）

    inference/dgcommon/quality.py          QualityPrior 与 Q 估计的纯计算入口（无 cv2 依赖）
    inference/channels/traditional/kernels/base.py      KernelContext / KernelResult / 注册表
    inference/channels/traditional/kernels/spectral_k.py   K1：包既有 spectral.py（不重写算法）
    inference/channels/traditional/kernels/mpdbscan.py     K2：MP-DBSCAN（P5）
    inference/channels/traditional/kernels/prior_dbscan.py K3：Prior-DBSCAN（P3）
    inference/channels/traditional/kernels/rdc.py           K4：RDC + 方向距离（P2）
    inference/channels/traditional/filters.py               RLHF 与方向距离基元（P2 算子）
    inference/channels/traditional/unified.py               统一前置 + 内核调度 → SparseEvidence
    inference/channels/dense/__init__.py
    inference/channels/dense/chfm.py          CHFM 矩滤波器组（自实现）
    inference/channels/dense/patchmatch.py    PatchMatch 偏移场（自实现）
    inference/channels/dense/dlf.py           密集线性拟合残差 + 双阈值
    inference/channels/dense/channel.py       K5-C 装配（K5-D 复用 channels/deep.py）
    inference/channels/blocks/__init__.py
    inference/channels/blocks/dct.py          8×8 DCT、15 低频直方图、Q₁ 候选搜索、块后验
    inference/channels/blocks/diffuse.py      各向异性扩散（PDE 平滑，参数化）
    inference/channels/blocks/channel.py      K6 装配 → BlockEvidence + QualityPrior
    inference/orchestrator/routing.py         规则 R0–R8 → RoutingPlan
    inference/arbiter/nsource.py              N 源证据级仲裁（向后兼容两源）
    bench/synth_gen.py                        可控合成集生成器
    bench/ablation.py                         消融矩阵执行器

### 1.2 改动文件（最小改动）

| 文件 | 改动 | 兼容性 |
|---|---|---|
| `inference/dgcommon/types.py` | 新增 5 个 dataclass，既有 6 个 dataclass 字段只增不改 | 旧字段与 to_dict 键不变 |
| `inference/orchestrator/pipeline.py` | `analyze_image` 内增加 Q→plan→三通道→仲裁的分支；旧两通道路径保留为 `plan.mode == "legacy"` | 默认开关关闭时行为与今日逐位一致 |
| `inference/arbiter/runner.py` | `arbitrate` 保留签名，内部委托 nsource（两源走旧式） | 签名与返回不变 |
| `config/config.yaml` | 新增 `quality` / `dense` / `blocks` / `routing` / `kernels` 段 | 旧键不动 |
| `docs/CAPABILITIES.md` | 逐阶段更新三态 | 见 §9 |

**不动的部分**：网关（server.js/express_app.js）、前端路由与字段、存储层、鉴权、配额、回调、迁移脚本。

---

## 2. 数据结构（types.py 扩展）

### 2.1 QualityPrior（条件项）

    @dataclass
    class QualityPrior:
        q1: List[float]            # 15 个低频量化步长估计，空表示未估出
        qf_est: Optional[float]    # 由 Q1 映射的质量因子（自定映射）
        double_compressed: Optional[bool]
        blockiness: float          # 8×8 边界周期能量比
        confidence: float          # Q 估计置信度 0–1（多候选峰比分）
        status: str = "ok"         # ok | degraded | failed
        timings: Dict[str, float] = field(default_factory=dict)
        notes: List[str] = field(default_factory=list)

`confidence` 是本设计的安全阀：低于 `quality.min_confidence` 时，路由必须退回固定阈值（不得用不可信的 Q 调制参数）。

### 2.2 KernelResult（sparse 统一输出）

    @dataclass
    class KernelResult:
        kernel_id: str             # K1 | K2 | K3 | K4
        status: str = "ok"         # ok | skipped | failed | fallback
        pairs: List[MatchPair] = ...
        clusters: List[Cluster] = ...
        mask: Optional[np.ndarray] = None      # bool[H][W]，原图坐标
        score: float = 0.0                     # 该内核的证据分（§3.4 公式）
        params_used: Dict[str, Any] = ...      # 实参快照（含来源标注键）
        fallback: bool = False
        notes: List[str] = ...
        timings: Dict[str, float] = ...

`params_used` 是消融与复现的前提：任何内核都必须回填本次实际使用的参数，不允许只回填默认值。

### 2.3 DenseEvidence / BlockEvidence

    @dataclass
    class DenseEvidence:
        soft: Optional[np.ndarray] = None      # float32[H][W]，0–1
        mask: Optional[np.ndarray] = None
        peak: float = 0.0
        pixel_cov: float = 0.0
        score: float = 0.0
        variant: str = "chfm"                  # chfm | mvss_resfcn
        status: str = "ok"
        offset_field: Optional[np.ndarray] = None   # int32[H][W][2]（调试/证据图用，可 None）
        params_used: Dict[str, Any] = ...
        notes: List[str] = ...
        timings: Dict[str, float] = ...

    @dataclass
    class BlockEvidence:
        post: Optional[np.ndarray] = None      # float32[H][W]，块级后验（块内复制填值）
        mask: Optional[np.ndarray] = None
        peak: float = 0.0
        area_ratio: float = 0.0
        uniform_outside: float = 0.0           # 区外后验均匀度（1−方差归一）
        score: float = 0.0
        quality: Optional[QualityPrior] = None
        status: str = "ok"
        params_used: Dict[str, Any] = ...
        notes: List[str] = ...
        timings: Dict[str, float] = ...

### 2.4 SparseEvidence（替代 TraditionalEvidence 的位置，保留旧类）

    @dataclass
    class SparseEvidence:
        plan: Dict[str, Any] = ...             # RoutingPlan 快照
        kernels: List[KernelResult] = ...      # 实际运行的内核
        selected: List[str] = ...              # 参与融合的内核 id
        pairs: List[MatchPair] = ...           # 融合后并集（供匹配线图）
        clusters: List[Cluster] = ...          # 融合后并集（带 kernel_id 来源标签）
        mask: Optional[np.ndarray] = None
        score: float = 0.0
        keypoint_count: int = 0
        pair_count: int = 0
        status: str = "ok"
        notes: List[str] = ...
        timings: Dict[str, float] = ...

`TraditionalEvidence` 不删：legacy 路径与既有测试、前端字段继续使用它；`SparseEvidence.to_legacy()` 提供转换。

### 2.5 EvidenceGraph（可解释输出）

    {
      "nodes": [
        {"id": "q",      "kind": "quality",  "label": "编码史",   "value": {"qf": 62, "double": true}, "source": "K6"},
        {"id": "plan",   "kind": "routing",  "label": "路由",     "value": {"kernels": ["K1","K3"], "upscale": false}},
        {"id": "k1",     "kind": "kernel",   "label": "K1 谱聚类","value": {"score": 0.42, "clusters": 2}},
        {"id": "k5",     "kind": "kernel",   "label": "K5 稠密",  "value": {"skipped": "R6 未触发"}},
        {"id": "s",      "kind": "evidence", "label": "稀疏源",   "value": {"s": 0.42, "w": 0.31}},
        {"id": "b",      "kind": "evidence", "label": "块级源",   "value": {"s": 0.18, "w": 0.12}},
        {"id": "verdict","kind": "verdict",  "label": "判定",     "value": {"is_tampered": true, "stage": "consistent"}}
      ],
      "edges": [{"from": "q", "to": "plan", "why": "qf=62 → 启用 R7 降档"}]
    }

字段名与 B03 六件套、A18 四视图一一映射（原图/深度掩码/热力图/叠加/簇掩膜/匹配线图 → nodes 的 media 字段），前端只需在既有面板增加一个图谱视图，不改上传与结果主流程。

---

## 3. 函数签名（逐字）

### 3.1 条件项

    # inference/dgcommon/quality.py
    def estimate_dct_prior(image_bgr: np.ndarray, cfg: Any) -> QualityPrior: ...
    def qf_from_q1(q1: Sequence[float]) -> Optional[float]: ...          # 自定映射，可配置表
    def is_double_compressed(q1, q2, cfg: Any) -> Tuple[Optional[bool], float]: ...

### 3.2 内核接口（统一契约，四个稀疏内核必须一致）

    # inference/channels/traditional/kernels/base.py
    @dataclass
    class KernelContext:
        pairs: List[MatchPair]
        keypoints: List[Keypoint]
        gray: np.ndarray                 # uint8[H][W]，工作图灰度
        image_shape: Tuple[int, int]     # 原图 (H, W)
        work_scale: float                # 工作图/原图
        q: Optional[QualityPrior]
        cfg: Any
        timings: Dict[str, float] = ...

    class Kernel(Protocol):
        kernel_id: str
        def available(self, ctx: KernelContext) -> bool: ...
        def run(self, ctx: KernelContext) -> KernelResult: ...

    def run_kernel(kernel_id: str, ctx: KernelContext) -> KernelResult: ...   # 永不抛异常

### 3.3 三通道

    # inference/channels/traditional/unified.py
    def prepare(image_bgr, cfg, q=None) -> Tuple[KernelContext, Dict[str, float]]: ...
    def analyze(image_bgr, cfg, q=None, timings=None) -> SparseEvidence: ...

    # inference/channels/dense/channel.py
    def analyze(image_bgr, cfg, q=None, timings=None) -> DenseEvidence: ...

    # inference/channels/blocks/channel.py
    def analyze(image_bgr, cfg, timings=None) -> BlockEvidence: ...
    def status(cfg=None) -> dict: ...

### 3.4 路由

    # inference/orchestrator/routing.py
    @dataclass
    class RoutingPlan:
        mode: str = "unified"            # unified | legacy
        upscale: bool = False
        kernels: List[str] = ...         # 参与融合的稀疏内核
        dense: bool = False
        blocks: bool = True
        filters: List[str] = ...         # rlhf | ts | none
        weights_hint: Dict[str, float] = ...
        reasons: List[Dict[str, str]] = ...   # 每步规则命中，供证据图谱

    def plan(q: Optional[QualityPrior], stats: Dict[str, Any], cfg: Any) -> RoutingPlan: ...

`stats` 由 `unified.prepare` 回填：`{"n_kp","rho","eigengap","sigma_p90_p10","min_cluster_dist","norm_iqr_ratio"}`。

### 3.5 仲裁

    # inference/arbiter/nsource.py
    @dataclass
    class SourceEvidence:
        kind: str        # sparse | dense | block
        score: float
        density: float   # 密度类统计量（匹配对数/覆盖度/连通面积）
        soft: Optional[np.ndarray]
        mask: Optional[np.ndarray]
        weight_scene: float = 1.0     # 场景系数矩阵查表值
        status: str = "ok"

    def arbitrate_sources(sources: List[SourceEvidence], cfg: Any,
                          image_shape=None, scene: str = "free") -> ArbiterResult: ...
    def fuse_n(softs: List[np.ndarray], weights: List[float], tau: float = 0.5,
               thr_prob: float = 0.5) -> Tuple[np.ndarray, np.ndarray]: ...

兼容要求：`arbitrate_sources([dense, sparse])` 在 `cfg` 为旧配置时的输出必须与 `runner.arbitrate(deep, trad, cfg)` 逐像素一致（回归测试比对 `p_final` 与 `final_mask`）。

### 3.6 稠密与块级内部

    # dense/chfm.py
    def build_filters(pairs: Sequence[Tuple[int,int]], patch: int = 16) -> np.ndarray: ...   # (16, patch, patch)
    def chfm_features(work_gray: np.ndarray, filters: np.ndarray, stride: int) -> np.ndarray: ...
    # dense/patchmatch.py
    def offsets(features: np.ndarray, shape, iters: int, exclude_below: int, seed: int = 42) -> np.ndarray: ...
    # dense/dlf.py
    def consistency(off: np.ndarray, radius: int = 6, thr: float = 300.0) -> np.ndarray: ...
    # blocks/dct.py
    def low_freq_hist(image_bgr: np.ndarray, n_coef: int = 15) -> List[np.ndarray]: ...
    def estimate_q1(h2, cfg) -> Tuple[List[float], float]: ...
    def block_posterior(image_bgr, q1, q2, cfg) -> np.ndarray: ...

---

## 4. 参数表（值 + 来源 + 配置键 + 状态）

### 4.1 K1 谱聚类内核（P1，JVCI 2026）

| 参数 | 值 | 来源 | 配置键 | 状态 |
|---|---|---|---|---|
| 长边归一化 | 3000 | P1 p.4 §3.1 | traditional.s_std | 论文原值（注意：sift.py 默认参数 1024，以配置为准） |
| 对比度阈值 | 0.1 | P1 p.4 §3.1 | traditional.contrast_threshold | 论文原值（现值 0.01 为待标定，需改） |
| 灰度分层数 L | 13 | P1 p.4 §3.2 | traditional.gray_levels | 论文原值 |
| 层重叠 ω₁ / 步长 ω₂ | 10 / 30 | P1 p.4 式(2) | traditional.layer_overlap / layer_step | 论文原值（当前实现为等宽 256/13，需改） |
| G2NN 比值 T_d | 0.5 | P1 p.4 式(4) | traditional.r_ratio | 论文原值（已对齐） |
| 近邻数 w | 12 | P1 p.5 §3.3 | traditional.tendency.neighbors | 论文原值 |
| 仿射采样次数 τ | 500 | P1 p.5 §3.3 | traditional.tendency.k | 论文原值 |
| 残差阈值 T_s | 5 | P1 p.5 式(5) | traditional.tendency.t_res | 论文原值 |
| 稀疏度阈值 Φ | 0.05 | P1 p.5 §3.4 | traditional.tendency.rho | 论文原值（**现值 0.5 来自早期版本，须改并保留说明**） |
| 预设簇数 α | 5 | P1 p.6 §3.5 | traditional.spectral.alpha | 论文原值 |
| 高斯核 σ | 0.2 | P1 p.6 式(9) | traditional.spectral.sigma | 论文原值 |
| 簇合并阈值 T_e | 20 | P1 p.6 式(13) | traditional.spectral.merge.t_t | 论文原值（量纲待核查，现未接线） |
| 可疑区系数 ξ | 20 | P1 p.6 式(14) | traditional.zncc.sigma_factor | 论文原值 |
| ZNCC 窗口 / 阈值 | 5×5 / 0.55 | P1 p.7 式(15)(16) | traditional.zncc.window / threshold | 论文原值 |

### 4.2 K2 对侧约束内核（P5，中国图象图形学报 2024）

| 参数 | 值 | 来源 | 配置键 | 状态 |
|---|---|---|---|---|
| 灰度分层 L | **未给** → 取 13 | P5 p.3599（缺） | kernels.mpdbscan.levels | 自定（与 K1 一致） |
| ω₁ / ω₂ | 10 / 30 | P5 p.3599 式(2) | kernels.mpdbscan.overlap/step | 论文原值 |
| G2NN 比值 | 0.37 | P5 p.3599 式(4) | kernels.mpdbscan.r_ratio | 论文原值 |
| 第 k 近距离 | 4 | P5 p.3601 式(6) | kernels.mpdbscan.k_dist | 论文原值 |
| Eps 系数 α | 5 | P5 p.3601 式(6) | kernels.mpdbscan.eps_alpha | 论文原值 |
| 对侧近邻数 | 12 | P5 p.3602 式(8) | kernels.mpdbscan.nearp | 论文原值 |
| 交集阈值 β | 4 | P5 p.3602 式(8) | kernels.mpdbscan.beta | 论文原值 |
| MinPts | 4 | P5 p.3601 §1.3.3 | kernels.mpdbscan.min_pts | 论文原值 |
| 先验圆系数 λ | 20 | P5 p.3602 式(9) | kernels.mpdbscan.lambda_sigma | 论文原值 |
| 点密度四档阈值 | 0.00025 / 0.00030 / 0.00040 / 0.00045 | P5 p.3603 式(11) | kernels.mpdbscan.dp_thresholds | 论文原值 |
| RANSAC 内点阈值 T_o | 10 | P5 p.3603 式(13) | kernels.mpdbscan.t_outlier | 论文原值 |
| ZNCC 阈值 T_z | 0.6 | P5 p.3603 式(14) | kernels.mpdbscan.t_zncc | 论文原值 |
| 先验面积口径 | 未给 → 取并集像素计数 | P5（缺） | kernels.mpdbscan.area_mode=union | 自定 |
| 形态学参数 | 未给 → 开运算 3×3、最小面积 200px | P5（缺） | kernels.mpdbscan.morph | 自定 |

### 4.3 K3 先验密度内核（P3，Springer 2025）

| 参数 | 值 | 来源 | 配置键 | 状态 |
|---|---|---|---|---|
| 点数下限 N_p | 10000 | P3 p.244 式(2) | kernels.prior_dbscan.n_p | 论文原值 |
| 点密度下限 T_ρ | 0.005 | P3 p.244 式(2) | kernels.prior_dbscan.t_rho | 论文原值 |
| G2NN 比值 | 0.6 | P3 p.244 式(4) | kernels.prior_dbscan.r_ratio | 论文原值 |
| 半径系数 α | 1/10 | P3 p.247 式(7) | kernels.prior_dbscan.r_alpha | 论文原值 |
| 簇最少点数 / 最少对数 | >4 / >4 | P3 p.247 §2.3 | kernels.prior_dbscan.min_pts / min_pairs | 论文原值 |
| 先验圆系数 β | 14 | P3 p.247 式(9) | kernels.prior_dbscan.beta | 论文原值（σ 与像素换算自定，见下） |
| 新半径系数 γ | 1/3 | P3 p.248 式(11) | kernels.prior_dbscan.gamma | 论文原值 |
| RANSAC 内点阈值 T1 | 9 | P3 p.250 式(13) | kernels.prior_dbscan.t1 | 论文原值（原文为平方范数，按距离≤3px 实现并注明） |
| 相关系数阈值 T2 | 0.5 | P3 p.250 | kernels.prior_dbscan.t2 | 论文原值 |
| RANSAC 迭代 Q | 50 | P3 p.250 | kernels.prior_dbscan.ransac_iters | 论文原值 |
| 迭代定位次数 N | 10 | P3 p.250 | kernels.prior_dbscan.n_iter | 论文原值 |
| 合并策略 | 未给 → 多数投票 ≥6/10 | P3（缺） | kernels.prior_dbscan.merge_vote | 自定 |
| σ→像素换算 | 未给 → σ_px = σ_kp × 2^(octave/3) 近似，缺失时按 1.0 | P3（缺） | kernels.prior_dbscan.sigma_mode=approx | 自定 |

### 4.4 K4 区域密度内核（P2，JVCI 2024）

| 参数 | 值 | 来源 | 配置键 | 状态 |
|---|---|---|---|---|
| 尺度归一化 | max<2000 → 3000/max，否则 1 | P2 p.3 式(1) | kernels.rdc.norm | 论文原值（与 K1 的 3000 阈值不同，需单独实现） |
| 对比度阈值 | 0.1 | P2 p.3 §2.2 | kernels.rdc.contrast | 论文原值 |
| 分层 n_lay / T_a / T_b | 13 / 20 / 30 | P2 p.3 式(2) | kernels.rdc.layers/ta/tb | 论文原值 |
| G2NN 比值 | 0.4 | P2 p.3 §2.3 | kernels.rdc.r_ratio | 论文原值 |
| RLHF 保留区间 | [0.1n, 0.9n] | P2 p.3 式(6)（原文 19n/10 疑误） | filters.rlhf.lo / hi | 论文意图 + **自定修正** |
| 方格边长 T_step | 100 | P2 p.4 式(9) | kernels.rdc.t_step | 论文原值 |
| 格内点数阈值 T_m | 4 | P2 p.4 式(9) | kernels.rdc.t_m | 论文原值 |
| 簇数上限 t | 60 | P2 p.5 §2.5.4 | kernels.rdc.max_centers | 论文原值 |
| 半径 r | max(M,N)/10 | P2 p.5 式(11) | kernels.rdc.r_div | 论文原值 |
| RANSAC 内点阈值 T_p | 10 | P2 p.5 式(13) | kernels.rdc.t_p | 论文原值 |
| ROI 系数 Q | 20 | P2 p.5 式(14) | kernels.rdc.q_roi | 论文原值 |
| ZNCC 阈值 | 0.6 | P2 p.5 式(16) | kernels.rdc.t_zncc | 论文原值 |
| 方向距离偏置 Z | **未给** → 短边/20 | P2 p.4 式(8)（缺） | filters.direction.z_ratio | 自定（必须标注） |

### 4.5 K5-C 稠密内核（P6，现代计算机 2023）

| 参数 | 值 | 来源 | 配置键 | 状态 |
|---|---|---|---|---|
| CHFM (n,m) 组 | 16 组，自定清单 | P6 p.28（只给"16 对"，未列） | dense.chfm.pairs | 自定（见 §6.1） |
| 块/滤波尺寸 | 16×16 | P6 p.28 §2.1 | dense.chfm.patch | 论文原值 |
| 归一化 | 最小-最大 | P6 p.29 式(7) | dense.chfm.norm | 论文原值 |
| 初始化排除偏移 | <8 | P6 p.29 §2.2.1 | dense.pm.exclude_below | 论文原值 |
| PatchMatch 迭代数 | **未给** → 5 | P6（缺） | dense.pm.iters | 自定 |
| 随机搜索初始半径 | 最长边，逐轮减半至 1 | P6 p.30 | dense.pm.search | 论文原值 |
| 块距离度量 | **未给** → L1 | P6（缺） | dense.pm.metric=l1 | 自定 |
| DLF 半径 / 阈值 | 6 / 300 | P6 p.30 式(14) | dense.dlf.radius / thr | 论文原值 |
| 中值滤波半径 | 4 | P6 p.30 | dense.post.median_radius | 论文原值 |
| 偏移距离阈值 | 50 | P6 p.30 | dense.post.min_dist | 论文原值 |
| 小区域面积阈值 | 600 | P6 p.30 | dense.post.min_area | 论文原值 |
| 输入缩放 | 384×512 | P6 p.4 实验设定 | dense.work_size | 论文原值 |
| 膨胀/边填充 | **未给** → 3×3 膨胀 1 次、边缘复制填充 | P6（缺） | dense.post.morph | 自定 |

### 4.6 K6 块级内核（P4，计算机工程与科学 2025）

| 参数 | 值 | 来源 | 配置键 | 状态 |
|---|---|---|---|---|
| 通道 | YUV 的 Y | P4 p.1790 §3.1 | blocks.channel=y | 论文原值 |
| 块尺寸 | 8×8，不重叠 | P4 p.1790 §3.1 | blocks.block | 论文原值 |
| 低频系数数 | 15（ZigZag） | P4 p.1791 §3.1 | blocks.n_coef | 论文原值 |
| 裁边预处理 | 去每块第 1 行第 1 列 | P4 p.1791 §3.2 | blocks.crop_edge | 论文原值 |
| Q1 候选范围 | QE ∈ [1,64] | P4 p.1791 §3.2 | blocks.qe_min/max | 论文原值 |
| 块后验阈值 | 0.8 | P4 p.1792 §3.4 | blocks.threshold | 论文原值（方向按"P≥阈值判篡改"，与原文歧义处已注明） |
| Q1 联合估计方式 | 原文歧义 → 15 个频率独立一维搜索 | P4（式4 与伪码矛盾） | blocks.q1_mode=per_coef | 自定（必须标注） |
| PDE 扩散参数 | **未给** → Perona-Malik，K=0.1、Δt=0.2、5 次迭代 | P4 p.1792（缺） | blocks.diffuse.* | 自定 |
| qf 映射表 | **未给** → 由 Q1 均值分段线性映射 | P4（缺） | quality.qf_map | 自定 |
| 二次压缩判定 | **未给** → 双量化周期峰显著度 > 0.3 | P4（缺） | quality.double_thr | 自定 |
| Q 置信度下限 | **未给** → 0.5（低于则退回固定阈值） | 本设计 | quality.min_confidence | 自定 |

### 4.7 仲裁与路由（新增）

| 参数 | 值 | 来源 | 配置键 |
|---|---|---|---|
| 证据分 s_S | 0.65×匹配密度+0.35×簇面积 | B03 §3.4.1 | arbiter.score.s2 |
| 证据分 s_D | 0.6×像素覆盖+0.4×峰值 | B03 §3.4.1 | arbiter.score.s1 |
| 证据分 s_B | 0.5×后验均值+0.5×连通面积占比 | 自定 | arbiter.score.block |
| 权重曲线 | 5→30 对，0.15→0.80 | B03 §3.4.2 | arbiter.weight.*（现值沿用） |
| 场景矩阵 M | 待标定（按场景 4×3） | A23 §3.5（无值） | scenes.yaml: arbiter.matrix |
| 分歧阈值 | 0.20 / 0.45 | B03 §3.4.3 | arbiter.stage.* |
| 融合 τ / 判决阈值 | 0.5 / 0.5 | B03 §3.4.4 | arbiter.tau_weight / thr_prob |
| 移除类 θ_low / θ_blk / A_min | 待标定 | 本设计 | arbiter.removal.* |
| 路由阈值 θ_f / e_min / s_ratio / cov_min / qf_min | 待标定 | 本设计 | routing.* |

---

## 5. 路由与仲裁流程（伪代码）

    # pipeline.analyze_image 内新增分支
    q = blocks.estimate_dct_prior(bgr, cfg)          # 先跑 K6 的 Q 估计（轻量，全图一次）
    stats0 = quick_stats(bgr, cfg)                    # 关键点粗估/梯度占比
    plan = routing.plan(q, stats0, cfg)
    if plan.mode == "legacy":
        return legacy_path(bgr, cfg)                  # 今日行为，逐位不变

    ctx, tim = unified.prepare(bgr, cfg, q, plan)     # 上采样(R0)+SIFT+分层+G2NN+过滤
    ctx.stats = stats1(ctx)                           # eigengap/距离/范数分布
    plan = routing.plan(q, ctx.stats, cfg)            # 二次规划（用真实统计量）
    sparse = unified.run_all(ctx, plan, cfg)          # K1..K4 按 plan 运行
    dense  = dense_channel.analyze(bgr, cfg, q) if plan.dense else None
    block  = blocks_channel.analyze(bgr, cfg)         # 与 q 共享一次 DCT

    sources = collect(sparse, dense, block)           # 按 §2.5 的 score 公式
    result  = arbitrate_sources(sources, cfg, shape, scene)
    result.extras["evidence_graph"] = build_graph(q, plan, sparse, dense, block, result)
    return result

仲裁核心（nsource.fuse_n）：

    anchor = max over others 的逐像素值
    p = 1
    for each source i:
        if w_i >= tau:  p *= (1 - soft_i)
        else:           p *= (1 - soft_i * anchor)
    p_final = 1 - p
    mask = p_final >= thr_prob

两源退化为 B03 现行 `fuse_masks`（见 TECH_V2 §5.4 的推导）。

---

## 6. 三处必须显式声明的自定实现

### 6.1 CHFM 的 16 组 (n,m)

论文只写"选取 16 对 (n,m)"未列清单。本设计按"阶数递增、覆盖低频、含径向项"规则自定：

    S16 = {(0,1),(1,1),(2,0),(2,2),(3,1),(3,3),(4,0),(4,2),
           (4,4),(5,1),(5,3),(5,5),(6,0),(6,2),(6,4),(6,6)}

取矩幅值 |F_nm| 作为 16 维块特征（旋转不变，适配拼接检测的旋转鲁棒性需求）。**文档与代码注释必须写"清单为自定"**，并在消融里对比"仅低频 8 对"。

### 6.2 方向距离的 Z

P2 式(8) 的 Z 只写"正整数"。本设计取 Z = max(H,W)/20（短边偏置），并明确：方向距离 = (‖Δ‖, θ) 的字典序比较，θ 折半空间分箱后与欧氏距离加权（权重待标定）。

### 6.3 RLHF 区间上界

P2 式(6) 写作 j∈[n_p/10, 19n_p/10]，上界超过总对数，判定为排版错误。本设计取 [0.1n, 0.9n]，并在注释与文档中写明原文数值与修正理由。

---

## 7. 评测协议

### 7.1 合成集（bench/synth_gen.py）

| 维度 | 取值 | 说明 |
|---|---|---|
| 底图 | 自建纹理库 + 4 张既有 GT 图 | 含平滑/纹理/含文字三类 |
| 变换 | 平移；旋转 ±2/5/10/30°；缩放 0.8/1.0/1.25；翻转；组合 | 与 P1/P5 攻击参数区间一致 |
| 压缩 | QF ∈ {20,40,60,80,95}；单次/二次/三次 | 二次压缩用于触发 R7 |
| 平台模拟 | 两级量化（模拟微信/FB 链路） | 可编程，不需真实上传 |
| 面积 | 小(<1%)/中(1–5%)/大(>5%) | 对应 K5 的适用边界 |
| 邻近 | 远(>10%长边)/近(<5%)/重叠 | 对应 K2 的适用边界 |
| 区域数 | 1 / 2 / 3 | 对应 K1/K2 |
| 第四类 | 单区移除（seam carving 或裁剪+补全） | 对应 K6 + 联合判据 |
| 生成/拼接 | 局部重绘、边界拼接 | 对应 K5 与拼接能力 |

输出：`var/synth/<set_id>/{img,gt}/` + `manifest.json`（种子 42、参数全量、哈希）。规模：每变量组合 20 对，总量约 2–5k。

### 7.2 消融矩阵（bench/ablation.py）

输出 CSV 列：`run_id, set_id, remove_component, metric, value, n, seed`。
构件 = {K1,K2,K3,K4,K5,K6,Q,routing,dual_factor_weight,removal_joint,N_source}。
条件 = {clean, strong_compress, multi_region}。
指标 = {pixel_P, pixel_R, pixel_F1, image_F1, region_IoU, recall_copymove, recall_splice, recall_removal, recall_generative, qf_decay, latency_ms}。
**"去掉某构件"必须是真实关闭该模块（配置开关），不是改阈值。**

### 7.3 验收判据（每阶段）

- 单元测试：`python -m unittest discover inference/tests` 全绿；
- 能力治理：`python scripts/audit_capabilities.py` 退出码 0；
- 文档治理：`python scripts/check_docs.py` 通过；
- 消融可复跑：同一 `set_id + seed` 两次运行 CSV 数值一致（浮点容差 1e-6）；
- 性能预算（目标，待实测）：单图 UFE ≤ 8s（CPU）/ ≤ 2s（GPU），显存增量 ≤ 1.2 GB。

---

## 8. 降级与风险

| 风险 | 触发 | 降级策略 |
|---|---|---|
| Q 估计不可信 | `confidence < min_confidence` | 全链路退回固定阈值（R2–R8 不生效），结果标 `degraded_reason=q_low_conf` |
| PatchMatch 超时/内存 | 图像 > 4K 或 stride 过密 | 降采样到 512 长边跑偏移场，结果上采样；标 `notes` |
| 内核异常 | 任一 KernelResult.status=failed | 该内核剔除，其余继续；仲裁按可用源数量降级（单源直接输出） |
| 路由退化 | 统计量全在阈值内 | 默认 K1+K3（"保守默认"），不影响基线 |
| CHFM 阶数不合适 | 消融显示 8 对更优 | 配置切换 `dense.chfm.pairs=low8`，文档同步 |
| 性能不达标 | 单图 > 8s | 分块（A23 §3.2 的四处工程适配之一）+ 降采样精修 |

---

## 9. 分阶段交付

| 阶段 | 交付文件 | 完成后能力状态 |
|---|---|---|
| **S1** | kernels/base.py、prior_dbscan.py、mpdbscan.py、filters.py(rlhf)、unified.py（仅 K2/K3 接线）、routing.py（R0/R1/R3/R5）、bench/synth_gen.py | 对应 CAPABILITIES 行改 **experimental**（有代码、可单测、未进主流程） |
| **S2** | spectral_k.py、rdc.py、direction.py、routing R2/R4、两内核消融 | 保持 experimental；消融表初版 |
| **S3** | blocks/dct.py、diffuse.py、channel.py、quality.py、pipeline 接线（Q→plan） | K6 行改 experimental；Q 门控单测（低置信度必须退回） |
| **S4** | dense/chfm.py、patchmatch.py、dlf.py、channel.py、arbiter/nsource.py、removal 判据、ablation.py 全矩阵 | 三通道行 experimental → 全部消融通过后 mounted |

每阶段收尾必须：更新 `docs/CAPABILITIES.md` 三态、`docs/PARAMS_E01.md` 式参数来源、`docs/API.md` 若字段有变、`bench/RESULTS.md` 记录实测。

---

## 10. 三个口径红线（写进代码注释与评审记录）

1. **不得把"待标定"写成"论文值"**：凡 §4 表格"状态"列为"自定"或"待标定"的，配置注释与文档必须同标。
2. **不得把 legacy 与 unified 的指标混排**：`bench/RESULTS.md` 分区记录，unified 结果必须带 `plan.mode` 与 `params_used` 快照。
3. **不得在 CAPABILITIES 里提前挂载**：代码合入但未进主流程一律 experimental；进主流程但未实跑一律 experimental 并注明"未实跑"。

---

## 11. 实现状态与偏差（2026-11-29，代码落地后回填）

> 本节是"代码 vs 本文规格"的对照表。**凡与 §1-§7 不一致处，以本节 + 代码注释为准**，并已同步
> `docs/CAPABILITIES.md` 三态。未落地部分保持 unsupported，不因本节而变更。

### 11.1 文件对照

| 规格文件（§1.1） | 状态 | 实际路径 | 偏差 |
|---|---|---|---|
| `dgcommon/quality.py` | 待落地 | — | K6 阶段 |
| `kernels/base.py` | 已落地 | `inference/channels/traditional/kernels/base.py` | 增 `mask_from_clusters`；`get()` 惰性导入且失败返回 None（内核缺失不炸主流程） |
| `kernels/spectral_k.py`（K1） | 已落地 | 同上目录 | 直接复用 `tendency`/`spectral`/`ransac`/`zncc`，不重写算法 |
| `kernels/mpdbscan.py`（K2） | 进行中 | — | — |
| `kernels/prior_dbscan.py`（K3） | 已落地 | 同上目录 | 单测 4 项；RANSAC 用 numpy 版保证确定性 |
| `kernels/rdc.py`（K4） | 已落地 | 同上目录 | — |
| `filters.py`（RLHF/方向距离） | 已落地 | `inference/channels/traditional/filters.py` | 方向距离＝(‖Δ‖,方向桶) 字典序的加权形式，Z 自定 |
| `unified.py` | 已落地 | `inference/channels/traditional/unified.py` | 层内 G2NN 一次性取**最宽 ratio(0.6)** 候选，各内核自滤自己的 ratio |
| `dense/{chfm,patchmatch,dlf,channel}.py` | 已落地 | `inference/channels/dense/` | 单测 8 项；见 §11.2-4 |
| `blocks/{dct,diffuse,channel}.py` | 进行中 | — | — |
| `orchestrator/routing.py` | 已落地 | `inference/orchestrator/routing.py` | R0-R8 + Q-GATE + K5-OFF 关门规则 |
| `arbiter/nsource.py` | 已落地 | `inference/arbiter/nsource.py` | 见 §11.3 |
| `bench/synth_gen.py`、`bench/ablation.py` | 未落地 | — | 下一步 |

**设计未列但必需的三个文件**（都是为了"一份实现"，不是叠加抽象）：

| 文件 | 为什么必须有 |
|---|---|
| `kernels/density.py` | K2/K3/K4 共用 DBSCAN/eps 邻域/第 k 近邻/方格计数；三个内核各抄一份会立刻漂移 |
| `kernels/locate.py` | K1/K4 共用"簇 → RANSAC 仿射 → 双向 ZNCC → bbox → 掩膜"的收敛段，保证各内核输出同形 |
| `orchestrator/craf.py` | 三通道装配、dense 源内部并集、证据图谱；让 `pipeline.py` 只多一个分支 |

### 11.2 口径偏差（全部已在代码注释标注）

1. **尺度归一化改为双向**（P1 原文 normalizes the image scale 的本意）：`traditional.scale_normalize=true`
   + `traditional.max_upscale_pixels=4000000`。旧实现只缩不放，导致小图在 contrast 0.1 下几乎提不出关键点。
   代价：小图 UFE 从 ~0.25s 升到 ~0.45s（4 图实测 prep 430–480ms）。**因此 legacy 与 unified 的结果都不能与
   2026-11-29 之前的记录直接比较**（参数族变了，不是代码路径变了）。
2. **灰度分层**：`traditional.layer_style=paper` 时按 P1 式(2)（a_i=20(i-1)、b_i=min(a_i+30,255)、L=13），
   一个关键点可属相邻两层（`Keypoint.layers`）；legacy 仍用等宽 256/L。CRAF 的 K1/K2/K4 共用这一次分层。
3. **参数校正**：`contrast_threshold` 0.01→0.1（P1 原值）、`tendency.rho` 0.5→0.05（JVCI2026 终版 Φ）。
4. **K5 三处工程换算**（P6 原文按像素定义，本实现按 16×16/stride 块格）：
   - 自匹配排除 8px → 1 块格；DLF 邻域 6px → 上限 2 块格（下限保护）；
   - 工作图**只缩不放**：放大重采样会破坏"复制块与原块逐像素一致"这一 DLF 前提；
   - DLF 残差**取反**成"一致度"软证据（高=可疑）：P6 的篡改区是低残差区，与本项目
     `DenseEvidence.soft` 的"高=可疑"约定相反，取反是语义对齐而不是调参。

### 11.3 两源向后兼容的实现方式（与原规格相反，但更强）

规格写"runner.arbitrate 内部委托 nsource"。实际实现是**反方向**：
`nsource.arbitrate_sources` 在两源 `(dense, sparse)` 时**构造 DeepEvidence/TraditionalEvidence
后直接调用 `runner.arbitrate`**。

为什么反方向更好：逐位一致如果靠"重写一遍 B03 公式"，任何一处舍入/分支漂移都会破坏兼容且难发现；
复用同一段代码则"兼容"是构造性的。单测同时锁定两层：
- `fuse_n([d,t],[1,w])` 在 w∈{0,0.15,0.3,0.49,0.5,0.6,0.8,1.0} 上与 `fuse_masks` **逐像素一致**
  （dense 权重恒 1、sparse 权重只在 ≥τ 时切换"直接并集/需锚定佐证"，所以 w 取任意值都退化到 B03 的两个分支）；
- `arbitrate_sources([dense,sparse])` 与 `runner.arbitrate` 的 p_final/final_mask/stage/w/verdict 全等
  （回归基准给 trad 补了 pixel_total，否则 s2 的 match_density 口径不同）。

### 11.4 已实测（仅开发期回归，**4 图无统计效力，不得作为准确率结论**）

`var/real_eval.py`（data_example 4 张，paper 参数 + 双向归一化，deep 未参与）：

| 指标 | 图1 | 图2 | 图3 | 图4 |
|---|---|---|---|---|
| K1 像素 F1 | 0.089 | 0.195 | 0.023 | 0.000 |
| K4 像素 F1 | 0.000 | 0.000 | 0.000 | 0.010 |
| K5 像素 F1 | 0.000 | 0.000 | 0.000 | 0.000 |
| prep ms | 449 | 467 | 428 | 481 |

- 口径：K1 逐图 F1 与 `bench/RESULTS.md` 的旧 trad_only 基线（0.09/0.30/0/0）**不可直接比较**，
  参数族与归一化同时变了（见 §11.2-1）。
- K5 在这 4 图上为 0：样例分辨率仅 384×256、复制位移接近论文 `min_dist=50` 的下限，属方法的适用边界
  （P6 的实验设定是 384×512 拼接图）；在 512×512、位移 100px 的结构化合成图上 K5 得 P=0.84/R=0.37/F1=0.52
  （`var/k5_struct.py`），说明实现链路是通的。

### 11.5 消融矩阵（已执行，2026-11-29）

评测集：`bench/gen_eval_set.py` 用 data_example 4 张**真实底图**生成 48 张（取前 24）；
执行器 `bench/ablation.py`（12 构件 × 3 条件 × 10 指标，全部走真实开关）。
完整表见 `bench/RESULTS.md`，可复跑：

    python -m bench.gen_eval_set --out var/evalset --set realA --limit 48
    python -m bench.ablation --set-dir var/evalset/realA --out bench/results/ablation_realA.csv --limit 24

要点（clean n=18 / strong_compress n=6，**无统计效力**）：
- 稳定正贡献：**K6（块级）**、**K2（对侧约束）**、**N 源融合（含块级源）**；
- **K1/K3 是召回-精度互补对**：K1 偏精度、K3 偏召回，强压缩下两者都转正；
- **K5 与 Q→R7 的耦合在 clean 下为负**（精度↑但 F1↓），强压缩下转正 → 故 K5 默认关闭；
- `dual_factor_weight` / `removal_joint` 在本集无差异（未触发，不是"没用"）；
- 结论**只能**作方向性判断：24 张、单一底图来源、multi_region 条件为空。


### 11.6 未完成与风险

| 项 | 状态 | 影响 |
|---|---|---|
| 公开数据集（FAU/MICC-F600/GRIP/CASIA v2.0）消融 | 未做 | 只有 24+4 张小样本，阈值与权重都不敢标定 |
| `multi_region` 条件 | 集内无样本 | K1/K2 在"多区域"下的作用面尚未验证 |
| K3 密集点性能（3.2s@4800 点） | 未优化 | 超 2s 预算；稀疏真实分布可达标 |
| 前端证据图谱视图 | 未做 | API 已有 `evidence_graph`，前端仍只显示六件套 |
| K5 小图/小位移 | 适用边界 | 位移 <50px 或块数过少不报（论文阈值决定） |
| 程序化合成集（synth_gen）对 SIFT 偏弱 | 已知限制 | 像素指标评测改用真实底图集 `gen_eval_set.py` |
| 移除类像素级定位（B7） | 弱 | realB removal baseline F1 0.0741 / IoU 0.0350；inpaint/diffuse 在 0.8MP 底图上几乎定位不到，clone 可被自相似证据抓到 → K6 的 diffuse 项与块后验需针对"补全类"重标定 |
| N 源融合无法单独消融（B8） | 未解决 | "退回两源"等于"去掉块级源"，矩阵里 N_source 行与 K6 行逐位一致 → 需要新增"三源都在、只换融合公式"的开关 |
| `arbiter.block_weight` 的标定区间无效（B9） | 待改 | 权重只在与 `arbiter.tau_weight`(0.5) 比较时起作用（w<τ 锚定 / w≥τ 直接并集），0.3~0.5 全在锚定侧 → 该轴是二值旋钮，标定对象应是 τ 与 w 的比值，不是 w 本身 |
| 阈值标定 | 未做 | 全部 `calibrated=false`；4 图/104 图均无负样本，image_F1 不可算；本轮只做敏感性平台（见 §11.7），不称标定 |


### 11.7 2026-11-29 补测：realB 全条件矩阵、真 GPU 三源、端口级契约（数字见 `bench/RESULTS.md`）

1. **条件覆盖补全**：`bench/gen_eval_set.py` 新增多区域（2~3 区）、移除（inpaint/clone/diffuse 三种补全）、三次压缩；
   用 4 张 720p~1.6K 真实照片生成 `var/evalset/realB` 共 104 张，条件样本量 clean 36 / strong_compress 28 /
   multi_region 24 / removal 24（realA 缺的 multi_region、recall_removal 两个空白由此补上）。
   底图来源、尺寸、sha256 前 8 位写入 manifest 的 `bases` 字段，可核对复跑。
2. **realB 消融矩阵**（12 构件 × 4 条件，480 行）：要点见 RESULTS。与 realA 相比新增三条可读结论：
   K6 是 removal 定位的唯一支撑（去掉后 F1→0.0004），但在 clean 上净负（去掉后 +0.0237）→ 必须按场景调权；
   K1 是 multi_region/removal 的召回主力；N_source 行与 K6 行逐位一致（B8）。
3. **真 GPU 三源端到端（首次）**：真实 torch/cuda（RTX 5060 Laptop 8GB）下 5/5 图 `deep.status=ok`、
   `sources=[dense,sparse,block]` 且未降级；深度前向显存增量 274.3MB、deep_ms 均值 74.7ms；
   同时暴露一个路由覆盖问题：`dense.enabled=false` 时 R7 虽命中也会被 K5-OFF 规则覆盖
   （plan.reasons 明确写着原因，属预期行为，不是 bug）。
4. **端口级契约**：`scripts/http_e2e.py` 新增 8 项 CRAF 检查（27→35），真实图经网关得到
   `craf_mode=unified`、三源分数、**`evidence_graph` 未被 API 裁剪**（10 nodes/7 edges）、
   传统六件套 + `trad_ms` 完好 → B6 只剩"前端视图"未做，API 侧契约成立。
5. **敏感性扫描**（`bench/sensitivity.py`，OFAT，仍然不是标定）：12 个轴点 × 104 张。三条事实结论：
   `routing.min_pairs_density` 12→20/30 是用 removal 召回（−0.038/−0.074）换 clean 精度（+0.015/+0.025），
   当前 12 是"保移除侧"的选择；`quality.min_confidence` 0.3~0.9 在像素指标上全平（0.9 时 Q-GATE 确实触发，
   但最终 mask 不变 → 该门限只作用于路由 Q 调制与状态标记）；`arbiter.block_weight` 0.3~0.5 全平、0.8 跨 τ 后
   全条件下降（确认 B9 的"二值旋钮"判断）。全部阈值仍 `calibrated=false`。完整表见 RESULTS。

