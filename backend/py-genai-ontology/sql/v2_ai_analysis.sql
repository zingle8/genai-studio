-- OntoV2 阶段 AI 分析生成：分析历史（只记录元信息，阶段产物仍由 stages API 落库）
-- 幂等脚本，服务启动时由 app/mapper/onto_mapper.py::init_v2_schema() 自动执行

CREATE TABLE IF NOT EXISTS tb_onto_ai_analysis (
  id SERIAL PRIMARY KEY,
  ontology_id INTEGER NOT NULL DEFAULT 0,
  stage_key TEXT NOT NULL,
  input_len INTEGER DEFAULT 0,
  confidence REAL DEFAULT 0,
  note TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_onto_ai_analysis_oid ON tb_onto_ai_analysis(ontology_id, id DESC);
