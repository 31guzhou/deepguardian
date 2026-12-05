# deploy/wheels —— core/verify 发布资产暂存位（构建输入，不入库）

`*.whl` 被 .gitignore 忽略。构建镜像前由脚本/交付包把以下文件放到这里：

- `dg_core-<ver>-py3-none-any.whl`
- `dg_verify-<ver>-py3-none-any.whl`

来源优先级：
1. deploy 离线包 `artifacts/`（sha256 由 `release-manifest.json` 锁定）；
2. 本地 core 检出 `dist/`（仅开发机）。

版本必须与 `deploy/Dockerfile.inference` 里的 pin 一致（当前 `0.2.0`）；不一致时 `pip install --no-index --find-links` 会失败，不会静默降级。

暂存命令见 `scripts/stage_wheels.ps1`。
