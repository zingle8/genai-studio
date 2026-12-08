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

ALTER TABLE tb_onto_stage ADD COLUMN IF NOT EXISTS artifacts_json TEXT DEFAULT '{}';
ALTER TABLE tb_onto_stage ADD COLUMN IF NOT EXISTS gate_json TEXT DEFAULT '{}';
ALTER TABLE tb_onto_rule ALTER COLUMN priority TYPE TEXT USING priority::TEXT;
ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS trigger_event_id INTEGER DEFAULT 0;
ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS action_json TEXT DEFAULT '{}';
ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS valid_interval_id INTEGER DEFAULT 0;

CREATE TABLE IF NOT EXISTS tb_onto_prop (
  id SERIAL PRIMARY KEY,
  ontology_id INTEGER NOT NULL,
  class_id INTEGER DEFAULT 0,
  class_name TEXT DEFAULT '',
  name TEXT NOT NULL,
  data_type TEXT DEFAULT 'xsd:string',
  nullable INTEGER DEFAULT 1,
  default_val TEXT DEFAULT '',
  enum_values TEXT DEFAULT '',
  value_range TEXT DEFAULT '',
  is_state_field INTEGER DEFAULT 0,
  comment TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tb_onto_state_transition (
  id SERIAL PRIMARY KEY,
  ontology_id INTEGER NOT NULL,
  class_id INTEGER DEFAULT 0,
  class_name TEXT DEFAULT '',
  prop_id INTEGER DEFAULT 0,
  from_state TEXT DEFAULT '',
  to_state TEXT NOT NULL,
  is_initial INTEGER DEFAULT 0,
  is_terminal INTEGER DEFAULT 0,
  event_def_id INTEGER DEFAULT 0,
  rule_id INTEGER DEFAULT 0,
  guard_expr TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tb_onto_event_def (
  id SERIAL PRIMARY KEY,
  ontology_id INTEGER NOT NULL,
  event_code TEXT DEFAULT '',
  name TEXT NOT NULL,
  class_name TEXT DEFAULT '',
  trigger_type TEXT DEFAULT '属性变更',
  time_semantics TEXT DEFAULT 'Instant',
  payload TEXT DEFAULT '[]',
  description TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_onto_stage_oid ON tb_onto_stage(ontology_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_onto_def_oid ON tb_onto_def(ontology_id, def_key);
CREATE INDEX IF NOT EXISTS idx_onto_prop_oid ON tb_onto_prop(ontology_id, class_id);
CREATE INDEX IF NOT EXISTS idx_onto_state_oid ON tb_onto_state_transition(ontology_id, class_id);
CREATE INDEX IF NOT EXISTS idx_onto_event_def_oid ON tb_onto_event_def(ontology_id, event_code);

-- 业务对象建模元数据（中文别名 / 对象分类 / 唯一标识提示）
ALTER TABLE tb_onto_class ADD COLUMN IF NOT EXISTS alias TEXT DEFAULT '';
ALTER TABLE tb_onto_class ADD COLUMN IF NOT EXISTS category TEXT DEFAULT '';
ALTER TABLE tb_onto_class ADD COLUMN IF NOT EXISTS pk_hint TEXT DEFAULT '';
