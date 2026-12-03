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
from app.dto.onto_dto import (ClassIn, ConstraintIn, EventIn, IndividualIn, ReasonIn,
                              RelIn, RuleIn, TimelineIn)
from app.mapper import onto_mapper as db

# ========== 数据源与图数据 ==========
# 内置示例数据源：公司组织样例。
# 这些数据必须真实落在图数据库（genai_graph 的 tb_graph_* 表），
# 不能以内存常量的形式返回给前端；首次访问时写入数据库，之后一律从数据库读取。
DEMO_GRAPH_NAME = "内置示例·公司数据"
DEMO_GRAPH_SOURCE = "ontology-demo"
# 实体类型 / 节点 / 边的定义（用于首次落库，之后不再使用）
DEMO_ENTITIES = ["c0", "a1", "b1", "c1"]
DEMO_NODES = [
    ("c0", "研发部", {"名称": "研发部", "编码": "C0-DEV"}),
    ("c0", "市场部", {"名称": "市场部", "编码": "C0-MKT"}),
    ("a1", "张三", {"姓名": "张三", "工号": "A1001"}),
    ("a1", "李四", {"姓名": "李四", "工号": "A1002"}),
    ("a1", "王五", {"姓名": "王五", "工号": "A1003"}),
    ("b1", "GenAI 平台", {"项目": "GenAI 平台", "编码": "B1-G01"}),
    ("b1", "本体 RAG", {"项目": "本体 RAG", "编码": "B1-G02"}),
    ("c1", "合作方甲", {"外部组织": "合作方甲", "编码": "C1-P01"}),
]
DEMO_EDGES = [
    ("works_in", "张三", "研发部", {}),
    ("works_in", "李四", "研发部", {}),
    ("works_in", "王五", "市场部", {}),
    ("join_project", "张三", "GenAI 平台", {"角色": "负责人"}),
    ("join_project", "李四", "本体 RAG", {"角色": "成员"}),
    ("cooperate_with", "研发部", "合作方甲", {}),
]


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


def onto_full(oid: int, limit: int = 0, q: str = "") -> dict:
    """本体详情：默认兼容旧调用（全量），传 limit 后按窗口返回并附总量。

    limit<=0 时不截断，保证旧版页面/脚本行为不变；V2 工作台传 limit=500 做渐进加载。
    """
    onto = db.one("SELECT * FROM tb_ontology WHERE id=?", (oid,))
    if not onto:
        raise HTTPException(404, "本体不存在")
    try:
        limit = max(0, min(5000, int(limit or 0)))
    except (TypeError, ValueError):
        limit = 0
    kw = str(q or "").strip()
    suffix, args = "", []
    if kw:
        suffix, args = " AND (name ILIKE ? OR comment ILIKE ?)", [f"%{kw}%", f"%{kw}%"]
    class_args = [oid] + args
    rel_args = [oid] + args
    tail = " ORDER BY id" + (" LIMIT ?" if limit else "")
    if limit:
        class_args.append(limit)
        rel_args.append(limit)
    class_total = db.one(
        "SELECT COUNT(*) c FROM tb_onto_class WHERE ontology_id=?" +
        (" AND (name ILIKE ? OR comment ILIKE ?)" if kw else ""), tuple([oid] + args))["c"]
    rel_total = db.one(
        "SELECT COUNT(*) c FROM tb_onto_rel WHERE ontology_id=?" +
        (" AND (name ILIKE ? OR comment ILIKE ?)" if kw else ""), tuple([oid] + args))["c"]
    return {
        "ontology": onto,
        "classes": db.rows("SELECT * FROM tb_onto_class WHERE ontology_id=?" + suffix + tail,
                           tuple(class_args)),
        "rels": db.rows("SELECT * FROM tb_onto_rel WHERE ontology_id=?" + suffix + tail,
                        tuple(rel_args)),
        "mappings": db.rows("SELECT * FROM tb_onto_mapping WHERE ontology_id=? ORDER BY id", (oid,)),
        "totals": {"classes": class_total, "rels": rel_total, "mappings": db.one(
            "SELECT COUNT(*) c FROM tb_onto_mapping WHERE ontology_id=?", (oid,))["c"]},
        "limit": limit, "q": kw,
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
    """平台基础一致性 + OWL 架构检查（报告会落库）。"""
    issues = check_ontology(oid)
    try:
        from app.common.owl_architecture_checker import check as owl_check
        report = owl_check(oid, persist=True)
        for x in report.get("issues", []):
            if x.get("level") in ("error", "warning"):
                issues.append(x)
    except Exception as e:
        issues.append({"level": "warning", "code": "OWL_CHECK_ERROR", "category": "OWL",
                       "message": "OWL 架构检查执行失败：" + str(e)[:120]})
    try:
        from app.service import foundry_service
        freport = foundry_service.check(oid)
        for x in freport.get("issues", []):
            if x.get("level") in ("error", "warning"):
                issues.append(x)
    except Exception as e:
        issues.append({"level": "warning", "code": "FOUNDRY_CHECK_ERROR", "category": "Foundry",
                       "message": "Foundry 元模型检查执行失败：" + str(e)[:120]})
    return issues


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


def _demo_graph_id() -> int:
    """内置示例数据源对应的图谱 id：确保示例图谱已真实落库到图数据库，返回其 id。

    数据落在 genai_graph 的 tb_graph / tb_graph_entity / tb_graph_node / tb_graph_edge，
    与其它图谱走同一套表；不存在时写入一次，之后只读数据库。
    """
    from psycopg2.extras import RealDictCursor
    with pg_connect(GRAPH_DSN) as con:
        with con.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id FROM tb_graph WHERE name=%s", (DEMO_GRAPH_NAME,))
            row = cur.fetchone()
            if row:
                gid = row["id"]
            else:
                cur.execute("SELECT id FROM tb_graph_space ORDER BY id LIMIT 1")
                sp = cur.fetchone()
                sid = sp["id"] if sp else 0
                cur.execute(
                    "INSERT INTO tb_graph(name, space_id, db_type, db_config, description, source_module) "
                    "VALUES(%s,%s,%s,%s,%s,%s) RETURNING id",
                    (DEMO_GRAPH_NAME, sid, "postgresql", "",
                     "内置示例数据源对应的图谱（本体模块自动落库）", DEMO_GRAPH_SOURCE))
                gid = cur.fetchone()["id"]
                # 实体类型
                ents = {}
                for en in DEMO_ENTITIES:
                    cur.execute("INSERT INTO tb_graph_entity(graph_id, name) VALUES(%s,%s) RETURNING id",
                                (gid, en))
                    ents[en] = cur.fetchone()["id"]
                # 节点
                node_ids = {}
                for en, name, props in DEMO_NODES:
                    cur.execute(
                        "INSERT INTO tb_graph_node(graph_id, entity_id, name, props) VALUES(%s,%s,%s,%s) RETURNING id",
                        (gid, ents[en], name, json.dumps(props, ensure_ascii=False)))
                    node_ids[name] = cur.fetchone()["id"]
                # 关系
                for rel, s, t, props in DEMO_EDGES:
                    cur.execute(
                        "INSERT INTO tb_graph_edge(graph_id, source_id, target_id, rel_type, props) "
                        "VALUES(%s,%s,%s,%s,%s)",
                        (gid, node_ids[s], node_ids[t], rel, json.dumps(props, ensure_ascii=False)))
                # 版本留痕
                cur.execute("SELECT MAX(version_no) m FROM tb_graph_version WHERE graph_id=%s", (gid,))
                last = cur.fetchone()["m"] or 0
                cur.execute("INSERT INTO tb_graph_version(graph_id, version_no, op, note, snapshot) VALUES(%s,%s,%s,%s,%s)",
                            (gid, last + 1, "seed", "内置示例数据落库",
                             json.dumps({"entities": DEMO_ENTITIES, "nodes": len(DEMO_NODES),
                                         "edges": len(DEMO_EDGES)}, ensure_ascii=False)))
                con.commit()
    db.audit("graph", gid, DEMO_GRAPH_NAME, "seed", "内置示例数据写入图数据库", module="ontology")
    return gid


def _demo_graph_data() -> dict:
    """内置示例数据源：从图数据库读取节点/边（与 graph-ref 走同一套查询）"""
    return _graph_ref_data({"graphId": _demo_graph_id()})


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


def _window_graph_data(data: dict, limit: int = 0, q: str = "", type: str = "") -> dict:
    """对图数据做服务端类型/关键词过滤与窗口截断（limit<=0 兼容旧全量调用）。"""
    try:
        limit = max(0, min(5000, int(limit or 0)))
    except (TypeError, ValueError):
        limit = 0
    kw, tv = str(q or "").strip().lower(), str(type or "").strip()
    nodes, edges = list(data.get("nodes") or []), list(data.get("edges") or [])
    if tv:
        nodes = [n for n in nodes if str(n.get("type") or n.get("entityName") or "") == tv]
        keep = {str(n.get("id")) for n in nodes}
        edges = [e for e in edges
                 if str(e.get("source_id")) in keep and str(e.get("target_id")) in keep]
    if kw:
        nodes = [n for n in nodes if kw in json.dumps(n, ensure_ascii=False).lower()]
        keep = {str(n.get("id")) for n in nodes}
        edges = [e for e in edges
                 if str(e.get("source_id")) in keep and str(e.get("target_id")) in keep
                 or kw in json.dumps(e, ensure_ascii=False).lower()]
    node_total, edge_total = len(nodes), len(edges)
    if limit:
        nodes = nodes[:limit]
        keep = {str(n.get("id")) for n in nodes}
        edges = [e for e in edges
                 if str(e.get("source_id")) in keep and str(e.get("target_id")) in keep][:limit]
    return {**data, "nodes": nodes, "edges": edges,
            "totals": {"nodes": node_total, "edges": edge_total},
            "limit": limit, "q": kw, "type": tv,
            "hasMore": bool(limit) and (node_total > len(nodes) or edge_total > len(edges))}


def graph_data(ds: int = 1, limit: int = 0, q: str = "", type: str = "") -> dict:
    src = db.one("SELECT * FROM tb_data_source WHERE id=?", (ds,))
    if not src:
        raise HTTPException(404, "数据源不存在")
    if src["type"] == "builtin-demo":
        # 内置示例：数据已真实落库到图数据库，这里只读数据库
        data = {**_demo_graph_data(), "source": src["name"], "readonly": True}
    else:
        cfg = json.loads(src["config"] or "{}")
        if src["type"] == "graph-ref":
            data = {**_graph_ref_data(cfg), "source": src["name"], "readonly": True}
        else:
            # Neo4j 等真实图库：按 config 连接拉取（MVP 阶段返回占位，接入后替换）
            data = {"nodes": [], "edges": [], "source": src["name"], "readonly": True,
                    "message": f"类型 {src['type']} 数据源待接入（config: {cfg.get('uri', '')}）"}
    return _window_graph_data(data, limit, q, type)


def view_graph(oid: int, ds: int = 1, limit: int = 0, q: str = "", type: str = "") -> dict:
    """本体视图投影：按本体映射将物理图数据投影为本体视角（MVP：映射类型过滤）"""
    maps = db.rows("SELECT * FROM tb_onto_mapping WHERE ontology_id=?", (oid,))
    node_types = {m["physical_type"] for m in maps if m["kind"] == "node"}
    edge_types = {m["physical_type"] for m in maps if m["kind"] == "edge"}
    src = db.one("SELECT * FROM tb_data_source WHERE id=?", (ds,))
    if src and src["type"] == "graph-ref":
        data = {**_graph_ref_data(json.loads(src["config"] or "{}")), "source": src["name"]}
    elif src and src["type"] == "builtin-demo":
        data = {**_demo_graph_data(), "source": src["name"]}
    else:
        # 未指定有效数据源时回退到内置示例图谱（数据同样来自数据库）
        data = {**_demo_graph_data(), "source": DEMO_GRAPH_NAME}
    if node_types:
        data["nodes"] = [n for n in data["nodes"] if n["type"] in node_types]
    if edge_types:
        data["edges"] = [e for e in data["edges"] if e["type"] in edge_types]
    return _window_graph_data(data, limit, q, type)


# ========== 数据关系视图：统一取数 / 统计 / 后端 BFS 邻域 ==========
def _view_data_for(oid: int, ds: int = 1, view: bool = False) -> dict:
    """view=True 按 tb_onto_mapping 投影为本体视角（TBox↔ABox），否则返回物理数据。"""
    return view_graph(oid, ds) if view else graph_data(ds)


def _node_key(n: dict, i: int = 0) -> str:
    v = n.get("id", n.get("node_id", i))
    return str(v)


def _node_label_of(n: dict, key: str) -> str:
    p = n.get("props") or {}
    if isinstance(p, str):
        try:
            p = json.loads(p)
        except Exception:
            p = {}
    if not isinstance(p, dict):
        p = {}
    return str(n.get("name") or p.get("姓名") or p.get("名称") or p.get("name") or key)


def _edge_ends(e: dict) -> tuple:
    s = e.get("source_id", e.get("from", ""))
    t = e.get("target_id", e.get("to", ""))
    return str(s), str(t)


def data_stats(oid: int, ds: int = 1, view: bool = False) -> dict:
    """节点数 / 边数 / 实体类型分布 / 关系类型分布 / Top 度数节点。"""
    data = _view_data_for(oid, ds, view)
    nodes, edges = data.get("nodes") or [], data.get("edges") or []
    node_types, edge_types, degree, labels = {}, {}, {}, {}
    for i, n in enumerate(nodes):
        k = _node_key(n, i)
        labels[k] = _node_label_of(n, k)
        t = str(n.get("type") or "节点")
        node_types[t] = node_types.get(t, 0) + 1
    for e in edges:
        t = str(e.get("type") or e.get("rel_type") or "关系")
        edge_types[t] = edge_types.get(t, 0) + 1
        s, x = _edge_ends(e)
        degree[s] = degree.get(s, 0) + 1
        degree[x] = degree.get(x, 0) + 1
    top = [{"node_id": k, "label": labels.get(k, k), "degree": v}
           for k, v in sorted(degree.items(), key=lambda kv: -kv[1])[:8]]
    return {"node_count": len(nodes), "edge_count": len(edges),
            "node_types": [{"type": k, "count": v} for k, v in sorted(node_types.items(), key=lambda kv: -kv[1])],
            "edge_types": [{"type": k, "count": v} for k, v in sorted(edge_types.items(), key=lambda kv: -kv[1])],
            "top_degree": top, "source": data.get("source", ""), "view": view}


def neighbors(oid: int, ds: int = 1, node_id: str = "", depth: int = 1, view: bool = False) -> dict:
    """后端 BFS 邻域：从起始节点按 1~7 级展开，返回子图（替代旧版前端内存 BFS）。"""
    data = _view_data_for(oid, ds, view)
    nodes, edges = data.get("nodes") or [], data.get("edges") or []
    if not node_id:
        return {**data, "center": "", "depth": 0, "node_count": len(nodes), "edge_count": len(edges),
                "message": "请先选择起始节点"}
    source = str(node_id)
    depth = max(1, min(7, int(depth or 1)))
    adj = {}
    for e in edges:
        s, t = _edge_ends(e)
        adj.setdefault(s, set()).add(t)
        adj.setdefault(t, set()).add(s)
    known = {_node_key(n, i) for i, n in enumerate(nodes)}
    if source not in known and source not in adj:
        return {**data, "center": source, "depth": 0, "node_count": 0, "edge_count": 0,
                "message": "起始节点不在当前数据源中"}
    front, seen = {source}, {source}
    for _ in range(depth):
        nxt = set()
        for k in front:
            nxt |= adj.get(k, set())
        nxt -= seen
        seen |= nxt
        front = nxt
    sub_nodes = [n for i, n in enumerate(nodes) if _node_key(n, i) in seen]
    sub_edges = [e for e in edges if _edge_ends(e)[0] in seen and _edge_ends(e)[1] in seen]
    return {**data, "center": source, "depth": depth, "nodes": sub_nodes, "edges": sub_edges,
            "node_count": len(sub_nodes), "edge_count": len(sub_edges),
            "neighbors": sorted(seen - {source})}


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

# 7 阶段工作区默认内容：(stage_key, name, description, deliverables, status)
DEFAULT_STAGES = [
    ("domain_analysis", "领域分析", "梳理业务领域边界、角色与术语，明确本体服务对象与复用来源。",
     "领域描述 / 术语表 / 建模目标 / 复用本体清单", "未开始"),
    ("concept_modeling", "概念建模", "识别核心概念与层级，确定类、属性、关系及基数的概念层定义。",
     "核心概念清单 / 类层次草图 / 属性与关系草案", "进行中"),
    ("formal_impl", "形式化实现", "将概念模型序列化为 OWL 2 DL / Turtle，落实命名空间与 IRI 规则。",
     "TTL / OWL 文件 / 命名空间规范 / 导入校验报告", "未开始"),
    ("rules_functions", "规则与函数", "把业务 if-then 规则转写为 SWRL，复杂计算封装为外部函数术语。",
     "SWRL 规则集 / 函数术语清单 / 规则优先级", "未开始"),
    ("reasoning_verify", "推理验证", "运行推理机做一致性检查、隐含子类分类与个体实例检测。",
     "一致性报告 / inferred 层级 / SHACL 校验结果", "未开始"),
    ("version_release", "版本发布", "对变更做 diff、提交测试环境、回归通过后发布生产环境。",
     "版本 diff / 测试环境验证记录 / 发布公告", "未开始"),
    ("system_integration", "系统集成", "将本体与知识图谱实例、Agent 及下游应用对接并持续监控。",
     "映射配置 / 实例同步方案 / 对接验收记录", "未开始"),
]

# 11 组成要素默认定义：(def_key, title, content, points)
DEFAULT_DEFS = [
    ("classes", "实体类 Classes", "类是具有相同本质属性的个体集合，是 TBox 的核心建模单元，通过 SubClassOf 构成层级。",
     "类名唯一且语义明确\n父类决定继承的属性与关系\nowl:Thing 为顶层类"),
    ("props", "属性 Attributes", "属性描述类与值之间的关系，分对象属性（类→类）与数据属性（类→xsd 数据类型）。",
     "Domain 限定可用类\nRange 限定取值范围\n基数与空值约束支撑校验"),
    ("relations", "关系 Relations", "关系本身可携带方向与逻辑特征（传递/对称/函数性），知识图谱中的边是其实例。",
     "区分结构关系与业务语义关系\n声明基数与可空性\n关系不等同于数据库外键"),
    ("functions", "函数术语 Functions", "函数术语由若干关系复合而成，可在陈述中替代一个具体项；复杂计算走外部 API 函数。",
     "由启用规则派生\n表达复合结构\nSWRL 不足时封装外部函数"),
    ("constraints", "依赖约束 Restrictions", "约束描述断言被接受前必须成立的条件，OWL 表达语义，SHACL 负责实例层校验。",
     "Cardinality 基数约束\nDependency 依赖约束\nDisjoint / Value Range 互斥与值域"),
    ("rules", "规则 Rules", "规则是 if-then（前因 → 后果）形式的逻辑推论，停用只影响推理而不删除定义。",
     "SWRL 表达式需可解析\n优先级决定冲突取舍\n变更规则后重跑推理"),
    ("axioms", "公理 Axioms", "公理是构成领域理论的逻辑断言，asserted 由建模者声明，inferred 由推理机导出。",
     "SubClassOf 子类公理\nDomain / Range 公理\n过滤不改变公理总数"),
    ("events", "事件 Events", "事件指属性或关系的变化，带时间、触发规则与影响对象，连接静态 TBox 与动态业务过程。",
     "记录变化前后内容\n关联触发规则\n按时间排序形成事件流"),
    ("individuals", "个体 Individuals", "本体层只放用于实例检测的示例个体，真实业务实体属于知识图谱层。",
     "用于 ABox 检测示例\n校验类型与属性定义\n真实实体前往知识图谱"),
    ("time", "时间 Time", "工程扩展：用 Instant / Interval 与 Allen 区间关系描述变化，规则与版本需有生效期。",
     "区分时间点与区间\nAllen 13 种区间关系\n按当时有效的规则解释历史"),
    ("versions", "版本 Versions", "本体变更像代码一样走版本管道，每步可审计、可回滚。",
     "提交 → 测试环境 → 生产发布\ndiff 记录变更明细\n回滚前自动保存快照"),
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
    if not db.one("SELECT id FROM tb_onto_stage WHERE ontology_id=? LIMIT 1", (oid,)):
        for i, (key, name, desc, deliverables, status) in enumerate(DEFAULT_STAGES):
            db.run("INSERT INTO tb_onto_stage(ontology_id,stage_key,name,description,deliverables,status,sort_order) "
                   "VALUES(?,?,?,?,?,?,?) ON CONFLICT(ontology_id,stage_key) DO NOTHING",
                   (oid, key, name, desc, deliverables, status, i))
    if not db.one("SELECT id FROM tb_onto_def WHERE ontology_id=? LIMIT 1", (oid,)):
        for key, title, content, points in DEFAULT_DEFS:
            db.run("INSERT INTO tb_onto_def(ontology_id,def_key,title,content,points) "
                   "VALUES(?,?,?,?,?) ON CONFLICT(ontology_id,def_key) DO NOTHING",
                   (oid, key, title, content, points))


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
def constraint_list(oid, limit=500):
    _ensure_v2_seed(oid)
    try:
        limit = max(1, min(5000, int(limit or 500)))
    except (TypeError, ValueError):
        limit = 500
    return db.rows("SELECT id,ontology_id,name,ctype,expr,severity,ok,created_at FROM tb_onto_constraint "
                   "WHERE ontology_id=? ORDER BY id LIMIT ?", (oid, limit))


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
def rule_list(oid, limit=500):
    _ensure_v2_seed(oid)
    try:
        limit = max(1, min(5000, int(limit or 500)))
    except (TypeError, ValueError):
        limit = 500
    return db.rows("SELECT * FROM tb_onto_rule WHERE ontology_id=? ORDER BY id LIMIT ?", (oid, limit))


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
def individual_list(oid, limit=500):
    _ensure_v2_seed(oid)
    try:
        limit = max(1, min(5000, int(limit or 500)))
    except (TypeError, ValueError):
        limit = 500
    return db.rows("SELECT * FROM tb_onto_individual WHERE ontology_id=? ORDER BY id LIMIT ?", (oid, limit))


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
def timeline(oid, limit=500):
    _ensure_v2_seed(oid)
    try:
        limit = max(1, min(5000, int(limit or 500)))
    except (TypeError, ValueError):
        limit = 500
    return db.rows("SELECT * FROM tb_onto_temporal WHERE ontology_id=? ORDER BY pos LIMIT ?", (oid, limit))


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


# ========== V2 编辑能力：约束 / 事件 / 个体 / 时间 完整 CRUD ==========
def constraint_update(oid, cid, body):
    row = db.one("SELECT * FROM tb_onto_constraint WHERE id=? AND ontology_id=?", (cid, oid))
    if not row:
        raise HTTPException(404, "约束不存在")
    db.run("UPDATE tb_onto_constraint SET name=?, ctype=?, expr=?, severity=?, ok=? WHERE id=?",
           (body.name or row["name"], body.ctype or row["ctype"], body.expr or "",
            body.severity or row["severity"], 1 if body.ok else 0, cid))
    db.audit("constraint", oid, body.name or row["name"], "update_constraint", body.expr or "")
    _event(oid, "ConstraintUpdated", "约束变更", "修改约束 " + (body.name or row["name"]), severity="info")
    return db.one("SELECT * FROM tb_onto_constraint WHERE id=?", (cid,))


def constraint_delete(oid, cid):
    row = db.one("SELECT * FROM tb_onto_constraint WHERE id=? AND ontology_id=?", (cid, oid))
    if not row:
        raise HTTPException(404, "约束不存在")
    db.run("DELETE FROM tb_onto_constraint WHERE id=?", (cid,))
    db.audit("constraint", oid, row["name"], "delete_constraint", "")
    _event(oid, "ConstraintDeleted", "约束变更", "删除约束 " + row["name"], severity="warn")
    return {"deleted": cid}


def event_add(oid, body):
    _ensure_v2_seed(oid)
    if not (body.name or "").strip():
        raise HTTPException(400, "事件名称不能为空")
    code = "e" + datetime.now().strftime("%Y%m%d%H%M%S%f")
    occurred = body.occurred_at or _now()
    db.run("INSERT INTO tb_onto_event(ontology_id,event_code,name,kind,description,rule_ref,severity,occurred_at) "
           "VALUES(?,?,?,?,?,?,?,?)",
           (oid, code, body.name.strip(), body.kind or "属性变化", body.description or "",
            body.rule_ref or "", body.severity or "info", occurred))
    db.audit("event", oid, body.name, "create_event", body.description or "")
    return db.one("SELECT * FROM tb_onto_event WHERE event_code=?", (code,))


def event_update(oid, eid, body):
    row = db.one("SELECT * FROM tb_onto_event WHERE id=? AND ontology_id=?", (eid, oid))
    if not row:
        raise HTTPException(404, "事件不存在")
    db.run("UPDATE tb_onto_event SET name=?, kind=?, description=?, rule_ref=?, severity=?, occurred_at=? WHERE id=?",
           (body.name or row["name"], body.kind or row["kind"], body.description or "",
            body.rule_ref or "", body.severity or row["severity"], body.occurred_at or row["occurred_at"], eid))
    db.audit("event", oid, body.name or row["name"], "update_event", "")
    return db.one("SELECT * FROM tb_onto_event WHERE id=?", (eid,))


def event_delete(oid, eid):
    row = db.one("SELECT * FROM tb_onto_event WHERE id=? AND ontology_id=?", (eid, oid))
    if not row:
        raise HTTPException(404, "事件不存在")
    db.run("DELETE FROM tb_onto_event WHERE id=?", (eid,))
    db.audit("event", oid, row["name"], "delete_event", "")
    return {"deleted": eid}


def individual_add(oid, body):
    _ensure_v2_seed(oid)
    if not (body.iri or "").strip():
        raise HTTPException(400, "个体 IRI 不能为空")
    if db.one("SELECT id FROM tb_onto_individual WHERE ontology_id=? AND iri=?", (oid, body.iri.strip())):
        raise HTTPException(400, "该 IRI 的个体已存在")
    db.run("INSERT INTO tb_onto_individual(ontology_id,iri,type_name,props,check_result,note) VALUES(?,?,?,?,?,?)",
           (oid, body.iri.strip(), body.type_name or "", body.props or "", "待校验", body.note or ""))
    db.audit("individual", oid, body.iri, "create_individual", body.type_name or "")
    return db.one("SELECT * FROM tb_onto_individual WHERE ontology_id=? AND iri=?", (oid, body.iri.strip()))


def individual_update(oid, iid, body):
    row = db.one("SELECT * FROM tb_onto_individual WHERE id=? AND ontology_id=?", (iid, oid))
    if not row:
        raise HTTPException(404, "个体不存在")
    dup = db.one("SELECT id FROM tb_onto_individual WHERE ontology_id=? AND iri=? AND id<>?",
                 (oid, body.iri or row["iri"], iid))
    if dup:
        raise HTTPException(400, "该 IRI 的个体已存在")
    db.run("UPDATE tb_onto_individual SET iri=?, type_name=?, props=?, note=?, check_result=? WHERE id=?",
           (body.iri or row["iri"], body.type_name or "", body.props or "", body.note or "", "待校验", iid))
    db.audit("individual", oid, body.iri or row["iri"], "update_individual", "")
    return db.one("SELECT * FROM tb_onto_individual WHERE id=?", (iid,))


def individual_delete(oid, iid):
    row = db.one("SELECT * FROM tb_onto_individual WHERE id=? AND ontology_id=?", (iid, oid))
    if not row:
        raise HTTPException(404, "个体不存在")
    db.run("DELETE FROM tb_onto_individual WHERE id=?", (iid,))
    db.audit("individual", oid, row["iri"], "delete_individual", "")
    return {"deleted": iid}


def timeline_add(oid, body):
    _ensure_v2_seed(oid)
    if not (body.name or "").strip():
        raise HTTPException(400, "时间点 / 区间名称不能为空")
    db.run("INSERT INTO tb_onto_temporal(ontology_id,name,ttype,rel,owner,pos,width) VALUES(?,?,?,?,?,?,?)",
           (oid, body.name.strip(), body.ttype or "Instant", body.rel or "", body.owner or "",
            int(body.pos or 0), int(body.width or 10)))
    db.audit("temporal", oid, body.name, "create_temporal", body.rel or "")
    return db.rows("SELECT * FROM tb_onto_temporal WHERE ontology_id=? ORDER BY pos, id DESC", (oid,))


def timeline_update(oid, tid, body):
    row = db.one("SELECT * FROM tb_onto_temporal WHERE id=? AND ontology_id=?", (tid, oid))
    if not row:
        raise HTTPException(404, "时间实体不存在")
    db.run("UPDATE tb_onto_temporal SET name=?, ttype=?, rel=?, owner=?, pos=?, width=? WHERE id=?",
           (body.name or row["name"], body.ttype or row["ttype"], body.rel or "",
            body.owner or "", int(body.pos if body.pos is not None else (row["pos"] or 0)),
            int(body.width if body.width is not None else (row["width"] or 10)), tid))
    db.audit("temporal", oid, body.name or row["name"], "update_temporal", "")
    return db.one("SELECT * FROM tb_onto_temporal WHERE id=?", (tid,))


def timeline_delete(oid, tid):
    row = db.one("SELECT * FROM tb_onto_temporal WHERE id=? AND ontology_id=?", (tid, oid))
    if not row:
        raise HTTPException(404, "时间实体不存在")
    db.run("DELETE FROM tb_onto_temporal WHERE id=?", (tid,))
    db.audit("temporal", oid, row["name"], "delete_temporal", "")
    return {"deleted": tid}


# ========== V2 编辑能力：阶段定义 / 模块定义 ==========
def stage_list(oid):
    _ensure_v2_seed(oid)
    return db.rows("SELECT * FROM tb_onto_stage WHERE ontology_id=? ORDER BY sort_order, id", (oid,))


def stage_save(oid, body):
    _ensure_v2_seed(oid)
    for i, s in enumerate(body.stages):
        if not s.stage_key:
            continue
        db.run("INSERT INTO tb_onto_stage(ontology_id,stage_key,name,description,deliverables,status,sort_order,updated_at) "
               "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(ontology_id,stage_key) DO UPDATE SET "
               "name=excluded.name, description=excluded.description, deliverables=excluded.deliverables, "
               "status=excluded.status, sort_order=excluded.sort_order, updated_at=excluded.updated_at",
               (oid, s.stage_key, s.name or "", s.description or "", s.deliverables or "",
                s.status or "未开始", i, _now()))
    db.audit("stage", oid, "process", "save_stages", "%d 个阶段" % len(body.stages))
    return stage_list(oid)


def def_list(oid):
    _ensure_v2_seed(oid)
    return db.rows("SELECT * FROM tb_onto_def WHERE ontology_id=? ORDER BY def_key", (oid,))


def def_save(oid, body):
    _ensure_v2_seed(oid)
    for d in body.defs:
        if not d.def_key:
            continue
        db.run("INSERT INTO tb_onto_def(ontology_id,def_key,title,content,points,updated_at) VALUES(?,?,?,?,?,?) "
               "ON CONFLICT(ontology_id,def_key) DO UPDATE SET title=excluded.title, "
               "content=excluded.content, points=excluded.points, updated_at=excluded.updated_at",
               (oid, d.def_key, d.title or "", d.content or "", d.points or "", _now()))
    db.audit("def", oid, "modules", "save_defs", "%d 项定义" % len(body.defs))
    return def_list(oid)


# ========== V2 编辑能力：AI 命令生成 / 预览执行 ==========
# 中文意图里的量词/指示词与实体类别后缀，抽取名称时统一清洗
_QUANTIFIER = (r"一个|一条|一项|一种|一类|某个|某一|某种|新建的|新增的|创建的|添加的|"
               r"定义的|新的|该|此|这个|那个|指定的|从|由|自")
_Q = r"(?:(?:" + _QUANTIFIER + r")\s*)?"
_NAME_PREFIX_RE = re.compile(r"^(?:(?:" + _QUANTIFIER + r")\s*)+")
_NAME_SUFFIX_RE = re.compile(r"(?:类|实体|类型|概念|对象|节点)\s*$")
# 抽取跨子句时容易混入后续动作词，按这些高信号词截断
_CLAUSE_RE = re.compile(r"继承|父类|子类|extends|新增|添加|创建|新建|定义|属性|关系|规则|约束|事件|类型|值域|范围|到|至")


def _clean_name(value):
    """去掉量词前缀（一个/某个/新建的…）、类别后缀（类/实体…）与跨子句尾巴，返回规范名称。"""
    v = str(value or "").strip().strip("\"'`:：,，。;；")
    for _ in range(5):
        before = v
        v = _NAME_PREFIX_RE.sub("", v).strip()
        v = _CLAUSE_RE.sub("", v, count=1).strip() if _CLAUSE_RE.match(v) else v
        m = _CLAUSE_RE.search(v)
        if m and m.start() > 0:
            v = v[:m.start()].strip()
        m = _NAME_SUFFIX_RE.search(v)
        if m and m.start() > 0:
            v = v[:m.start()].strip()
        if v == before:
            break
    return v


def _pick(text, patterns):
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return _clean_name(m.group(1))
    return ""


def ai_command(body):
    """按规则解析中文意图，只生成命令与预览，不执行任何写操作。"""
    raw = (body.intent or "").strip()
    if not raw:
        raise HTTPException(400, "自然语言意图不能为空")
    text = raw.replace("，", ",").replace("：", ":")
    name_pat = r"([\w\u4e00-\u9fa5]+)"
    typ, command, preview, risk, params = "unknown", raw, "未识别的意图，请改用示例句式。", "low", {}

    delete_class = bool(re.search(r"(删除|移除|去掉).{0,6}(?:类|实体)|delete.{0,6}class", text, re.I))
    add_class = bool(re.search(r"(新增|添加|创建|建立|新建|定义).{0,6}(?:类|实体)|add.{0,6}class|create.{0,6}class", text, re.I))
    add_prop = bool(re.search(r"(属性|property|slot)", text, re.I))
    add_rel = bool(re.search(r"(关系|relation|relationship)", text, re.I))
    add_rule = bool(re.search(r"(规则|rule|swrl)", text, re.I))
    add_constraint = bool(re.search(r"(约束|constraint|shacl)", text, re.I))
    add_event = bool(re.search(r"(事件|event)", text, re.I))
    validate = bool(re.search(r"(校验|检查|一致性|validate|check)", text, re.I))
    reason = bool(re.search(r"(推理|推断|reason|infer)", text, re.I))
    query = bool(re.search(r"(查询|列出|显示|查看|检索|找出|有哪些|哪些|什么|show|list|query|select|describe)", text, re.I))
    explicit_write = bool(re.search(r"(新增|添加|创建|建立|新建|定义|删除|移除|去掉|ADD|CREATE|DELETE|REMOVE)", text, re.I))

    # 只读自然语言查询优先：避免“客户与评估之间是什么关系”被误判成 ADD RELATION
    if query and not explicit_write and not validate and not reason:
        q = re.sub(
            r"(?:请问|帮我|麻烦|一下|关于|本体中|本体里|本体的|有哪些|哪些|什么|哪些类|所有|全部|一切|查询|列出|显示|查看|检索|找出|"
            r"show|list|query|select|describe|是|的|吗|呢|？|\?)", " ", text, flags=re.I)
        q = re.sub(r"[\s,，、；;:：]+", " ", q).strip()
        command = "SHOW" + ((" " + q) if q else "")
        preview = "将只读检索本体" + (("中与「%s」相关的内容" % q) if q else "中的所有组成要素")
        risk, typ, params = "low", "snapshot", {"q": q}

    if typ == "snapshot":
        pass
    elif delete_class:
        cls = _pick(text, [r"(?:删除|移除|去掉)\s*(?:类|CLASS)\s*[:：]?\s*" + _Q + name_pat,
                           r"DELETE\s+CLASS\s+" + _Q + name_pat,
                           r"(?:删除|移除)\s*" + _Q + name_pat + r"\s*(?:类|实体)?"])
        command = "REMOVE CLASS " + (cls or "ClassName")
        preview = "将删除类「%s」及其相关关系定义（高风险，需确认）" % (cls or "ClassName")
        risk, typ, params = "high", "delete_class", {"name": cls}
    elif add_class and not (add_prop or add_rel or add_rule or add_constraint or add_event):
        lazy_name = r"([\w\u4e00-\u9fa5]+?)"
        cls = _pick(text, [r"(?:类|CLASS)\s*(?:叫做|叫|名为|name\s*[:=]?|[:：])\s*" + _Q + name_pat,
                           r"(?:ADD|CREATE)\s+CLASS\s+" + _Q + name_pat,
                           r"(?:新增|添加|创建|建立|新建|定义)\s*" + _Q + lazy_name +
                           r"\s*(?:类|实体)(?=\s|$|[,，]|继承|父类|extends|AS|的)",
                           r"(?:新增|添加|创建|建立|新建|定义)\s*(?:一个|某个)?\s*(?:类|CLASS)\s+" + _Q + name_pat])
        parent = _pick(text, [r"(?:继承|extends|父类|parent|AS)\s*" + _Q + name_pat])
        command = "ADD CLASS " + (cls or "ClassName") + ((" AS " + parent) if parent else "")
        preview = "将新增类「%s」%s" % (cls or "ClassName", ("，父类为「%s」" % parent) if parent else "")
        risk, typ, params = "medium", "create_class", {"name": cls, "parent": parent}
    elif add_prop:
        prop = _pick(text, [r"(?:属性|property)\s*[:：]?\s*" + _Q + name_pat,
                            r"(?:添加|新增|加)\s*" + _Q + name_pat + r"\s*属性"])
        owner = _pick(text, [r"(?:在|于|为|ON|on)\s*" + _Q + r"([\w\u4e00-\u9fa5]+?)\s*(?:类|上|添加|新增|加)",
                             r"(?:类)\s*" + _Q + name_pat])
        rng = _pick(text, [r"(?:类型|范围|值域|RANGE|TO)\s*(?:为\s*)?(?:xsd:)?\s*" + _Q + "(" + name_pat + r")",
                           r"为\s*(?:xsd:)?\s*" + _Q + "(" + name_pat + r")"])
        command = "ADD PROPERTY " + (prop or "prop") + " ON " + (owner or "ClassName") + ((" TO " + rng) if rng else "")
        preview = "将为类「%s」新增属性「%s」%s" % (owner or "ClassName", prop or "prop", ("，值域 " + rng) if rng else "")
        risk, typ, params = "medium", "create_property", {"name": prop, "owner": owner, "range": rng}
    elif add_rel:
        rel = _pick(text, [r"(?:关系|relation|relationship)\s*[:：]?\s*" + _Q + name_pat,
                           r"(?:添加|新增|加)\s*" + _Q + name_pat + r"\s*关系"])
        ends = re.findall(_Q + name_pat + r"\s*(?:->|→|至|到)\s*" + _Q + name_pat, text)
        subj, obj = (tuple(map(_clean_name, ends[0])) if ends else ("", ""))
        command = "ADD RELATION " + (rel or "rel") + " FROM " + (subj or "Subject") + " TO " + (obj or "Object")
        preview = "将新增关系「%s」：%s → %s" % (rel or "rel", subj or "Subject", obj or "Object")
        risk, typ, params = "medium", "create_relation", {"name": rel, "subj": subj, "obj": obj}
    elif add_rule:
        nm = _pick(text, [r"(?:规则|rule)\s*[:：]?\s*" + _Q + name_pat])
        body_txt = re.split(r"\s*[:：]\s*", text, maxsplit=1)
        expr = body_txt[1] if len(body_txt) > 1 else raw
        expr = re.sub(r"^(?:如果|若|IF)\s*", "", expr, flags=re.I)
        expr = re.sub(r"\s*(?:则|那么|THEN)\s*", " → ", expr, flags=re.I)
        command = "ADD RULE " + (nm or "r") + ": " + expr
        preview = "将新增 SWRL 规则「%s」：%s" % (nm or "r", expr[:80])
        risk, typ, params = "medium", "create_rule", {"name": nm, "swrl": expr}
    elif add_constraint:
        nm = _pick(text, [r"(?:约束|constraint)\s*[:：]?\s*" + _Q + name_pat])
        expr = re.split(r"\s*[:：]\s*", text, maxsplit=1)
        expr = expr[1] if len(expr) > 1 else raw
        command = "ADD CONSTRAINT " + (nm or "c") + ": " + expr
        preview = "将新增约束「%s」：%s" % (nm or "c", expr[:80])
        risk, typ, params = "medium", "create_constraint", {"name": nm, "expr": expr}
    elif add_event:
        nm = _pick(text, [r"(?:事件|event)\s*[:：]?\s*" + _Q + name_pat])
        command = "ADD EVENT " + (nm or "Event")
        preview = "将新增事件「%s」" % (nm or "Event")
        risk, typ, params = "medium", "create_event", {"name": nm}
    elif reason:
        command, typ, preview = "REASON", "reason", "将运行推理机进行一致性检查、分类与实例检测"
    elif validate:
        command, typ, preview = "VALIDATE", "validate", "将运行一致性校验与 SHACL 约束校验"
    else:
        preview = "可使用：新增类 X / 删除类 X / 为 C 添加属性 p / 新增关系 r A→B / 加规则 r: IF…THEN… / 校验 / 推理"

    return {"command_type": typ, "command": command, "preview": preview, "risk": risk,
            "params": params, "mode": body.mode or "onto"}


# ========== V2 阶段 AI 分析生成：中文规则 + 阶段模板（只生成不落库阶段内容） ==========
_AI_STOP = set("""的 了 和 与 及 或 在 是 有 为 对 从 到 中 上 下 这 那 该 此 一个 一种 一类 一些
以及 通过 用于 可以 需要 应该 我们 你们 他们 系统 平台 模块 功能 数据 信息 内容 相关 进行 使用
包括 主要 其他 并且 因此 所以 如果 那么 例如 等等 其中 之间 之外 之后 之前""".split())

_STAGE_AI_TEMPLATES = {
    "domain_analysis": {
        "name": "领域分析",
        "focus": "领域边界、角色、术语表、建模目标与可复用上层本体",
        "goals": ["界定领域边界与外部依赖", "梳理核心业务角色与职责", "沉淀术语表并识别可复用上层本体"],
        "deliverables": ["领域描述（边界 / 场景 / 干系人）", "角色清单与职责说明", "术语表（中文 / 英文 / 定义）",
                         "建模目标与非目标", "可复用上层本体 / 已有词表清单"],
    },
    "concept_modeling": {
        "name": "概念建模",
        "focus": "核心概念、类层级、属性与关系的概念层定义",
        "goals": ["从术语中提炼核心概念", "建立类层次与继承关系", "标注关键属性、关系及基数"],
        "deliverables": ["核心概念清单", "类层次草图（SubClassOf）", "属性与关系草案", "基数与可空性约定"],
    },
    "formal_impl": {
        "name": "形式化实现",
        "focus": "OWL 2 DL / Turtle 序列化、命名空间与 IRI 规则",
        "goals": ["选择 OWL 2 构造函数表达公理", "确定命名空间与 IRI 规范", "导出可导入的 Turtle 文件"],
        "deliverables": ["TTL / OWL 文件", "命名空间与 IRI 规范", "导入校验报告", "类与关系的形式化公理清单"],
    },
    "rules_functions": {
        "name": "规则与函数",
        "focus": "业务 if-then 规则转写 SWRL，复杂计算封装外部函数",
        "goals": ["从关系线索抽取 if-then 规则", "确定规则优先级与冲突取舍", "识别需外部 API 封装的计算"],
        "deliverables": ["SWRL 规则草案", "函数术语清单", "规则优先级表", "规则测试用例"],
    },
    "reasoning_verify": {
        "name": "推理验证",
        "focus": "一致性检查、隐含子类分类与个体实例检测",
        "goals": ["运行推理机检查 TBox 一致性", "导出隐含子类与公理", "用示例个体做实例检测"],
        "deliverables": ["一致性检查报告", "inferred 层级清单", "SHACL 校验结果", "实例检测记录"],
    },
    "version_release": {
        "name": "版本发布",
        "focus": "版本 diff、测试环境回归与生产发布",
        "goals": ["对比版本差异并审核变更", "在测试环境完成一致性回归", "发布生产环境并记录公告"],
        "deliverables": ["版本 diff 清单", "测试环境验证记录", "发布公告", "回滚预案"],
    },
    "system_integration": {
        "name": "系统集成",
        "focus": "本体到物理数据的映射、知识图谱实例同步与 Agent 对接",
        "goals": ["建立 TBox↔ABox 映射配置", "设计实例同步方案", "对接下游 Agent 与应用并持续监控"],
        "deliverables": ["本体到数据源映射配置", "实例同步方案", "数据关系视图验收记录", "Agent / 应用对接清单"],
    },
}


def _ai_extract_terms(text, limit=14):
    """术语抽取：显式声明 + 中英对照 + 引号强调 + 高频中文片段，去重后按长度优先。"""
    raw = []
    for m in re.finditer(r"(?:术语|概念|名词|词汇)(?:表)?\s*[:：]?\s*([^\n。；;]{2,160})", text):
        raw.extend(re.split(r"[、,，;；/｜|]", m.group(1)))
    for m in re.finditer(r"([\u4e00-\u9fa5]{2,8})[（(]([A-Za-z][\w -]{1,20})[）)]", text):
        raw.append(m.group(1))
    raw.extend(re.findall(r"[「『“\"]([\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z0-9_]{1,11})[」』”\"]", text))
    raw.extend(re.findall(r"([\u4e00-\u9fa5]{2,8})(?:是指|指的是|是一种|是一类|定义为|用于描述)", text))
    grams = {}
    for run in re.findall(r"[\u4e00-\u9fa5]{2,}", text):
        for size in (2, 3, 4, 5):
            for i in range(len(run) - size + 1):
                g = run[i:i + size]
                if g in _AI_STOP:
                    continue
                grams[g] = grams.get(g, 0) + 1
    for g, n in sorted(grams.items(), key=lambda kv: (-kv[1], -len(kv[0]))):
        if n >= 2 and len(g) <= 6:
            raw.append(g)
    seen, out = set(), []
    for t in raw:
        t = str(t).strip().strip("「」『』（）()[]【】:：,，。;；. ")
        if not (2 <= len(t) <= 16) or t in _AI_STOP or t in seen:
            continue
        seen.add(t)
        out.append(t)
    keep = [t for t in out if not any(t != other and t in other for other in out)]
    return (keep or out)[:limit] or ["领域对象", "业务规则"]


def _ai_extract_roles(text, limit=8):
    raw = []
    m = re.search(r"(?:角色|用户|人员|参与者|干系人|actor)\s*(?:包括|包含|：|:|有|如下)?\s*([^\n。；;]{2,120})", text, re.I)
    if m:
        raw.extend(re.split(r"[、,，;；/｜|和及与]", m.group(1)))
    raw.extend(re.findall(r"([\u4e00-\u9fa5]{2,8})(?:角色|用户|人员|管理员|操作员|师傅|医生|患者|客户|教师|学生|会员|顾问|工程师)", text))
    seen, out = set(), []
    for r in raw:
        r = str(r).strip().strip("「」『』（）()[]【】:：,，。;；. ")
        if 2 <= len(r) <= 10 and r not in _AI_STOP and r not in seen:
            seen.add(r)
            out.append(r)
    return out[:limit]


def _ai_extract_relations(text, limit=8):
    out = []
    for m in re.finditer(r"([\u4e00-\u9fa5A-Za-z0-9_]{2,12})\s*(?:与|和|跟)\s*([\u4e00-\u9fa5A-Za-z0-9_]{2,12})\s*(?:有关|相关|关联|有关系|存在关系)", text):
        out.append("%s ↔ %s（关联）" % (m.group(1), m.group(2)))
    for m in re.finditer(r"([\u4e00-\u9fa5A-Za-z0-9_]{2,12})\s*(属于|包含|拥有|继承|依赖|作用于|参与)\s*([\u4e00-\u9fa5A-Za-z0-9_]{2,12})", text):
        out.append("%s —%s→ %s" % (m.group(1), m.group(2), m.group(3)))
    for m in re.finditer(r"([\u4e00-\u9fa5A-Za-z0-9_]{2,12})\s*(?:与|和)\s*([\u4e00-\u9fa5A-Za-z0-9_]{2,12})\s*(?:的)?\s*[\u4e00-\u9fa5]{0,12}关系", text):
        out.append("%s ↔ %s（业务关系）" % (m.group(1), m.group(2)))
    for m in re.finditer(r"([A-Za-z][\w-]{2,20})\s*(?:->|→)\s*([A-Za-z][\w-]{2,20})", text):
        out.append("%s → %s" % (m.group(1), m.group(2)))
    return out[:limit]


def _ai_clause(text, keys, limit=200):
    pat = "(?:%s)\\s*[:：]?\\s*([^\\n。；;]{2,%d})" % ("|".join(keys), limit)
    m = re.search(pat, text)
    return m.group(1).strip() if m else ""


def ai_analyze(body):
    """阶段 AI 分析：中文规则抽取术语/角色/关系，结合 stage_key 模板生成结构化产物。
    只生成预览，不写入阶段表；前端预览后走现有 stages API 保存。"""
    raw = (body.text or "").strip()
    if not raw:
        raise HTTPException(400, "领域描述 / 需求文本不能为空")
    key = (body.stage_key or "").strip() or "domain_analysis"
    tpl = _STAGE_AI_TEMPLATES.get(key, _STAGE_AI_TEMPLATES["domain_analysis"])
    text = raw.replace("，", ",").replace("：", ":").replace("；", ";")
    terms = _ai_extract_terms(text)
    roles = _ai_extract_roles(text)
    relations = _ai_extract_relations(text)
    goals_text = _ai_clause(text, ["建模目标", "目标", "目的", "希望", "为了", "需要解决"])
    reusable_text = _ai_clause(text, ["复用", "参考", "上层本体", "已有词表", "标准", "借鉴"])
    split = lambda s: [x.strip() for x in re.split(r"[,;，；、]", s) if x.strip()]
    goals = (split(goals_text) or tpl["goals"])[:6]
    reusable = (split(reusable_text) or ["OWL 2 DL 标准词表", "本组织已有领域词表"])[:6]
    deliverables = list(tpl["deliverables"])
    if key == "domain_analysis":
        if terms:
            deliverables.append("术语表（自动抽取 %d 项）" % len(terms))
        if roles:
            deliverables.append("角色清单（自动抽取 %d 项）" % len(roles))
    if relations:
        deliverables.append("关系线索（%d 条）" % len(relations))
    desc = ("基于输入文本（%d 字）完成规则分析：识别 %d 个术语、%d 类角色、%d 条关系线索。"
            "本阶段聚焦%s。%s%s") % (
        len(raw), len(terms), len(roles), len(relations), tpl["focus"],
        ("建模目标：" + goals_text + "。") if goals_text else "",
        ("输入摘要：" + raw[:90] + ("…" if len(raw) > 90 else "")))
    confidence = round(min(0.95, 0.42 + 0.06 * len(terms) + 0.05 * len(roles) + 0.04 * len(relations)), 2)
    note = "中文规则分析（非大语言模型），结果仅供参考，请人工复核后应用到阶段。"
    if not terms and not roles and not relations:
        note += " 未识别到明确术语 / 角色 / 关系，已回退为阶段默认模板，建议补充更具体的领域描述。"
    result = {
        "stage_key": key, "stage_name": tpl["name"], "description": desc,
        "deliverables": deliverables, "terms": terms, "roles": roles, "relations": relations,
        "goals": goals, "reusable": reusable, "confidence": confidence, "note": note,
        "mode": body.mode or "onto", "input_length": len(raw),
    }
    try:
        db.run("INSERT INTO tb_onto_ai_analysis(ontology_id,stage_key,input_len,confidence,note) VALUES(?,?,?,?,?)",
               (body.ontology_id or 0, key, len(raw), confidence, note[:200]))
    except Exception:
        pass
    _event(body.ontology_id or 0, "AiStageAnalyzed", "阶段 AI 分析",
           "%s：%d 术语 / %d 角色，置信度 %.2f" % (tpl["name"], len(terms), len(roles), confidence))
    return result


_DANGEROUS_SQL = re.compile(
    r"\b(DROP|TRUNCATE|GRANT|REVOKE|ALTER\s+TABLE|DELETE\s+FROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET)\b", re.I)


def _parse_command(cmd):
    """把预览命令解析回结构化动作；不支持的语句返回 None。"""
    m = re.match(r"ADD\s+CLASS\s+(\S+)(?:\s+AS\s+(\S+))?$", cmd, re.I)
    if m:
        return {"type": "create_class", "name": m.group(1), "parent": m.group(2) or "", "mutating": True}
    m = re.match(r"(?:REMOVE|DELETE)\s+CLASS\s+(\S+)$", cmd, re.I)
    if m:
        return {"type": "delete_class", "name": m.group(1), "mutating": True}
    m = re.match(r"ADD\s+PROPERTY\s+(\S+)\s+ON\s+(\S+)(?:\s+(?:TO|RANGE)\s+(\S+))?$", cmd, re.I)
    if m:
        return {"type": "create_property", "name": m.group(1), "owner": m.group(2),
                "range": m.group(3) or "", "mutating": True}
    m = re.match(r"ADD\s+RELATION\s+(\S+)\s+FROM\s+(\S+)\s+TO\s+(\S+)$", cmd, re.I)
    if m:
        return {"type": "create_relation", "name": m.group(1), "subj": m.group(2),
                "obj": m.group(3), "mutating": True}
    m = re.match(r"ADD\s+RULE\s+(\S+)\s*[:：]\s*(.+)$", cmd, re.I | re.S)
    if m:
        return {"type": "create_rule", "name": m.group(1), "swrl": m.group(2), "mutating": True}
    m = re.match(r"ADD\s+CONSTRAINT\s+(\S+)\s*[:：]\s*(.+)$", cmd, re.I | re.S)
    if m:
        return {"type": "create_constraint", "name": m.group(1), "expr": m.group(2), "mutating": True}
    m = re.match(r"ADD\s+EVENT\s+(.+)$", cmd, re.I)
    if m:
        return {"type": "create_event", "name": m.group(1), "mutating": True}
    if re.match(r"^(?:VALIDATE|CHECK|校验|一致性检查)$", cmd, re.I):
        return {"type": "validate", "mutating": False}
    if re.match(r"^(?:REASON|INFER|推理)$", cmd, re.I):
        return {"type": "reason", "mutating": False}
    m = re.match(r"^SHOW(?:\s+(.+))?$", cmd, re.I | re.S)
    if m:
        q = (m.group(1) or "").strip()
        if q.upper() in ("ALL", "全部", "所有"):
            q = ""
        return {"type": "snapshot", "q": q, "mutating": False}
    if re.match(r"^(?:SELECT|MATCH|查询)\b", cmd, re.I):
        return {"type": "snapshot", "q": cmd, "mutating": False}
    return None


def execute(oid, body):
    """执行预览命令：危险语句拦截 + 写操作二次确认 + 调用既有 service 方法。"""
    cmd = (body.command or "").strip()
    source = body.source or "manual"
    if not cmd:
        raise HTTPException(400, "命令不能为空")

    if _DANGEROUS_SQL.search(cmd) or re.search(r"(删库|清空(?:所有|全部)|全量删除)", cmd):
        _event(oid, "CommandBlocked", "命令执行", "危险语句已拦截：" + cmd[:80], severity="warn")
        return {"ok": False, "blocked": True, "command": cmd, "source": source,
                "message": "危险语句已拦截：不允许 DROP / TRUNCATE / DELETE FROM / INSERT INTO / UPDATE SET 等直接写库操作"}

    parsed = _parse_command(cmd)
    if not parsed:
        return {"ok": False, "command": cmd, "source": source,
                "message": "未识别命令。支持：ADD CLASS / REMOVE CLASS / ADD PROPERTY / ADD RELATION / "
                           "ADD RULE / ADD CONSTRAINT / ADD EVENT / VALIDATE / REASON / SHOW"}

    typ = parsed["type"]
    preview = "执行 " + typ + "：" + cmd[:100]
    if parsed["mutating"] and not body.confirmed:
        return {"ok": False, "need_confirm": True, "command_type": typ, "preview": preview,
                "command": cmd, "source": source,
                "message": "该命令会修改本体，请确认后再次提交执行"}

    data, msg = {}, ""
    if typ == "create_class":
        class_add(ClassIn(ontologyId=oid, name=parsed["name"], parentName=parsed.get("parent") or "",
                          comment="由%s命令创建" % source))
        msg = "已新增类 " + parsed["name"]
    elif typ == "delete_class":
        row = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, parsed["name"]))
        if not row:
            raise HTTPException(404, "类不存在：" + parsed["name"])
        class_delete(row["id"])
        msg = "已删除类 " + parsed["name"]
    elif typ == "create_property":
        rel_add(RelIn(ontologyId=oid, name=parsed["name"], subjClass=parsed["owner"],
                      objClass=parsed.get("range") or "xsd:string", cardinality="many", nullable=True,
                      comment="由%s命令创建的属性" % source))
        msg = "已新增属性 " + parsed["name"]
    elif typ == "create_relation":
        rel_add(RelIn(ontologyId=oid, name=parsed["name"], subjClass=parsed["subj"],
                      objClass=parsed["obj"], comment="由%s命令创建的关系" % source))
        msg = "已新增关系 " + parsed["name"]
    elif typ == "create_rule":
        rules = rule_add(oid, RuleIn(rule_code=parsed["name"], name=parsed["name"],
                                     swrl=parsed["swrl"], priority="P2", enabled=False))
        data["rules"] = rules
        msg = "已新增规则 " + parsed["name"] + "（默认停用，可在规则工作区编辑）"
    elif typ == "create_constraint":
        data["constraints"] = constraint_add(oid, ConstraintIn(name=parsed["name"], expr=parsed["expr"]))
        msg = "已新增约束 " + parsed["name"]
    elif typ == "create_event":
        data["event"] = event_add(oid, EventIn(name=parsed["name"], description="由%s命令创建" % source))
        msg = "已新增事件 " + parsed["name"]
    elif typ == "validate":
        data["shacl"] = constraint_validate(oid)
        data["checks"] = check(oid)
        msg = "校验完成"
    elif typ == "reason":
        data["reason"] = onto_reason(ReasonIn(onto_id=oid))
        msg = "推理完成"
    elif typ == "snapshot":
        q = (parsed.get("q") or "").strip()
        sections = {
            "ontology": db.rows("SELECT name, namespace, scope, authority, version, status, comment FROM tb_ontology WHERE id=?", (oid,)),
            "classes": db.rows("SELECT name, parent_name, comment FROM tb_onto_class WHERE ontology_id=? ORDER BY id", (oid,)),
            "rels": db.rows("SELECT name, subj_class, obj_class, cardinality, comment FROM tb_onto_rel WHERE ontology_id=? ORDER BY id", (oid,)),
            "mappings": db.rows("SELECT onto_type, physical_type, kind FROM tb_onto_mapping WHERE ontology_id=? ORDER BY id", (oid,)),
            "constraints": db.rows("SELECT name, ctype, expr, severity FROM tb_onto_constraint WHERE ontology_id=? ORDER BY id", (oid,)),
            "rules": db.rows("SELECT rule_code, name, swrl, priority, enabled FROM tb_onto_rule WHERE ontology_id=? ORDER BY id", (oid,)),
            "events": db.rows("SELECT event_code, name, kind, description, rule_ref FROM tb_onto_event WHERE ontology_id=? ORDER BY id", (oid,)),
            "individuals": db.rows("SELECT iri, type_name, props, check_result, note FROM tb_onto_individual WHERE ontology_id=? ORDER BY id", (oid,)),
            "timeline": db.rows("SELECT name, ttype, rel, owner FROM tb_onto_temporal WHERE ontology_id=? ORDER BY id", (oid,)),
            "stages": db.rows("SELECT stage_key, name, description, deliverables, status FROM tb_onto_stage WHERE ontology_id=? ORDER BY sort_order", (oid,)),
            "defs": db.rows("SELECT def_key, title, content, points FROM tb_onto_def WHERE ontology_id=? ORDER BY def_key", (oid,)),
        }
        if q:
            tokens = [q] + [t for t in re.split(
                r"[\s,，、；;:：/\\?？。!！]+|与|和|之间|是什么|有哪些|哪些|什么", q, flags=re.I) if t]
            def _hit(row):
                blob = " ".join(str(v) for v in row.values() if v is not None).lower()
                return any(tok.lower() in blob for tok in tokens)
            data = {k: [r for r in rows if _hit(r)] for k, rows in sections.items()}
        else:
            data = sections
        counts = {k: len(v) for k, v in data.items() if v}
        msg = "只读检索：" + (" / ".join(f"{k} {v}" for k, v in counts.items()) if counts else "未命中")

    _event(oid, "CommandExecuted", "命令执行", msg + "（来源 " + source + "）", severity="ok")
    return {"ok": True, "command_type": typ, "command": cmd, "source": source, "message": msg, "data": data}
