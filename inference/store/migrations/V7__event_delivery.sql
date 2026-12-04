-- V7：事件消费幂等（v2.1 P6-3）
-- 至少一次投递 → 效果一次：先 claim，投递成功后标 delivered；重复事件直接跳过。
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