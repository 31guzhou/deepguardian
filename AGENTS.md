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

    python -m unittest discover -s inference/tests -t .     # 期望 325 tests OK (skipped=4)
    python -m unittest discover -s bench/tests -t .         # 期望 22 tests OK (skipped=3)
    python scripts/audit_capabilities.py                    # 期望 exit 0 PASS
    python scripts/check_docs.py                            # 期望 exit 0 PASS（Windows 下需设 DG_NODE）

文档里的测试计数必须与实跑一致（`scripts/check_docs.py` 会校验 README/ACCEPTANCE 的数字）。

## 3. 工程纪律

- 不新增第三方库；cv2/torch 一律函数内延迟 import；算法模块要能在无 cv2 环境 import + 单测。
- 参数来源必须可追溯：论文原值 / 自定 / 待标定 三类，写在配置注释、代码 docstring 与 `docs/CRAF_DESIGN.md §11`。
- 不得把"待标定/自定"写成论文值；不得把目标态写成现状；未落地的能力在 `docs/CAPABILITIES.md` 保持 unsupported。
- 指标只能由脚本生成并追加进 `bench/RESULTS.md`（append-only）；4 图/24 图等小样本一律标"无统计效力"。
- 提交信息用中文，写清"做了什么 + 为什么 + 验证命令"。
