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
  status       ENUM('pending','running','done','failed') NOT NULL,
  sha256       CHAR(64) NOT NULL,
  file_path    VARCHAR(512) NOT NULL,
  file_bytes   BIGINT NOT NULL,
  error_code   VARCHAR(48) NULL,
  metrics_json JSON NULL,
  evidence_json JSON NULL,
  created_at   DATETIME(3) NOT NULL,
  started_at   DATETIME(3) NULL,
  finished_at  DATETIME(3) NULL,
  KEY idx_status (status),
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

SET FOREIGN_KEY_CHECKS = 1;
