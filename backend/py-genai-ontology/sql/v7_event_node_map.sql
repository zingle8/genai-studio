-- 事件定义的多图节点映射（2026-12-09）
--
-- 一个事件可能同时落到多个物理图节点（实体类）上，例如「申请事件」既关联
-- application_step，也关联 customer。原来的 graph_node / entity_name / prop_map
-- 只能描述单个节点，这里补一个 node_map 保存完整映射：
--   [{"graphNode": "...", "entityName": "...", "props": [{"eventProp": "...", "entityProp": "..."}]}]
-- graph_node / entity_name / prop_map 继续写第一个节点，兼容旧版读取。
--
-- 幂等脚本，服务启动时由 app/mapper/onto_mapper.py::init_v2_schema() 自动执行。

ALTER TABLE tb_onto_event_def ADD COLUMN IF NOT EXISTS node_map TEXT DEFAULT '[]';
