-- V4：P1 证据链 —— 只追加叶子 + 签名检查点
-- 适用：V4 之前创建的库；新库由 schema.sql 直接建成最终形态（不要重复执行本文件）。
-- 单 writer（sequencer）假设：应用层串行 append；PK 冲突即重试。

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