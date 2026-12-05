# 契约真源（contracts/）

> 本目录是 **HTTP API 形状的唯一真源**（分仓方案 §6.1）。`web/src/entities/*/*.gen.ts` 是生成物，不允许手改。

## 纪律

1. 后端响应形状变化 → **先**改这里的 `*.schema.json`、升 minor、发布契约资产；前端只能消费已发布版本。
2. 前端不得在本目录之外新增字段；需要新字段在 service 提 PR。
3. 生成与校验（在 `web/` 下）：

```powershell
node scripts/gen_contracts.mjs           # 生成 TS/Zod
node scripts/gen_contracts.mjs --check   # 只比对，不写盘（CI 用）
```

4. 本目录归属 `deepguardian-service`（契约源在服务侧），以发布资产形式供 `deepguardian-web` 消费。

## 文件

| 文件 | 覆盖 |
|---|---|
| `report.schema.json` | 报告投影（含 CRAF/多模态/证据图/融合附加字段） |
| `task.schema.json` | 任务与状态 |
| `provenance.schema.json` | 证据来源与链 |
| `capability.schema.json` | 能力清单三态声明 |
| `objection.schema.json` | 异议 |
| `audit.schema.json` / `stats.schema.json` / `key.schema.json` | 治理面 |

未核对：schema 与后端真实响应的一致性目前只靠 `test_api_compat` + smoke 断言，尚无逐字段 conformance golden（方案 §6.2 待补）。