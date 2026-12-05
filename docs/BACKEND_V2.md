# DG 后端 v2 · 可验证取证内核（设计 + 实施状态）

- 版本：v2.3（2026-12-05）
- 状态：v2/v2.1/v2.2 已落地；v2.3 补证明平面写者门与快照审计、密钥轮换/多公钥、治理面（operator）、检测重放、WORM；默认异步切换仍待前端轮询
- 代码基线：分支 `feat/lead-fix-p0`，从 `0b99ffd` 切出
- 依据：RQ / Trillian / immudb / OpenCTI 的源码级核验（`var/research/source-analysis/`）

## 1. 设计公理

1. 不信任服务端：复验只需要证据包 + 公钥 + 复验器。
2. 过程也是证据：方法版本、参数、输入摘要、环境摘要可重放。
3. 拒答是合法结论：证据不足输出 `INCONCLUSIVE + 原因码`。

## 2. 目标架构：四平面 + 五进程 + 三条链

```text
体验平面   Web / 报告 / 证据图 / dg-verify CLI
取证平面   api（鉴权/校验/入队/写库+outbox；同步路径保留兼容，异步路径不跑检测）
分析平面   worker（CRAF 引擎 / 多通道 / 仲裁 + outbox relay + 看门狗）
证明平面   sequencer（独立进程：批量 Merkle + 签名检查点）
数据平面   MySQL（元数据/状态/日志） MinIO（WORM） Redis（队列/租约/事件流）
治理平面   身份/租户/配额/审计/密钥轮换（operator 跨租户只读已实现；KMS 未做）
```

进程：`gateway` / `api` / `worker` / `sequencer` + `dg_verify`（CLI，不常驻）。

三条链：保管链（exhibit→artifact→custody）、判定链（run→finding→rationale）、证明链（leaf→node→checkpoint）。

## 3. 数据模型（P0 已实现，迁移 V3）

| 表 | 作用 | 关键字段 |
|---|---|---|
| `tenant` / `api_key` | 租户与密钥 | 密钥只存 sha256 |
| `task` | 任务/租约 | `status`（pending/running/done/failed/**dead**）、`lease_until`、`attempts`、`max_attempts`、`idempotency_key` |
| `report` | 报告 | `report_sha256`、`chain_json`（P1 升级为 prev_hash 链） |
| `evidence_file` | 证据文件索引 | `sha256`、`kind` |
| `objection` | 异议闭环 | `status`、`reply` |
| `audit_log` | 访问审计 | `request_id`、`ms` |
| `outbox` | 事务性事件 | `topic`、`payload`、`published_at` |
| `idempotency_keys` | 幂等响应 | `(tenant_id, idem_key)` 唯一 |
| `report_projection`（P2） | 报告列表投影 | `verdict`/`confidence`/`ledger_seq`/`created_at` |
| `log_leaf` / `log_head` / `log_subtree`（P1/P2） | 证据链 | `seq`/`leaf_hash`；`root_hash`/`signature`；分层节点快照 |

迁移：`inference/store/migrations/V3__p0_queue_outbox_idem.sql` 至 `V6__p2_report_projection.sql`；新库由 `schema.sql` 一次建成。
`schema_migrations` 记账 + checksum 校验由 `scripts/migrate_db.py` 维护。

## 4. 队列内核（P0 已实现）

```text
dg:q:task      list   待处理（LPUSH / BRPOP）
dg:wip         zset   score = 租约到期时间戳（运行中）
dg:q:dead      list   死信（task_id/reason/at/attempts）
```

- 出队即登记租约；执行期间每 20s 心跳续租（DB `lease_until` + Redis `wip` 同步）。
- `_drain` 内看门狗 `reclaim_due()` 回收过期租约；任务按 `attempts/max_attempts` 回队或进 dead。
- 语义来源：RQ `StartedJobRegistry.cleanup()`（源码核验）。

## 5. 事务与幂等（P0 已实现）

- `repo.transaction()`：MySQL 单连接、异常整体回滚；MemoryRepo 用快照回滚（测试/联调）。
- `_persist_result` / `_persist_multimodal`：报告 + 证据文件 + 任务状态 + `run.finished` outbox **一次提交**。
- `Idempotency-Key` 请求头：`/v1/detect/image` 先查 `idempotency_keys`，命中直接返回首次响应；成功后写入。

## 6. 证据链与复验（P1 已实现）

- 日志表（V4）：`log_leaf(tree_id, seq, leaf_hash, payload, created_at)` + `log_head(tree_id, tree_size, root_hash, signature, created_at)`。
- 叶子：`sha256("dg:leaf:v1\0" + canonical(payload))`；节点：`sha256("dg:node:v1\0" + left + right)`。
- 追加：事务内取 seq → 写 leaf → 重算根 → Ed25519 签名检查点（``DG_SIGNING_KEY_PATH``，默认 `var/keys/dg_ed25519.pem`）。
- 粒度：每个 run 一个 leaf、一个检查点（`tree_size = seq`）；批量建树/`log_subtree` 留 P2。
- 复验：`inference/evidence/verify.py` 校验 leaf 哈希、Merkle 路径、checkpoint 大小、签名、manifest 与 leaf 的一致性；
  `scripts/dg_verify.py bundle.json` 离线执行，`0=VERIFIED`、`2=FAILED`。
- 证据包：`GET /v1/bundles/{task_id}` 自包含 manifest + leaf + proof + checkpoint + 公钥；不暴露内部路径与私钥。

- 写者互斥（v2.3）：`checkpoint` 走 `repo.writer_lock()`（MySQL `GET_LOCK`，进程崩溃连接断开即释放，可安全接管）；
  同一 `tree_size` 幂等不重复签名。
- 分层快照（v2.3）：`log_subtree` 存该检查点的层节点；`ledger.snapshot()/snapshots()` 读路径 +
  `scripts/check_ledger.py` 重算 Merkle 根/验签/比对快照（叶子或快照被改写即 FAIL）。
- 密钥轮换（v2.3）：`keys/index.json` 记 active+retired 公钥（只含公钥）；bundle 的 `pubkeys` 全量自带；
  `scripts/rotate_key.py` 归档旧钥、生成新钥并更新 `SHA256SUMS`。

## 7. API 面

| 资源 | 状态 |
|---|---|
| `POST /v1/detect/image`（幂等） | 已实现 |
| `POST /v1/detect/{batch,video,audio,text,deepfake}` | 已实现 |
| `GET /v1/task/{id}` / `GET /v1/tasks` / `GET /v1/report/{id}` | 已实现 |
| `GET /v1/agent/capabilities` / objections / stats / logs / keys | 已实现 |
| `POST /v1/detect/image/async`（202 + task_id） | 已实现（架构补齐） |
| `GET /v1/reports`（投影列表） | 已实现（P2） |
| `GET /v1/bundles/{task_id}` | 已实现（P1） |
| `GET /v1/admin/overview` / `GET /v1/admin/audit` / `POST /v1/admin/replay/{task_id}` | 已实现（v2.3，operator 治理面） |
| `POST /v1/bundles/{task_id}/verify` + `scripts/dg_verify.py` | 已实现（P1） |

约定：`Idempotency-Key`、`X-Request-Id`、`X-DG-Ms`、15 个错误码。

## 8. 可观测与门禁

- 指标沿用 `observe/metrics`（RED + 队列长度 + 后端可用性）；P2 已增 `dg_dead_letter_depth`、`dg_log_leaves`、`dg_checkpoint_age_seconds`。
- 已增（v2.3）：`dg_run_replay_match_total{result}`（治理面按需重放）。后续可增：`dg_proof_verify_total{result}`。
- 每次合并门禁：compileall 0；`unittest discover -s inference/tests` 全绿；`scripts/audit_capabilities.py`；`scripts/check_docs.py`。
- 证据链运维门禁（v2.3）：`scripts/check_ledger.py` 0（根/签名/快照）；`scripts/replay_run.py --task-id` 0/2。
- 混沌验证（P1）：`kill -9` worker、Redis 只读、MySQL 断连、检查点回滚 → 不丢证据、不重复入链。

## 9. 迭代路线

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 事务/outbox/幂等 + 租约队列 + worker 看门狗 | **已完成** |
| P1 | Merkle 日志 → 签名检查点 → bundle → `dg-verify` | **已完成** |
| P2 | 批量检查点/`log_subtree`、报告投影、DB 角色、指标 | **已完成** |
| P3 | 报告/复验页 + 比赛 Demo + 开源包装 | 部分完成（Demo）；页面/包装未做 |
| v2.1-P4 | forward-only 策略 + 迁移门禁 + 弃用双坐标 + flag 契约 | **已完成**（`docs/FLAGS.md`，默认关） |
| v2.1-P5 | 202/`Location`、同步弃用头、投影新鲜度、重建脚本 | **已完成**（默认异步待前端） |
| v2.1-P6 | 事件信封 v1、V7 幂等、webhook 消费者、死信重放、优雅停机 | **已完成**（需配 `DG_WEBHOOK_URL`） |
| v2.1-P7 | schema 启动前置、`--trusted-key` 信任锚、V3–V7 apply | **已完成**（迁移已应用；前端复验页已构建） |
| v2.3-A | 证明平面写者门/检查点幂等/快照审计、多公钥轮换、治理面 operator、检测重放、WORM | **已完成**（测试与真库演练见 §12） |

## 10. 明确不做

不拆微服务、不引 Kafka/RabbitMQ/NATS、不换 MySQL、不引 Temporal/RQ 依赖（只抄语义）、不做 2PC、不做"区块链存证"叙事。

## 11. 可信度

- 本文件描述的 P0/P1 行为可由代码路径直接验证：`repo.transaction()`、`redis_store` wip/dead、`worker` 心跳/看门狗、
  `v1.detect_image` 幂等、`ledger.append/verify_bundle`、`scripts/dg_verify.py`。
- 未实施部分不得对外表述为"已具备"。

## 12. 提交记录（分支 `feat/lead-fix-p0`）

| 提交 | 内容 | 验证 |
|---|---|---|
| `a7fd324` | V3 迁移：task 租约/重试/幂等列 + outbox + idempotency_keys | test_store+migrations 35 OK |
| `cee83b0` | `repo.transaction()` + outbox + idem 读写 | test_p0_core 10 OK |
| `32dca04` | RQ 式租约队列（wip/dead/心跳/回收） | 25 tests OK |
| `1d50941` | worker 心跳/看门狗/重试死信 | test_p0_core 10 OK |
| `633dfb2` | pipeline 报告/证据/任务/outbox 单事务 | 全量 478 OK |
| `051f841` | API `Idempotency-Key` + 本文件 + 计数同步 | 全量 478 OK / audit / check_docs |
| `aacd398` | P0 收口基线（CRAF_PROGRESS + 提交记录） | 478 OK |
| `126f9ba` | Merkle + Ed25519 + append/checkpoint | 15 tests OK |
| `dbfa7eb` | bundle + verify + `dg_verify.py` | 9 tests OK；CLI 篡改 FAILED |
| `c20f4c6` | pipeline 写链 + `/v1/bundles` API + 网关 34 路由 | 487 OK(skipped=5)；gateway 46/46 |
| `5868ab1` | 批量检查点（默认 32）+ `log_subtree` | 21 tests OK |
| `7341e96` | 同步 P1 证据链（API 路由/计数/进度） | 文档 |
| `66c0475` | 报告投影 + `GET /v1/reports` | 489 OK；gateway 46/46 |
| `ea026d2` | `scripts/db_roles.sql`（app/ro/ops 分权） | SQL 交付（需维护窗口执行） |
| `5b1e389` | 死信/叶数/检查点新鲜度指标 | 33 tests OK |
| `a4d1f13` | 异步单图 `/v1/detect/image/async`（202 + task_id） | 2 tests OK；gateway 46/46 |
| `da76a30` | 3 分钟证据链演示 + P2 文档收口 | `demo_proof.py` 0 |
| `4c6b1a4` | `ledger.append` 只追加叶子，检查点移入独立 sequencer | 27 tests OK |
| `9971a99` | worker 内 outbox relay → `dg:events`，失败记 attempts | 30 tests OK |
| `a23cbff` | 架构对照表（目标 vs 现状）+ 三步升级收口 | 文档 |
| `c2d7a24` | v2.1 演进纪律：三版本策略、迁移门禁、弃用双坐标 | 497 OK；check_migrations 0 |
| `3e10dee` | v2.1 执行：flags/异步契约/投影重建/事件闭环/优雅停机/信任锚；V3–V7 apply | 523 OK；check_schema 0；demo 0 |
| `a546f0e` | 交接（HANDOVER/WORKLOG）+ 部署/API 同步 | check_docs 0 |
| `eb24133` | v2.2 P1 补齐：跨主机对象回退、事件积压指标、事件出站灰度（relay flag）+ 消费者在飞队列、ledger_seq 回填、脚本/compose 同步、真库回归（后续补刀：消费者多副本心跳门控） | 547 OK(skipped=8)；真库 3 OK；全门禁 0 |
| `cce74ce` | v2.2 收尾：事件延迟重试/消费位点/保留开关、webhook 本地演练、DB 角色执行、信任锚入库、前端复验页代码 | 547 OK(skipped=8)；演练与探针通过 |
| `d4336f2` / `1c14910` | v2.2 最终验收记录 / 复验页 `web/dist` 重建上线 | verify_all 13 块 0；`GET /verify` 200 |
| `93e8e21` | 写者门（GET_LOCK）+ 检查点幂等 + `check_ledger.py` + 多公钥索引/bundle pubkeys | 556 OK(skipped=10)；真库 5 OK；check_ledger PASS |
| `c14d213` | 治理面：operator 角色 + `/v1/admin/{overview,audit}` + `rotate_key.py` + 网关 38 路由 | 566 OK；gateway 47/47 |
| `ae8dac5` | 检测重放：`replay.py` + CLI + `/v1/admin/replay/{task_id}` + `dg_run_replay_match_total` | 580 OK；真库 run reproduced |
| `fb2a321` | WORM：写一次语义 + MinIO COMPLIANCE 保留期 + `check_worm.py` | 580 OK(skipped=10)；漂移门禁 0 |

## 13. 演示

`python scripts/demo_proof.py`：封存 → 分析结果 → 写链 → 出 bundle → 离线复验（VERIFIED）→ 篡改 1 字段（FAILED），退出码 0/2 自校验。
`python scripts/dg_verify.py var/demo/bundle.json` 可脱离进程复验。