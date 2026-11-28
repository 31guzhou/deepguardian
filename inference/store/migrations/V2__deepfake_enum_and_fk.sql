-- V2：多模态落库缺口 + 同库外键（43_DG生产化加固实施方案 §6.4）
-- 适用：V2 之前创建的库；新库由 schema.sql 直接建成最终形态（不要重复执行本文件）。
-- MySQL 8 的 ALTER 会锁表：先备份，维护窗口执行。

-- 1) 内容类型补 deepfake（多模态任务落库会写该值）
ALTER TABLE task MODIFY COLUMN content_type
  ENUM('image','video','audio','text','deepfake') NOT NULL;

-- 2) 证据 kind 改为可扩展字符串（多模态 evidence_file 写 upload）
ALTER TABLE evidence_file MODIFY COLUMN kind VARCHAR(32) NOT NULL;

-- 3) 同库外键（依赖顺序：tenant -> api_key/task -> report -> evidence/objection）
ALTER TABLE api_key       ADD CONSTRAINT fk_api_key_tenant  FOREIGN KEY (tenant_id) REFERENCES tenant(tenant_id);
ALTER TABLE task          ADD CONSTRAINT fk_task_tenant     FOREIGN KEY (tenant_id) REFERENCES tenant(tenant_id);
ALTER TABLE report        ADD CONSTRAINT fk_report_task     FOREIGN KEY (task_id)   REFERENCES task(task_id);
ALTER TABLE evidence_file ADD CONSTRAINT fk_evidence_task   FOREIGN KEY (task_id)   REFERENCES task(task_id);
ALTER TABLE objection     ADD CONSTRAINT fk_objection_report FOREIGN KEY (report_id) REFERENCES report(report_id);
