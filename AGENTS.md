# D:/DG 仓库协作约定（主 agent 与子 agent 都适用）

## 1. 断点可恢复（硬要求）

任何任务（含子 agent 的独立任务）都必须**把进度写到盘上**，不允许只留在上下文里：

- 全局进度台账：`docs/CRAF_PROGRESS.md`（任务板 + 验证命令 + 断点/下一步 + 已知缺陷）。
  **开工前先读它，完成后立即更新状态与"最近验证"**。
- 子 agent 断点卡片：`var/ckpt/<agent-name>.md`，内容按 `docs/CRAF_PROGRESS.md §5` 模板：
  目标一句话 / 已写文件 / 已跑命令与真实输出 / 未完成与下一步 / 自定值与风险 / 恢复提示词。
  **每写完一个文件、每跑完一次测试就更新一次**，不要等最后一次性写。
- 长任务优先"先落可运行的最小版本，再迭代"：宁可留下半成品 + 断点，也不要只在上下文里攒完整方案。

## 2. 收口门禁（每次提交前）

    python -m unittest discover -s inference/tests -t .     # 期望 580 tests OK (skipped=10)
    python -m unittest discover -s bench/tests -t .         # 期望 25 tests OK (skipped=3)
    node --test gateway/test/                               # 期望 47 tests, 47 pass（40 条路由）
    cd web; npx tsc -b; npx vite build                      # 前端类型检查 + 构建（dist 不入库）
    python scripts/audit_capabilities.py                    # 期望 exit 0 PASS
    python scripts/check_docs.py                            # 期望 exit 0 PASS（Windows 下需设 DG_NODE）
    python scripts/check_layering.py                        # 期望 LAYERING PASS：core 侧 0 处 I/O 依赖

构建镜像前额外一步（W3 起服务不再 COPY 算法源，改装 core/verify wheel）：

    pwsh -File scripts/stage_wheels.ps1                     # 暂存 deploy/wheels/*.whl（pin 与 Dockerfile 一致）；*.whl 不入库

分仓现状与跨仓边界见 `docs/SPLIT_WORKLOG.md`；改 `inference/{dgcommon,channels,arbiter,evidence,ledger}` 等于改 core 仓，须同步到 `31guzhou/deepguardian-core`。

文档里的测试计数必须与实跑一致（`scripts/check_docs.py` 会校验 README/ACCEPTANCE 的数字）。

治理真源在独立仓：`31guzhou/deepguardian-docs`（L0 宪法 / ADR-0001 / 架构叙述 / 术语表）。业务仓只引 ADR 编号，不抄宪法正文。

## 3. 工程纪律

- 不新增第三方库；cv2/torch 一律函数内延迟 import；算法模块要能在无 cv2 环境 import + 单测。
- 参数来源必须可追溯：论文原值 / 自定 / 待标定 三类，写在配置注释、代码 docstring 与 `docs/CRAF_DESIGN.md §11`。
- 不得把"待标定/自定"写成论文值；不得把目标态写成现状；未落地的能力在 `docs/CAPABILITIES.md` 保持 unsupported。
- 指标只能由脚本生成并追加进 `bench/RESULTS.md`（append-only）；4 图/24 图等小样本一律标"无统计效力"。
- 提交信息用中文，写清"做了什么 + 为什么 + 验证命令"。

## 4. 多工作树并行（同一仓库两棵树）

仓库有两个工作树：`D:\DG`（`main`，前端 v2 主线）与 `D:\work\dg-fix-p0`（`feat/lead-fix-p0`，后端 v2.3 分支）。

- **同一时间只在一侧起服务**：两侧 `.env` 相同（同一 MySQL `dg` 库、同一 Redis、端口 8080/8081、同一 S3 桶），
  同时起会互相消费任务/租约、抢端口。另一侧只跑单测与静态检查（memory/stub），不要起 app/worker/sequencer。
- **合并方向**：`feat/lead-fix-p0` → `main`。main 未前进时用 `git -C D:\DG merge --ff-only feat/lead-fix-p0`；
  若 main 已前进，先把 main 合回 feat（冲突按“两边内容取并集、计数以实跑为准”）再让 main 快进。
- **文档归属**：`docs/WORKLOG.md` 属前端（main），`docs/BACKEND_WORKLOG.md` 属后端（feat）；
  `HANDOFF.md`/`NOTES.md`（main，前端交接）与 `docs/HANDOVER.md`（feat，后端交接）各自维护，不互相改写。
- **构建产物**：`web/dist` 不入库（`web/.gitignore`），各树本地 `tsc -b && vite build`；`web/node_modules` 不跨树共用。
- **信任锚与数据**：`keys/` 是后端信任锚（feat 引入，合并后进 main）；`var/` 是各树本地运行数据；
  共享库的迁移只允许 forward-only，执行前先备份（`var/db_backup_*/restore.sql`）。
