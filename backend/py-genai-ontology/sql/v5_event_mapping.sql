-- 事件定义的关系映射：事件 → 物理图节点，以及事件属性 ⇄ 实体属性的对应关系
-- 幂等脚本，服务启动时由 app/mapper/onto_mapper.py::init_v2_schema() 自动执行
ALTER TABLE tb_onto_event_def ADD COLUMN IF NOT EXISTS graph_node TEXT DEFAULT '';
ALTER TABLE tb_onto_event_def ADD COLUMN IF NOT EXISTS prop_map TEXT DEFAULT '[]';
ALTER TABLE tb_onto_event_def ADD COLUMN IF NOT EXISTS entity_name TEXT DEFAULT '';
