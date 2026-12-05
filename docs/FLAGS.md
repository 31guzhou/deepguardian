# DG feature flags（v2.1）

> 规则照 GitLab：**默认关**、**必须带 actor（tenant）**、**短命**、**有移除版本**。
> flag 不是长期配置；长期开关走 `config/config.yaml`。

## 1. 机制

```bash
DG_FLAGS='{"async_default": {"on": true, "percent": 10}}'
```

- `on=false` 或未配置 → 关；`on=true` 不给 `percent` → 全量。
- `percent`：按 `sha256("<flag>:<tenant_id>")` 前 8 位取 0–99，稳定命中；无 tenant 视作 `anonymous`。
- 非法 JSON / 未登记的 flag → 忽略（防拼写错误误开）；`inference/flags.py` 的 `KNOWN` 是唯一登记处。
- 改环境变量后需重启进程（启动时解析一次），这是有意为之：避免运行中行为漂移。

## 2. 登记表

| flag | 用途 | 引入 | owner | remove_with | 状态 |
|---|---|---|---|---|---|
| `async_default` | 同步 `/v1/detect/image` 对该租户切 202 异步（前端轮询就绪后按百分比放量） | v2.1 | backend | v2.3 | active（默认关） |
| `event_consumer` | 事件出站灰度（relay 侧）：未命中的租户事件**留在 outbox 不发**（不丢，放量后补发）；未配置=全量（保持 v2.1 行为），显式 `on=false` 即全关 | v2.1 | backend | v2.4 | active（默认全量） |

## 3. 与 config 的边界

| 用 flag | 用 config |
|---|---|
| 新旧行为切换、按租户灰度、上线/回滚 | 端口、路径、租约秒数、限流阈值等长期参数 |

## 4. 验收

```bash
python -m unittest inference.tests.test_flags
python -m unittest inference.tests.test_api_async_flag
```

flag 到期未删的，按 `docs/MIGRATION_POLICY.md` §4 的弃用登记处理。