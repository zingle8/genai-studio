-- 数据修正：万家家族族谱的人物「万增贵」出生年 2018 → 1993（2026-12-08）
--
-- 手工脚本，不在服务启动时自动执行，需在 genai_graph 库按需执行；重复执行无副作用。
-- 线上更正请优先走接口 PUT /api/onto/graph-nodes/{nid}
-- （会同时写 tb_graph_version 版本快照与 tb_audit_log 审计留痕），
-- 本脚本仅用于无接口环境下的等价修正。

UPDATE tb_graph_node n
   SET props = jsonb_set(n.props::jsonb, '{出生年}', '1993'::jsonb)::text
 WHERE n.name = '万增贵'
   AND n.graph_id = (SELECT g.id FROM tb_graph g WHERE g.name = '万家家族族谱')
   AND n.props LIKE '%出生年%'
   AND (n.props::jsonb ->> '出生年') = '2018';
