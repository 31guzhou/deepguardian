-- DG 数据库角色（P2）：应用 / 只读 / 运维 分权
-- 用法（先替换占位密码，勿把口令提交进仓库）：
--   mysql -u root -p dg < scripts/db_roles.sql
-- 原则：应用账号只有 DML，没有 DDL/DROP；迁移与备份走 dg_ops；看板走 dg_ro。

CREATE USER IF NOT EXISTS 'dg_app'@'%' IDENTIFIED BY '<APP_PASSWORD>';
CREATE USER IF NOT EXISTS 'dg_ro'@'%'  IDENTIFIED BY '<RO_PASSWORD>';
CREATE USER IF NOT EXISTS 'dg_ops'@'%' IDENTIFIED BY '<OPS_PASSWORD>';

-- 应用：只读写数据，不能改表结构
GRANT SELECT, INSERT, UPDATE, DELETE ON dg.* TO 'dg_app'@'%';
-- 只读：报表/看板/排障
GRANT SELECT ON dg.* TO 'dg_ro'@'%';
-- 运维：迁移、备份、恢复（仍不授予全局权限）
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP, REFERENCES ON dg.* TO 'dg_ops'@'%';

FLUSH PRIVILEGES;