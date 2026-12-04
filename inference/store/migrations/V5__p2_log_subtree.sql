-- V5：P2 证据链表 —— 检查点分层节点快照（审计/重建用，复验不依赖）
CREATE TABLE IF NOT EXISTS log_subtree (
  tree_id    BIGINT NOT NULL,
  subtree_id VARCHAR(64) NOT NULL,
  nodes      JSON NOT NULL,
  revision   INT NOT NULL,
  created_at DATETIME(3) NOT NULL,
  PRIMARY KEY (tree_id, subtree_id, revision)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;