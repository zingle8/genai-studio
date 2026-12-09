-- 本体业务流程：把 YAML ABox 里的 Process / ProcessStep 实例沉淀成可展示的流程
-- 幂等脚本，服务启动时由 app/mapper/onto_mapper.py::init_v2_schema() 自动执行
CREATE TABLE IF NOT EXISTS tb_onto_process (
    id SERIAL PRIMARY KEY,
    ontology_id INTEGER NOT NULL,
    code VARCHAR(128) NOT NULL DEFAULT '',
    name VARCHAR(256) NOT NULL DEFAULT '',
    comment TEXT DEFAULT '',
    step_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_onto_process_oid ON tb_onto_process(ontology_id);

CREATE TABLE IF NOT EXISTS tb_onto_process_step (
    id SERIAL PRIMARY KEY,
    ontology_id INTEGER NOT NULL,
    process_id INTEGER NOT NULL,
    step_no INTEGER NOT NULL DEFAULT 0,
    code VARCHAR(128) NOT NULL DEFAULT '',
    name VARCHAR(256) NOT NULL DEFAULT '',
    actor VARCHAR(256) DEFAULT '',
    input TEXT DEFAULT '',
    output TEXT DEFAULT '',
    class_name VARCHAR(128) DEFAULT '',
    description TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_onto_process_step_oid ON tb_onto_process_step(ontology_id);
CREATE INDEX IF NOT EXISTS idx_onto_process_step_pid ON tb_onto_process_step(process_id);
