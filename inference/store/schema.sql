-- DG MySQL 8.0 七张表（方案 4.5 节，逐字段对齐；已含 V2：deepfake 枚举、kind 放宽、5 条外键）
-- 初始化：mysql -u root -p < schema.sql  或 python scripts/init_db.py --create-db
-- 已有库升级：python scripts/migrate_db.py --baseline 然后 --apply（见 migrations/README.md）
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

CREATE TABLE IF NOT EXISTS tenant (
  tenant_id   CHAR(36) PRIMARY KEY,
  name        VARCHAR(128) NOT NULL,
  plan        VARCHAR(32) NOT NULL DEFAULT 'free',
  created_at  DATETIME(3) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS api_key (
  api_key_id  CHAR(36) PRIMARY KEY,
  tenant_id   CHAR(36) NOT NULL,
  key_prefix  CHAR(8) NOT NULL,
  key_hash    CHAR(64) NOT NULL,
  role        ENUM('viewer','editor','admin') NOT NULL DEFAULT 'editor',
  quota_month INT NOT NULL DEFAULT 10000,
  status      ENUM('active','disabled') NOT NULL DEFAULT 'active',
  created_at  DATETIME(3) NOT NULL,
  UNIQUE KEY uk_prefix (key_prefix),
  KEY idx_tenant (tenant_id),
  CONSTRAINT fk_api_key_tenant FOREIGN KEY (tenant_id) REFERENCES tenant(tenant_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS task (
  task_id      CHAR(36) PRIMARY KEY,
  batch_id     CHAR(36) NULL,
  tenant_id    CHAR(36) NOT NULL,
  content_type ENUM('image','video','audio','text','deepfake') NOT NULL,   -- V2 补 deepfake
  scene        VARCHAR(32) NOT NULL DEFAULT 'free',
  status       ENUM('pending','running','done','failed','dead') NOT NULL,
  sha256       CHAR(64) NOT NULL,
  file_path    VARCHAR(512) NOT NULL,
  file_bytes   BIGINT NOT NULL,
  error_code   VARCHAR(48) NULL,
  metrics_json JSON NULL,
  evidence_json JSON NULL,
  created_at   DATETIME(3) NOT NULL,
  started_at   DATETIME(3) NULL,
  finished_at  DATETIME(3) NULL,
  lease_until  DATETIME(3) NULL,          -- V3：任务租约到期（worker 心跳续租）
  attempts     INT NOT NULL DEFAULT 0,    -- V3：已尝试次数
  max_attempts INT NOT NULL DEFAULT 3,    -- V3：重试预算
  idempotency_key CHAR(64) NULL,          -- V3：幂等键
  KEY idx_status (status),
  KEY idx_lease (status, lease_until),
  UNIQUE KEY uk_idem (tenant_id, idempotency_key),
  KEY idx_batch (batch_id),
  KEY idx_sha256 (sha256),
  KEY idx_tenant_time (tenant_id, created_at),
  CONSTRAINT fk_task_tenant FOREIGN KEY (tenant_id) REFERENCES tenant(tenant_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS report (
  report_id      CHAR(36) PRIMARY KEY,
  task_id        CHAR(36) NOT NULL,
  verdict        ENUM('real','fake','suspicious','undetermined') NOT NULL,
  confidence     DECIMAL(5,1) NOT NULL,
  is_tampered    TINYINT(1) NOT NULL,
  tampered_ratio DECIMAL(8,6) NOT NULL,
  report_json    JSON NOT NULL,
  report_sha256  CHAR(64) NOT NULL,
  chain_json     JSON NOT NULL,
  created_at     DATETIME(3) NOT NULL,
  UNIQUE KEY uk_task (task_id),
  CONSTRAINT fk_report_task FOREIGN KEY (task_id) REFERENCES task(task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS evidence_file (
  id      BIGINT AUTO_INCREMENT PRIMARY KEY,
  task_id CHAR(36) NOT NULL,
  kind    VARCHAR(32) NOT NULL,   -- V2 放宽：允许 upload 及后续证据类型（应用层白名单校验）
  path    VARCHAR(512) NOT NULL,
  bytes   INT NOT NULL,
  sha256  CHAR(64) NOT NULL,
  KEY idx_task (task_id),
  CONSTRAINT fk_evidence_task FOREIGN KEY (task_id) REFERENCES task(task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS objection (
  objection_id   CHAR(36) PRIMARY KEY,
  report_id      CHAR(36) NOT NULL,
  contact_method VARCHAR(32) NOT NULL,
  contact_info   VARCHAR(128) NOT NULL,
  reason         TEXT NOT NULL,
  status         ENUM('pending','processing','completed') NOT NULL DEFAULT 'pending',
  reply          TEXT NULL,
  created_at     DATETIME(3) NOT NULL,
  handled_at     DATETIME(3) NULL,
  KEY idx_report (report_id),
  KEY idx_status (status),
  CONSTRAINT fk_objection_report FOREIGN KEY (report_id) REFERENCES report(report_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS audit_log (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  tenant_id   CHAR(36) NULL,
  api_key_id  CHAR(36) NULL,
  method      VARCHAR(8) NOT NULL,
  path        VARCHAR(256) NOT NULL,
  status_code SMALLINT NOT NULL,
  ip          VARCHAR(45) NULL,
  ms          INT NOT NULL,
  request_id  CHAR(36) NOT NULL,
  created_at  DATETIME(3) NOT NULL,
  KEY idx_tenant_time (tenant_id, created_at),
  KEY idx_request (request_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- V3：事务性 outbox（业务写与事件写同事务；relay 至少一次投递）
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

-- V3：幂等响应表（重复请求直接返回首次结果，不重复入库/计费）
CREATE TABLE IF NOT EXISTS idempotency_keys (
  tenant_id     CHAR(36) NOT NULL,
  idem_key      CHAR(64) NOT NULL,
  response_json JSON NOT NULL,
  created_at    DATETIME(3) NOT NULL,
  PRIMARY KEY (tenant_id, idem_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- V4：P1 证据链 —— 只追加叶子 + 签名检查点（单树 tree_id=1）
CREATE TABLE IF NOT EXISTS log_leaf (
  tree_id    BIGINT NOT NULL,
  seq        BIGINT NOT NULL,
  leaf_hash  CHAR(64) NOT NULL,
  payload    JSON NOT NULL,
  created_at DATETIME(3) NOT NULL,
  PRIMARY KEY (tree_id, seq),
  KEY idx_log_leaf_hash (leaf_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS log_head (
  tree_id    BIGINT NOT NULL,
  tree_size  BIGINT NOT NULL,
  root_hash  CHAR(64) NOT NULL,
  signature  VARCHAR(512) NOT NULL,
  created_at DATETIME(3) NOT NULL,
  PRIMARY KEY (tree_id, tree_size)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- V5：检查点分层节点快照（审计/重建用）
CREATE TABLE IF NOT EXISTS log_subtree (
  tree_id    BIGINT NOT NULL,
  subtree_id VARCHAR(64) NOT NULL,
  nodes      JSON NOT NULL,
  revision   INT NOT NULL,
  created_at DATETIME(3) NOT NULL,
  PRIMARY KEY (tree_id, subtree_id, revision)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- V6：报告投影表（列表/统计读投影，不解析 report_json）
CREATE TABLE IF NOT EXISTS report_projection (
  report_id   CHAR(36) PRIMARY KEY,
  tenant_id   CHAR(36) NOT NULL,
  task_id     CHAR(36) NOT NULL,
  verdict     ENUM('real','fake','suspicious','undetermined') NOT NULL,
  confidence  DECIMAL(5,1) NOT NULL,
  is_tampered TINYINT(1) NOT NULL,
  ledger_seq  BIGINT NULL,
  created_at  DATETIME(3) NOT NULL,
  KEY idx_tenant_time (tenant_id, created_at),
  KEY idx_task (task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- V7：事件消费幂等（至少一次投递 → 效果一次）
CREATE TABLE IF NOT EXISTS event_delivery (
  event_id     CHAR(64) NOT NULL,
  consumer     VARCHAR(64) NOT NULL,
  status       VARCHAR(16) NOT NULL DEFAULT 'pending',
  attempts     INT NOT NULL DEFAULT 0,
  last_error   VARCHAR(256) NULL,
  delivered_at DATETIME(3) NULL,
  created_at   DATETIME(3) NOT NULL,
  PRIMARY KEY (event_id, consumer),
  KEY idx_delivery_status (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

SET FOREIGN_KEY_CHECKS = 1;
