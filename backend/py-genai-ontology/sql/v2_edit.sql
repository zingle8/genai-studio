-- OntoV2 编辑能力扩展：阶段定义 / 组成要素定义
-- 幂等脚本，服务启动时由 app/mapper/onto_mapper.py::init_v2_schema() 自动执行

CREATE TABLE IF NOT EXISTS tb_onto_stage (
  id SERIAL PRIMARY KEY,
  ontology_id INTEGER NOT NULL,
  stage_key TEXT NOT NULL,
  name TEXT DEFAULT '',
  description TEXT DEFAULT '',
  deliverables TEXT DEFAULT '',
  status TEXT DEFAULT '未开始',
  sort_order INTEGER DEFAULT 0,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(ontology_id, stage_key)
);

CREATE TABLE IF NOT EXISTS tb_onto_def (
  id SERIAL PRIMARY KEY,
  ontology_id INTEGER NOT NULL,
  def_key TEXT NOT NULL,
  title TEXT DEFAULT '',
  content TEXT DEFAULT '',
  points TEXT DEFAULT '',
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(ontology_id, def_key)
);

CREATE INDEX IF NOT EXISTS idx_onto_stage_oid ON tb_onto_stage(ontology_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_onto_def_oid ON tb_onto_def(ontology_id, def_key);
