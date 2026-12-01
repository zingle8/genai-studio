-- 知识图谱 V2 工作台：已保存场景（视图状态）
-- 启动由 app/mapper/graph_mapper.py 的 ensure_scene_table() 幂等执行，兼容存量库
CREATE TABLE IF NOT EXISTS tb_gw_kg_scene(
  id SERIAL PRIMARY KEY,
  graph_id INTEGER NOT NULL,
  name TEXT NOT NULL,
  node_ids JSONB DEFAULT '[]'::jsonb,
  config JSONB DEFAULT '{}'::jsonb,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_kg_scene_graph ON tb_gw_kg_scene(graph_id, id DESC);
