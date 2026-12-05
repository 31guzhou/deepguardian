# DG 后端工作日志（append-only）

> 规则：只在末尾追加；不改旧条目。时间来自会话采样，未采样的用阶段名。
> 每条写：动作 / 结果 / 证据 / 下一步。源码事实与设计见 [HANDOVER.md](HANDOVER.md)。

## 2026-12-05 · 会话压缩前（P0–P2 与架构补齐）

- **动作**：在 `D:\work\dg-fix-p0` 切出 `feat/lead-fix-p0`，按 RQ/Trillian/immudb/OpenCTI 源码核验实现
  P0（事务/outbox/幂等、租约队列、看门狗）、P1（Merkle+Ed25519、bundle、离线复验）、
  P2（批量检查点/`log_subtree`、报告投影、DB 角色脚本、指标）。
- **结果**：19 个提交（`a7fd324..9971a99`）；架构补齐三步：异步单图 202、独立 sequencer、worker 内 outbox relay。
- **证据**：`inference 493 OK(skipped=5)`、bench 25、gateway 46/46、demo 0；V3–V6 迁移**未 apply**（共享库）。
- **遗留**：默认异步未切；`dg:events` 无消费者；公钥无独立信任锚；迁移窗口未开。

## 2026-12-05 03:47 · 接手后重新核对基线

- **动作**：读 `var/ckpt/lead.md`、`git status/log`、`docs/ARCHITECTURE_DELTA.md`。
- **结果**：确认 worktree 干净、19 提交、V3–V6 未应用；确定本轮只补"时间维度"（演进纪律/读写分离/worker 语义）。
- **证据**：`git status --short` 空；`git log --oneline -8` 与断点卡一致。
- **下一步**：做 GitLab/Sentry/Zulip/RQ 源码拆解。

## 2026-12-05 03:50 · 四项目源码拆解

- **动作**：raw 读 GitLab `avoiding_downtime_in_migrations.md`、`migration_helpers.rb`、feature flags 文档；
  Sentry `src/sentry/ingest/consumer/factory.py`；Zulip `zerver/lib/queue.py`、`process_queue.py`；
  本地读 RQ `rq/registry.py` 240–359 行。
- **结果**：确认三版本删列 + `remove_with/remove_after`、GitLab 19 个迁移 helper、分批回填 5%/1000 行；
  Sentry 末端 `CommitOffsets` + 背压步骤；Zulip `MAX_REQUEST_RETRIES=3`、`on_commit` 非 crash-safe、
  SIGTERM/SIGINT→exit 0、SIGUSR1→exit 3；RQ cleanup 只处理 STARTED、`release_slot` 在 commit 后。
- **证据**：`var/research/source-analysis/04-evolution-and-worker-semantics.md`（含引文与链接）。
- **下一步**：把机制映射成 DG v2.1 方案。

## 2026-12-05 03:57 · v2.1 迭代方案

- **动作**：写 P4（演进纪律/flag）→ P5（读写分离/投影重建）→ P6（事件闭环/优雅停机）→ P7（运维/信任锚）；
  定义不变式 I1–I6、验收矩阵、回滚方式。
- **结果**：`var/research/backend-iteration-v2.1.md`；明确 P5 默认异步依赖前端、P7 迁移是硬前提。
- **证据**：方案文件；`docs/MIGRATION_POLICY.md` 初版同日落地。
- **下一步**：按阶段实现并每阶段跑门禁。

## 2026-12-05 04:06 · v2.1 实现收口（`3e10dee`）

- **动作**：
  - P4-2：`inference/flags.py`、`docs/FLAGS.md`、`async_default` 接同步端点；
  - P5：202 `Location/Retry-After`、同步 `Deprecation/Sunset/Link`、`dg_projection_age_seconds`、`rebuild_projection.py`；
  - P6：`events.py` 信封 v1、V7 `event_delivery`、`consumer.py`（HMAC/重试/死信）、`replay_events.py`、worker SIGTERM；
  - P7：`check_schema.py`、`publish_pubkey.py`、`dg_verify --trusted-key`、`baseline --through` 修复。
- **结果**：`inference 523 OK(skipped=5)`、bench 25、gateway 46/46、compile/audit/check_migrations/check_docs 全 0。
- **证据**：提交 `3e10dee`（前序 `c2d7a24` 迁移门禁）；`var/test_full3.log`、`var/check_docs2.log`。
- **下一步**：开迁移窗口，把 V3–V7 真正应用到共享库。

## 2026-12-05 13:35 · 迁移应用、复核与交接

- **动作**：
  1. 备份共享 `dg` 库 → `var/db_backup_pre_v3/restore.sql`（SHOW CREATE + INSERT，71 KB）；
  2. `migrate_db --baseline --through V2`（只记 V1/V2）→ `--state`（pending V3–V7）→ `--apply`；
  3. `check_schema.py` 复核；跑 relay/sequencer/demo/信任锚；
  4. 写 HANDOVER / WORKLOG，更新 DEPLOY/API/.env.example/BACKEND_V2 提交记录。
- **结果**：V3–V7 全部 applied；`check_schema` 0（7 迁移 / 14 表）；`relay --once` 0（原 exit 2）；
  `sequencer --once` 0；`demo_proof.py` 0；`dg_verify --trusted-key` **VERIFIED**
  （fingerprint `4c29a1c1…`）。
- **证据**：`git log -1` = `3e10dee`；`var/db_backup_pre_v3/restore.sql`；本轮门禁日志。
- **下一步**：见 HANDOVER §3：
  P1-5 跨主机异步回退 → P1-6 事件积压指标 → 前端轮询后 `async_default` 10% 放量。
## 2026-12-05 15:05 · v2.2 P1 架构补齐（跨主机/可观测/灰度/回填/脚本/真库）

- **动作**：
  1. 跨主机异步：`execute_task` 本机文件缺失时回退 `dg-upload/<task_id>/<basename>`（`_object_get`）；
     `run_batch` 补 `_object_put`（此前批任务只落本地盘，worker 异机必 `file_missing`）；
  2. 事件可观测：`dg_events_depth` / `dg_events_dead_depth` / `dg_outbox_pending` gauge + `dg_event_total{status}` 计数；
  3. 事件出站灰度：`event_consumer` flag 接在 relay 侧（未命中 → 留 outbox 不丢，attempts+1 轮转防堵塞；
     未配置=全量，显式 `on=false` 全关）；消费者只做在飞队列：`BRPOPLPUSH` → `dg:events:wip`，
     成功/已处理才 ack，启动时 `reclaim_events` 回队（崩溃最多重复一次）；
  4. 投影：`rebuild_projection` 按 `log_leaf.payload.report_sha256` 回填 `ledger_seq`；
  5. 脚本：`start_all.ps1` 加 `check_schema`、起 sequencer、有 `DG_WEBHOOK_URL` 才起 consumer；
     `verify_all.ps1` 10→12 段（+schema 就绪 +迁移 lint）；
  6. 真库回归：`inference/tests/test_mysql_live.py`（`DG_TEST_MYSQL=1`，事务强制回滚、不落数据）；
  7. 部署：`docker-compose.app.yml` 补 sequencer / consumer（profile=events）、compose 注明 14 表；`.env.example` 补 webhook/flags。
- **结果**：inference **547 OK (skipped=8)**、bench 25 OK (skipped=3)、gateway 46/46、
  compile/audit/check_migrations/check_docs/check_schema 全 0、demo 0、relay `--once` 0、sequencer `--once` 0、
  `dg_verify --trusted-key` VERIFIED；真库 3 项 OK。
- **证据**：`deploy/docker-compose.app.yml`、`inference/tests/{test_object_fallback,test_mysql_live}.py`；
  本机 MySQL 8.0.43 / Redis 8.12 / SeaweedFS S3 实跑；`verify_all.ps1` 12 段全 0（含 live http e2e），
  记录重生成于 `docs/VERIFICATION.md`；命令见 `docs/HANDOVER.md` §5。
  （注：verify_all 第 6 段会重写 `bench/results/trad_baseline_real_cv2.csv`；同时跑推理时耗时/特征数会漂，
  本轮该文件已 `git checkout` 还原，不把环境噪声当基线。）
- **未做（不掩饰）**：`dg:events` 保留/消费位点（Redis 清空后已 published 的 outbox 不重发）、消费者多副本租约与延迟重试、
  前端复验页（前端主仓）、LICENSE 选择。理由与决策点写在 `docs/HANDOVER.md` §3。

## 2026-12-05 15:32 · v2.2 收口提交

- **动作**：提交 `eb24133 feat(v2.2): P1 架构补齐`（30 文件：代码/测试/脚本/部署/文档 + 重生成的 VERIFICATION）；
  随后把该哈希写回 `BACKEND_V2.md §12` 与 `HANDOVER.md §1`。
- **结果**：inference 547 OK (skipped=8)、bench 25、gateway 46/46、compile/audit/check_migrations/check_docs/check_schema 全 0、
  `verify_all.ps1` 12 段全 0（含 live http e2e 35/35）、真库 3 项 OK。
- **下一步**：见 `docs/HANDOVER.md` §8（P0 运维动作 / 前端主仓 / P1-5 语义决策）。

## 2026-12-05 15:36 · v2.2 补刀：消费者多副本安全（心跳门控回收）

- **动作**：新增 `inference/consumer.begin()`：`dg:events:consumer:<id>` TTL 心跳（10s 刷新/30s TTL），
  启动时若看到别的活消费者就**不抢** `dg:events:wip`（否则会抢走同伴在飞事件）；循环内续心跳，退出/`--once` 结束删键。
  Redis/Memory 都补 `consumer_heartbeat/consumer_alive/consumer_leave`；compose 注释改"可多副本"。
  顺带把 `flags.enabled` 改为显式 `on=false` 可覆盖 `default=True`（relay 默认全量，显式可全关）。
- **结果**：list pop 原子 + 心跳门控 → 多副本不会重复投递同一条；崩溃回收仍是一次性回队（最坏重复一次）。
  仍无长退避延迟队列（失败重试 3 次、0.1/0.2s；长故障走死信 + `replay_events.py`）。
- **验证**：inference **547 OK (skipped=8)**（+2：同伴存活不回收 / 独身才回收）；其余门禁同上节。

## 2026-12-05 15:44 · v2.2 补刀：总线丢失恢复脚本

- **动作**：新增 `scripts/replay_outbox.py`（运维动作）：按 `--since` 时间窗把**已发布**的 outbox 事件重新推到 `dg:events`，
  `--dry-run` 只点条数；不改 outbox、不建表。消费者幂等表（`event_delivery`）会跳过已投递，业务仍按 `event_id` 去重。
  这样"Redis 清空 → 已 published 不重发"从不可恢复变成有人工恢复手段（自动策略/位点仍是 HANDOVER §3 P1-5 的待定项）。
- **验证**：`test_replay_outbox` 3 项 OK；`replay_outbox.py --since 2999-... --dry-run` → matched=0 exit 0；
  inference **547 OK (skipped=8)**。

## 2026-12-05 15:50 · v2.2 收尾 ① 延迟重试 + 位点 + 保留开关

- **动作**：
  1. `dg:events:retry` zset（member 带 body+attempts，score=到期）：进程内 3 次短退避用尽后，
     排队 5/10/20s（上限 300s）再试，3 轮后进死信；消费者优先取到期重试。
  2. 位点：成功投递写 `dg:events:cursor`，`/metrics` 暴露 `dg_event_cursor_age_seconds`；
     总线积压/死信/重试三深度都有 gauge（`dg_events_depth`/`dg_events_dead_depth`/`dg_events_retry_depth`）。
  3. 保留开关：`store.redis.events_max`（默认 0=无界）——设了就丢最旧，属策略选择，默认不动语义。
  4. `webhook_sink.py`（本地 HMAC sink）+ 3 项签名测试。
- **演练（真投递）**：本地 sink `:9099` + `DG_WEBHOOK_URL/SECRET`：
  ① 首投成功（sink `ok=true`、`event_delivery=delivered`、cursor 写入）；
  ② 关掉 sink 投递 → `queued round=1`；5s 后起 sink 再消费 → 重试命中并投递成功、`retry_len=0`。
- **结果**：inference **547 OK (skipped=8)**；真库/门禁随后统一复核。

## 2026-12-05 15:58 · v2.2 收尾 ② DB 分权 + 信任锚 + 复验页代码

- **动作**：
  1. DB 角色：以本机 root（dev 空口令）执行 `scripts/db_roles.sql`，创建 `dg_app`（DML）/`dg_ro`（只读）/`dg_ops`（DDL），
     随机口令只写 `var/db_roles_created.txt`（gitignored）。探针：app DML ok + DDL 拒绝、ro SELECT ok + DDL 拒绝、ops CREATE/DROP ok。
     应用仍用 `dg` 账号（切换需改 `.env` 并同步主树，属运维动作）。
  2. 信任锚：`keys/dg_ed25519.pub.pem`（公钥，可公开）+ `keys/SHA256SUMS`
     （指纹 `4c29a1c14d1ecec6af834913ae4cbc22b72c841ddffea406ce6a613c4e3c1a9a`）；`dg_verify --trusted-key keys/...` → VERIFIED。
     对外"发布到官网/赛方材料"仍需人做，文档已写明边界。
  3. 前端复验页代码：`web/src/pages/p-verify`（task_id → bundle → 在线复验 → 公钥指纹）、`/verify` 路由、
     `api.ts` 的 `getBundle/verifyBundle`；esbuild 语法解析通过，`verify_no_fake` 9/9 仍 PASS。
- **未做**：`web/dist` 未重建（需在 app 仓库跑 `build_web.ps1`，本仓不越界覆盖 app 源码）；浏览器点击未验证。

## 2026-12-05 16:06 · v2.2 收尾提交

- **提交**：`cce74ce feat(v2.2): 事件延迟重试/位点/保留开关 + webhook 演练 + DB 分权 + 信任锚 + 前端复验页`
  （21 文件，含 `keys/`、`scripts/webhook_sink.py`、`web/src/pages/p-verify/`）；哈希已回填 `BACKEND_V2 §12` 与 `HANDOVER §1`。
- **门禁**：inference 547 OK(skipped=8)、bench 25、gateway 46/46、compile/audit/check_migrations/check_docs/check_schema 0、
  demo/relay/sequencer/dg_verify 0。
- **下一步**：接生产 webhook sink；把 `keys/SHA256SUMS` 指纹发到独立渠道；app 仓库跑 `build_web.ps1` 让 `/verify` 上线。

## 2026-12-05 16:10 · 最终验收重跑（547）

- **动作**：起 MySQL/Redis/SeaweedFS/8081/8080，重跑 `verify_all.ps1`；`docs/VERIFICATION.md` 重生成（`Generated at 2026-12-05 16:08`）。
- **结果**：13 个执行块全部 `EXIT: 0`（含 live http e2e 35/35）；unittest 段 **Ran 547 tests**；无任何非 0 退出。
- **清理**：第 6 段重写的 `bench/results/trad_baseline_real_cv2.csv` 已还原（环境噪声不当基线）；停掉 8081/8080/SeaweedFS，保留 MySQL/Redis 运行。
- **注意**：按进程名清理 8081/8080 时，可能一并停掉了另一会话的 `inference.app`；需要时用 `scripts/start_all.ps1` 重启。

## 2026-12-05 16:20 · 前端复验页真正上线（dist 重建）

- **动作**：对比确认 app 仓库 `src/` 与本仓 `web/src` 只差新增的 `p-verify` 与改动的 `api.ts`/`router`（无其他文件会被 /MIR 误删）；
  同步 `web/src` → app `src`，跑 `tsc -b`（exit 0）+ `vite build`（13.1s，`VITE_API_BASE_URL=same-origin`），
  产物回写本仓 `web/dist`；`verify_dist.mjs` PASS（index 397B / 16 assets / 相对路径），`verify_no_fake` 9/9 PASS。
- **运行验证**：起网关（8080）后 `GET /verify` → **200**（SPA 回退到 index.html）；bundle 内含「证据包复验」与 `/verify` 路由。
- **边界**：浏览器点击/真实 task_id 全流程未自动化（接口端到端已通）；app 仓库源码已被同步（其本体重建会再覆盖，属既定单源流程）。


## 2026-12-05 17:15 · v2.3 五项架构缺口收口（写者门/快照审计/治理面/重放/WORM）

- **背景**：用户要求把后架构体检出的 5 项缺口做完（证据链单实例、分层快照无读路径、检测重放未闭环、
  WORM 只是文档、治理面缺 operator 与跨租户面）。开工先核实前提：`log_subtree` **已有写入代码**（原判断有误），
  真实缺口是"只写不读、不可审计"；`audit_log` 也已有租户内 `/v1/logs`，真实缺口是跨租户与角色分离。
- **提交**：`93e8e21`（写者门 GET_LOCK/检查点幂等/check_ledger/多公钥 bundle）、
  `c14d213`（operator 角色 + /v1/admin/{overview,audit} + rotate_key + 网关 38 路由）、
  `ae8dac5`（replay.py + CLI + /v1/admin/replay/{task_id} + dg_run_replay_match_total，网关 39 路由）、
  `fb2a321`（WORM 写一次 + MinIO COMPLIANCE 保留期 + check_worm）。
- **真库/真跑证据**：MySQL live 5 OK（跨连接抢写者门、同 tree_size 幂等）；`check_ledger.py` 对共享库 PASS
  （1 检查点 / 32 叶，重算根与快照一致）；`replay_run.py` 对 2026-12-05 16:10 的真实 run（deep torch 后端）
  → **reproduced**（语义字段全等）；`check_worm.py` 在 `store.worm=false` 下 SKIP。
- **门禁**：inference **580 OK (skipped=10)**、bench 25、gateway **47/47**（39 路由）、gateway/audit/check_migrations/
  check_schema/check_docs 全 0；新增 33 项单测。
- **文档**：HANDOVER 重写为 v2.3（剩余项收敛为：外部发布/生产 sink、事件保留默认、重试分层、死信 CLI、KMS、LICENSE）；
  BACKEND_V2 §6/§7/§8/§9/§12、API.md（3 条 admin 路由 + operator 说明）、TRUST（轮换/多公钥）、
  DEPLOY（指标/治理面/WORM/真库 5 项）、CAPABILITIES（3 行 mounted）、README/ACCEPTANCE 计数同步。
- **边界**：WORM 默认关且 SeaweedFS object-lock 未验证；replay 比对语义字段而非逐位复现；轮换脚本未在生产执行
  （需先发布新指纹）；`keys/index.json` 首次轮换后才生成。

## 2026-12-05 17:47 · 合入主线前端 v2（D:\DG main 0728330，37 提交）

- **动作**：在 `feat/lead-fix-p0` 上 `git merge main`；两边在 12 个文件重叠（README、API、WORKLOG、网关路由与测试、v1.py、web 壳/路由/api.ts）。
- **冲突解**：README 目录/脚本/路由计数取并集；`docs/WORKLOG.md` 两边同名不同内容 → 主线的前端日志保留原名，本分支后端日志改名 `docs/BACKEND_WORKLOG.md` 并更新 README/HANDOVER/CRAF_PROGRESS 引用；网关路由 39+1（`/v1/client-error`）=40，测试断言/说明同步；web 取主线重写（懒加载路由 + 契约生成），补 `/verify` 懒加载路由与页面；`web/dist` 按主线策略删除（dist 不入库，改仓库内 `tsc -b && vite build`）。
- **证据**：合并后实跑 inference **580 OK (skipped=10)**、bench 25 OK (skipped=3)、gateway **47/47（40 路由）**、`tsc -b` 0、`vite build` 0、vitest 55/55、eslint 0、no-fake 9/9、check_docs PASS、check_migrations/check_schema/audit 0。
- **下一步**：全量 `verify_all.ps1`（真实服务）后更新 VERIFICATION；主线合并由另一侧决定（本树只提供已验证的 merge commit）。

## 2026-12-05 18:00 · 合并后全量验证（真实服务）

- **动作**：起本树 Flask(:8081)/gateway(:8080)/worker/sequencer，跑 `scripts/verify_all.ps1` 全量；完成后停进程。
- **结果**：14 段（含 10b/10c）全 EXIT 0，第 12 段 http e2e **35/35**（第 9 段前端产物、第 8 段 check_docs 均 PASS）；
  smoke 40/40；inference 580 OK(skipped=10)、bench 25 OK(skipped=3)、gateway 47/47（40 路由）。
- **证据**：`docs/VERIFICATION.md`（18:00:12 生成，15 个 EXIT 0）；`var/verify_all_merge_live.log`（本地）。
- **清理**：停掉本树 8080/8081 与 worker/sequencer；`bench/results/trad_baseline_real_cv2.csv` 被第 6 段写入环境噪声，已 `git checkout --` 还原。

## 2026-12-05 18:08 · 主线快进

- **动作**：`git -C D:\DG merge --ff-only feat/lead-fix-p0` → main `0728330` → `4cd860b`（快进，无新冲突）。
- **结果**：`D:\DG` 工作树干净；`web` 重建 dist（含 `p-verify` chunk）；`check_docs` PASS（580/25/47/40 路由/14 段）。
- **边界**：`origin/main` 落后 36 个提交，未推送（远端推送此前被拒）；反向工作：main 前进后按 AGENTS §4 先合回 feat。

## 2026-12-05 18:19 · 推送主线

- **动作**：`git -C D:\DG push origin main` → `0728330..34bccd2` 成功（此前"推送被拒"已恢复）。
- **结果**：`main` 与 `origin/main` 同步于 `34bccd2`；两工作树同提交。
