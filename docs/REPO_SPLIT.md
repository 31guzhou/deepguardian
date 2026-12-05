# DG 分仓完整方案（思路 + 设计 + 迁移）

> **日期**：2026-12-05｜**版本**：v3（完整版，取代 v1/v2 与 `ECOSYSTEM.md` v0.1）
> **性质**：**方案，未执行拆分**。所有现状数字为本机实测或 git 直接统计；推断处标"推断"。
> **本文的生命周期**：执行后拆分——§11 → `deepguardian-docs/ECOSYSTEM.md`（L0）；§4.2 → 各仓 `AGENTS.md`（L1）；§9 的裁决 → `docs/adr/adr-0001-repo-split.md`；§1–§3 的测绘与判据保留为方案档案。
> **输入**：`D:\DG`（621 跟踪文件 / 152 提交 / 7 天）、`deploy/*`、`gateway/*`、`web/*`、`inference/*`、`docs/*`（27 份 + 2 份未跟踪）。
> **参考**：`D:\all\4-rak`（15 仓 + `.rak-docs` 宪法 + ECO-ADR 0001–0031）；Kubernetes `staging/` 发布模型；Home Assistant 架构；Supabase / Grafana / LangChain 的仓形态（后者为既有知识，未逐一抓取）。

---

## §0 一页摘要

1. **5 个仓，不是一个 monorepo，也不是 15 个**：`core`（算法+验证器）、`service`（平台+网关+契约源）、`web`（前端）、`deploy`（交付与运维）、`docs`（治理真源）。可选第 6 个 `bench`（研究节奏出现时）。
2. **每个仓必须能独立迭代**：独立版本轴、独立发布触发、独立门禁、独立 clean-room 验收。做不到这四条，就不该拆。
3. **独立迭代只靠三种跨仓接口**：发布物（wheel / 镜像 digest / bundle / 交付包）、契约（Schema / OpenAPI / 信封 / bundle 规范 / 能力清单）、治理（ADR 编号 + 真源索引）。**禁止第四种：跨仓源码 import。**
4. **拆仓判据是可度量的**（借 RAK ECO-ADR-0021）：工具链 / 发布节奏 / 运行时 / 所有权，至少两条不同；**不以"代码多"或"应用数量"为据**。
5. **有三个伪断层必须拒绝**：按四平面拆、按目录拆、把文档整体拆出去。证据在 §3.2。
6. **契约方向必须反过来**：现在 626 行 `report.schema.json` 在前端手里可单方面改；拆分后是"后端行为变 → 先升契约 → 前端消费"。这条纪律比仓数更决定工程化成败。
7. **发布列车 = BOM**（`release-manifest.json`）：core 版本、契约版本、镜像 digest、bundle sha256、迁移上界、验证器版本。跨仓门禁与跨仓数字**只允许出现在 deploy 一处**。
8. **迁移 5 波**：W0 治理 → W1 契约归位 → W2 web 出仓 → W3 core 出仓 → W4 deploy 出仓（W5 bench 可选）。历史用 `git subtree split` / `git filter-repo` 保留（实测 web = 39 提交 / 285 文件）。
9. **六个前置债（§9.0）**：① 没有 `pyproject.toml`；② 10 处测试绑仓根；③ 契约在前端；④ `check_docs` 跨仓读文件；⑤ CI 从未成功运行（workflow scope）；⑥ **本机没有 Docker**（交付验证的硬前置）。
10. **成本**：3 仓内 ≈2 h/月；第 4–5 仓每仓 ≈3–4 h/月。合回条件写死在 §10.3（连续 2 月无发布 / 跨仓协调 >1 天/周 / 某仓 3 周无提交）。

---

## §1 需求与依据

### 1.1 已确认需求

| 编号 | 需求（原话/确认） | 它约束什么 |
|---|---|---|
| U1 | 架构与工程能力**用描述的**：语言要高级、工程化、可理解 | 文档的抽象层级与用词；不是门面/公开仓（那是 §12 与单独立项） |
| U2 | 私有化交付给客户/甲方部署 | 交付物组成、版本固定、许可、升级/回滚 |
| U3 | 前端与后端算法分离 | 至少两条硬边界：前端、算法 |
| U4 | **肯定要分仓，而且要分开迭代** | 每仓独立版本轴/发布/门禁/验收 |
| U5 | 公开面"还没想" | 按"结构上可公开、默认私有"设计；不靠公开仓表达 |

### 1.2 依据的效力顺序

**需求 > 产物 > 依赖 > 节奏。** 五条判据只作可行性校验，不作"该不该拆"的裁决：

| 判据 | 含义 | 本项目证据 | 落到 |
|---|---|---|---|
| 产物不同 | 独立发布物 | 镜像（五进程共用）/ bundle / wheel / 交付包 | service / web / core / deploy |
| 工具链不同 | 构建、测试不同 | Python unittest+torch vs Vite+Playwright vs Docker | service·core / web / deploy |
| 节奏不同 | 独立开发波次 | web 单日 30 提交；`inference+scripts` 共变 31 次；bench 11 次 | web / core / service |
| 运行时·所有权 | 可独立部署/授权 | 算法是可单独授权资产；交付物只属客户侧 | core / deploy |
| 接口窄且稳 | 只通过窄接口耦合 | gateway 16 提交全跟 API（否）；四平面共享事务（否） | 否决项 |

### 1.3 可度量触发（而不是"感觉该拆"）

拆一个仓之前，必须能写出下面三项中的至少两项，且每项有数字或文件证据：

1. **发布物不同**：它能构建出别人不构建的东西（如 `dg-verify` wheel）。
2. **节奏不同**：过去 30 天它有独立提交波次（如 web 12-05 一天 30 提交）。
3. **所有权/运行时不同**：不同的人/agent 维护，或不同部署/交付边界（算法授权、客户交付）。
4. **合回触发**（反向）：连续 2 月无独立发布；或跨仓协调 >1 天/周；或某仓 3 周无提交、其改动 100% 由别的仓驱动。

> 反例：RAK 明确否决"以应用数量为依据"拆微前端/拆仓（ECO-ADR-0021 §6）；K8s 拆 30 个仓不是因为大，而是外部模块需要独立 `go get`。

---

## §2 现状测绘（实测基线）

### 2.1 体积

| 区域 | 文件 | 行数 | 说明 |
|---|---|---|---|
| `inference/` Python | 242 | 33,851 | 测试 64 文件 / 7,524 行 |
| `web/src` TS/TSX | 205 | 13,814 | widgets 7,299 / pages 3,865 / entities 978 / features 720；另有 4 张 webp（~208 KB，非代码） |
| `gateway/src` JS | 16 | 2,224 | 零依赖回落 + Express 同构 |
| `web/contracts` JSON | 8 | 866 | `report.schema.json` 626 行 |
| `docs/` | 27（跟踪）+2 | — | 最高 churn（83 次提交） |
| 跟踪文件合计 | 621 | — | `web/dist` 未入库（`git ls-files web/dist` = 0） |

`inference/` 子包行数：channels 7,263 · orchestrator 2,249 · arbiter 1,580 · api 1,398 · store 1,285 · dgcommon 1,109 · agents 1,071 · evidence 778 · auth 351 · assets 296 · metrics 253 · ledger 240 · observe 159。

### 2.2 运行时拓扑（为什么镜像内不可分）

`deploy/docker-compose.app.yml` 五个服务共用**同一镜像** `dg-inference:1.0.0`，仅 entrypoint 不同：

```
inference → python -m inference.app        :8081
worker    → python -m inference.worker     租约消费
sequencer → python -m inference.sequencer  全局序号
consumer  → python -m inference.consumer --loop  事件总线
gateway   → dg-gateway:1.0.0               :8080（同源出 web/dist + 反代 /v1）
```

`deploy/Dockerfile.inference` 只 `COPY inference / config / scripts`——**镜像的构建单位就是这三个目录**。任何切 `inference/` 的动作，必须先让镜像能用 wheel 装出来。

### 2.3 依赖方向与分层（可复现，脚本见 §13）

- `bench/*.py` → `inference.{dgcommon,arbiter,channels,orchestrator,metrics}`，含私有名 `_couple`。
- `scripts/*.py` → `inference.{orchestrator.router,ledger,evidence,store,app,...}`。
- `orchestrator/pipeline.py` → `store.*`、`events`、`observe.metrics`、`callback`。
- `ledger/ledger.py` → `store.repo`（**写侧绑事务**）；`evidence/verify.py` → `store.repo`（仅读快照）。
- `gateway/src/*` → 无 Python 依赖（env + 可选 dist 路径）；`web/src/*` → 无后端代码依赖（契约 + HTTP）；`config/config.yaml` → 仅 Python 侧。

分层测量（193 个模块）：**53 个直接 import I/O（非测试 21）；120 个在传递闭包上不触 I/O（非测试 96）**。`verify.py` 闭包 8 模块 / 1,204 行；`ledger.py` 闭包 7 模块 / 1,128 行。→ **纯计算层客观存在；写与验天然分属两侧。**

### 2.4 git 证据

- 152 提交 / 跨 7 天。区域提交数：docs 83 · inference 55 · web 39 · scripts 38 · config 20 · gateway 16 · bench 11 · deploy 6 · calib 2 · keys 1。
- 共变对：docs+scripts 36 · inference+scripts 31 · docs+inference 29 · README+docs 24 · docs+web 22 · **gateway+inference 11** · bench+docs 6 · deploy+inference 4 · **gateway+web 3** · **inference+web 3**。
- web 节奏：11-29 两提交、11-30 六提交、12-04 一提交、**12-05 三十提交**。
- 全部分支已并入 `main`（`git branch --no-merged main` 为空）→ 拆分窗口开着。
- 历史提取实测：`-P web` → 39 提交 / 285 文件；`-P gateway` → 16 / 18；`-P web/contracts` → 5 / 8；**多个 `-P` 只取最后一个**（43 vs 52 文件）→ 多路径必须 `filter-repo`。

### 2.5 门禁与文档耦合

- `verify_all.ps1` 14 段：compileall / unittest 580 / bench 25 / smoke 40 / gateway 47（40 路由）/ no-fake 9 / trad baseline / capability audit / docs drift / dist / schema / ledger / WORM / migration / http_e2e。
- `check_docs.py:156-224` 读 **README + ACCEPTANCE + API**，比对 580/25/47/9/36/14 与实跑；`:64-99` 解析 `url_map` 与 API 路由表对账。**这是拆仓后第一个会红的门禁。**
- `.github` 不存在；`docs/CI.md` 记录 workflow 因缺 `workflow` scope 被拒，结论"不接入"。

### 2.6 打包债（拆分的技术前提）

- 无 `pyproject.toml`；测试靠 `-t .` 把仓根塞进 `sys.path`。
- **10 处**测试用 `Path(__file__).parents[2]` 当仓根（`test_ledger.py:104`、`test_migrate_runner.py:8`、`test_objects_worm.py:15` …）。
- bench 直接 import 私有名（`bench/eval_fusion_v2.py:32`）。
- `Dockerfile.inference` COPY 源码，不是装 wheel。

### 2.7 结论

**可拆**：core（纯计算+验证器）、web（独立工具链/产物/节奏）、deploy（交付物）、docs（治理）。**不可拆**：service 内部（五进程一镜像一事务）；gateway（跟随 API）；migrations（与 repo 同生共死）。

---

## §3 分仓思路（判断公理）

### 3.1 三种跨仓接口，禁止第四种

| 接口 | 形式 | 版本化 | 校验 |
|---|---|---|---|
| 发布物 | wheel / 镜像 digest / bundle tar+sha / 交付包 | semver 或不可变 tag | 安装、启动、解包即验 |
| 契约 | JSON Schema、OpenAPI、事件信封 v1、`bundle_v1`、能力清单 schema | 契约 semver（major = API 版本） | 生成物无漂移 + golden conformance |
| 治理 | ADR 编号、真源表、术语表 | 宪法版本 | 引用完整性 + 回标齐全 |

**禁止**：跨仓源码 import、共享 `.env`、共用一张业务表、同一 schema 两处手写、同一数字两处维护。违反任一条，"分仓"就退化成"五个能互相 import 的目录"。

### 3.2 三个伪断层（必须拒绝，附实测证据）

1. **平面 ≠ 仓库**。四平面五进程是**进程内职责划分**。`worker.py` 同时 import `relay`、`store.repo`、`redis_store`；`pipeline.py` 同时 import `store`、`events`、`observe`、`callback`；`ledger.py` 依赖 `store.repo`。按平面切 5 仓 = 分布式单体：一次改动跨 3 仓对齐版本，收益为零。
2. **目录 ≠ 仓库**。`channels/`、`agents/`、`store/` 互相 import 私有函数；切出去只能靠"永远同步发布"，是假拆。
3. **文档整体 ≠ 仓库**。`check_docs` 的存在证明"代码↔数字↔文档"必须同仓同类提交。**但可以有一个只管裁决、不管数字的治理仓**（RAK `.rak-docs` 的先例）——前提是数字留在各仓、治理仓只放索引与裁决。这解决了上述矛盾。

### 3.3 clean-room 三条验收（每仓必须过）

1. **空环境克隆**：只 clone 本仓 → 装依赖 → 本仓门禁全绿；不得引用兄弟仓路径。
2. **单产物构建**：只用本仓内容构建出发布物（wheel / 镜像 / bundle / 交付包）。
3. **单向依赖**：`A → B` 有版本约束；反向无源码引用；跨仓联调只出现在 deploy。

### 3.4 粒度约束

- **不得细于"可独立验证的产物"**：产物是一个镜像，镜像内的一切同仓。
- **不得细于"能独立验收"**：过不了 clean-room 就不拆。
- **上限是维护成本**：单人+agent 的仓数上限 5（+1 可选）。

### 3.5 为什么不是 15（与 RAK/Supabase 的分野）

RAK 有 15 个仓，因为它是 15 个**独立部署的产品/平台件**（Java 身份、Go 网关、Go 分发、Python 运行时、多个前端、GitOps）。DG 只有**一个镜像内五进程** + 一个前端 + 一个交付物 + 一个内核 → 5 个可迭代单元。**仓数由发布单元数决定，不由模块数决定。**

### 3.6 不拆清单

| 项 | 理由（实测） |
|---|---|
| 四平面/五进程 | 共享事务与租约：`worker.py:52-106` + `store/repo.py:483-609` |
| `gateway/` | 16 次提交全跟 API；40 条路由就是 service API |
| `migrations/` | 与 `repo.py` / `schema.sql` 同生共死 |
| 契约独立仓 | RAK 的 `contracts/` 也在服务仓内；DG 用 service 内源 + 发布资产，少一仓 |
| `keys/` 私钥、`var/`、权重、外部 `ImageTampering` 仓 | 秘密/数据/大文件 |
| 每个 channel 一仓 | 插件应走协议（能力清单 schema），不走多仓 |

---

## §4 目标仓库

### 4.1 注册表

| 仓 | 定位（一句话） | 生命周期 | 栈 | 上游 | 下游 | 发布物 / 版本轴 | 独立迭代内容 |
|---|---|---|---|---|---|---|---|
| **deepguardian-core** | 算法与证据内核：通道、仲裁、融合、判据、哈希链、独立验证器 | 主线 | Python 3.12；numpy/opencv/torch（函数内延迟 import） | 第三方库 | service、bench、外部验证者 | `dg-core` wheel（0.x）+ `dg-verify` wheel（0.x） | 算法、通道、标定表、证据格式 |
| **deepguardian-service** | 平台：Flask API、队列与事务、worker/consumer/relay/sequencer、迁移、flags、网关、契约源 | 主线 | Python 3.12 + Flask + MySQL/Redis/S3；Node（gateway） | core（pin minor） | web、deploy、客户 | 镜像 `service-vX.Y.Z`（tag+digest）；迁移 `V*` | API 形状、事务/队列、迁移、flags、网关路由 |
| **deepguardian-web** | 前端控制台与报告页 | 主线 | React 19 + Vite + Zod + Playwright | 契约资产（pin） | deploy、客户 | bundle `web-vX.Y.Z` + sha256 | UI、交互、可访问性、页面预算 |
| **deepguardian-deploy** | 交付与运维：compose、BOM、离线包、升级/回滚、许可、交付验收、公钥分发 | 主线 | Docker/compose + PS/Py 脚本 | service、web、core | 客户/甲方、运维 | release train `release-YYYY.MM.N` + `release-manifest.json` | 交付形态、升级路径、验收脚本、许可证 |
| **deepguardian-docs** | 生态治理真源：宪法、ADR、术语表、架构描述、验收索引 | 主线 | Markdown | 无 | 人 + agent | 宪法 `vX.Y` + ADR 编号 | 裁决、术语、叙述、口径 |
| （可选）**deepguardian-bench** | 研究/标定/评测与可复现实验 | 触发式 | Python + GPU + 数据集（仓外） | core（wheel） | 论文/答辩、docs | `RESULTS.md`（append-only）+ 协议 | 实验设计、数据集协议、指标 |

**现有仓改名**：`deepguardian` → `deepguardian-service`（GitHub 旧 URL 自动重定向；本地 remote 改一次）。若不愿动链接，保留原名亦可，**边界不因名字改变**。

### 4.2 逐仓设计

#### R1 `deepguardian-core`（算法与验证器）

**内容（精确路径）**

```
inference/dgcommon/**                      # 9 文件：config/errors/types/logging/imaging/quality/response/prodcheck
inference/channels/**                      # 43 文件：traditional/dense/deep/blocks/generated/independent + registry
inference/arbiter/**                       # 14 文件：fusion/score/stage/weight/copula/combine/ds/v2/crossmodal/calib_cross/runner/nsource/rationale
inference/orchestrator/{craf,routing,scenes,router}.py
inference/metrics/**
inference/evidence/{boxes,render,provenance,verify,bundle}.py
inference/ledger/{__init__,merkle,signing}.py
inference/assets/**
config/                                    # 默认配置（发布进 wheel；env 可覆盖）
calib/                                     # 标定表（版本化数据）
```

**明确不进 core**：`ledger/ledger.py`（写侧依赖 `store.repo`）、`evidence/files.py`（写盘）、`agents/`（`agents/video.py` import `orchestrator.pipeline`，反向依赖平台侧）。

**两个 wheel**
- `dg-core`：算法与配置默认值；依赖 numpy/opencv/torch（延迟 import）。
- `dg-verify`：`ledger/{merkle,signing}` + `evidence/{verify,bundle}` + `dgcommon/errors` + CLI `dg-verify`。闭包 8 模块 / 1,204 行；唯一改造是把"读快照"抽成 `SnapshotReader` 协议（文件/S3/zip 三实现，约 100 行）。

**门禁**：闭包单测 + `pip wheel` 于空 venv + 分层检查（禁 I/O import，`scripts/check_layering.py`）+ golden bundle 复验。**不碰** MySQL/Flask/网络。

**独立迭代**：算法/标定变即发；0.x 的 minor 可破坏，service 在同一 minor 内使用，跨 minor 显式升级并跑 parity。

#### R2 `deepguardian-service`（平台）

**内容**

```
inference/{app,wsgi,worker,consumer,relay,sequencer,replay,flags,events}.py
inference/api/**          # v1/legacy/internal/manage/admin/multimodal/health/access/deps
inference/auth/**         # guard/jwt/quota/keys
inference/store/**        # repo/redis_store/objects/schema.sql/migrations/
inference/observe/**      # metrics/middleware
inference/agents/**       # video/audio/text/deepfake/av_sync/common
inference/orchestrator/{pipeline,callback,scheduler}.py
inference/evidence/files.py
inference/ledger/ledger.py
gateway/**                # 40 路由 + 限流/边界/同源托管
contracts/**              # schema 源（从 web/ 归位；发布为契约资产）
scripts/                  # ops 子集：init_db/migrate_db/replay_*/rebuild_projection/check_schema/check_ledger/check_worm/check_migrations
tests/                    # 其余单测
```

**门禁**：580 单测 + 47 网关 + smoke 40 + 迁移 lint + schema/ledger/WORM + docs drift（本仓三文件）。

**独立迭代**：API 形状变 → 先升契约 → 再发镜像；迁移只前进；`/v1` 向后兼容承诺。

#### R3 `deepguardian-web`

**内容**：`web/src`、`web/e2e`、`web/scripts`、`web/package.json`、`web/vite.config.ts`、`docs/FRONTEND*`、`docs/WORKLOG.md`。**不含** `contracts/`、`node_modules`、`dist`。

**门禁**：`tsc -b` → eslint → `gen:contracts --check` → vitest 55 → 页面预算 → build → `verify_no_fake` → budget → `verify_dist` → Playwright（35 过 / 1 跳过）。原 `web/scripts/ci_gates.ps1` 即本仓唯一门禁。

**独立迭代**：消费 `@dg/contracts`（GitHub Packages 私有 npm，或 release tarball）。**只能消费已发布契约，不得在本仓新增字段。**

#### R4 `deepguardian-deploy`

**内容**：`deploy/*`（两份 compose + 两个 Dockerfile 引用）、`release-manifest.json`、`scripts/{verify_all.ps1,http_e2e.py,start_all.ps1,publish_pubkey.py,rotate_key.py,db_roles.sql}`、`keys/{dg_ed25519.pub.pem,SHA256SUMS}`、交付文档（安装/升级/回滚/许可）、离线包组装脚本。

**BOM 示例**

```json
{
  "release": "2026.12.1",
  "core": "0.7.0",
  "contracts": "1.4.0",
  "verifier": "0.1.0",
  "images": { "inference": "ghcr.io/.../dg-inference@sha256:...", "gateway": "ghcr.io/.../dg-gateway@sha256:..." },
  "web_bundle": { "sha256": "...", "url": "https://.../web-1.4.0.tar.gz" },
  "db": { "migrations_max": "V7", "forward_only": true },
  "gates": { "unittest": "580/10", "bench": "25/3", "gateway": "47/47", "vitest": "55", "playwright": "35/1", "verify_all": "14/14" }
}
```

**离线包**：`images/*.tar` + `web-bundle.tar.gz` + `compose.yml` + `BOM.json` + `.env.example` + `verify.ps1`（起服务 + http_e2e + 证据链复验）。**不含源码、不含 wheel**（防止算法源码外流）。

**门禁**：干净目录解包 → 起栈 → http_e2e → 升级/回滚演练。**跨仓 e2e 只在这里跑。**

#### R5 `deepguardian-docs`

**内容**：本文件 §11 的 L0 宪法、`ARCHITECTURE.md`（叙述层）、`GLOSSARY.md`（术语表）、`adr/**`、验收索引（指向各仓的 `VERIFICATION.md`，**不抄数字**）。

**门禁**：引用完整性（ADR 编号存在、回标齐全、真源表每条有版本）+ "正文抄写"扫描（禁止在业务仓出现宪法段落的关键词）。

**明确不做**：不放测试计数、不放 API 明细、不放代码。RAK ECO-ADR-0005 原话：**文档没有强制力，失守是必然**——所以每条"必须"要么有机器检查，要么有明确的人工裁决点。

#### R6（可选）`deepguardian-bench`

依赖 `dg-core` 的方式：`pip install "dg-core @ git+https://.../deepguardian-core@v0.7.0"`。首次要求把 `_couple`、`channels.dense.channel` 等私有 import 变成公共 API。`RESULTS.md` append-only，实验协议与数据集清单随仓；数字进 BOM 引用。

### 4.3 目录 → 仓库全量映射

| 现路径 | 目标 | 备注 |
|---|---|---|
| `inference/{dgcommon,channels,arbiter,metrics,assets}` `config` `calib` | core | 纯计算侧 |
| `inference/orchestrator/{craf,routing,scenes,router}.py` | core | 编排策略（无 I/O） |
| `inference/evidence/{boxes,render,provenance,verify,bundle}.py` | core | 含验证器 |
| `inference/ledger/{merkle,signing}` | core | 哈希链/签名 |
| `inference/{app,wsgi,worker,consumer,relay,sequencer,replay,flags,events}.py` | service | 进程入口与总线 |
| `inference/{api,auth,store,observe,agents}` | service | I/O 侧 |
| `inference/orchestrator/{pipeline,callback,scheduler}.py` | service | 触达 store/events |
| `inference/evidence/files.py` `inference/ledger/ledger.py` | service | 写侧 |
| `gateway/**` `contracts/**` | service | 网关与契约源 |
| `inference/store/migrations/**` | service | 数据面 |
| `inference/tests/**` | 按导入侧跟随 | `test_ledger_bundle`→core；`test_migrations`/`test_rotate_key`→service |
| `web/**`（除 contracts） | web | 含 e2e/scripts |
| `deploy/**` `keys/**` `release-manifest.json` | deploy | 交付与信任锚分发 |
| `scripts/{verify_all,http_e2e,start_all,publish_pubkey,rotate_key}` `db_roles.sql` | deploy | 运维/交付 |
| `scripts/{check_ledger,check_worm,check_schema,check_migrations,init_db,migrate_db,replay_*}` | service | 数据面门禁与运维 |
| `scripts/{calibrate_*,eval_*,measure_*,gen_synth_dataset,build_genimage_subset,train_av_sync,fetch_independent_models,smoke_independent,snapshot_golden}` | bench | 研究 |
| `scripts/{audit_capabilities,check_docs}` | service | 本仓门禁 |
| `docs/{CRAF_DESIGN,PARAMS_E01,FUSION_V2,AIGC_PREDICATES,MULTIMODAL}` | core | 方法与参数 |
| `docs/{API,CAPABILITIES,FLAGS,BACKEND_V2,BACKEND_WORKLOG,HANDOVER,ACCEPTANCE,MIGRATION_POLICY}` | service | 服务口径与验收 |
| `docs/{FRONTEND*,WORKLOG}` | web | 前端 |
| `docs/{ARCHITECTURE_DELTA,TECH_V2_UNIFIED,TRUST,CONTRACT,CRAF_PROGRESS}` | docs | 治理/叙述（`CONTRACT` 作历史档案） |
| `docs/{DEPLOY,CI,VERIFICATION}` | deploy | 交付与验收 |
| `var/` `web/dist` `node_modules` `.venv` `keys/*.pem`（私钥） | 不入仓 | 已在 `.gitignore` |
| 外部 `ImageTampering`、`论文/`、模型权重 | 不入仓 | 路径/版本 pin（`config/config.yaml:11`） |

---

## §5 独立迭代模型

### 5.1 版本矩阵

| 仓 | 版本轴 | 兼容承诺 | 谁必须跟着升 |
|---|---|---|---|
| core | `0.x`（minor 可破坏） | service 同一 minor；跨 minor 需 parity | service、bench |
| service | `X.Y.Z` + 迁移 `V*` | `/v1` 向后兼容；迁移只前进 | web（经契约） |
| web | `X.Y.Z` + sha | 与契约 major 兼容 | deploy（BOM） |
| deploy | `release-*` | 声明所 pin 的全部版本 | 客户 |
| docs | `vX.Y` | ADR 只追加 + 回标 | 人 |

### 5.2 发布顺序

```
core tag → service 镜像（消费 core wheel）→ web bundle（消费契约资产）
        → deploy 组 BOM → 跨仓 e2e → 打 release
```

反向（先发镜像后改契约）禁止——那正是现在"前端按响应倒推契约"的状态。

### 5.3 门禁分布与失败半径

| 仓 | 本仓门禁 | 红了的半径 |
|---|---|---|
| core | 单测 + wheel + 分层 + golden bundle | 挡 service/bench 发版，不挡已在跑 |
| service | 580 单测 + 47 网关 + smoke + 数据面检查 + docs | 挡镜像 |
| web | 上表全链 | 挡 bundle，不挡后端 |
| deploy | 解包启动 + e2e + 升级回滚 | 挡 release tag |
| docs | 引用完整性 + 抄写扫描 | 挡裁决生效 |

**跨仓数字只在 deploy**；`check_docs` 在 core/service/web 只看本仓文件（改造见 §9.0）。

### 5.4 dev 联调（避免"每次算法改动都要发版"）

- core：`pip install -e ../deepguardian-core`（本地链接，不 pin）。
- web：契约用 tarball/`file:` 依赖，或 `npm link`。
- deploy：`docker compose -f compose.yml -f compose.override.yml`（本地构建镜像）。
- 只有 release 时才 pin + BOM。

---

## §6 契约治理

### 6.1 真源表（每类只有一个）

| 契约 | 唯一真源 | 消费方 | 现状 |
|---|---|---|---|
| HTTP API 形状 | `service/contracts/*.schema.json` + `openapi.json` | web、集成者 | 现在 `web/contracts/`（方向错了） |
| 证据包规范 | core 的 `bundle_v1` + `dg-verify` | deploy、审计者 | CLI 已支持 `--trusted-key`（`scripts/dg_verify.py:5`） |
| 检查点/哈希链 | `core/ledger/{merkle,signing}` | service（写）、verify（读） | 已实现；`keys/index.json` 缺失（实测） |
| 事件信封 | `service/inference/events.py`（v1） | consumer、外部 sink | 已实现 |
| 能力清单 | `service/docs/CAPABILITIES.md` + `contracts/capability.schema.json` | web、审计 | 三态已实现 |
| DB schema/迁移 | `service/inference/store/{schema.sql,migrations}` | service、deploy | V1–V7；V3 索引名与 schema.sql 漂移（实测） |
| 配置默认值 | `core/config/config.yaml` | service（覆盖）、bench | 现为仓根 |
| 端口/资源 | L0 §11（拆后为 ECOSYSTEM.md §3） | 全部 | 8080/8081 |
| 术语与口径 | `docs/GLOSSARY.md` + `docs/ARCHITECTURE.md` | 人 + agent | 待建 |

### 6.2 契约先行纪律

1. 后端响应形状变化 → **先**改 schema、升 minor、发契约资产；PR 模板加一行"契约是否变更"。
2. service 的 `test_api_compat` 拉取 pin 的契约跑 golden 样例；web 的 `gen:contracts --check` 保证生成物无漂移。
3. 前端**不得**在本仓改 schema；需要新字段 → 在 service 提 PR。
4. `report.schema.json`（626 行）从"前端所有"改为"service 所有、web 消费"。

---

## §7 治理制度

### 7.1 文档三级（借 RAK ECO-ADR-0005）

- **L0** 生态宪法（§11）：仓库定位、真源、资源、白名单、ADR 制度。
- **L1** 各仓 `AGENTS.md` 五节：定位与上下游（引 L0）/ 构建与测试基线 / 契约同步义务 / 反模式表 / 提交规范。
- **L2** 门禁（§5.3）：让"文档说必须做的"变成"机器检查的"。

### 7.2 引用制与反模式

- 业务仓只引 `ADR-NNNN` 编号与链接，**不抄宪法正文**。
- **禁止**把 docs 仓以 submodule/subtree 挂进业务仓：pinned 快照必然滞后，且回答不了"这个仓遵守哪版"（RAK ECO-ADR-0019 的理由）。
- 可执行规范写在实现它的仓：`<仓>/skills/<name>/SKILL.md`，自足、agent 可直接执行。
- 不建模板仓、不做中心化审计；**重开条件**：同一模板被 ≥3 仓共享且开始互相冲突。

### 7.3 ADR 两级 + 回标义务

- 生态级：`docs/adr/adr-NNNN-<slug>.md`；仓级：各仓 `docs/adr/`。
- 仓级与生态冲突 → 标"被 ADR-NNNN 覆盖"。
- 修订时双向标注："被修订：§N 被 ADR-00XX 取代/收窄"，让只读一条 ADR 也能判断是否现行（RAK ECO-ADR-0031）。

### 7.4 新仓准入四问

① 在 L0 注册表登记定位与生命周期；② 说明为何不能挂靠既有仓的可部署单元；③ 选型在 §7.5 白名单内（突破需生态 ADR）；④ 若提供接入方式，写本仓 `skills/`。

### 7.5 技术白名单（管增量，不强制迁移存量）

Python 3.12 + Flask；Node ≥18；React 19 + Vite；MySQL 8 / Redis 7 / S3（MinIO 兼容）；Docker + compose；GitHub 为提交真源，CI 用 Actions（workflow scope 用带权限的 PAT 或网页创建）。

---

## §8 对照：开源项目怎么分仓 + RAK 给了什么

### 8.1 五种形态

| 模式 | 代表 | 机制 | 代价 | DG 取舍 |
|---|---|---|---|---|
| 权威 monorepo + 只读发布仓 | Kubernetes `staging/` + publishing-bot（`staging/src/k8s.io/*` → 30+ 仓） | 代码只在主仓，bot 发布到只读仓供外部 import | 机器人、模板、权限治理 | **不采用**（无外部 `go get` 需求）；借"单源 + 发布物"思想 |
| 可独立部署的部件各一仓 | Home Assistant：core / frontend / supervisor / OS / apps | 各自发版；core 托管 frontend 产物；supervisor 管安装更新回滚 | 版本矩阵、跨仓 e2e | **采用**：service/web/deploy 的形状；deploy ≈ supervisor |
| 基础设施各一仓 | Supabase：postgres/auth/realtime/storage/studio | 多运行时、多语言、独立扩缩 | 跨仓契约 + 联调重 | **不采用**（DG 五进程同镜像） |
| monorepo 多包 | Grafana、LangChain `packages/*` | 包边界 + 统一发版 | 大仓、统一工具链 | **部分采用**：拆分前先做包边界；前端节奏不同必须出仓 |
| 治理仓 | RAK `.rak-docs`、CNCF `community` | 宪法 + ADR + 引用制 | 裁决纪律 | **采用** |

### 8.2 三条规律

1. **拆仓理由是"发布节奏/所有权不同"，不是"代码多"**（K8s 拆的是外部模块，HA 拆的是 UI 与内核）。
2. **凡"必须一起发版"的留同仓**，用 workspace/包边界解决内聚（Grafana 前后端同仓即此逻辑）。
3. **单源可以多发布面**：k8s staging、HA frontend 构建物、Supabase SDK——不必每个发布面一个仓。

### 8.3 RAK 逐条对照

**借用（7 条）**：宪法七节（注册表/真源/资源/白名单/ADR/路线图/修改规则）｜引用制（只引编号）｜禁 submodule/subtree 挂治理仓｜不建模板仓与中心化审计（重开条件 ≥3 仓共享且冲突）｜ADR 回标义务｜**可度量拆仓触发**（所有权/节奏/运行时，不以应用数量为据）｜`git subtree split -P` 拆历史（RAK 25 提交；DG 实测 39/16/5）。

**拒绝（4 条）**：GitHub+GitLab 双平台（多一套平台=多一套漂移）｜15 仓粒度（DG 一镜像五进程）｜自建分发服务（RAK `rak-dist` 有带宽/租户治理需求；DG 用 Release + 离线包，除非出现客户渠道）｜完整端口总表（DG 只有 8080/8081）。

---

## §9 迁移方案（W0–W5）

### 9.0 六个前置债（缺一不可）

| # | 债 | 动作 | 验收 |
|---|---|---|---|
| a | 无 `pyproject.toml` | 根 `pyproject.toml`（name=`dg`，deps 抄 `requirements.txt`，packages=`inference*`） | 空 venv `pip install -e .` → `python -m inference.app --help` |
| b | 10 处 `parents[2]` | 改 `importlib.resources` 或 `DG_ROOT` env | unittest 不带 `-t .` 可跑 |
| c | 契约在前端 | §9.2 | `gen_contracts --check` 绿 |
| d | `check_docs` 跨仓读文件 | 参数化（`--readme/--acceptance/--api`） | 各仓只读本仓 |
| e | CI 从未成功 | 建 `deepguardian-ci` reusable workflow（网页创建或带 `workflow` scope 的 PAT） | 一次 push 全绿 |
| f | **本机无 Docker** | 装 Docker Desktop 或换 Linux/WSL 宿主 | `docker build` 两个镜像成功 |

### 9.1 W0 治理先行（1 天，零代码风险）

```powershell
gh repo create 31guzhou/deepguardian-docs --private
git subtree split -P docs -b split/docs          # 保留 83 次 docs 提交中的治理部分
```

内容：§11 宪法 + `ARCHITECTURE.md` + `GLOSSARY.md` + `adr/adr-0001-repo-split.md`（含被否决方案）+ 各仓 `AGENTS.md` 五节模板。

**出口**：引用完整性检查通过；`docs` 仓不含任何测试数字。

### 9.2 W1 契约归位（3–5 天）

```powershell
git mv web/contracts contracts
# web/scripts/gen_contracts.mjs:10 的 CONTRACTS 路径改为 ../contracts
```

**出口**：web 不含 schema 源；生成物 `--check` 绿；service 发布 `contracts-1.0.0` tarball（或 GitHub Packages）。

### 9.3 W2 前端出仓（1 周）

```powershell
gh repo create 31guzhou/deepguardian-web --private
git subtree split -P web -b split/web            # 实测 39 提交 / 285 文件
git -C ..\deepguardian-web pull D:\DG split/web
```

收尾：web 删本仓 `contracts/`、改消费契约资产、`ci_gates.ps1` 全绿、发 `web-1.0.0.tar.gz` + sha；service 删 `web/`（保留历史的一次提交），compose 改挂载 bundle。

**出口**：clean-room 只 clone web → `npm ci` + `ci_gates.ps1` 全绿。

### 9.4 W3 算法出仓（2 周）

```powershell
# 单 wheel 先行（W3 前置）：根 pyproject.toml
# 再拆 core（多路径必须 filter-repo；subtree 多 -P 只取最后一个）
git filter-repo --path inference/dgcommon --path inference/channels --path inference/arbiter `
  --path inference/orchestrator/craf.py --path inference/orchestrator/routing.py `
  --path inference/orchestrator/scenes.py --path inference/orchestrator/router.py `
  --path inference/metrics --path inference/evidence/boxes.py --path inference/evidence/render.py `
  --path inference/evidence/provenance.py --path inference/evidence/verify.py --path inference/evidence/bundle.py `
  --path inference/ledger/merkle.py --path inference/ledger/signing.py --path inference/ledger/__init__.py `
  --path inference/assets --path config --path calib
```

注意：`ledger/ledger.py` **不进 core**（依赖 `store.repo`）；`agents/` **不进 core**（反向依赖 pipeline）；测试按导入侧跟随。

**出口**：空 venv 装 `dg-core` + `dg-verify` 可跑；service 镜像改为 `pip install` wheel，不再 COPY 算法源码。

### 9.5 W4 交付出仓（1 周，依赖 9.0f）

```powershell
gh repo create 31guzhou/deepguardian-deploy --private
git filter-repo --path deploy --path keys --path scripts/verify_all.ps1 --path scripts/http_e2e.py `
  --path scripts/start_all.ps1 --path scripts/publish_pubkey.py --path scripts/rotate_key.py --path scripts/db_roles.sql
```

内容加：`release-manifest.json`、离线包脚本、安装/升级/回滚文档、LICENSE/EULA。

**出口**：干净目录解包 → 一条命令起 → http_e2e 全绿；升级与回滚各演练一次。

### 9.6 W5（可选）bench

```powershell
git subtree split -P bench -b split/bench
git filter-repo --path bench --path scripts/eval_ ... # 多路径
```

**出口**：空 venv 装 core wheel → 实验可复现。

### 9.7 回滚与时间线

- 每波一个 tag；原仓 `D:\DG` 不删，打 `archive/pre-split-2026-12`。
- 某波 3 周内 CI 未稳定 → 该目录合回并按 §10.3 处理。
- 依赖：W1 → W2；W3 → W4；W4 需 Docker。
- 估算：W0 1d → W1 3–5d → W2 1w → W3 2w → W4 1w（总计约 6 周，单人+agent）。

---

## §10 成本、风险、反向决策

### 10.1 成本（单人+agent，月）

| 项 | 3 仓内 | 第 4–5 仓（每仓） |
|---|---|---|
| 发布/tag | 0.5 h | 0.5 h |
| CI 维护 | 0.5 h | 0.5–1 h |
| 跨仓联调 | 0.5 h | 1 h |
| 文档/门禁同步 | 0.5 h | 1 h |
| 合计 | ~2 h | ~3–4 h/仓 |

### 10.2 风险登记

| 风险 | 信号 | 处置 |
|---|---|---|
| 契约漂移（最可能） | 前端私自加字段；后端改响应不升版 | 契约源在 service + 生成物门禁 + golden 样例 |
| 五仓协调成本 > 收益 | 每周 >1 天在跨仓对齐 | 合回 web/deploy（保 docs+core） |
| core 发布过频 | 每周 >2 次 core tag | dev 用 `pip -e`，release 才 pin；按 minor 批量发 |
| 治理仓变第二真源 | 业务仓抄宪法正文 | 引用制 + 抄写扫描 |
| CI 起不来 | workflow scope 再拒 | 网页创建（一次性） |
| 跨仓 e2e 不可复现 | BOM 的 sha 对不上 | BOM 只引 tag + digest，不引分支 |
| 拆完没人用 | 某仓 3 周无提交 | 合回并留 tag（RAK 冻结仓先例） |
| 公开面误判 | 把"描述"做成"展示" | §12 只管叙述；公开单独立 ADR |

### 10.3 合回条件（任一成立）

1. 某仓连续 **2 个月**无独立发布；
2. 跨仓改动占比 >50%，或每周跨仓协调 >1 天；
3. CI 月失败率 >30% 且原因在跨仓版本；
4. 为少改一个仓而绕过门禁。

### 10.4 明确不做

不做按平面拆仓｜不做 15 仓｜不做 contracts 独立仓｜不做 submodule/subtree 挂治理｜不做 GitLab 双平台｜不自建分发服务｜不做中心化 policy-audit｜不做模板仓（除非 ≥3 仓共享且冲突）。

---

## §11 拆分后的 L0 宪法草案（W0 抽出为 `deepguardian-docs/ECOSYSTEM.md`）

> **效力**：执行后为最高规范；与仓级文档冲突以本文件为准；修改须先写生态 ADR。

**§1 仓库注册表**：见 §4.1（5 行 + 可选 1 行）。新仓先注册、未注册不得引入业务功能。

**§2 跨仓契约真源**：见 §6.1（9 行）。其余文档只写"真源在 X + 版本"。

**§3 资源与命名**：

| 类别 | 分配 | 独占者 |
|---|---|---|
| 端口 | 8080 gateway / 8081 inference | service |
| MySQL | database `dg`，表由 service 迁移独占 | service |
| Redis | 前缀 `dg:`（wip/res/queue/cb/lock） | service |
| S3 | `dg-upload` / `dg-evidence` | service |
| 环境变量 | `DG_` 前缀；默认值真源在 core `config.yaml` | core/service |
| 信任锚 | 公钥 + `SHA256SUMS` 在 deploy；私钥只在 `var/keys`/KMS | deploy/core |

**§4 技术白名单**：见 §7.5。管增量、不强制迁移存量；突破先立 ADR。

**§5 ADR 制度**：生态级编号 `ADR-NNNN`；仓级自增；冲突标注；回标义务；格式 = 状态/日期 + 背景/决策/后果。

**§6 路线图**：W0–W5（§9）状态表；每项完成后标注。

**§7 修改规则**：§1/§2/§3/§4 变更须先立生态 ADR；§6 状态可直接改。

---

## §12 叙述层（U1 的交付物，不是门面）

### 12.1 三层描述骨架（每层一个问题）

| 层 | 回答的问题 | 核心概念 | 锚点 |
|---|---|---|---|
| 架构化 | 边界凭什么这样划 | 五平面、五进程、三条链、三种合法耦合、**刻意禁止独立部署** | compose、`store/repo.py:483-609`、`ledger/merkle.py`、`flags.py` |
| 生态化 | 别人怎么接进来而不改我代码 | 契约先行、能力三态、写验分离、发布列车、扩展走协议 | `contracts/`、`CAPABILITIES.md`、`dg-verify`、BOM、`capability.schema.json` |
| 工程化 | 怎么保证说的和做的一致 | 分级门禁、口径、参数三来源、只追加、单向前进、失败半径、断点可恢复 | 14 段门禁、`calibrated=false`、`bench/RESULTS.md`、`migrations/`、`AGENTS.md §1` |

### 12.2 术语表（10 条，一句人话 + 锚点）

| 术语 | 一句人话 | 锚点 |
|---|---|---|
| 五平面 | 按"谁负责什么"切的五块职责，不是五个部署 | 本文件 §3.2 |
| 三条链 | 任务、证据、事件各自一条可追溯的路 | `pipeline.py`、`ledger/`、`events.py` |
| 契约先行 | 先定接口形状，再写两端代码 | `contracts/`、`gen_contracts.mjs` |
| 能力三态 | 挂载了/实验性/不支持，禁止把目标写成现状 | `CAPABILITIES.md`、`audit_capabilities.py` |
| 写验分离 | 写靠平台事务，验靠数学 | `ledger.py` vs `verify.py` |
| BOM | 一套能一起跑的版本清单 | §5.2 |
| clean-room | 只拿这个仓，能不能自己活 | §3.3 |
| 真源 | 同一件事只允许一处说了算 | §6.1 |
| 回标 | 改过的裁决要互相标注，避免读到过时结论 | §7.3 |
| 失败半径 | 这里红了，最远挡住谁 | §5.3 |

### 12.3 可以说 / 不能说（口径纪律）

- 可以说："四平面是职责划分，进程内共享一个事务"——**不能说**"微服务化架构"。
- 可以说："`dg-verify` 可独立复验证据链"——**不能说**"已通过第三方审计"。
- 可以说："融合 v2 默认关闭、报告态"——**不能说**"融合提升准确率"（实测 +0.0285，n=120，不显著）。
- 可以说："单机 compose 交付"——**不能说**"高可用/多租户 SaaS"。

### 12.4 文档分工

`ARCHITECTURE.md`（叙述）/ `GLOSSARY.md`（术语）/ `ECOSYSTEM.md`（L0 裁决）/ `adr/`（决策记录）/ 各仓 `AGENTS.md`（L1）。**任何一层不重复另一层的正文，只引用编号。**

---

## §13 复现与未核对

复现：

```powershell
# 分层测量（193 模块 / 53 直接 I/O / 96 非测试零 I/O）
.\.venv\Scripts\python.exe var\tmp\pure3.py
# 共变统计（§2.4）
git log --format='C%h' --name-only
# 历史提取试跑（已在 var/tmp/split-test 验证，未推送）
git subtree split -P web -b split/web
```

未核对（本文边界）：

- 152 提交未逐个打开 diff；判据依据是 import 图 + 路径统计 + 产物/部署拓扑，不是语义史。
- 开源仓形态中，K8s staging 与 HA 架构页本回合抓取；Supabase/Grafana/LangChain 的仓清单来自既有知识，未逐一核对。
- RAK 只读了文档与 ADR（ECOSYSTEM + 0004/0005/0019/0021），未跑其 CI，也未核对 15 仓的远端可见性。
- `@dg/contracts` 走 GitHub Packages 未实测；退路是 release tarball。
- GitHub Actions 在本项目从未成功运行；§9.0e 是计划。
- `orchestrator/scheduler.py`、`agents/` 的归属已按依赖判定（agents→service），但语义归属仍建议人工复核一次。
- Docker 未安装，W4 的构建/启动/回滚全部未实测。