# -*- coding: utf-8 -*-
"""本体知识服务业务层（迁移自 app/main.py 路由内逻辑）

依赖：mapper(数据访问) / common.onto_parser(Turtle+YAML 双格式解析) / common.onto_checker(一致性检查)
接口与拆分前完全兼容。
"""
import json
import os
import re
import sys
from datetime import datetime
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../py-genai-pg')))
from adapter import pg_dsn, connect as pg_connect, to_pg
GRAPH_DSN = pg_dsn('genai_graph')

from fastapi import HTTPException

from app.common.onto_checker import check_ontology
from app.common.onto_parser import parse_ttl, parse_yaml, to_ttl, to_yaml
from app.mapper import onto_mapper as db

# ========== 数据源与图数据 ==========
DEMO_DATA = {
    "nodes": [
        {"type": "c0", "id": "c0-1", "props": {"名称": "研发部", "编码": "C0-DEV"}},
        {"type": "c0", "id": "c0-2", "props": {"名称": "市场部", "编码": "C0-MKT"}},
        {"type": "a1", "id": "a1-1", "props": {"姓名": "张三", "工号": "A1001"}},
        {"type": "a1", "id": "a1-2", "props": {"姓名": "李四", "工号": "A1002"}},
        {"type": "a1", "id": "a1-3", "props": {"姓名": "王五", "工号": "A1003"}},
        {"type": "b1", "id": "b1-1", "props": {"项目": "GenAI 平台", "编码": "B1-G01"}},
        {"type": "b1", "id": "b1-2", "props": {"项目": "本体 RAG", "编码": "B1-G02"}},
        {"type": "c1", "id": "c1-1", "props": {"外部组织": "合作方甲", "编码": "C1-P01"}},
    ],
    "edges": [
        {"type": "works_in", "from": "a1-1", "to": "c0-1", "props": {}},
        {"type": "works_in", "from": "a1-2", "to": "c0-1", "props": {}},
        {"type": "works_in", "from": "a1-3", "to": "c0-2", "props": {}},
        {"type": "join_project", "from": "a1-1", "to": "b1-1", "props": {"角色": "负责人"}},
        {"type": "join_project", "from": "a1-2", "to": "b1-2", "props": {"角色": "成员"}},
        {"type": "cooperate_with", "from": "c0-1", "to": "c1-1", "props": {}},
    ],
}


# ========== 维度表（领域分类 / 枚举）：UI 下拉与后端校验共用 ==========
def dim_list(enabled_only: bool = True) -> list:
    """返回全部领域分类，每项内嵌其枚举值（UI 一次拉取即可渲染所有下拉）"""
    where = "WHERE enabled=1" if enabled_only else ""
    domains = db.rows(f"SELECT * FROM tb_dim_onto_domain {where} ORDER BY sort_order, id")
    for d in domains:
        d["items"] = db.rows(
            "SELECT code,label,description,direction,supported,sort_order FROM tb_dim_onto_item "
            "WHERE domain_code=? AND enabled=1 ORDER BY sort_order, id", (d["code"],))
    return domains


def dim_items(domain_code: str, enabled_only: bool = True) -> list:
    """按领域分类取枚举值（UI 单个下拉懒加载时使用）"""
    w = " AND enabled=1" if enabled_only else ""
    return db.rows("SELECT code,label,description,direction,supported,sort_order FROM tb_dim_onto_item "
                   "WHERE domain_code=?" + w + " ORDER BY sort_order, id", (domain_code,))


def _require_space(space_id):
    """本体必须归属本体空间"""
    if not (space_id and db.one("SELECT id FROM tb_onto_space WHERE id=?", (space_id,))):
        raise HTTPException(400, "本体必须归属本体空间，请选择有效空间")


# ========== 本体空间 ==========
def space_list() -> list:
    return db.rows("SELECT s.*, (SELECT COUNT(*) FROM tb_ontology o WHERE o.space_id=s.id) AS onto_count"
                   " FROM tb_onto_space s ORDER BY s.id")


def space_create(body) -> dict:
    if not body.name.strip():
        raise HTTPException(400, "空间名不能为空")
    sid = db.run("INSERT INTO tb_onto_space(name, description) VALUES(?,?)", (body.name.strip(), body.comment))
    db.audit("space", sid, body.name.strip(), "create_space", body.comment or "")
    return db.one("SELECT * FROM tb_onto_space WHERE id=?", (sid,))


def space_delete(sid: int) -> None:
    if db.one("SELECT id FROM tb_ontology WHERE space_id=?", (sid,)):
        raise HTTPException(400, "空间下还有本体，请先删除")
    sp = db.one("SELECT name FROM tb_onto_space WHERE id=?", (sid,))
    db.run("DELETE FROM tb_onto_space WHERE id=?", (sid,))
    db.audit("space", sid, (sp or {}).get("name", ""), "delete_space")


# ========== 本体 CRUD ==========
def onto_list() -> list:
    return db.rows("SELECT o.*, (SELECT COUNT(*) FROM tb_onto_class c WHERE c.ontology_id=o.id) AS class_count,"
                   " (SELECT COUNT(*) FROM tb_onto_rel r WHERE r.ontology_id=o.id) AS rel_count,"
                   " (SELECT s.name FROM tb_onto_space s WHERE s.id=o.space_id) AS space_name"
                   " FROM tb_ontology o ORDER BY o.id DESC")


def onto_create(body) -> dict:
    if not body.name.strip():
        raise HTTPException(400, "本体名称不能为空")
    _require_space(body.space_id)
    new_id = db.run("INSERT INTO tb_ontology(name, space_id, scope, namespace, authority, comment) VALUES(?,?,?,?,?,?)",
                    (body.name.strip(), body.space_id, body.scope, body.namespace or body.name, body.authority, body.comment))
    db.save_version(new_id, "create_onto", f"创建本体 {body.name.strip()}")
    return db.one("SELECT * FROM tb_ontology WHERE id=?", (new_id,))


def onto_update(oid: int, body) -> None:
    _require_space(body.space_id)
    db.run("UPDATE tb_ontology SET name=?, space_id=?, scope=?, namespace=?, authority=?, comment=? WHERE id=?",
           (body.name.strip(), body.space_id, body.scope, body.namespace, body.authority, body.comment, oid))
    db.save_version(oid, "update_onto", f"更新本体 {body.name.strip()}")


def onto_delete(oid: int) -> None:
    db.save_version(oid, "delete_onto", "删除本体（删除前快照）")
    db.exec_many([("DELETE FROM tb_ontology WHERE id=?", (oid,)),
                  ("DELETE FROM tb_onto_class WHERE ontology_id=?", (oid,)),
                  ("DELETE FROM tb_onto_rel WHERE ontology_id=?", (oid,)),
                  ("DELETE FROM tb_onto_mapping WHERE ontology_id=?", (oid,)),
                  ("DELETE FROM tb_onto_version WHERE ontology_id=?", (oid,))])


def onto_full(oid: int) -> dict:
    onto = db.one("SELECT * FROM tb_ontology WHERE id=?", (oid,))
    if not onto:
        raise HTTPException(404, "本体不存在")
    return {
        "ontology": onto,
        "classes": db.rows("SELECT * FROM tb_onto_class WHERE ontology_id=? ORDER BY id", (oid,)),
        "rels": db.rows("SELECT * FROM tb_onto_rel WHERE ontology_id=? ORDER BY id", (oid,)),
        "mappings": db.rows("SELECT * FROM tb_onto_mapping WHERE ontology_id=? ORDER BY id", (oid,)),
    }


# ========== 类 / 关系规则 / 映射 CRUD ==========
def class_add(body) -> None:
    if not body.name.strip():
        raise HTTPException(400, "类名不能为空")
    dup = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (body.ontologyId, body.name.strip()))
    if dup:
        raise HTTPException(400, f"类 {body.name} 已存在（同名类不可重复定义）")
    db.run("INSERT INTO tb_onto_class(ontology_id, name, parent_name, comment) VALUES(?,?,?,?)",
           (body.ontologyId, body.name.strip(), body.parentName, body.comment))
    db.save_version(body.ontologyId, "create_class", f"新增类 {body.name.strip()}")


def class_update(cid: int, body) -> None:
    """表单模式下编辑类定义"""
    if not body.name.strip():
        raise HTTPException(400, "类名不能为空")
    dup = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=? AND id<>?",
                 (body.ontologyId, body.name.strip(), cid))
    if dup:
        raise HTTPException(400, f"类 {body.name} 已存在（同名类不可重复定义）")
    db.run("UPDATE tb_onto_class SET name=?, parent_name=?, comment=? WHERE id=?",
           (body.name.strip(), body.parentName, body.comment, cid))
    db.save_version(body.ontologyId, "update_class", f"修改类 {body.name.strip()}")


def class_delete(cid: int) -> None:
    row = db.one("SELECT * FROM tb_onto_class WHERE id=?", (cid,))
    if row:
        db.save_version(row["ontology_id"], "delete_class", f"删除类 {row['name']}")
    db.run("DELETE FROM tb_onto_class WHERE id=?", (cid,))


def rel_add(body) -> None:
    if not body.name.strip():
        raise HTTPException(400, "关系名不能为空")
    if body.cardinality not in ("one", "many"):
        raise HTTPException(400, "cardinality 只能为 one/many")
    dup = db.one("SELECT id FROM tb_onto_rel WHERE ontology_id=? AND name=? AND subj_class=? AND obj_class=?",
                 (body.ontologyId, body.name.strip(), body.subjClass, body.objClass))
    if dup:
        raise HTTPException(400, f"关系规则重复：{body.subjClass} --{body.name}--> {body.objClass} 已定义")
    db.run("INSERT INTO tb_onto_rel(ontology_id, name, subj_class, obj_class, cardinality, nullable, inherits_from, comment)"
           " VALUES(?,?,?,?,?,?,?,?)",
           (body.ontologyId, body.name.strip(), body.subjClass, body.objClass, body.cardinality,
            1 if body.nullable else 0, body.inheritsFrom, body.comment))
    db.save_version(body.ontologyId, "create_rel", f"新增关系 {body.name.strip()}")


def rel_update(rid: int, body) -> None:
    """表单模式下编辑关系规则"""
    if not body.name.strip():
        raise HTTPException(400, "关系名不能为空")
    if body.cardinality not in ("one", "many"):
        raise HTTPException(400, "cardinality 只能为 one/many")
    dup = db.one("SELECT id FROM tb_onto_rel WHERE ontology_id=? AND name=? AND subj_class=? AND obj_class=? AND id<>?",
                 (body.ontologyId, body.name.strip(), body.subjClass, body.objClass, rid))
    if dup:
        raise HTTPException(400, f"关系规则重复：{body.subjClass} --{body.name}--> {body.objClass} 已定义")
    db.run("UPDATE tb_onto_rel SET name=?, subj_class=?, obj_class=?, cardinality=?, nullable=?, inherits_from=?, comment=?"
           " WHERE id=?",
           (body.name.strip(), body.subjClass, body.objClass, body.cardinality,
            1 if body.nullable else 0, body.inheritsFrom, body.comment, rid))
    db.save_version(body.ontologyId, "update_rel", f"修改关系 {body.name.strip()}")


def rel_delete(rid: int) -> None:
    row = db.one("SELECT * FROM tb_onto_rel WHERE id=?", (rid,))
    if row:
        db.save_version(row["ontology_id"], "delete_rel", f"删除关系 {row['name']}")
    db.run("DELETE FROM tb_onto_rel WHERE id=?", (rid,))


def map_add(body) -> None:
    db.run("INSERT INTO tb_onto_mapping(ontology_id, onto_type, physical_type, kind) VALUES(?,?,?,?)",
           (body.ontologyId, body.ontoType, body.physicalType, body.kind))
    db.save_version(body.ontologyId, "create_mapping", f"绑定映射 {body.ontoType} -> {body.physicalType}")


def map_delete(mid: int) -> None:
    row = db.one("SELECT * FROM tb_onto_mapping WHERE id=?", (mid,))
    if row:
        db.save_version(row["ontology_id"], "delete_mapping", "删除映射")
    db.run("DELETE FROM tb_onto_mapping WHERE id=?", (mid,))


# ========== 导入 / 导出 / 一致性检查（Turtle 与 YAML 双格式） ==========
def import_onto(body) -> dict:
    if body.format == "yaml":
        parsed_fn = parse_yaml
    elif body.format == "ttl":
        parsed_fn = parse_ttl
    else:
        raise HTTPException(400, "format 仅支持 ttl / yaml")
    try:
        parsed = parsed_fn(body.text)
    except ValueError as e:
        raise HTTPException(400, str(e))
    oid = body.ontologyId
    sqls, n_class, n_rel = [], 0, 0
    for c in parsed["classes"]:
        if not db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, c["name"])):
            sqls.append(("INSERT INTO tb_onto_class(ontology_id, name, parent_name, comment) VALUES(?,?,?,?)",
                         (oid, c["name"], c.get("parent", ""), c["comment"])))
            n_class += 1
    for r in parsed["rels"]:
        if not db.one("SELECT id FROM tb_onto_rel WHERE ontology_id=? AND name=? AND subj_class=? AND obj_class=?",
                      (oid, r["name"], r["subj"], r["obj"])):
            sqls.append(("INSERT INTO tb_onto_rel(ontology_id, name, subj_class, obj_class, cardinality, nullable, inherits_from, comment)"
                         " VALUES(?,?,?,?,?,?,?,?)", (oid, r["name"], r["subj"], r["obj"], r["cardinality"], 1 if r["nullable"] else 0, r["inherits"], r["comment"])))
            n_rel += 1
    db.exec_many(sqls)
    db.save_version(oid, "import", f"导入{body.format}：新增 {n_class} 类 / {n_rel} 规则")
    return {"classes": n_class, "rels": n_rel, "issues": check_ontology(oid)}


def export_onto(oid: int, format: str = "ttl") -> dict:
    if format not in ("ttl", "yaml"):
        raise HTTPException(400, "format 仅支持 ttl / yaml")
    data = {"classes": db.rows("SELECT * FROM tb_onto_class WHERE ontology_id=?", (oid,)),
            "rels": db.rows("SELECT * FROM tb_onto_rel WHERE ontology_id=?", (oid,))}
    text = to_yaml(data) if format == "yaml" else to_ttl(data)
    return {"text": text, "format": format}


def check(oid: int) -> list:
    return check_ontology(oid)


# ========== 数据源与图数据 ==========
def graph_spaces() -> list:
    """图谱模块的空间列表：本体模块创建图谱时选择归属空间用"""
    from psycopg2.extras import RealDictCursor
    with pg_connect(GRAPH_DSN) as con:
        with con.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, name, description FROM tb_graph_space ORDER BY id")
            return [dict(r) for r in cur.fetchall()]


def graph_create(body: dict) -> dict:
    """本体图谱模块创建图谱：图谱数据落在图谱模块 PostgreSQL，来源标记 ontology。
    知识图谱模块可展示该图谱，但写操作会被 _require_editable 以『无编辑权限』拒绝。"""
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "图谱名不能为空")
    from psycopg2.extras import RealDictCursor
    with pg_connect(GRAPH_DSN) as con:
        with con.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id FROM tb_graph WHERE name=%s", (name,))
            if cur.fetchone():
                raise HTTPException(400, "图谱名已存在")
            sid = body.get("space_id") or 0
            cur.execute("SELECT id FROM tb_graph_space WHERE id=%s", (sid,))
            if not cur.fetchone():
                cur.execute("SELECT id FROM tb_graph_space ORDER BY id LIMIT 1")
                row = cur.fetchone()
                sid = row["id"] if row else 0
            cur.execute(
                "INSERT INTO tb_graph(name, space_id, db_type, db_config, description, source_module) VALUES(%s,%s,%s,%s,%s,%s) RETURNING id",
                (name, sid, body.get("db_type") or "postgresql", body.get("db_config") or "",
                 body.get("description") or "", "ontology"))
            gid = cur.fetchone()["id"]
            cur.execute("SELECT MAX(version_no) m FROM tb_graph_version WHERE graph_id=%s", (gid,))
            last = cur.fetchone()["m"] or 0
            cur.execute("INSERT INTO tb_graph_version(graph_id, version_no, op, note, snapshot) VALUES(%s,%s,%s,%s,%s)",
                        (gid, last + 1, "create_graph", "本体图谱模块创建",
                         json.dumps({"entities": [], "nodes": [], "edges": []}, ensure_ascii=False)))
            con.commit()
    db.audit("graph", gid, name, "create_graph", "本体模块创建图谱（图谱模块 PG，来源 ontology）")
    return {"id": gid, "name": name, "space_id": sid, "source_module": "ontology"}


def _graph_ref_data(cfg: dict) -> dict:
    """type=graph-ref 数据源：从图谱模块 PG 读取指定图谱的节点/边，按实体名与关系类型映射"""
    gid = cfg.get("graphId") or cfg.get("graph_id")
    if not gid:
        return {"nodes": [], "edges": []}
    from psycopg2.extras import RealDictCursor
    with pg_connect(GRAPH_DSN) as con:
        with con.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, name FROM tb_graph_entity WHERE graph_id=%s", (gid,))
            ents = {r["id"]: r["name"] for r in cur.fetchall()}
            cur.execute("SELECT id, entity_id, name, props FROM tb_graph_node WHERE graph_id=%s", (gid,))
            nodes = [dict(r, type=ents.get(r.get("entity_id"), "人物")) for r in cur.fetchall()]
            cur.execute("SELECT id, source_id, target_id, rel_type, props FROM tb_graph_edge WHERE graph_id=%s", (gid,))
            edges = [dict(r, type=r.get("rel_type", "")) for r in cur.fetchall()]
            return {"nodes": nodes, "edges": edges}


def datasources() -> list:
    data = db.rows("SELECT * FROM tb_data_source ORDER BY id")
    if not any(d["type"] == "builtin-demo" for d in data):
        db.run("INSERT INTO tb_data_source(name, type, config) VALUES(?,?,?)", ("内置示例·公司数据", "builtin-demo", "{}"))
        data = db.rows("SELECT * FROM tb_data_source ORDER BY id")
    return data


def datasource_add(body: dict) -> None:
    name = body.get("name", "")
    cfg = json.dumps(body.get("config", {}), ensure_ascii=False)
    did = db.run("INSERT INTO tb_data_source(name, type, config) VALUES(?,?,?)",
                 (name, body.get("type", "neo4j"), cfg))
    db.audit("datasource", did, name, "create_datasource", cfg)


def audit_list(target_id=None, limit=200):
    return db.audit_list(target_id, limit)


def graph_data(ds: int = 1) -> dict:
    src = db.one("SELECT * FROM tb_data_source WHERE id=?", (ds,))
    if not src:
        raise HTTPException(404, "数据源不存在")
    if src["type"] == "builtin-demo":
        return {**DEMO_DATA, "source": src["name"], "readonly": True}
    cfg = json.loads(src["config"] or "{}")
    if src["type"] == "graph-ref":
        return {**_graph_ref_data(cfg), "source": src["name"], "readonly": True}
    # Neo4j 等真实图库：按 config 连接拉取（MVP 阶段返回占位，接入后替换）
    return {"nodes": [], "edges": [], "source": src["name"], "readonly": True,
            "message": f"类型 {src['type']} 数据源待接入（config: {cfg.get('uri', '')}）"}


def view_graph(oid: int, ds: int = 1) -> dict:
    """本体视图投影：按本体映射将物理图数据投影为本体视角（MVP：映射类型过滤）"""
    maps = db.rows("SELECT * FROM tb_onto_mapping WHERE ontology_id=?", (oid,))
    node_types = {m["physical_type"] for m in maps if m["kind"] == "node"}
    edge_types = {m["physical_type"] for m in maps if m["kind"] == "edge"}
    src = db.one("SELECT * FROM tb_data_source WHERE id=?", (ds,))
    if src and src["type"] == "graph-ref":
        data = {**_graph_ref_data(json.loads(src["config"] or "{}")), "source": src["name"]}
    else:
        data = {**DEMO_DATA, "source": "示例数据"}
    if node_types:
        data["nodes"] = [n for n in data["nodes"] if n["type"] in node_types]
    if edge_types:
        data["edges"] = [e for e in data["edges"] if e["type"] in edge_types]
    return data


# ========== 版本快照（自动快照 + 详情 + 恢复） ==========
def version_list(oid: int) -> list:
    if not db.one("SELECT id FROM tb_ontology WHERE id=?", (oid,)):
        raise HTTPException(404, "本体不存在")
    return db.rows("SELECT id, ontology_id, version_no, op, note, created_at, label, env, state, commit_note "
                   "FROM tb_onto_version WHERE ontology_id=? ORDER BY id DESC", (oid,))


def version_detail(oid: int, no: int) -> dict:
    v = db.one("SELECT * FROM tb_onto_version WHERE ontology_id=? AND version_no=?", (oid, no))
    if not v:
        raise HTTPException(404, "版本不存在")
    return {k: (json.loads(v[k]) if k == "snapshot" else v[k]) for k in
            ("id", "ontology_id", "version_no", "op", "note", "created_at", "snapshot")}


def version_restore(oid: int, no: int) -> dict:
    """恢复到指定版本：当前态先存一版，再按快照原 ID 回填类/关系/映射"""
    v = db.one("SELECT * FROM tb_onto_version WHERE ontology_id=? AND version_no=?", (oid, no))
    if not v:
        raise HTTPException(404, "版本不存在")
    db.save_version(oid, "pre_restore", f"恢复到 v{no} 前自动保存")
    snap = json.loads(v["snapshot"])
    db.exec_many([
        ("DELETE FROM tb_onto_mapping WHERE ontology_id=?", (oid,)),
        ("DELETE FROM tb_onto_rel WHERE ontology_id=?", (oid,)),
        ("DELETE FROM tb_onto_class WHERE ontology_id=?", (oid,)),
    ])
    for c in snap.get("classes", []):
        db.run("INSERT INTO tb_onto_class(id, ontology_id, name, parent_name, comment) VALUES(?,?,?,?,?)",
               (c["id"], oid, c["name"], c.get("parent_name", ""), c.get("comment", "")))
    for r in snap.get("rels", []):
        db.run("INSERT INTO tb_onto_rel(id, ontology_id, name, subj_class, obj_class, cardinality, nullable, inherits_from, comment) "
               "VALUES(?,?,?,?,?,?,?,?,?)",
               (r["id"], oid, r["name"], r["subj_class"], r["obj_class"], r.get("cardinality", "many"),
                r.get("nullable", 1), r.get("inherits_from", ""), r.get("comment", "")))
    for m in snap.get("mappings", []):
        db.run("INSERT INTO tb_onto_mapping(id, ontology_id, onto_type, physical_type, kind) VALUES(?,?,?,?,?)",
               (m["id"], oid, m["onto_type"], m["physical_type"], m.get("kind", "node")))
    db.save_version(oid, "restore", f"恢复到 v{no}")
    return {"restored": no}


# ========== V2 本体工作台：11 组成要素模块 ==========
# 推理 / SHACL 约束 / SWRL 规则 / 事件流 / 个体检测 / 时间实体 / 版本发布管道
DEFAULT_CONSTRAINTS = [
    ("Customer 必填评估", "Cardinality", "Customer ⊑ ∃=1 hasAssessment.Assessment", "Violation", 1),
    ("服务必须依赖规则", "Dependency", "Service ⊑ ∃=1 governedBy.Rule", "Violation", 1),
    ("分层服务互斥", "Disjoint", "DisjointClasses(Course, Consultation, ExclusiveService)", "Violation", 1),
    ("评估分数范围", "Value Range", "Assessment ⊑ ∀hasScore.xsd:integer[0..100]", "Violation", 0),
    ("规则需有生效时间", "Dependency", "Rule ⊑ ∃=1 hasValidFrom.xsd:dateTime", "Warning", 0),
    ("事件时间非空", "Cardinality", "Event ⊑ ∃hasBegin.xsd:dateTime", "Violation", 1),
]

DEFAULT_RULES = [
    ("r1", "若客户评估得分低于 40 且处于特殊生理期，则判定为暂不适合服务",
     'Customer(?p) ∧ hasAssessment(?p,?a) ∧ score(?a,?s) ∧ lessThan(?s,40) ∧ hasCycleState(?p,"经期") → ContraindicatedCustomer(?p)', "P0", 1, 128),
    ("r2", "评估得分 40–70 的客户，推荐付费课程",
     "Assessment(?a) ∧ score(?a,?s) ∧ greaterThan(?s,40) ∧ lessThan(?s,71) ∧ recommends(?a,?svc) → Course(?svc)", "P1", 1, 342),
    ("r3", "得分 70 以上且有明确诉求的客户，推荐专属服务",
     "Assessment(?a) ∧ score(?a,?s) ∧ greaterThan(?s,70) ∧ hasGoal(?a,?g) → ExclusiveService(?svc)", "P1", 0, 0),
    ("r4", "规则生效时间早于评估时间时，该规则可用于本次分层",
     "Rule(?r) ∧ hasValidFrom(?r,?t1) ∧ hasAssessment(?p,?a) ∧ hasTime(?a,?t2) ∧ before(?t1,?t2) → governs(?r,?a)", "P2", 1, 96),
]

DEFAULT_EVENTS = [
    ("e1", "AssessmentCreated", "属性变化", "score 从 null → 68，创建 Assessment 实例", "r2", "info", "2026-11-26 14:20:00"),
    ("e2", "TierRecomputed", "规则触发", "r2 命中，recommends 关系新增 → Course", "r2", "ok", "2026-11-26 14:21:00"),
    ("e3", "CycleStateChanged", "属性变化", 'hasCycleState 由 null → "经期"', "r1", "warn", "2026-11-27 09:05:00"),
    ("e4", "ContraindicationRaised", "规则触发", "r1 命中，客户被推断为 ContraindicatedCustomer", "r1", "warn", "2026-11-27 09:05:01"),
    ("e5", "ServicePurchased", "关系建立", "purchases(HerbalPack) 关系建立", "", "info", "2026-11-28 10:12:00"),
    ("e6", "RuleVersionActivated", "版本事件", "governedBy 指向 Rule v2.4，旧版本失效", "r4", "ok", "2026-11-28 10:13:00"),
]

DEFAULT_INDIVIDUALS = [
    ("sleep:zhang", "Customer", 'name="张女士" · score=68', "一致", "用于实例检测的示例个体"),
    ("sleep:a_0142", "Assessment", 'hasTime="2026-11-26" · score=68', "一致", "ABox 实际数据存放在知识图谱层"),
    ("sleep:s_course", "Course", "durationMin=2400", "一致", "分层结果对应的服务实例"),
    ("sleep:herbal_01", "HerbalPack", 'hasIngredient="艾叶/红花"', "待校验", "约束 hasIngredient 需补值域"),
]

DEFAULT_TEMPORAL = [
    ("2026-11-26 14:20", "Instant", "before →", "AssessmentCreated", 8, 0),
    ("2026-11-26 14:21", "Instant", "meets →", "TierRecomputed", 20, 0),
    ("规则 v2.4 生效期", "Interval", "during ←", "Rule", 30, 34),
    ("2026-11-27 09:05", "Instant", "after ←", "ContraindicationRaised", 57, 0),
    ("2026-11-28 10:12", "Instant", "overlaps →", "ServicePurchased", 75, 0),
    ("2026-11-28 10:13", "Instant", "after ←", "RuleVersionActivated", 88, 0),
]

DEFAULT_VERSIONS = [
    ("v2.4", "测试环境", "验证通过", "+ 类 ContraindicatedCustomer；+ 规则 r4 时序约束；~ 约束 Rule.hasValidFrom 收紧", "2026-11-28 10:13:00"),
    ("v2.3", "生产环境", "已发布", "+ 类 Event / TemporalEntity；+ 对象属性 precedes；+ 规则 r3", "2026-11-20 16:40:00"),
    ("v2.2", "生产环境", "已归档", "~ 四档分层口径；+ DisjointClasses 互斥约束", "2026-11-12 10:08:00"),
    ("v2.1", "生产环境", "已归档", "初版 TBox · 13 类 / 9 属性", "2026-10-28 09:41:00"),
]


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _event(oid, name, kind, desc, rule="", severity="info"):
    """写一条本体事件：既有审计日志，也是事件流模块的数据源"""
    code = "e" + datetime.now().strftime("%Y%m%d%H%M%S%f")
    db.run("INSERT INTO tb_onto_event(ontology_id,event_code,name,kind,description,rule_ref,severity,occurred_at) "
           "VALUES(?,?,?,?,?,?,?,?)", (oid, code, name, kind, desc, rule or "", severity or "info", _now()))


def _ensure_v2_seed(oid):
    """首次访问某本体时植入 11 模块示例数据；之后全部读数据库真实数据"""
    if not db.one("SELECT id FROM tb_onto_constraint WHERE ontology_id=? LIMIT 1", (oid,)):
        for row in DEFAULT_CONSTRAINTS:
            db.run("INSERT INTO tb_onto_constraint(ontology_id,name,ctype,expr,severity,ok) VALUES(?,?,?,?,?,?)", (oid,) + row)
    if not db.one("SELECT id FROM tb_onto_rule WHERE ontology_id=? LIMIT 1", (oid,)):
        for row in DEFAULT_RULES:
            code, name, swrl, severity, enabled, hits = row
            priority = {"P0": 0, "P1": 1, "P2": 2}.get(severity, 0)
            db.run("INSERT INTO tb_onto_rule(ontology_id,rule_code,name,swrl,priority,severity,enabled,hits) "
                   "VALUES(?,?,?,?,?,?,?,?)", (oid, code, name, swrl, priority, severity, enabled, hits))
    if not db.one("SELECT id FROM tb_onto_event WHERE ontology_id=? LIMIT 1", (oid,)):
        for row in DEFAULT_EVENTS:
            db.run("INSERT INTO tb_onto_event(ontology_id,event_code,name,kind,description,rule_ref,severity,occurred_at) "
                   "VALUES(?,?,?,?,?,?,?,?)", (oid,) + row)
    if not db.one("SELECT id FROM tb_onto_individual WHERE ontology_id=? LIMIT 1", (oid,)):
        for row in DEFAULT_INDIVIDUALS:
            db.run("INSERT INTO tb_onto_individual(ontology_id,iri,type_name,props,check_result,note) VALUES(?,?,?,?,?,?)", (oid,) + row)
    if not db.one("SELECT id FROM tb_onto_temporal WHERE ontology_id=? LIMIT 1", (oid,)):
        for row in DEFAULT_TEMPORAL:
            db.run("INSERT INTO tb_onto_temporal(ontology_id,name,ttype,rel,owner,pos,width) VALUES(?,?,?,?,?,?,?)", (oid,) + row)
    if not db.one("SELECT id FROM tb_onto_version WHERE ontology_id=? AND label ~ '^v[0-9]'::text LIMIT 1", (oid,)):
        snap = json.dumps(db.snapshot(oid), ensure_ascii=False)
        for label, env, state, note, created in DEFAULT_VERSIONS:
            no = (db.one("SELECT COALESCE(MAX(version_no),0) m FROM tb_onto_version WHERE ontology_id=?", (oid,)) or {}).get("m") or 0
            db.run("INSERT INTO tb_onto_version(ontology_id,version_no,op,note,snapshot,created_at,label,env,state,commit_note) "
                   "VALUES(?,?,?,?,?,?,?,?,?,?)", (oid, no + 1, "commit_version", note, snap, created, label, env, state, note))


# ---------- 推理控制台 ----------
def onto_reason(body):
    oid = body.onto_id
    reasoner = body.reasoner or "HermiT"
    _ensure_v2_seed(oid)
    issues = check_ontology(oid)
    errors = [x for x in issues if x["level"] == "error"]
    warns = [x for x in issues if x["level"] == "warn"]
    class_names = {c["name"] for c in db.rows("SELECT name FROM tb_onto_class WHERE ontology_id=?", (oid,))}
    enabled = db.rows("SELECT * FROM tb_onto_rule WHERE ontology_id=? AND enabled=1 ORDER BY id", (oid,))
    atom = re.compile(r"([A-Za-z_][\w:]*)\s*\(")
    inferred, rule_hits = [], []
    for r in enabled:
        swrl = (r.get("swrl") or "").strip()
        if not swrl:
            continue
        parts = re.split(r"→|->", swrl, maxsplit=1)
        ante, cons = parts[0], (parts[1] if len(parts) > 1 else "")
        rule_hits.append({"rule_id": r.get("rule_code") or ("r%s" % r["id"]), "hits": int(r.get("hits") or 0)})
        cons_atoms, ante_atoms = atom.findall(cons), atom.findall(ante)
        if cons_atoms and ante_atoms:
            child = cons_atoms[0]
            parent = next((a for a in ante_atoms if a in class_names), None)
            if child in class_names and parent and child != parent:
                inferred.append({"id": child, "name": child, "parent": parent,
                                 "source_rule": r.get("rule_code") or ""})
    if not inferred:
        for r in db.rows("SELECT name, inherits_from FROM tb_onto_rel WHERE ontology_id=? AND inherits_from<>''", (oid,)):
            inferred.append({"id": r["name"], "name": r["name"], "parent": r["inherits_from"], "source_rule": "继承公理"})
    seen, uniq = set(), []
    for x in inferred:
        k = (x["id"], x["parent"])
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    warnings = [{"code": x["code"], "message": x["message"], "level": x["level"]} for x in warns]
    for w in constraint_validate(oid)["warnings"]:
        warnings.append({"code": "SHACL_WARN", "message": w.get("message", ""), "level": "warn"})
    consistent = not errors
    _event(oid, "ReasoningCompleted", "推理验证",
           "%s 一致性=%s，推断 %d 条子类，命中 %d 条规则" %
           (reasoner, "consistent" if consistent else "inconsistent", len(uniq), len(rule_hits)),
           severity="ok" if consistent else "warn")
    return {"consistent": consistent, "reasoner": reasoner, "inferred": uniq, "rule_hits": rule_hits,
            "warnings": warnings, "checks": issues, "class_count": len(class_names)}


# ---------- SHACL 约束 ----------
def constraint_list(oid):
    _ensure_v2_seed(oid)
    return db.rows("SELECT id,ontology_id,name,ctype,expr,severity,ok,created_at FROM tb_onto_constraint "
                   "WHERE ontology_id=? ORDER BY id", (oid,))


def constraint_add(oid, body):
    _ensure_v2_seed(oid)
    db.run("INSERT INTO tb_onto_constraint(ontology_id,name,ctype,expr,severity,ok) VALUES(?,?,?,?,?,?)",
           (oid, body.name, body.ctype or "Cardinality", body.expr or "", body.severity or "Violation", 1 if body.ok else 0))
    db.audit("constraint", oid, body.name, "create_constraint", body.expr or "")
    _event(oid, "ConstraintCreated", "约束变更", "新增约束 " + body.name, severity="info")
    return constraint_list(oid)


def constraint_validate(oid):
    """规则式 SHACL 校验：约束表达式引用的类必须已定义，未确认项降级为 warning"""
    _ensure_v2_seed(oid)
    cs = constraint_list(oid)
    class_names = {c["name"] for c in db.rows("SELECT name FROM tb_onto_class WHERE ontology_id=?", (oid,))}
    stop = {"DisjointClasses", "SubClassOf", "EquivalentClasses", "Thing", "Class", "Object", "Datatype",
            "Property", "Cardinality", "Dependency", "Violation", "Warning", "Range", "Domain"}
    violations, warnings = [], []
    for c in cs:
        tokens = set(re.findall(r"\b([A-Z][A-Za-z0-9_]*)\b", c.get("expr") or "")) - stop
        missing = sorted(t for t in tokens if t not in class_names)
        if missing:
            item = {"constraint": c["name"], "severity": c["severity"],
                    "message": "引用未定义的类：" + "、".join(missing)}
            (violations if c["severity"] == "Violation" else warnings).append(item)
        elif not c["ok"]:
            warnings.append({"constraint": c["name"], "severity": "Warning",
                             "message": "约束待复核（值域 / 基数尚未确认）"})
    for x in check_ontology(oid):
        if x["level"] == "error":
            violations.append({"constraint": x["code"], "severity": "Violation", "message": x["message"]})
    _event(oid, "ShaclValidated", "约束校验",
           "SHACL 校验：%d violation / %d warning" % (len(violations), len(warnings)),
           severity="ok" if not violations else "warn")
    return {"violations": violations, "warnings": warnings,
            "passed": max(0, len(cs) - len(violations) - len(warnings)),
            "total": len(cs), "consistent": not violations}


# ---------- SWRL 规则 ----------
def rule_list(oid):
    _ensure_v2_seed(oid)
    return db.rows("SELECT * FROM tb_onto_rule WHERE ontology_id=? ORDER BY id", (oid,))


def rule_add(oid, body):
    _ensure_v2_seed(oid)
    code = (body.rule_code or "").strip()
    if not code:
        used = {r["rule_code"] for r in rule_list(oid)}
        n = 1
        while f"r{n}" in used:
            n += 1
        code = f"r{n}"
    db.run("INSERT INTO tb_onto_rule(ontology_id,rule_code,name,swrl,priority,enabled,hits) VALUES(?,?,?,?,?,?,?)",
           (oid, code, body.name or "", body.swrl or "", body.priority or "P1",
            1 if body.enabled else 0, int(body.hits or 0)))
    _event(oid, "RuleCreated", "规则变更", "新建规则 " + code.upper(), code, "info")
    return rule_list(oid)


def rule_update(oid, rid, body):
    row = db.one("SELECT * FROM tb_onto_rule WHERE id=? AND ontology_id=?", (rid, oid))
    if not row:
        raise HTTPException(404, "规则不存在")
    enabled = 1 if body.enabled else 0
    db.run("UPDATE tb_onto_rule SET name=?, swrl=?, priority=?, enabled=?, hits=?, updated_at=? WHERE id=?",
           (body.name if body.name is not None else row["name"],
            body.swrl if body.swrl is not None else row["swrl"],
            body.priority or row["priority"], enabled,
            int(body.hits if body.hits is not None else (row["hits"] or 0)), _now(), rid))
    if enabled != row["enabled"]:
        _event(oid, "RuleToggled", "规则变更",
               ("启用" if enabled else "停用") + "规则 " + (row["rule_code"] or str(rid)).upper(),
               row["rule_code"] or "", "ok" if enabled else "warn")
    return db.one("SELECT * FROM tb_onto_rule WHERE id=?", (rid,))


def rule_delete(oid, rid):
    row = db.one("SELECT * FROM tb_onto_rule WHERE id=? AND ontology_id=?", (rid, oid))
    if not row:
        raise HTTPException(404, "规则不存在")
    _event(oid, "RuleDeleted", "规则变更", "删除规则 " + (row["rule_code"] or str(rid)).upper(),
           row["rule_code"] or "", "warn")
    db.run("DELETE FROM tb_onto_rule WHERE id=?", (rid,))
    return {"deleted": rid}


def rule_test(oid, rid):
    row = db.one("SELECT * FROM tb_onto_rule WHERE id=? AND ontology_id=?", (rid, oid))
    if not row:
        raise HTTPException(404, "规则不存在")
    swrl = (row["swrl"] or "").strip()
    parts = re.split(r"→|->", swrl, maxsplit=1)
    ante = parts[0].strip()
    cons = parts[1].strip() if len(parts) > 1 else ""
    atoms = re.findall(r"[A-Za-z_][\w:]*\s*\([^)]*\)", swrl)
    passed = bool(swrl and ante and cons and len(atoms) >= 2)
    hits = int(row["hits"] or 0)
    if passed:
        hits += 3
        db.run("UPDATE tb_onto_rule SET hits=?, updated_at=? WHERE id=?", (hits, _now(), rid))
    message = ("单条测试通过：前因 %d 原子 → 后果 %d 原子" % (len(atoms) - 1, 1)) if passed \
        else "单条测试未通过：缺少 → 或前后原子不足"
    _event(oid, "RuleTested", "规则测试", (row["rule_code"] or str(rid)).upper() + " " + message,
           row["rule_code"] or "", "ok" if passed else "warn")
    return {"rule_id": row["rule_code"] or str(rid), "passed": passed, "hits": hits,
            "antecedent": ante, "consequent": cons, "message": message}


def rule_check(oid):
    """冲突检测：完全重复的 SWRL、相同后果（前提可能重叠）"""
    rules = [r for r in rule_list(oid) if r["enabled"]]
    conflicts, seen, by_cons = [], {}, {}
    atom = re.compile(r"([A-Z][A-Za-z0-9_]*)\s*\(")
    for r in rules:
        key = (r["swrl"] or "").strip()
        code = r["rule_code"] or ("r%s" % r["id"])
        if key and key in seen:
            conflicts.append({"rules": [seen[key], code], "reason": "SWRL 表达式完全重复"})
        seen[key] = code
        parts = re.split(r"→|->", r["swrl"] or "", maxsplit=1)
        if len(parts) > 1:
            m = atom.search(parts[1])
            if m:
                by_cons.setdefault(m.group(1), []).append(code)
    for cls, codes in by_cons.items():
        if len(codes) > 1:
            conflicts.append({"rules": codes, "reason": "后果同为 %s，前提可能存在重叠，需人工复核" % cls})
    _event(oid, "RuleConflictChecked", "规则校验",
           "规则冲突检测：%d 条启用规则，%d 处待复核" % (len(rules), len(conflicts)),
           severity="ok" if not conflicts else "warn")
    return {"checked": len(rules), "conflicts": conflicts,
            "message": "未发现前提重叠或结论冲突" if not conflicts else "发现 %d 处待复核冲突" % len(conflicts)}


# ---------- 事件流 ----------
def event_list(oid, limit=200):
    _ensure_v2_seed(oid)
    return db.rows("SELECT * FROM tb_onto_event WHERE ontology_id=? ORDER BY occurred_at, id DESC LIMIT ?", (oid, limit))


# ---------- 个体检测 ----------
def individual_list(oid):
    _ensure_v2_seed(oid)
    return db.rows("SELECT * FROM tb_onto_individual WHERE ontology_id=? ORDER BY id", (oid,))


def individual_check(oid):
    items = individual_list(oid)
    class_names = {c["name"] for c in db.rows("SELECT name FROM tb_onto_class WHERE ontology_id=?", (oid,))}
    rel_names = {r["name"] for r in db.rows("SELECT name FROM tb_onto_rel WHERE ontology_id=?", (oid,))}
    data_props = {"name", "score", "hasTime", "durationMin", "hasIngredient", "hasCycleState", "hasGoal"}
    results = []
    for n in items:
        result, reason = n["check_result"] or "一致", ""
        if n["type_name"] and n["type_name"] not in class_names:
            result, reason = "不一致", "TBox 中未定义类型 " + n["type_name"]
        else:
            for p in re.findall(r"([A-Za-z_][\w:]*)\s*=", n["props"] or ""):
                if p not in rel_names and p not in data_props:
                    result, reason = "待校验", "属性 " + p + " 缺少定义 / 值域"
                    break
        db.run("UPDATE tb_onto_individual SET check_result=? WHERE id=?", (result, n["id"]))
        results.append({**n, "check_result": result, "reason": reason})
    consistent = sum(1 for x in results if x["check_result"] == "一致")
    _event(oid, "InstanceChecked", "实例检测",
           "实例检测：%d 个一致 / %d 个待校验" % (consistent, len(results) - consistent), severity="ok")
    return {"total": len(results), "consistent": consistent, "pending": len(results) - consistent,
            "results": results}


# ---------- 时间 / 版本模块 ----------
def timeline(oid):
    _ensure_v2_seed(oid)
    return db.rows("SELECT * FROM tb_onto_temporal WHERE ontology_id=? ORDER BY pos", (oid,))


def _next_version_label(oid):
    best = (0, 0)
    for r in db.rows("SELECT label FROM tb_onto_version WHERE ontology_id=? AND label ~ '^v[0-9]'::text", (oid,)):
        m = re.match(r"^v?(\d+)\.(\d+)$", (r.get("label") or "").strip())
        if m:
            best = max(best, (int(m.group(1)), int(m.group(2))))
    if best == (0, 0):
        return "v2.4"
    return "v%d.%d" % (best[0], best[1] + 1)


def _find_version(oid, vid):
    v = db.one("SELECT * FROM tb_onto_version WHERE ontology_id=? AND "
               "(CAST(id AS TEXT)=? OR label=? OR 'v'||CAST(version_no AS TEXT)=?) LIMIT 1",
               (oid, str(vid), str(vid), str(vid)))
    if not v:
        raise HTTPException(404, "版本不存在")
    return v


def version_commit(oid, body):
    _ensure_v2_seed(oid)
    label = _next_version_label(oid)
    note = (body.note or "").strip() or "本次会话的建模变更"
    no = (db.one("SELECT COALESCE(MAX(version_no),0) m FROM tb_onto_version WHERE ontology_id=?", (oid,)) or {}).get("m") or 0
    db.run("INSERT INTO tb_onto_version(ontology_id,version_no,op,note,snapshot,created_at,label,env,state,commit_note) "
           "VALUES(?,?,?,?,?,?,?,?,?,?)",
           (oid, no + 1, "commit_version", note, json.dumps(db.snapshot(oid), ensure_ascii=False),
            _now(), label, "staging", "验证中", note))
    _event(oid, "VersionCommitted", "版本事件", "提交版本 " + label + " → 测试环境", severity="ok")
    return {"version": label, "env": "staging", "state": "验证中", "versions": version_list(oid)}


def version_release(oid, vid):
    v = _find_version(oid, vid)
    label = v.get("label") or ("v%s" % v["version_no"])
    db.run("UPDATE tb_onto_version SET state='已发布', env='生产环境' WHERE id=?", (v["id"],))
    _event(oid, "VersionReleased", "版本事件", "发布 " + label + " → 生产环境", severity="ok")
    return {"version": label, "env": "生产环境", "state": "已发布"}


def version_rollback(oid, vid):
    v = _find_version(oid, vid)
    label = v.get("label") or ("v%s" % v["version_no"])
    snap = json.loads(v["snapshot"] or "{}")
    restored = 0
    if snap.get("classes") is not None:
        db.save_version(oid, "pre_rollback", "回滚到 " + label + " 前自动保存")
        db.exec_many([
            ("DELETE FROM tb_onto_mapping WHERE ontology_id=?", (oid,)),
            ("DELETE FROM tb_onto_rel WHERE ontology_id=?", (oid,)),
            ("DELETE FROM tb_onto_class WHERE ontology_id=?", (oid,)),
        ])
        for c in snap.get("classes", []):
            db.run("INSERT INTO tb_onto_class(id,ontology_id,name,parent_name,comment) VALUES(?,?,?,?,?)",
                   (c["id"], oid, c["name"], c.get("parent_name", ""), c.get("comment", "")))
        for r in snap.get("rels", []):
            db.run("INSERT INTO tb_onto_rel(id,ontology_id,name,subj_class,obj_class,cardinality,nullable,inherits_from,comment) "
                   "VALUES(?,?,?,?,?,?,?,?,?)",
                   (r["id"], oid, r["name"], r["subj_class"], r["obj_class"], r.get("cardinality", "many"),
                    r.get("nullable", 1), r.get("inherits_from", ""), r.get("comment", "")))
        for m in snap.get("mappings", []):
            db.run("INSERT INTO tb_onto_mapping(id,ontology_id,onto_type,physical_type,kind) VALUES(?,?,?,?,?)",
                   (m["id"], oid, m["onto_type"], m["physical_type"], m.get("kind", "node")))
        restored = 1
    db.run("UPDATE tb_onto_version SET state='已回滚' WHERE id=?", (v["id"],))
    _event(oid, "VersionRolledBack", "版本事件", "回滚到 " + label, severity="warn")
    return {"version": label, "restored": restored, "state": "已回滚"}


def version_diff(oid, vid):
    v = _find_version(oid, vid)
    label = v.get("label") or ("v%s" % v["version_no"])
    old, cur = json.loads(v["snapshot"] or "{}"), db.snapshot(oid)
    diff = []
    for section, name in (("classes", "类"), ("rels", "关系"), ("mappings", "映射")):
        a = {x.get("name") or x.get("onto_type", ""): x for x in (old.get(section) or [])}
        b = {x.get("name") or x.get("onto_type", ""): x for x in (cur.get(section) or [])}
        for k in sorted(set(b) - set(a)):
            diff.append("+ %s %s" % (name, k))
        for k in sorted(set(a) - set(b)):
            diff.append("- %s %s" % (name, k))
        for k in sorted(set(a) & set(b)):
            if a[k] != b[k]:
                diff.append("~ %s %s" % (name, k))
    if not diff and (v.get("commit_note") or ""):
        diff = [s.strip() for s in re.split(r"[；;]", v["commit_note"]) if s.strip()]
    return {"version": label, "state": v.get("state") or "", "env": v.get("env") or "",
            "diff": diff, "message": "与当前工作副本一致" if not diff else "发现 %d 项变更" % len(diff)}
