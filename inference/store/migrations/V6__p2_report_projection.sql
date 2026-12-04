-- V6：P2 报告投影表（列表/统计读投影，不再解析 report_json）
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