-- 实体类型层次 + 数据浏览器：存量库结构升级
-- 由 app/mapper/graph_mapper.py 的 ensure_entity_hierarchy() 启动时幂等执行
-- parent_id：所属父类实体类型 id，0 表示顶层类；存量行默认 0，不影响既有数据
ALTER TABLE tb_graph_entity ADD COLUMN IF NOT EXISTS parent_id INTEGER DEFAULT 0;
CREATE INDEX IF NOT EXISTS idx_graph_entity_parent ON tb_graph_entity(graph_id, parent_id);
