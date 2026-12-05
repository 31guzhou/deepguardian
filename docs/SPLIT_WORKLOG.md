# 分仓工作日志（W0–W5 落地）

> 记录 2026-12-06 一轮完整落地：从"方案"到六仓并存 + W3 服务接线。
> 与 `docs/REPO_SPLIT.md`（方案档案）不同，**本文件记录"实际做了什么、怎么验的、还差什么"**，append-only，新的写在最前。

## 0. 决策（本轮拍板，按时间）

| # | 决策 | 影响 |
|---|---|---|
| D1 | "主仓全部不变"（W2 阶段） | 主仓 `web/` 不删 → 与新 web 仓两份代码长期并存，需人工同步 |
| D2 | 契约分发走 **vendor tarball**（`vendor/dg-contracts-<ver>.tgz`） | 客户内网/离线可 `npm ci`，不依赖 GitHub Packages |
| D3 | 推理镜像**维持 GPU 单镜像** | 客户必须有 NVIDIA 卡+驱动；镜像 5–7 GB；无 GPU 不能降级 |
| D4 | 模型权重**不进交付包** | 现场接入甲方模型；BOM 不锁权重 sha |
| D5 | CI **不接**（token 缺 `workflow` scope） | 所有门禁＝各仓本地脚本；不存在 "push 即跑" |
| D6 | service 仓名**不改**（仍是 `deepguardian`） | 与 docs 宪法 §1 注一致 |
| D7 | 后续授权改主仓，落 **W3 第 7 条**（服务接 wheel） | 见 §3；`ledger.py`/`bundle.py` 归 `store/` |

## 1. 六仓现状

| 仓 | GitHub | 本地 | tag | 提交数 | 门禁 |
|---|---|---|---|---|---|
| service | `31guzhou/deepguardian`（public） | `D:\DG` | 无 | 主线 | `verify_all.ps1` 14 段 |
| docs | `31guzhou/deepguardian-docs` | `D:\repos\deepguardian-docs` | `docs-v1.0` / `docs-v1.1` | 3 | 引用完整性；**不含测试数字** |
| core | `31guzhou/deepguardian-core` | `D:\repos\deepguardian-core` | `core-0.1.0` / `core-0.2.0` | 45 | `check_layering` + `check_wheels` + unittest |
| web | `31guzhou/deepguardian-web` | `D:\repos\deepguardian-web` | `web-1.0.0` / `web-1.0.1` | 42 | `ci_gates.ps1` 8 段 |
| deploy | `31guzhou/deepguardian-deploy` | `D:\repos\deepguardian-deploy` | `deploy-0.1.0` | 19 | `check_manifest.py` + `http_e2e.py` |
| bench | `31guzhou/deepguardian-bench` | `D:\repos\deepguardian-bench` | `bench-0.1.0` | 17 | unittest（装 `dg-core` wheel） |

历史是真拆的：core（`git filter-repo`，多路径）、web/bench（`git subtree split -P`）、deploy（`filter-repo`）。**多 `-P` subtree 只取最后一个**，所以 core 必须用 filter-repo。

## 2. W2 前端出仓（完成）

- 新仓从 split 历史起步（40 提交 / 277 文件），契约改消费 `vendor/dg-contracts-1.0.0.tgz`。
- `scripts/{ci_gates,build_web}.ps1` 去硬编码（`$PSScriptRoot` 推导 + node 回退），README 重写。
- 出口实测：**从 GitHub 全新 clone → `npm ci` → `ci_gates.ps1` 8 段 PASS，E2E 35 passed / 1 skipped**。
- 1.0.1 补 `dist/dg-build.json`（version/git_sha/built_at，供 BOM 追溯）。
- 抓到并修的环境 flake：Playwright webServer 用 `localhost:4173` 时 Node 解析 `::1` 而 vite 绑 IPv4 → 120 s 超时；已钉 `127.0.0.1`。INP 用例偶发 `0ms`，单跑稳定，已记 README。

## 3. W3 算法出仓 + 服务接线（完成，含一次归属修正）

- core 仓：`dg-core` + `dg-verify` 两条 wheel；`SnapshotReader`/`verify_chain` 让复验只吃 JSON 快照，不 import store；`head_bytes`/`verify_head` 收敛到 `signing.py`。
- 空 venv 验证：`247 tests OK`；`dg-verify` bundle=VERIFIED(0)、篡改=FAILED(2)、`--snapshot` 链级=VERIFIED(0)。
- **归属修正（0.2.0）**：`ledger/ledger.py`、`evidence/bundle.py` 依赖 `store`，不是纯计算 → 移到 `inference/store/{ledger,bundle}.py`，core 删除 `evidence/bundle.py`。
- 主仓接线：根 `pyproject.toml` 改显式 `packages`（只打 glue），`deploy/Dockerfile.inference` 改多阶段（builder 产服务 wheel；runtime 先装 core/verify、后装服务 wheel），新增 `.dockerignore`、`scripts/stage_wheels.ps1`、`deploy/wheels/README.md`（`*.whl` 不入库）。
- 实测：
  - 源码树 `580 OK (10 skipped)`；
  - **wheel-only**（全新 venv，只装三条 wheel、无源码目录）：`import inference.app` 通过、`__version__=1.0.0`、`dgcommon/ledger` 来自 core、`store.ledger` 来自服务 → **580 OK (10 skipped)**（CPU torch）。
- 未验证：`docker build --target builder` 与完整镜像（见 §5）。

## 4. W4/W5（完成）

- deploy：`filter-repo` 拆 deploy/keys/scripts；`release-manifest.json`（BOM）成为五版本轴唯一汇聚点；`pack_release.ps1` 回填 sha256 并产 `dg-release-<ver>.zip` + `SHA256SUMS`；`check_manifest.py` 校验 sha/字段/路径逃逸；`http_e2e.py` / `start_all.ps1` / `verify_all.ps1` 参数化（`DG_APP_ROOT`、`DG_E2E_BASE`、`-AppRoot`）。
- 演练（`deploy/docs/REHEARSAL.md`，原始输出）：1.0.0↔1.0.1 升级/回滚、篡改 1 字节 → `MANIFEST FAIL`、从解包目录 `start_all` → root 200、`http_e2e` **35/35 PASS**。
- 演练抓到真缺陷：service `.env` 的 `DG_WEB_DIST=./web/dist` 是相对路径，被网关按 CWD 解析 → 静态层静默关闭、`GET /` 404；已在 deploy 的 `start_all` 钉成绝对路径（未动 service 仓 `.env`）。
- bench：装 `dg-core` wheel + `DG_ROOT` 指数据根 → `25 OK (3 skipped)`；`bench/ablation.py`、`gen_eval_set.py` 的配置路径改走 `inference.dgcommon.config.DG_ROOT`。

## 5. 未做 / 风险（按优先级）

1. **`docker build` 全程未成功过一次**（含 `--target builder`）：WSL dockerd 的 systemd drop-in 指向失效代理 `127.0.0.1:17890`；容器内直连 registry 可用（curl 401），daemon 拉基础镜像被拦。修法需改 WSL 系统配置并重启 dockerd（未擅自做）。
2. **GPU 路径未演练**：镜像构建/启动、compose 换 tag、GPU 性能；`release-manifest.json` 的 `images.*.digest` 为空 → 按自查规则等于"未发布"。
3. `LICENSE`/EULA 文本未定：包里是 `LICENSE-PENDING.md`，且 `check_manifest` 未把它列必填。
4. `keys/index.json` 缺失；checkpoint 签名漂移（文档 `4c29a1c1…` vs 派生 `9401381c…`）来源未核对。
5. 前端两份代码（主仓 `web/` + web 仓）会漂移；主仓 docs 仍引用 `web/...` 路径。
6. service 仓在 GitHub 上是 **public**，其余五仓 private——需明确是否统一。
7. `torchvision` 未在 staging venv 验；GPU 轮未验。

## 6. 下一步（可直接抄）

```powershell
# A. 修 WSL dockerd 代理后，验证镜像打包层（约 1 分钟，不需要 GPU）
wsl -u root -e bash -lc "rm /etc/systemd/system/docker.service.d/http-proxy.conf; systemctl daemon-reload; systemctl restart docker"
wsl -e bash -lc "cd /mnt/d/repos/deepguardian-deploy && docker build --target builder -f deploy/Dockerfile.inference -t dg-inference-builder:test ."

# B. GPU 宿主上完整演练
pwsh -File scripts/stage_wheels.ps1 -Source <artifacts>
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.app.yml --env-file .env up -d

# C. 真正收尾（需再授权一次主仓删改）
git rm -r web/ && git commit -m "chore(split): web 出仓收尾（保留历史）"
#   inference/ 只留 glue；docs 引用清扫；check_docs 加 --profile
```

## 7. 给下一位的上下文（记忆）

- 五仓划分的**判据**与**被否方案**在 `docs/REPO_SPLIT.md` §1–§8；治理裁决在 `deepguardian-docs` 的 `ECOSYSTEM.md` + `adr-0001`。
- 跨仓只允许三种接口：发布物、契约、治理引用；**禁止源码 import**。
- 合并点只有两处：`inference/__init__.py`（版本以服务为准）与 `inference/orchestrator/__init__.py`（服务版含 pipeline）；安装顺序必须 core → verify → service。
- 测试数字只进 service/core/web/bench 各仓门禁，**不进 docs 仓**。
- 本机环境：无 GPU；Docker 只在 WSL；node 在 `D:\tools\node\node.exe`（不在 PATH）；GitHub HTTPS 常抖，push 需重试。