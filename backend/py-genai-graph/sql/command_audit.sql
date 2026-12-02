-- V2 图谱编辑器：命令生成 / 确认执行审计表
-- 由 app/mapper/graph_mapper.py 的 ensure_command_audit_table() 幂等执行
CREATE TABLE IF NOT EXISTS tb_graph_command_audit(
  id SERIAL PRIMARY KEY,
  graph_id INTEGER NOT NULL,
  source TEXT DEFAULT 'manual',          -- manual=手动语句 | ai=AI 生成命令
  command_type TEXT DEFAULT '',          -- create_node / delete_node / create_edge / execute_raw ...
  statement TEXT DEFAULT '',             -- 预览/执行的语句（截断 2000 字符）
  params JSONB DEFAULT '{}'::jsonb,      -- AI 解析出的结构化参数
  result JSONB DEFAULT '{}'::jsonb,      -- 执行结果摘要
  operator TEXT DEFAULT 'system',        -- 从 JWT 解析的操作人
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_graph_cmd_audit ON tb_graph_command_audit(graph_id, id DESC);
