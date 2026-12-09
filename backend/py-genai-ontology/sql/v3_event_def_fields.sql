-- 事件定义扩展：触发字段 / 触发条件 / 生效时间字段（2026-12-08）
--
-- 建模流水线拆出「事件定义」阶段后，事件不再只是名称 + 关联对象，
-- 需要依托对象已有属性描述「发生了什么」以及「按哪个时间字段生效」。
--
-- 幂等脚本，服务启动时由 app/mapper/onto_mapper.py::init_v2_schema() 自动执行。

ALTER TABLE tb_onto_event_def ADD COLUMN IF NOT EXISTS trigger_props TEXT DEFAULT '[]';
ALTER TABLE tb_onto_event_def ADD COLUMN IF NOT EXISTS cond_expr TEXT DEFAULT '';
ALTER TABLE tb_onto_event_def ADD COLUMN IF NOT EXISTS time_field TEXT DEFAULT '';
