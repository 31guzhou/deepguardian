-- V3：P0 可靠性内核 —— 任务租约/重试/幂等 + outbox + 幂等响应表
-- 适用：V3 之前创建的库；新库由 schema.sql 直接建成最终形态（不要重复执行本文件）。
-- MySQL 8 的 ALTER 会锁表：先备份，维护窗口执行。

-- 1) 任务表：租约、重试预算、幂等键、死信状态
ALTER TABLE task
  MODIFY COLUMN status ENUM('pending','running','done','failed','dead') NOT NULL,
  ADD COLUMN lease_until DATETIME(3) NULL,
  ADD COLUMN attempts INT NOT NULL DEFAULT 0,
  ADD COLUMN max_attempts INT NOT NULL DEFAULT 3,
  ADD COLUMN idempotency_key CHAR(64) NULL,
  ADD UNIQUE KEY uk_task_idem (tenant_id, idempotency_key),
  ADD KEY idx_task_lease (status, lease_until);

-- 2) 事务性 outbox：业务写与事件写同事务
CREATE TABLE IF NOT EXISTS outbox (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  tenant_id   CHAR(36) NOT NULL,
  topic       VARCHAR(64) NOT NULL,
  payload     JSON NOT NULL,
  created_at  DATETIME(3) NOT NULL,
  published_at DATETIME(3) NULL,
  attempts    INT NOT NULL DEFAULT 0,
  last_error  VARCHAR(256) NULL,
  KEY idx_outbox_pending (published_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3) 幂等响应表：重复请求直接返回首次结果
CREATE TABLE IF NOT EXISTS idempotency_keys (
  tenant_id     CHAR(36) NOT NULL,
  idem_key      CHAR(64) NOT NULL,
  response_json JSON NOT NULL,
  created_at    DATETIME(3) NOT NULL,
  PRIMARY KEY (tenant_id, idem_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;