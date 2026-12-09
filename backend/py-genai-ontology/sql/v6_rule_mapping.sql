-- 规则与流程步骤的映射参数（2026-12-09）
--
-- 新版 OWL 风格 YAML 把规则拆成 dataRules / flowRules，并额外给出
-- dataRuleMappings / flowRuleMappings（约束实体、实体属性、绑定步骤、触发事件、结果），
-- 流程步骤也自带 stepPurpose / entityMapping / propertyMapping 与规则引用。
-- 这些信息原先无处存放，导入时被丢弃，这里补齐列。
--
-- 幂等脚本，服务启动时由 app/mapper/onto_mapper.py::init_v2_schema() 自动执行。

ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS description TEXT DEFAULT '';
ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS category TEXT DEFAULT '';
ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS rule_level TEXT DEFAULT '';
ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS bound_step TEXT DEFAULT '';
ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS bound_event TEXT DEFAULT '';
ALTER TABLE tb_onto_rule ADD COLUMN IF NOT EXISTS mapping_json TEXT DEFAULT '{}';

ALTER TABLE tb_onto_process_step ADD COLUMN IF NOT EXISTS purpose TEXT DEFAULT '';
ALTER TABLE tb_onto_process_step ADD COLUMN IF NOT EXISTS entity_map TEXT DEFAULT '[]';
ALTER TABLE tb_onto_process_step ADD COLUMN IF NOT EXISTS prop_map TEXT DEFAULT '[]';
ALTER TABLE tb_onto_process_step ADD COLUMN IF NOT EXISTS rule_refs TEXT DEFAULT '[]';
ALTER TABLE tb_onto_process_step ADD COLUMN IF NOT EXISTS entity_refs TEXT DEFAULT '[]';
