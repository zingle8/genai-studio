-- 万家家族族谱：补齐「男女朋友」关系定义与物理映射（2026-12-08）
--
-- 背景：图谱数据里存在 万增贵 --男女朋友--> 余慧华 的边，但本体只定义了
-- father_of / mother_of / spouse_of / sibling_of / grandparent_of /
-- belongs_to_generation / head_of / married_in / inherits_rank / generation_of，
-- 且没有对应的物理映射，导致「本体投影」把这条边过滤掉，只剩物理图谱可见。
--
-- 幂等脚本，服务启动时由 app/mapper/onto_mapper.py::init_v2_schema() 自动执行；
-- 按本体名定位，不依赖各环境自增 id。

INSERT INTO tb_onto_rel (ontology_id, name, subj_class, obj_class, cardinality, nullable, inherits_from, comment)
SELECT o.id, 'partner_of', 'person', 'person', 'many', 1, '',
       '男女朋友（恋爱关系，未婚；区别于夫妻 spouse_of）'
  FROM tb_ontology o
 WHERE o.name = '万家家族族谱'
   AND NOT EXISTS (
     SELECT 1 FROM tb_onto_rel r
      WHERE r.ontology_id = o.id
        AND r.name = 'partner_of'
        AND r.subj_class = 'person'
        AND r.obj_class = 'person');

INSERT INTO tb_onto_mapping (ontology_id, onto_type, physical_type, kind)
SELECT o.id, 'partner_of', '男女朋友', 'edge'
  FROM tb_ontology o
 WHERE o.name = '万家家族族谱'
   AND NOT EXISTS (
     SELECT 1 FROM tb_onto_mapping m
      WHERE m.ontology_id = o.id
        AND m.onto_type = 'partner_of'
        AND m.physical_type = '男女朋友'
        AND m.kind = 'edge');
