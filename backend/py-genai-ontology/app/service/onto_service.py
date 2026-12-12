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
from app.common.onto_parser import parse_ttl, parse_yaml, parse_yaml_any, strip_yaml_fence, to_ttl, to_yaml
from app.common import llm_client
from app.dto.onto_dto import (AiAssembleIn, AiBlueprintIn, AiDocAnalyzeIn, ClassIn, ConstraintIn,
                              EventDefIn, EventIn, IndividualIn, MapIn, PropIn, ReasonIn, RelIn,
                              RuleIn, StateTransitionIn, TimelineIn, VersionCommitIn)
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
                   " (SELECT COUNT(*) FROM tb_onto_prop p WHERE p.ontology_id=o.id) AS prop_count,"
                   " (SELECT COUNT(*) FROM tb_onto_state_transition st WHERE st.ontology_id=o.id) AS state_count,"
                   " (SELECT COUNT(*) FROM tb_onto_constraint ct WHERE ct.ontology_id=o.id) AS constraint_count,"
                   " (SELECT COUNT(*) FROM tb_onto_rule ru WHERE ru.ontology_id=o.id) AS rule_count,"
                   " (SELECT COUNT(*) FROM tb_onto_mapping mp WHERE mp.ontology_id=o.id) AS mapping_count,"
                   " (SELECT COUNT(*) FROM tb_onto_event_def ed WHERE ed.ontology_id=o.id) AS event_count,"
                   " (SELECT s.name FROM tb_onto_space s WHERE s.id=o.space_id) AS space_name"
                   " FROM tb_ontology o ORDER BY o.id DESC")


def onto_create(body) -> dict:
    if not body.name.strip():
        raise HTTPException(400, "本体名称不能为空")
    _require_space(body.space_id)
    new_id = db.run("INSERT INTO tb_ontology(name, space_id, scope, namespace, authority, comment) VALUES(?,?,?,?,?,?)",
                    (body.name.strip(), body.space_id, body.scope, body.namespace or body.name, body.authority, body.comment))
    db.save_version(new_id, "create_onto", f"创建本体 {body.name.strip()} · 空间 #{body.space_id} · 权威级 {body.authority}")
    return db.one("SELECT * FROM tb_ontology WHERE id=?", (new_id,))


def onto_update(oid: int, body) -> None:
    _require_space(body.space_id)
    db.run("UPDATE tb_ontology SET name=?, space_id=?, scope=?, namespace=?, authority=?, comment=? WHERE id=?",
           (body.name.strip(), body.space_id, body.scope, body.namespace, body.authority, body.comment, oid))
    db.save_version(oid, "update_onto", f"更新本体 {body.name.strip()} · 范围 {body.scope} · 权威级 {body.authority}")


def onto_delete(oid: int) -> None:
    db.save_version(oid, "delete_onto", "删除本体（删除前快照）")
    # 连同要素表与阶段/定义表一起清理，避免残留孤立数据被其他空间/本体误统计
    sqls = [("DELETE FROM %s WHERE ontology_id=?" % t, (oid,)) for _, t in db.SNAPSHOT_TABLES]
    for extra in ("tb_onto_def", "tb_onto_stage", "tb_onto_ai_analysis", "tb_onto_event", "tb_owl_check_report",
                  "tb_foundry_object_type", "tb_foundry_link_type", "tb_foundry_property_type",
                  "tb_foundry_action_type", "tb_foundry_lineage"):
        sqls.append(("DELETE FROM %s WHERE ontology_id=?" % extra, (oid,)))
    sqls.append(("DELETE FROM tb_onto_version WHERE ontology_id=?", (oid,)))
    sqls.append(("DELETE FROM tb_ontology WHERE id=?", (oid,)))
    db.exec_many(sqls)


def onto_reset(oid: int) -> dict:
    """清空本体要素、重新开始配置：保留本体与空间，先做版本快照以便回滚。"""
    onto = db.one("SELECT id, name FROM tb_ontology WHERE id=?", (oid,))
    if not onto:
        raise HTTPException(404, "本体不存在")
    cleared = {}
    for key, table in db.SNAPSHOT_TABLES:
        row = db.one("SELECT COUNT(*) AS c FROM %s WHERE ontology_id=?" % table, (oid,)) or {}
        cleared[key] = int(row.get("c") or 0)
    # 快照保留在版本表里，回滚仍可恢复到清空前
    db.save_version(oid, "reset_onto", "清空全部要素并重新开始配置")
    sqls = [("DELETE FROM %s WHERE ontology_id=?" % t, (oid,)) for _, t in db.SNAPSHOT_TABLES]
    sqls.append(("DELETE FROM tb_onto_def WHERE ontology_id=?", (oid,)))
    db.exec_many(sqls)
    # 流程阶段保留骨架，但清掉草案产物，避免 restoreDraft 把旧蓝图带回界面
    db.run("UPDATE tb_onto_stage SET status=?, artifacts_json=?, gate_json=?, updated_at=? WHERE ontology_id=?",
           ("未开始", "{}", "{}", _now(), oid))
    db.audit("ontology", oid, onto.get("name") or "", "reset_onto",
             "清空要素：" + json.dumps(cleared, ensure_ascii=False))
    return {"ontology_id": oid, "cleared": cleared}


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
    db.run("INSERT INTO tb_onto_class(ontology_id, name, parent_name, comment, alias, category, pk_hint) VALUES(?,?,?,?,?,?,?)",
           (body.ontologyId, body.name.strip(), body.parentName, body.comment,
            getattr(body, "alias", "") or "", getattr(body, "category", "") or "",
            getattr(body, "pkHint", "") or ""))
    db.save_version(body.ontologyId, "create_class", f"新增类 {body.name.strip()} · 父类 {body.parentName or '无'}")


def class_update(cid: int, body) -> None:
    """表单模式下编辑类定义"""
    if not body.name.strip():
        raise HTTPException(400, "类名不能为空")
    dup = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=? AND id<>?",
                 (body.ontologyId, body.name.strip(), cid))
    if dup:
        raise HTTPException(400, f"类 {body.name} 已存在（同名类不可重复定义）")
    db.run("UPDATE tb_onto_class SET name=?, parent_name=?, comment=?, alias=?, category=?, pk_hint=? WHERE id=?",
           (body.name.strip(), body.parentName, body.comment,
            getattr(body, "alias", "") or "", getattr(body, "category", "") or "",
            getattr(body, "pkHint", "") or "", cid))
    db.save_version(body.ontologyId, "update_class", f"修改类 {body.name.strip()} · 父类 {body.parentName or '无'}")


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
    db.save_version(body.ontologyId, "create_rel", f"新增关系 {body.name.strip()} · {body.subjClass} → {body.objClass}")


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
    db.save_version(body.ontologyId, "update_rel", f"修改关系 {body.name.strip()} · {body.subjClass} → {body.objClass}")


def rel_delete(rid: int) -> None:
    row = db.one("SELECT * FROM tb_onto_rel WHERE id=?", (rid,))
    if row:
        db.save_version(row["ontology_id"], "delete_rel", f"删除关系 {row['name']}")
    db.run("DELETE FROM tb_onto_rel WHERE id=?", (rid,))


def map_add(body) -> None:
    db.run("INSERT INTO tb_onto_mapping(ontology_id, onto_type, physical_type, kind) VALUES(?,?,?,?)",
           (body.ontologyId, body.ontoType, body.physicalType, body.kind))
    db.save_version(body.ontologyId, "create_mapping", f"绑定映射 {body.ontoType} ⇄ {body.physicalType}（{body.kind}）")


def map_delete(mid: int) -> None:
    row = db.one("SELECT * FROM tb_onto_mapping WHERE id=?", (mid,))
    if row:
        db.save_version(row["ontology_id"], "delete_mapping",
                        "删除映射 %s ⇄ %s" % (row["onto_type"], row["physical_type"]))
    db.run("DELETE FROM tb_onto_mapping WHERE id=?", (mid,))


# ========== 导入 / 导出 / 一致性检查（Turtle 与 YAML 双格式） ==========
def import_onto(body) -> dict:
    style = body.format
    try:
        if body.format == "yaml":
            # 自动识别：OWL 风格（TBox/ABox/SWRL）或简单 DSL；容忍模型/用户粘贴的 ``` 围栏
            parsed, style = parse_yaml_any(strip_yaml_fence(body.text))
        elif body.format == "ttl":
            parsed = parse_ttl(body.text)
        else:
            raise HTTPException(400, "format 仅支持 ttl / yaml")
    except ValueError as e:
        raise HTTPException(400, str(e))
    oid = body.ontologyId
    mode = str(getattr(body, "mode", "") or "merge").lower()
    if mode == "replace":
        # 以文件为准重建：先存快照（可通过版本回滚），再清空当前要素，
        # 保证导入结果 = YAML 里的内容，不与存量数据合并
        db.save_version(oid, "import_replace", "按 YAML 重建前自动快照")
        db.exec_many([("DELETE FROM %s WHERE ontology_id=?" % t, (oid,))
                      for _, t in db.SNAPSHOT_TABLES])
    sqls, n_class, n_rel = [], 0, 0
    for c in parsed["classes"]:
        if not db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, c["name"])):
            sqls.append(("INSERT INTO tb_onto_class(ontology_id, name, parent_name, comment, alias, category)"
                         " VALUES(?,?,?,?,?,?)",
                         (oid, c["name"], c.get("parent", ""), c["comment"],
                          c.get("alias", "") or "", c.get("category", "") or "")))
            n_class += 1
    for r in parsed["rels"]:
        if not db.one("SELECT id FROM tb_onto_rel WHERE ontology_id=? AND name=? AND subj_class=? AND obj_class=?",
                      (oid, r["name"], r["subj"], r["obj"])):
            sqls.append(("INSERT INTO tb_onto_rel(ontology_id, name, subj_class, obj_class, cardinality, nullable, inherits_from, comment)"
                         " VALUES(?,?,?,?,?,?,?,?)", (oid, r["name"], r["subj"], r["obj"], r["cardinality"], 1 if r["nullable"] else 0, r["inherits"], r["comment"])))
            n_rel += 1
    # 字段属性
    n_prop = 0
    for p in parsed.get("props") or []:
        if db.one("SELECT id FROM tb_onto_prop WHERE ontology_id=? AND class_name=? AND name=?",
                  (oid, p["class"], p["name"])):
            continue
        cls = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, p["class"]))
        sqls.append(("INSERT INTO tb_onto_prop(ontology_id,class_id,class_name,name,data_type,nullable,"
                     "default_val,enum_values,value_range,is_state_field,comment) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                     (oid, cls["id"] if cls else 0, p["class"], p["name"], p["type"],
                      1 if p["nullable"] else 0, p["default"], p["enum"], p["range"],
                      1 if p["stateField"] else 0, p["comment"])))
        n_prop += 1
    # 状态流转
    n_state = 0
    for s in parsed.get("states") or []:
        if db.one("SELECT id FROM tb_onto_state_transition WHERE ontology_id=? AND class_name=? AND to_state=?",
                  (oid, s["class"], s["to"])):
            continue
        cls = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, s["class"]))
        sqls.append(("INSERT INTO tb_onto_state_transition(ontology_id,class_id,class_name,prop_id,from_state,"
                     "to_state,is_initial,is_terminal,event_def_id,rule_id,guard_expr,created_at)"
                     " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (oid, cls["id"] if cls else 0, s["class"], 0, s["from"], s["to"],
                      1 if s["initial"] else 0, 1 if s["terminal"] else 0, 0, 0, s["guard"], _now())))
        n_state += 1
    # 防呆约束
    n_constraint = 0
    for c in parsed.get("constraints") or []:
        if db.one("SELECT id FROM tb_onto_constraint WHERE ontology_id=? AND name=?", (oid, c["name"])):
            continue
        sqls.append(("INSERT INTO tb_onto_constraint(ontology_id,name,ctype,expr,severity,ok) VALUES(?,?,?,?,?,?)",
                     (oid, c["name"], c["ctype"], c["expr"], c["severity"], 1)))
        n_constraint += 1
    # 推导规则
    n_rule = 0
    for r2 in parsed.get("rules") or []:
        if db.one("SELECT id FROM tb_onto_rule WHERE ontology_id=? AND rule_code=?", (oid, r2["code"])):
            continue
        priority = r2.get("priority") or "P1"
        sqls.append(("INSERT INTO tb_onto_rule(ontology_id,rule_code,name,swrl,priority,severity,enabled,hits,"
                     "description,category,rule_level,bound_step,bound_event,mapping_json) "
                     "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (oid, r2["code"], r2["name"], r2["swrl"], priority, priority,
                      1 if r2["enabled"] else 0, 0,
                      r2.get("description") or "", r2.get("category") or "", r2.get("level") or "",
                      r2.get("boundStep") or "", r2.get("boundEvent") or "",
                      json.dumps(r2.get("mapping") or {}, ensure_ascii=False))))
        n_rule += 1
    # 事件定义
    n_event = 0
    for e in parsed.get("event_defs") or []:
        if db.one("SELECT id FROM tb_onto_event_def WHERE ontology_id=? AND name=?", (oid, e["name"])):
            continue
        sqls.append(("INSERT INTO tb_onto_event_def(ontology_id,event_code,name,class_name,trigger_type,"
                     "time_semantics,payload,description,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (oid, "EV-" + str(n_event + 1), e["name"], e["class"], e["triggerType"],
                      e["timeSemantics"], e["payload"], e["description"], _now(), _now())))
        n_event += 1
    # 事件时间窗
    n_time = 0
    for t in parsed.get("timeline") or []:
        if db.one("SELECT id FROM tb_onto_temporal WHERE ontology_id=? AND name=?", (oid, t["name"])):
            continue
        sqls.append(("INSERT INTO tb_onto_temporal(ontology_id,name,ttype,rel,owner,pos,width) VALUES(?,?,?,?,?,?,?)",
                     (oid, t["name"], t["ttype"], t["rel"], t["owner"], t["pos"], t["width"])))
        n_time += 1
    # 测试个体
    n_ind = 0
    for x in parsed.get("individuals") or []:
        if db.one("SELECT id FROM tb_onto_individual WHERE ontology_id=? AND iri=?", (oid, x["iri"])):
            continue
        sqls.append(("INSERT INTO tb_onto_individual(ontology_id,iri,type_name,props,check_result,note) VALUES(?,?,?,?,?,?)",
                     (oid, x["iri"], x["type"], x["props"], "待校验", x["note"])))
        n_ind += 1
    # 业务流程（Process / ProcessStep 实例）
    n_proc = n_step = 0
    for p in parsed.get("processes") or []:
        if db.one("SELECT id FROM tb_onto_process WHERE ontology_id=? AND code=?", (oid, p["code"])):
            continue
        db.run("INSERT INTO tb_onto_process(ontology_id,code,name,comment,step_count) VALUES(?,?,?,?,?)",
               (oid, p["code"], p["name"], p["comment"], len(p["steps"])))
        row = db.one("SELECT id FROM tb_onto_process WHERE ontology_id=? AND code=?", (oid, p["code"]))
        pid = (row or {}).get("id")
        if not pid:
            continue
        n_proc += 1
        for s in p["steps"]:
            db.run("INSERT INTO tb_onto_process_step(ontology_id,process_id,step_no,code,name,actor,input,output,class_name,description,"
                   "purpose,entity_map,prop_map,rule_refs,entity_refs) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (oid, pid, s["no"], s["code"], s["name"], s["actor"], s["input"], s["output"],
                    s["class_name"], s["description"], s.get("purpose") or "",
                    json.dumps(s.get("entity_mapping") or [], ensure_ascii=False),
                    json.dumps(s.get("property_mapping") or [], ensure_ascii=False),
                    json.dumps(s.get("rule_refs") or [], ensure_ascii=False),
                    json.dumps(s.get("entity_refs") or [], ensure_ascii=False)))
            n_step += 1
    # 事件定义：文件未直接给出时，按业务流程的步骤生成（一步一事件）
    if n_event == 0 and (parsed.get("processes") or []):
        seq = 0
        base = int((db.one("SELECT COUNT(*) AS c FROM tb_onto_event_def WHERE ontology_id=?", (oid,)) or {}).get("c") or 0)
        for p in parsed.get("processes") or []:
            for s in p["steps"]:
                seq += 1
                name = (s["name"] or ("步骤 %d" % seq)) + "事件"
                if db.one("SELECT id FROM tb_onto_event_def WHERE ontology_id=? AND name=?", (oid, name)):
                    continue
                desc = "流程「%s」第 %s 步" % (p["name"], s["no"] or seq)
                if s.get("purpose"):
                    desc += " · 目的 " + s["purpose"]
                if s["actor"]:
                    desc += " · 参与方 " + s["actor"]
                if s["input"] or s["output"]:
                    desc += " · 输入 %s → 输出 %s" % (s["input"] or "—", s["output"] or "—")
                payload = {
                    "stepNo": s["no"], "actor": s["actor"],
                    "input": s["input"], "output": s["output"],
                    "purpose": s.get("purpose") or "",
                    "rules": s.get("rule_refs") or [],
                    "entities": [e["entity"] for e in (s.get("entity_mapping") or [])],
                }
                db.run("INSERT INTO tb_onto_event_def(ontology_id,event_code,name,class_name,trigger_type,"
                       "time_semantics,payload,trigger_props,cond_expr,time_field,description,created_at,updated_at) "
                       "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (oid, "EV-%d" % (base + seq), name,
                        s["class_name"] or "", "状态迁移", "Instant",
                        json.dumps(payload, ensure_ascii=False),
                        "[]", "", "", desc, _now(), _now()))
                n_event += 1
    # 物理映射
    n_map = 0
    for m in parsed.get("mappings") or []:
        if db.one("SELECT id FROM tb_onto_mapping WHERE ontology_id=? AND onto_type=? AND kind=?",
                  (oid, m["ontoType"], m["kind"])):
            continue
        sqls.append(("INSERT INTO tb_onto_mapping(ontology_id, onto_type, physical_type, kind) VALUES(?,?,?,?)",
                     (oid, m["ontoType"], m["physicalType"], m["kind"])))
        n_map += 1
    db.exec_many(sqls)
    db.save_version(oid, "import",
                    f"导入{body.format}（{'按文件重建' if mode == 'replace' else '同名跳过合并'}）："
                    f"{n_class} 类 / {n_rel} 关系 / {n_prop} 字段 / {n_state} 状态 / "
                    f"{n_constraint} 约束 / {n_rule} 规则 / {n_event} 事件 / {n_time} 时间窗 / {n_ind} 个体 / "
                    f"{n_proc} 流程（{n_step} 步） / {n_map} 映射")
    return {"classes": n_class, "rels": n_rel, "props": n_prop, "states": n_state,
            "constraints": n_constraint, "rules": n_rule, "event_defs": n_event,
            "timeline": n_time, "individuals": n_ind, "processes": n_proc,
            "process_steps": n_step, "mappings": n_map, "mode": mode,
            "style": style, "stats": parsed.get("stats") or {},
            "issues": check_ontology(oid)}


def onto_processes(oid: int) -> list:
    """本体的业务流程及其步骤（YAML 导入的 Process / ProcessStep）。"""
    procs = db.rows("SELECT * FROM tb_onto_process WHERE ontology_id=? ORDER BY id", (oid,))
    steps = db.rows("SELECT * FROM tb_onto_process_step WHERE ontology_id=? ORDER BY step_no, id", (oid,))
    for p in procs:
        p["steps"] = [s for s in steps if s["process_id"] == p["id"]]
    return procs


def export_onto(oid: int, format: str = "ttl") -> dict:
    if format not in ("ttl", "yaml"):
        raise HTTPException(400, "format 仅支持 ttl / yaml")
    data = {
        "classes": db.rows("SELECT * FROM tb_onto_class WHERE ontology_id=? ORDER BY id", (oid,)),
        "rels": db.rows("SELECT * FROM tb_onto_rel WHERE ontology_id=? ORDER BY id", (oid,)),
        "props": db.rows("SELECT * FROM tb_onto_prop WHERE ontology_id=? ORDER BY class_name, id", (oid,)),
        "states": db.rows("SELECT * FROM tb_onto_state_transition WHERE ontology_id=? ORDER BY id", (oid,)),
        "constraints": db.rows("SELECT * FROM tb_onto_constraint WHERE ontology_id=? ORDER BY id", (oid,)),
        "rules": db.rows("SELECT * FROM tb_onto_rule WHERE ontology_id=? ORDER BY id", (oid,)),
        "event_defs": db.rows("SELECT * FROM tb_onto_event_def WHERE ontology_id=? ORDER BY id", (oid,)),
        "timeline": db.rows("SELECT * FROM tb_onto_temporal WHERE ontology_id=? ORDER BY pos, id", (oid,)),
        "individuals": db.rows("SELECT * FROM tb_onto_individual WHERE ontology_id=? ORDER BY id", (oid,)),
        "mappings": db.rows("SELECT * FROM tb_onto_mapping WHERE ontology_id=? ORDER BY id", (oid,)),
    }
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
    # 统一级别命名：OWL/Foundry 检查使用 warning，平台其它检查使用 warn，前端按 warn 统计
    for it in issues:
        if it.get("level") == "warning":
            it["level"] = "warn"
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


def _ds_graph_id(ds: int) -> int:
    """取数据源对应的图谱 id（graph-ref / builtin-demo 指向真实图谱）"""
    src = db.one("SELECT * FROM tb_data_source WHERE id=?", (ds,))
    if not src:
        raise HTTPException(404, "数据源不存在")
    if src["type"] == "builtin-demo":
        return _demo_graph_id()
    cfg = json.loads(src["config"] or "{}")
    gid = cfg.get("graphId") or cfg.get("graph_id")
    if not gid:
        raise HTTPException(400, "该数据源未绑定图谱，无法修改数据节点")
    return int(gid)


def update_graph_node(ds: int, nid: int, props: dict = None, name: str = "") -> dict:
    """修改图数据节点（本体图谱里的数据节点）。

    图模块只允许编辑它自己创建的图谱，本体模块创建的图谱（source_module=ontology）
    必须从这里改；改动会同时写图侧版本快照（tb_graph_version）与本体审计日志。
    """
    gid = _ds_graph_id(ds)
    from psycopg2.extras import RealDictCursor
    with pg_connect(GRAPH_DSN) as con:
        with con.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, entity_id, name, props FROM tb_graph_node WHERE id=%s AND graph_id=%s", (nid, gid))
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "节点不存在或不属于该图谱")
            old = row.get("props") or {}
            if isinstance(old, str):
                try:
                    old = json.loads(old)
                except Exception:
                    old = {}
            if not isinstance(old, dict):
                old = {}
            new_props = dict(old)
            for k, v in (props or {}).items():
                new_props[k] = v
            new_name = (name or row.get("name") or "").strip()
            cur.execute("UPDATE tb_graph_node SET name=%s, props=%s WHERE id=%s AND graph_id=%s",
                        (new_name, json.dumps(new_props, ensure_ascii=False), nid, gid))
            changed = [k for k in (props or {}) if str(old.get(k)) != str(new_props.get(k))]
            detail = "、".join("%s %s→%s" % (k, old.get(k), new_props.get(k)) for k in changed) or "无字段变化"
            # 图侧版本快照：与图模块 save_version 同构，便于图谱模块回滚
            cur.execute("SELECT MAX(version_no) m FROM tb_graph_version WHERE graph_id=%s", (gid,))
            no = ((cur.fetchone() or {}).get("m") or 0) + 1
            snap = {}
            for key, sql in (("entities", "SELECT * FROM tb_graph_entity WHERE graph_id=%s"),
                             ("nodes", "SELECT * FROM tb_graph_node WHERE graph_id=%s"),
                             ("edges", "SELECT * FROM tb_graph_edge WHERE graph_id=%s")):
                cur.execute(sql, (gid,))
                snap[key] = [dict(r) for r in cur.fetchall()]
            cur.execute("INSERT INTO tb_graph_version(graph_id, version_no, op, note, snapshot) "
                        "VALUES(%s,%s,%s,%s,%s)",
                        (gid, no, "update_node", "%s · %s" % (new_name, detail),
                         json.dumps(snap, ensure_ascii=False, default=str)))
            cur.execute("SELECT version FROM tb_graph WHERE id=%s", (gid,))
            g = cur.fetchone() or {}
            try:
                nv = int(str(g.get("version") or "v1").lstrip("v")) + 1
            except Exception:
                nv = 2
            cur.execute("UPDATE tb_graph SET version=%s WHERE id=%s", ("v%d" % nv, gid))
        con.commit()
    db.audit("node", nid, new_name, "update_node", "图 #%s · %s · v%s" % (gid, detail, no))
    return {"id": nid, "name": new_name, "props": new_props, "graphId": gid, "version": "v%d" % nv}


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
    raw_nodes, raw_edges = list(data.get("nodes") or []), list(data.get("edges") or [])
    if node_types:
        data["nodes"] = [n for n in raw_nodes if n.get("type") in node_types]
    if edge_types:
        data["edges"] = [e for e in raw_edges if e.get("type") in edge_types]
    # 过滤后为空时给出可诊断的说明，避免前端只显示笼统的「没有图数据」
    if raw_nodes and not data["nodes"]:
        avail = sorted({str(n.get("type") or "") for n in raw_nodes})
        data["mappedTypes"] = sorted(node_types)
        data["availableTypes"] = avail
        data["message"] = "数据源「%s」缺少本体映射的节点类型（%s），该数据源实际类型：%s" % (
            data.get("source") or ("#" + str(ds)),
            "、".join(sorted(node_types)) or "未配置",
            "、".join(avail[:8]) or "无")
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
    """首次访问某本体时植入 11 模块示例数据；之后全部读数据库真实数据。

    仅对「首次访问时已有业务对象」的本体植入示例（演示用本体），
    每个本体最多植入一次（审计标记 v2_seed 落库），避免新建的空白本体
    被 Customer / Assessment 等示例约束与规则污染，也避免用户清空后被反复回填。
    """
    if db.one("SELECT id FROM tb_audit_log WHERE target_id=? AND op='v2_seed' LIMIT 1", (oid,)):
        return
    # 通过导入（TBox/ABox/SWRL）获得的要素是真实建模结果，不能再混入演示用示例约束
    if db.one("SELECT id FROM tb_audit_log WHERE target_id=? AND op='import' LIMIT 1", (oid,)):
        db.audit("ontology", oid, "", "v2_seed", "已导入本体，跳过示例植入")
        return
    has_classes = bool(db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? LIMIT 1", (oid,)))
    db.audit("ontology", oid, "", "v2_seed",
             "示例要素植入" if has_classes else "空本体跳过示例植入")
    if not has_classes:
        return
    if not db.one("SELECT id FROM tb_onto_constraint WHERE ontology_id=? LIMIT 1", (oid,)):
        for row in DEFAULT_CONSTRAINTS:
            db.run("INSERT INTO tb_onto_constraint(ontology_id,name,ctype,expr,severity,ok) VALUES(?,?,?,?,?,?)", (oid,) + row)
    if not db.one("SELECT id FROM tb_onto_rule WHERE ontology_id=? LIMIT 1", (oid,)):
        for row in DEFAULT_RULES:
            code, name, swrl, severity, enabled, hits = row
            priority = severity if severity in ("P0", "P1", "P2") else "P1"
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
    db.audit("reason", oid, reasoner, "run_reason",
             "一致性=%s · 推断 %d 条 · 命中 %d 条规则" % ("通过" if consistent else "未通过", len(uniq), len(rule_hits)))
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
    db.audit("constraint", oid, "SHACL 校验", "validate_constraints",
             "%d 违规 / %d 警告 · 共 %d 条约束" % (len(violations), len(warnings), len(cs)))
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
    sev = (getattr(body, "severity", "") or body.priority or "P1").strip()[:8] or "P1"
    db.run("INSERT INTO tb_onto_rule(ontology_id,rule_code,name,swrl,priority,severity,enabled,hits,"
           "trigger_event_id,action_json,valid_interval_id,description,category,rule_level,"
           "bound_step,bound_event,mapping_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
           (oid, code, body.name or "", body.swrl or "", sev, sev,
            1 if body.enabled else 0, int(body.hits or 0), body.trigger_event_id or 0,
            body.action_json or "{}", body.valid_interval_id or 0,
            body.description or "", body.category or "", body.rule_level or "",
            body.bound_step or "", body.bound_event or "", body.mapping_json or "{}"))
    _event(oid, "RuleCreated", "规则变更", "新建规则 " + code.upper(), code, "info")
    db.audit("rule", oid, code, "create_rule", (body.name or "") + " · " + (body.swrl or "")[:160])
    return rule_list(oid)


def rule_update(oid, rid, body):
    row = db.one("SELECT * FROM tb_onto_rule WHERE id=? AND ontology_id=?", (rid, oid))
    if not row:
        raise HTTPException(404, "规则不存在")
    enabled = 1 if body.enabled else 0
    sev = (getattr(body, "severity", "") or body.priority or row.get("priority") or "P1").strip()[:8] or "P1"
    db.run("UPDATE tb_onto_rule SET name=?, swrl=?, priority=?, severity=?, enabled=?, hits=?, "
           "trigger_event_id=?, action_json=?, valid_interval_id=?, description=?, category=?, "
           "rule_level=?, bound_step=?, bound_event=?, mapping_json=?, updated_at=? WHERE id=?",
           (body.name if body.name is not None else row["name"],
            body.swrl if body.swrl is not None else row["swrl"],
            sev, sev, enabled,
            int(body.hits if body.hits is not None else (row["hits"] or 0)),
            body.trigger_event_id if body.trigger_event_id is not None else (row.get("trigger_event_id") or 0),
            body.action_json if body.action_json else (row.get("action_json") or "{}"),
            body.valid_interval_id if body.valid_interval_id is not None else (row.get("valid_interval_id") or 0),
            body.description if body.description is not None else (row.get("description") or ""),
            body.category if body.category is not None else (row.get("category") or ""),
            body.rule_level if body.rule_level is not None else (row.get("rule_level") or ""),
            body.bound_step if body.bound_step is not None else (row.get("bound_step") or ""),
            body.bound_event if body.bound_event is not None else (row.get("bound_event") or ""),
            body.mapping_json if body.mapping_json else (row.get("mapping_json") or "{}"),
            _now(), rid))
    if enabled != row["enabled"]:
        _event(oid, "RuleToggled", "规则变更",
               ("启用" if enabled else "停用") + "规则 " + (row["rule_code"] or str(rid)).upper(),
               row["rule_code"] or "", "ok" if enabled else "warn")
    db.audit("rule", oid, row.get("rule_code") or str(rid), "update_rule",
             (body.name or row.get("name") or "") + (" · " + ("启用" if enabled else "停用")))
    return db.one("SELECT * FROM tb_onto_rule WHERE id=?", (rid,))


def rule_delete(oid, rid):
    row = db.one("SELECT * FROM tb_onto_rule WHERE id=? AND ontology_id=?", (rid, oid))
    if not row:
        raise HTTPException(404, "规则不存在")
    _event(oid, "RuleDeleted", "规则变更", "删除规则 " + (row["rule_code"] or str(rid)).upper(),
           row["rule_code"] or "", "warn")
    db.audit("rule", oid, row.get("rule_code") or str(rid), "delete_rule", row.get("name") or "")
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


def _individual_prop_keys(raw):
    """解析个体属性：兼容 JSON 对象与 `k=v · k2=v2` 两种写法，只取键名"""
    raw = (raw or "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return [str(k) for k in data.keys()]
    except Exception:
        pass
    return re.findall(r"([A-Za-z_][\w:]*)\s*[=:]", raw)


def individual_check(oid):
    items = individual_list(oid)
    class_names = {c["name"] for c in db.rows("SELECT name FROM tb_onto_class WHERE ontology_id=?", (oid,))}
    rel_names = {r["name"] for r in db.rows("SELECT name FROM tb_onto_rel WHERE ontology_id=?", (oid,))}
    # 数据属性以本体字段定义（tb_onto_prop）为准，不再写死示例字段
    data_props = {r["name"] for r in db.rows("SELECT name FROM tb_onto_prop WHERE ontology_id=?", (oid,))}
    results, violations = [], []
    for n in items:
        result, reason = "一致", ""
        if n["type_name"] and n["type_name"] not in class_names:
            result, reason = "不一致", "TBox 中未定义类型 " + n["type_name"]
        else:
            for p in _individual_prop_keys(n["props"]):
                if p not in rel_names and p not in data_props:
                    result, reason = "待校验", "属性 " + p + " 未在字段定义中登记 / 缺少值域"
                    break
        db.run("UPDATE tb_onto_individual SET check_result=? WHERE id=?", (result, n["id"]))
        row = {**n, "check_result": result, "reason": reason}
        results.append(row)
        if result != "一致":
            violations.append({"individual": n["iri"] or ("#" + str(n["id"])),
                               "type": n["type_name"] or "未分类",
                               "severity": "Violation" if result == "不一致" else "Warning",
                               "reason": reason})
    consistent = sum(1 for x in results if x["check_result"] == "一致")
    pending = len(results) - consistent
    sample = "；".join("%s（%s）" % (v["individual"], v["reason"]) for v in violations[:2])
    summary = "检查 %d 个个体：%d 个一致 / %d 个待处理" % (len(results), consistent, pending)
    if sample:
        summary += "；" + sample
    _event(oid, "InstanceChecked", "实例检测",
           "实例检测：%d 个一致 / %d 个待校验" % (consistent, pending),
           severity="ok" if not violations else "warn")
    db.audit("individual", oid, "实例检测", "check_individuals",
             "%d 个个体 · %d 一致 / %d 待处理（已回写校验结果）" % (len(results), consistent, pending))
    return {"total": len(results), "consistent": consistent, "pending": pending,
            "violations": violations, "summary": summary, "results": results}


# ---------- 时间 / 版本模块 ----------
def timeline(oid, limit=500):
    _ensure_v2_seed(oid)
    try:
        limit = max(1, min(5000, int(limit or 500)))
    except (TypeError, ValueError):
        limit = 500
    return db.rows("SELECT * FROM tb_onto_temporal WHERE ontology_id=? ORDER BY pos LIMIT ?", (oid, limit))


def _find_version(oid, vid=0):
    v = None
    if vid:
        v = db.one("SELECT * FROM tb_onto_version WHERE ontology_id=? AND "
                   "(CAST(id AS TEXT)=? OR 'v'||CAST(version_no AS TEXT)=?) LIMIT 1",
                   (oid, str(vid), str(vid)))
    if not v:
        v = db.one("SELECT * FROM tb_onto_version WHERE ontology_id=? ORDER BY id DESC LIMIT 1", (oid,))
    if not v:
        raise HTTPException(404, "尚未发布版本")
    return v


def version_commit(oid, body):
    """版本快照已取消：日常编辑不产生版本记录，只保留发布后的唯一版本。"""
    _ensure_v2_seed(oid)
    return {"version": "", "env": "", "state": "", "versions": version_list(oid)}


def version_release(oid, vid=0):
    """发布当前建模状态：覆盖唯一的「已发布」版本，不生成版本号。"""
    _ensure_v2_seed(oid)
    snap = json.dumps(db.snapshot(oid), ensure_ascii=False, default=str)
    note = "发布当前建模状态"
    db.run("DELETE FROM tb_onto_version WHERE ontology_id=?", (oid,))
    db.run("INSERT INTO tb_onto_version(ontology_id,version_no,op,note,snapshot,created_at,label,env,state,commit_note) "
           "VALUES(?,?,?,?,?,?,?,?,?,?)",
           (oid, 1, "release", note, snap, _now(), "", "生产环境", "已发布", note))
    db.run("UPDATE tb_ontology SET version='已发布' WHERE id=?", (oid,))
    _event(oid, "VersionReleased", "版本事件", "发布当前建模状态 → 生产环境", severity="ok")
    db.audit("version", oid, "已发布", "release_version", "覆盖唯一发布版本")
    return {"version": "已发布", "env": "生产环境", "state": "已发布", "versions": version_list(oid)}


def version_rollback(oid, vid=0):
    v = _find_version(oid, vid)
    snap = json.loads(v["snapshot"] or "{}")
    restored = 0
    # 只要快照里带了任意一类要素就执行回滚（旧快照仅含 classes，也仍然兼容）
    if snap.get("classes") is not None or any(snap.get(k) for k in (
            "props", "rels", "states", "constraints", "rules",
            "eventDefs", "timeline", "mappings", "individuals")):
        restored = db.restore_snapshot(oid, snap)
    db.run("UPDATE tb_onto_version SET state='已发布', env='生产环境' WHERE id=?", (v["id"],))
    _event(oid, "VersionRolledBack", "版本事件", "恢复到已发布版本", severity="warn")
    db.audit("version", oid, "已发布", "rollback_version", "恢复 %d 项要素" % restored)
    return {"version": "已发布", "restored": restored, "state": "已发布"}


# 差异对比：快照 key → (中文名, 稳定标识)；id/时间戳不参与相等比较
_DIFF_SECTIONS = (
    ("classes", "类", lambda x: x.get("name") or ""),
    ("props", "属性", lambda x: "%s.%s" % (x.get("class_name") or "", x.get("name") or "")),
    ("rels", "关系", lambda x: x.get("name") or ""),
    ("states", "状态流转", lambda x: "%s:%s→%s" % (
        x.get("class_name") or "", x.get("from_state") or "", x.get("to_state") or "")),
    ("constraints", "约束", lambda x: x.get("name") or ""),
    ("rules", "规则", lambda x: x.get("rule_code") or x.get("name") or ""),
    ("eventDefs", "事件", lambda x: x.get("name") or ""),
    ("timeline", "时间窗", lambda x: x.get("name") or ""),
    ("mappings", "映射", lambda x: "%s→%s" % (x.get("onto_type") or "", x.get("physical_type") or "")),
    ("individuals", "个体", lambda x: x.get("iri") or ""),
)
_VOLATILE_COLS = ("id", "ontology_id", "created_at", "updated_at")


def version_diff(oid, vid):
    v = _find_version(oid, vid)
    label = "已发布"
    old, cur = json.loads(v["snapshot"] or "{}"), db.snapshot(oid)
    diff = []
    for section, name, keyfn in _DIFF_SECTIONS:
        a_list = old.get(section) or []
        b_list = cur.get(section) or []
        # 旧快照未包含该类要素时跳过，避免整类被误报为新增
        if not a_list and not b_list:
            continue
        a = {keyfn(x): x for x in a_list}
        b = {keyfn(x): x for x in b_list}
        for k in sorted(set(b) - set(a)):
            diff.append("+ %s %s" % (name, k))
        for k in sorted(set(a) - set(b)):
            diff.append("- %s %s" % (name, k))
        for k in sorted(set(a) & set(b)):
            x = {kk: vv for kk, vv in a[k].items() if kk not in _VOLATILE_COLS}
            y = {kk: vv for kk, vv in b[k].items() if kk not in _VOLATILE_COLS}
            if x != y:
                diff.append("~ %s %s" % (name, k))
    # 仅当旧快照本身没有任何要素（历史遗留空快照）时，才用备注兜底说明；
    # 否则差异为空就表示与已发布版本一致，不能再把发布备注当成变更项。
    if not diff and not any(old.get(s) for s, _, _ in _DIFF_SECTIONS) and (v.get("commit_note") or ""):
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
        db.run("INSERT INTO tb_onto_stage(ontology_id,stage_key,name,description,deliverables,status,sort_order,artifacts_json,gate_json,updated_at) "
               "VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(ontology_id,stage_key) DO UPDATE SET "
               "name=excluded.name, description=excluded.description, deliverables=excluded.deliverables, "
               "status=excluded.status, sort_order=excluded.sort_order, artifacts_json=excluded.artifacts_json, "
               "gate_json=excluded.gate_json, updated_at=excluded.updated_at",
               (oid, s.stage_key, s.name or "", s.description or "", s.deliverables or "",
                s.status or "未开始", i, s.artifacts_json or "{}", s.gate_json or "{}", _now()))
    db.audit("stage", oid, "process", "save_stages", "%d 个阶段" % len(body.stages))
    return stage_list(oid)


# ---------- 阶段结构化产物：独立数据属性 / 状态迁移 / 事件定义 ----------
def _jload(s, default):
    try:
        return json.loads(s) if s else default
    except Exception:
        return default


def prop_list(oid, class_name=""):
    sql, args = "SELECT * FROM tb_onto_prop WHERE ontology_id=?", [oid]
    if class_name:
        sql += " AND class_name=?"
        args.append(class_name)
    return db.rows(sql + " ORDER BY class_name, id", tuple(args))


def prop_add(oid, body):
    if not (body.name or "").strip():
        raise HTTPException(400, "属性名不能为空")
    row = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, body.className))
    pid = db.run(
        "INSERT INTO tb_onto_prop(ontology_id,class_id,class_name,name,data_type,nullable,default_val,"
        "enum_values,value_range,is_state_field,comment,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (oid, row["id"] if row else 0, body.className or "", body.name.strip(), body.dataType or "xsd:string",
         1 if body.nullable else 0, body.defaultVal or "", body.enumValues or "", body.valueRange or "",
         1 if body.isStateField else 0, body.comment or "", _now(), _now()))
    db.audit("ontology", oid, body.name.strip(), "create_prop", body.className or "")
    return db.one("SELECT * FROM tb_onto_prop WHERE id=?", (pid,))


def prop_update(oid, pid, body):
    row = db.one("SELECT * FROM tb_onto_prop WHERE id=? AND ontology_id=?", (pid, oid))
    if not row:
        raise HTTPException(404, "属性不存在")
    cls = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, body.className))
    db.run("UPDATE tb_onto_prop SET class_id=?,class_name=?,name=?,data_type=?,nullable=?,default_val=?,"
           "enum_values=?,value_range=?,is_state_field=?,comment=?,updated_at=? WHERE id=?",
           (cls["id"] if cls else 0, body.className or row["class_name"], body.name or row["name"],
            body.dataType or row["data_type"], 1 if body.nullable else 0, body.defaultVal or "",
            body.enumValues or "", body.valueRange or "", 1 if body.isStateField else 0,
            body.comment or "", _now(), pid))
    db.audit("ontology", oid, body.name or row["name"], "update_prop",
             "%s · %s" % (body.className or row["class_name"], body.dataType or row["data_type"]))
    return db.one("SELECT * FROM tb_onto_prop WHERE id=?", (pid,))


def prop_delete(oid, pid):
    row = db.one("SELECT * FROM tb_onto_prop WHERE id=? AND ontology_id=?", (pid, oid))
    if not row:
        raise HTTPException(404, "属性不存在")
    db.run("DELETE FROM tb_onto_prop WHERE id=?", (pid,))
    db.audit("ontology", oid, row["name"], "delete_prop", row["class_name"] or "")
    return {"deleted": pid}


def state_list(oid, class_name=""):
    sql, args = "SELECT * FROM tb_onto_state_transition WHERE ontology_id=?", [oid]
    if class_name:
        sql += " AND class_name=?"
        args.append(class_name)
    return db.rows(sql + " ORDER BY class_name, id", tuple(args))


def state_add(oid, body):
    if not (body.toState or "").strip():
        raise HTTPException(400, "目标状态不能为空")
    cls = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, body.className))
    sid = db.run(
        "INSERT INTO tb_onto_state_transition(ontology_id,class_id,class_name,prop_id,from_state,to_state,"
        "is_initial,is_terminal,event_def_id,rule_id,guard_expr,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (oid, cls["id"] if cls else 0, body.className or "", body.propId or 0, body.fromState or "",
         body.toState.strip(), 1 if body.isInitial else 0, 1 if body.isTerminal else 0,
         body.eventDefId or 0, body.ruleId or 0, body.guardExpr or "", _now()))
    db.audit("state", oid, (body.className or "") + ":" + (body.toState or ""), "create_state",
             "%s → %s · %s" % (body.fromState or "初始", body.toState.strip(), body.guardExpr or ""))
    return db.one("SELECT * FROM tb_onto_state_transition WHERE id=?", (sid,))


def state_delete(oid, sid):
    row = db.one("SELECT * FROM tb_onto_state_transition WHERE id=? AND ontology_id=?", (sid, oid))
    if not row:
        raise HTTPException(404, "状态迁移不存在")
    db.run("DELETE FROM tb_onto_state_transition WHERE id=?", (sid,))
    db.audit("state", oid, (row.get("class_name") or "") + ":" + (row.get("to_state") or ""), "delete_state",
             "%s → %s" % (row.get("from_state") or "初始", row.get("to_state") or ""))
    return {"deleted": sid}


def event_def_list(oid):
    return db.rows("SELECT * FROM tb_onto_event_def WHERE ontology_id=? ORDER BY id", (oid,))


def _event_legacy_mapping(body):
    """多图节点映射的第一个节点回写到旧的单节点字段，保证旧读取路径一致。"""
    graph, entity, prop = body.graphNode or "", body.entityName or "", body.propMap or "[]"
    try:
        arr = json.loads(body.nodeMap or "[]")
    except (TypeError, ValueError):
        arr = []
    first = arr[0] if isinstance(arr, list) and arr and isinstance(arr[0], dict) else {}
    if first:
        graph = str(first.get("graphNode") or graph or "")
        entity = str(first.get("entityName") or entity or "")
        props = first.get("props") or []
        if isinstance(props, list) and props:
            pairs = [{"eventProp": str(p.get("eventProp") or ""), "entityProp": str(p.get("entityProp") or "")}
                     for p in props if isinstance(p, dict) and (p.get("eventProp") or p.get("entityProp"))]
            prop = json.dumps(pairs, ensure_ascii=False)
    return graph, entity, prop


def event_def_add(oid, body):
    if not (body.name or "").strip():
        raise HTTPException(400, "事件定义名称不能为空")
    code = (body.eventCode or "").strip() or ("ev" + datetime.now().strftime("%Y%m%d%H%M%S%f"))
    graph, entity, prop = _event_legacy_mapping(body)
    eid = db.run(
        "INSERT INTO tb_onto_event_def(ontology_id,event_code,name,class_name,trigger_type,time_semantics,"
        "payload,trigger_props,cond_expr,time_field,graph_node,entity_name,prop_map,node_map,description,created_at,updated_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (oid, code, body.name.strip(), body.className or "", body.triggerType or "属性变更",
         body.timeSemantics or "Instant", body.payload or "[]", body.triggerProps or "[]",
         body.condExpr or "", body.timeField or "", graph, entity,
         prop, body.nodeMap or "[]", body.description or "", _now(), _now()))
    db.audit("ontology", oid, body.name.strip(), "create_event_def", code)
    return db.one("SELECT * FROM tb_onto_event_def WHERE id=?", (eid,))


def event_def_update(oid, eid, body):
    """修改事件定义（事件名 / 关联对象 / 触发字段与条件 / 生效时间字段）"""
    row = db.one("SELECT * FROM tb_onto_event_def WHERE id=? AND ontology_id=?", (eid, oid))
    if not row:
        raise HTTPException(404, "事件定义不存在")
    if not (body.name or "").strip():
        raise HTTPException(400, "事件定义名称不能为空")
    graph, entity, prop = _event_legacy_mapping(body)
    db.run(
        "UPDATE tb_onto_event_def SET name=?,class_name=?,trigger_type=?,time_semantics=?,"
        "payload=?,trigger_props=?,cond_expr=?,time_field=?,graph_node=?,entity_name=?,prop_map=?,node_map=?,description=?,updated_at=?"
        " WHERE id=? AND ontology_id=?",
        (body.name.strip(), body.className or "", body.triggerType or "属性变更",
         body.timeSemantics or "Instant", body.payload or "[]", body.triggerProps or "[]",
         body.condExpr or "", body.timeField or "", graph, entity,
         prop, body.nodeMap or "[]", body.description or "", _now(), eid, oid))
    db.audit("event_def", oid, body.name.strip(), "update_event_def", row.get("event_code") or str(eid))
    return db.one("SELECT * FROM tb_onto_event_def WHERE id=?", (eid,))


def event_def_delete(oid, eid):
    row = db.one("SELECT * FROM tb_onto_event_def WHERE id=? AND ontology_id=?", (eid, oid))
    if not row:
        raise HTTPException(404, "事件定义不存在")
    db.run("DELETE FROM tb_onto_event_def WHERE id=?", (eid,))
    db.audit("event_def", oid, row.get("name") or "", "delete_event_def", row.get("event_code") or "")
    return {"deleted": eid}


def stage_overview(oid):
    """阶段列表 + 实时门禁结果（门禁缓存同时落库到 gate_json）。"""
    stages = stage_list(oid)
    gates = stage_gate(oid)
    return [dict(s, gate=gates.get(s["stage_key"], {})) for s in stages]


def stage_gate(oid, key=None):
    stages = stage_list(oid)
    classes = db.rows("SELECT name,parent_name FROM tb_onto_class WHERE ontology_id=?", (oid,))
    props = prop_list(oid)
    states = state_list(oid)
    event_defs = event_def_list(oid)
    rules = rule_list(oid)
    issues = check_ontology(oid)
    errors = [i for i in issues if i.get("level") == "error" or i.get("severity") == "error"]
    gates = {}
    for idx, s in enumerate(stages):
        k = s["stage_key"]
        art = _jload(s.get("artifacts_json"), {})
        detail, passed = "", False
        if k == "domain_analysis":
            confirmed = art.get("confirmed") or art.get("terms") or []
            if isinstance(confirmed, dict):
                confirmed = sum((v for v in confirmed.values() if isinstance(v, list)), [])
            passed = len(confirmed) >= 1
            detail = "确认候选 %d 项（需 ≥1）" % len(confirmed)
        elif k == "concept_modeling":
            passed = len(classes) > 0 and not errors
            detail = "%d 类 / %d 属性 / %d 状态迁移 · %d 错误" % (len(classes), len(props), len(states), len(errors))
        elif k == "formal_impl":
            try:
                export_onto(oid, "ttl")
                from app.common.owl_architecture_checker import check as owl_checker
                owl = owl_checker(oid, persist=False)
                n = int(owl.get("errors") or 0)
                passed = n == 0
                detail = "OWL 架构检查 errors=%d" % n
            except Exception as e:
                detail = "TTL / OWL 检查失败：%s" % e
        elif k == "rules_functions":
            conflicts = rule_check(oid).get("conflicts") or []
            passed = len(rules) > 0 and not conflicts
            detail = "%d 规则 / %d 事件定义 · %d 冲突" % (len(rules), len(event_defs), len(conflicts))
        elif k == "reasoning_verify":
            individuals = individual_list(oid)
            passed = not errors and len(individuals) > 0
            detail = "%d 个体 · %d 一致性错误" % (len(individuals), len(errors))
        elif k == "version_release":
            versions = db.rows("SELECT id FROM tb_onto_version WHERE ontology_id=?", (oid,))
            passed = len(versions) > 0
            detail = "%d 个版本快照" % len(versions)
        else:
            ds = db.rows("SELECT id FROM tb_data_source")
            maps = db.rows("SELECT id FROM tb_onto_mapping WHERE ontology_id=?", (oid,))
            passed = bool(ds and maps)
            detail = "%d 数据源 / %d 映射" % (len(ds), len(maps))
        gates[k] = {"stage": k, "order": idx, "passed": passed, "detail": detail}
        db.run("UPDATE tb_onto_stage SET gate_json=? WHERE id=?",
               (json.dumps(gates[k], ensure_ascii=False), s["id"]))
    return gates if not key else gates.get(key, {})


def _parse_relation_hint(hint):
    m = re.match(r"^\s*(.+?)\s*[—\-]\s*(.+?)\s*→\s*(.+?)\s*$", hint)
    if m:
        return m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
    m = re.match(r"^\s*(.+?)\s*↔\s*(.+?)\s*", hint)
    if m:
        return m.group(1).strip(), "关联", m.group(2).strip()
    return None


def stage_apply(oid, key):
    """把上一阶段结构化产物一键带入当前阶段，真实写入底层表。"""
    stages = {s["stage_key"]: s for s in stage_list(oid)}
    s = stages.get(key)
    if not s:
        raise HTTPException(404, "阶段不存在")
    art = _jload(s.get("artifacts_json"), {})
    created = {"classes": 0, "props": 0, "rels": 0, "states": 0, "eventDefs": 0}
    if key == "domain_analysis":
        confirmed = art.get("confirmed") or {}
        if not isinstance(confirmed, dict):
            confirmed = {"classes": confirmed if isinstance(confirmed, list) else []}
        for name in confirmed.get("classes") or art.get("terms") or []:
            name = str(name).strip()
            if not name or db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, name)):
                continue
            db.run("INSERT INTO tb_onto_class(ontology_id,name,parent_name,comment) VALUES(?,?,?,?)",
                   (oid, name, "", "阶段1候选确认带入"))
            created["classes"] += 1
        for item in confirmed.get("rels") or []:
            hint = item if isinstance(item, str) else (item.get("hint") or item.get("name") or "")
            parsed = _parse_relation_hint(str(hint))
            if not parsed:
                continue
            subj, rel, obj = parsed
            if db.one("SELECT id FROM tb_onto_rel WHERE ontology_id=? AND name=? AND subj_class=? AND obj_class=?",
                      (oid, rel, subj, obj)):
                continue
            db.run("INSERT INTO tb_onto_rel(ontology_id,name,subj_class,obj_class,cardinality,nullable) "
                   "VALUES(?,?,?,?,'many',1)", (oid, rel, subj, obj))
            created["rels"] += 1
    elif key == "concept_modeling":
        for item in art.get("states") or []:
            if not isinstance(item, dict) or not item.get("to"):
                continue
            state_add(oid, StateTransitionIn(
                className=item.get("className") or "", fromState=item.get("from") or "",
                toState=item.get("to") or "", guardExpr=item.get("guard") or ""))
            created["states"] += 1
        for item in art.get("eventDefs") or []:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            event_def_add(oid, EventDefIn(**{k: v for k, v in item.items() if k in EventDefIn.__fields__}))
            created["eventDefs"] += 1
    else:
        raise HTTPException(400, "该阶段暂无一键带入动作")
    db.audit("stage", oid, key, "stage_apply", json.dumps(created, ensure_ascii=False))
    stage_gate(oid)
    return created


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


_LLM_CMD_SYSTEM = (
    "你是本体命令生成器。把用户意图改写成下列 DSL 中的一行，只输出该行，不要解释、不要 Markdown、不要引号：\n"
    "ADD CLASS <类名>[ AS <父类>]\n"
    "REMOVE CLASS <类名>\n"
    "ADD PROPERTY <属性> ON <类>[ TO <类型>]\n"
    "ADD RELATION <关系> FROM <起点类> TO <终点类>\n"
    "ADD RULE <规则名>: <IF … THEN …>\n"
    "ADD CONSTRAINT <约束名>: <表达式>\n"
    "ADD EVENT <事件名>\n"
    "VALIDATE\nREASON\nSHOW [关键词]\n"
    "类名/属性名只能由字母、数字、下划线或中文组成，不能含空格；无法归入上述语法时输出 SHOW。"
)

_LLM_CMD_PREVIEW = {
    "create_class": "将新增类「%(name)s」%(parent)s",
    "delete_class": "将删除类「%(name)s」及其相关关系定义（高风险，需确认）",
    "create_property": "将为类「%(owner)s」新增属性「%(name)s」%(range)s",
    "create_relation": "将新增关系「%(name)s」：%(subj)s → %(obj)s",
    "create_rule": "将新增 SWRL 规则「%(name)s」：%(expr)s",
    "create_constraint": "将新增约束「%(name)s」：%(expr)s",
    "create_event": "将新增事件「%(name)s」",
    "validate": "将运行一致性校验与 SHACL 约束校验",
    "reason": "将运行推理机进行一致性检查、分类与实例检测",
    "snapshot": "将只读检索本体%(q)s",
}


def _ai_command_llm(raw, api_key, model, mode):
    """大模型只产出受控 DSL，再用 _parse_command 白名单校验；不合法则抛错回落规则引擎。"""
    text = llm_client.chat(
        [{"role": "system", "content": _LLM_CMD_SYSTEM}, {"role": "user", "content": raw}],
        api_key=api_key, model=model, temperature=0, max_tokens=200,
    )
    cmd = llm_client.one_line(text, 240)
    if not cmd:
        raise llm_client.LlmError("模型返回空命令")
    parsed = _parse_command(cmd)
    if not parsed:
        raise llm_client.LlmError("模型输出不在受控语法内：%s" % cmd[:80])
    typ = parsed.get("type") or "unknown"
    params = {k: v for k, v in parsed.items() if k not in ("type", "mutating")}
    fill = {
        "parent": ("，父类为「%s」" % parsed["parent"]) if parsed.get("parent") else "",
        "range": ("，值域 " + parsed["range"]) if parsed.get("range") else "",
        "expr": str(parsed.get("swrl") or parsed.get("expr") or "")[:80],
        "q": ("中与「%s」相关的内容" % parsed["q"]) if parsed.get("q") else "中的所有组成要素",
    }
    fill.update({k: (v or "") for k, v in params.items()
                 if k not in ("range", "parent") and isinstance(v, str)})
    preview = _LLM_CMD_PREVIEW.get(typ, "将只读检索本体") % fill
    risk = "high" if typ == "delete_class" else ("low" if typ in ("validate", "reason", "snapshot") else "medium")
    return {"command_type": typ, "command": cmd, "preview": preview, "risk": risk,
            "params": params, "mode": mode, "generated_by": "llm"}


def ai_command(body, api_key="", llm_model=""):
    """按规则解析中文意图，只生成命令与预览，不执行任何写操作。

    带 API Key + 模型时优先由大模型生成受控 DSL（仍经白名单校验），失败自动回落规则解析。
    """
    raw = (body.intent or "").strip()
    if not raw:
        raise HTTPException(400, "自然语言意图不能为空")
    if llm_client.enabled(api_key, llm_model):
        try:
            return _ai_command_llm(raw, api_key, llm_model, body.mode or "onto")
        except llm_client.LlmError:
            pass  # 模型不可用 → 走下面的规则实现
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


def _ai_extract_terms(text, limit=200):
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


def _ai_extract_roles(text, limit=100):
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


def _ai_extract_relations(text, limit=200):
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


# ========== 文本分析（建模流水线步骤 0）：文档 → 本体 YAML ==========
# 内置提示词：本体工程师方法论（提炼自《本体生成提示词.md》）
_DOC_ONTO_PROMPT = """你是一名本体工程师（Ontology Engineer），负责把业务文档转换为标准本体论 YAML 文件。

## 任务
完整阅读我提供的业务文档，从中提炼「类—属性—关系—规则—实例—流程」六层本体结构，
输出为一个符合下方 schema 的 YAML 文件。只输出 YAML 原文：不要 markdown 代码围栏，不要解释，不要前言后记。

## 结构硬约束（逐条满足，否则导入会直接报错）
1. 顶层是映射。classes、datatypeProperties、objectProperties、accountTypeEnums、dataRules、flowRules、
   dataRuleMappings、flowRuleMappings、processes、individuals 一律写成「键 → 定义」的映射（mapping），
   严禁写成以 `-` 开头的列表（sequence）。键名本身就是标识，不要再写 name / id 充当标识。
2. 类：classes 的键就是类名（英文大驼峰，不带前缀）。每个类可含 label / subClassOf / category / disjointWith。
   - 根类固定为 Thing，且 Thing 不写 subClassOf；其余每个类的 subClassOf 必须指向 classes 中已定义的类名。
   - 字段名只能是 subClassOf，不得写成 rdfs:subClassOf；值只能是裸类名（如 Agent），不得写 pao:Agent、bpb:Agent。
3. 数据属性：datatypeProperties 的键是属性名；字段 domain（所属类）、range（string/integer/decimal/boolean/date 之一）、label。
   domain 必须是已定义类名，字段名不写 rdfs: 前缀。
4. 对象属性：objectProperties 的键是关系名；字段 domain（起点类）、range（终点类）、label，可选 inverseOf。
   字段名不写 rdfs: 前缀，值不带命名空间前缀。
5. 枚举：枚举段键名固定为 accountTypeEnums，写成「枚举个体名 → {type, label}」，type 指向枚举所属类；
   不要输出 enumerations 列表。
6. 规则：dataRules、flowRules 都是「规则编号 → 定义」的映射，编号同时写进 id 字段。
   - dataRules（数据规则）：约束实体自身的属性/数值/静态结构，与流程步骤无关。
     字段：id、name、category=data、level、natural、body（前提）、head（结论）、executable、
     constrainedEntity（被约束实体）、constrainedProps（被约束属性列表）。
   - flowRules（流程/事件规则）：决定流程怎么走、分支、动作、事件处置，与步骤强绑定。
     字段：id、name、category=flow、level、natural、body、head、executable、boundStep、event。
   判断标准：约束「数据本身合不合法」→ dataRules；约束「某一步该做什么 / 遇到什么事件怎么处理」→ flowRules。
7. 规则映射同样必须是映射：
   - dataRuleMappings 键=规则编号，字段 rule / constrainedEntity / constrainedProps / semantics；
   - flowRuleMappings 键=规则编号，字段 rule / boundStep / stepName / event / entities / mappedProps / outcome。
8. 实例：individuals 的键是实例 IRI（如 CUST001），字段 type（裸类名）、props（数据属性键值对）、
   rels（对象属性 → 实例 IRI 列表）。覆盖边界/异常情况；证件号、手机号、账号等敏感数据一律脱敏。
9. 流程：文档中的业务流程必须落到 processes（键=流程编号），字段 id、name、comment、steps（列表）。
   先在 classes 中定义流程类：Process（subClassOf Thing）→ ProcessStep（subClassOf Process），
   再为每类步骤定义子类（如 ApplicationStep / AcceptanceStep / SigningStep，均 subClassOf ProcessStep），
   避免所有步骤共用同一个 ProcessStep 导致图上合并。
   每个步骤的字段：code、no、name、type（必须是 classes 中已定义的步骤子类；不得引用未定义类，
   否则该步骤的参与关系无法派生）、actor、input、output、purpose、
   entityMapping、propertyMapping、rules、involves。
   - entityMapping 每项：entity（裸类名）、role（中文角色）、kind（participant=步骤执行参与者 / resource=被处理或被引用的要素）、
     source（actor / entity / mapping）、props（属性名列表）。
     执行主体（客户、网点、渠道、系统）标 participant，凭证/材料/账户/规则/介质/功能标 resource。
   - 步骤 actor 里出现的每个执行主体（如 客户、营业网点、手机银行），都应在 classes 中定义对应类并挂在 Agent 之下，
     否则该参与者在导入后无法归一化成参与关系。
   - rules 引用 flowRules 编号，involves 引用 individuals 的 IRI。
10. 引用完整性：subClassOf / domain / range / type / entity / entities / involves 必须命中已定义的类或实例，零悬空引用。

## 输出顺序（固定）
prefixes → ontology → classes → datatypeProperties → objectProperties → accountTypeEnums →
dataRules → flowRules → dataRuleMappings → flowRuleMappings → processes → individuals

## 最小合法样例（只示范结构与字段名，不要照抄内容）
prefixes:
  pao: "https://example.org/pao#"
ontology:
  iri: "https://example.org/pao"
  label: "示例本体"
classes:
  Thing:
    label: 事物
    category: 抽象分面
  Agent:
    label: 参与者
    subClassOf: Thing
    category: 抽象分面
  Customer:
    label: 客户
    subClassOf: Agent
    category: 客户
  Account:
    label: 账户
    subClassOf: Thing
    category: 账户
  AccountType:
    label: 账户种类
    subClassOf: Thing
    category: 账户
  Process:
    label: 流程
    subClassOf: Thing
    category: 流程
  ProcessStep:
    label: 流程步骤
    subClassOf: Process
    category: 流程
  ApplicationStep:
    label: 申请步骤
    subClassOf: ProcessStep
    category: 流程
datatypeProperties:
  customerName:
    domain: Customer
    range: string
    label: 客户姓名
objectProperties:
  holdsAccount:
    domain: Customer
    range: Account
    label: 持有账户
accountTypeEnums:
  ClassIAccount:
    type: AccountType
    label: Ⅰ类账户
dataRules:
  R01:
    id: R01
    name: 未成年开户须监护人
    category: data
    level: TBox结构约束
    natural: 未成年人开户须提供监护人。
    body: age < 18
    head: guardianId != null
    executable: true
    constrainedEntity: Customer
    constrainedProps:
      - guardianId
flowRules:
  R02:
    id: R02
    name: Ⅰ类账户须网点申请
    category: flow
    level: 流程行为
    natural: Ⅰ类账户必须到营业网点申请。
    body: accountType == ClassIAccount
    head: channel == BranchOutlet
    executable: true
    boundStep: STEP1
    event: 选择账户类别与渠道
dataRuleMappings:
  R01:
    rule: R01
    constrainedEntity: Customer
    constrainedProps:
      - guardianId
    semantics: 未成年人开户须提供监护人信息。
flowRuleMappings:
  R02:
    rule: R02
    boundStep: STEP1
    stepName: 申请
    event: 选择账户类别与渠道
    entities:
      - Account
    mappedProps:
      - Account.applyChannel
    outcome: Ⅰ类账户只能网点申请
processes:
  PROC_OPEN:
    id: PROC_OPEN
    name: 个人账户开户流程
    steps:
      - code: STEP1
        no: 1
        name: 申请
        type: ApplicationStep
        actor: 客户
        input: 身份凭证与申请材料
        output: 开户申请
        purpose: 提交材料并选择账户类别与渠道
        entityMapping:
          - entity: Customer
            role: 申请人
            kind: participant
            source: actor
            props:
              - customerName
        propertyMapping:
          - from: Customer
            to: Account
            relation: appliesFor
        rules:
          - R02
        involves:
          - CUST001
individuals:
  CUST001:
    type: Customer
    props:
      customerName: 张三
    rels:
      holdsAccount:
        - ACC001

## 质量要求
- YAML 必须能被 yaml.safe_load 严格解析；
- 类名、属性名、关系名、实例 IRI 一律英文标识符，中文只放在 label / name / natural / role 等展示字段；
- 原文信息不足时宁可标注「可选/条件/待确认」，绝不臆造字段、数值或规则。"""


def get_doc_prompt():
    """返回内置本体工程师提示词（前端可展示 / 编辑后随请求回传覆盖）。"""
    return {"prompt": _DOC_ONTO_PROMPT}


def ai_doc_analyze(body: AiDocAnalyzeIn, api_key="", llm_model=""):
    """文本分析：业务文档文本 → 大模型 → 本体 YAML（只生成不落库，前端预览后走导入）。"""
    raw = (body.text or "").strip()
    if not raw:
        raise HTTPException(400, "文档内容不能为空（docx 请先转为纯文本 / md）")
    if not llm_client.enabled(api_key, llm_model):
        raise HTTPException(400, "未配置本地 AI 模型（需要 x-genai-api-key 与 x-genai-llm-model 请求头）")
    # 提示词优先级：请求携带的完整提示词（前端可编辑内置提示词后回传）> 内置提示词
    user_msg = (body.prompt or "").strip() or _DOC_ONTO_PROMPT
    if (body.extra_prompt or "").strip():
        user_msg += "\n\n## 补充要求\n" + body.extra_prompt.strip()
    user_msg += "\n\n## 业务文档%s\n%s" % (
        ("（%s）" % body.doc_name.strip()) if (body.doc_name or "").strip() else "",
        raw[:60000])
    try:
        out = llm_client.chat([{"role": "user", "content": user_msg}],
                              api_key=api_key, model=llm_model, temperature=0.1,
                              max_tokens=16384, timeout=600.0)
    except llm_client.LlmError as e:
        raise HTTPException(502, "大模型调用失败：%s" % e)
    yaml_text = strip_yaml_fence(out)
    if not yaml_text.strip():
        raise HTTPException(502, "大模型未返回 YAML 内容，请重试或补充提示词")
    # 预校验 YAML 可解析，能解析则统计要素数量
    stats, style = {}, ""
    try:
        from app.common.onto_parser import parse_yaml_any as _p
        parsed, style = _p(yaml_text)
        stats = parsed.get("stats") or {}
    except (ValueError, AttributeError, TypeError) as e:
        # 结构不符（如某段写成列表）不应 500：返回原文并提示人工修正
        stats = {"warn": "生成内容未通过 YAML 预校验，请人工检查后再导入",
                 "reason": str(e)[:160]}
    note = "由本地模型（%s）按本体工程师提示词生成%s，请人工复核后进入「导入本体」。" % (
        llm_model or "默认模型", "（样式：%s）" % style if style else "")
    try:
        db.run("INSERT INTO tb_onto_ai_analysis(ontology_id,stage_key,input_len,confidence,note) VALUES(?,?,?,?,?)",
               (body.ontology_id or 0, "doc_analyze", len(raw), 0.0, note[:200]))
    except Exception:
        pass
    _event(body.ontology_id or 0, "AiDocAnalyzed", "文本分析",
           "%s → 生成 YAML%s" % (body.doc_name or "文档",
                                 ("：%d 类 / %d 规则" % (stats.get("classes", 0), stats.get("rules", 0)))
                                 if stats.get("classes") else ""),
           "", "info")
    return {"yaml": yaml_text, "doc_name": body.doc_name or "", "model": llm_model or "",
            "style": style, "stats": stats, "note": note}


def ai_analyze(body, api_key="", llm_model=""):
    """阶段 AI 分析：中文规则抽取术语/角色/关系，结合 stage_key 模板生成结构化产物。
    只生成预览，不写入阶段表；前端预览后走现有 stages API 保存。
    带 API Key + 模型时由大模型分析（JSON 受控解析），失败静默回落规则。"""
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
    # 大模型增强：模型可用时用其分析结果覆盖规则抽取结果，失败静默回落
    llm_desc, llm_conf, llm_note = "", 0.0, ""
    if llm_client.enabled(api_key, llm_model):
        try:
            extra = _ai_analyze_llm(raw, tpl, key, api_key, llm_model)
            terms = extra.get("terms") or terms
            roles = extra.get("roles") or roles
            relations = extra.get("relations") or relations
            goals = extra.get("goals") or goals
            llm_desc = str(extra.get("description") or "").strip()
            llm_conf = float(extra.get("confidence") or 0)
            llm_note = "由大模型（%s）分析生成，请人工复核后应用到阶段。" % (llm_model or "默认模型")
        except (llm_client.LlmError, ValueError, TypeError):
            llm_note = "大模型不可用，已回落中文规则分析，请人工复核。"
    deliverables = list(tpl["deliverables"])
    if key == "domain_analysis":
        if terms:
            deliverables.append("术语表（自动抽取 %d 项）" % len(terms))
        if roles:
            deliverables.append("角色清单（自动抽取 %d 项）" % len(roles))
    if relations:
        deliverables.append("关系线索（%d 条）" % len(relations))
    desc = llm_desc or ("基于输入文本（%d 字）完成规则分析：识别 %d 个术语、%d 类角色、%d 条关系线索。"
            "本阶段聚焦%s。%s%s") % (
        len(raw), len(terms), len(roles), len(relations), tpl["focus"],
        ("建模目标：" + goals_text + "。") if goals_text else "",
        ("输入摘要：" + raw[:90] + ("…" if len(raw) > 90 else "")))
    confidence = round(min(0.95, 0.42 + 0.06 * len(terms) + 0.05 * len(roles) + 0.04 * len(relations)), 2)
    if llm_conf:
        confidence = round(min(0.98, max(confidence, llm_conf)), 2)
    note = llm_note or "中文规则分析（非大语言模型），结果仅供参考，请人工复核后应用到阶段。"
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


def _ai_analyze_llm(raw, tpl, key, api_key, model):
    """大模型阶段分析：只接受 JSON，字段缺失或类型不符时由调用方回落规则结果。"""
    system = (
        "你是领域本体建模分析师，当前阶段是「%s」。请阅读用户给出的领域描述，输出结构化 JSON："
        '{"terms":["术语"],"roles":["业务角色"],"relations":["A —关系→ B"],'
        '"goals":["建模目标"],"description":"150 字以内的分析结论","confidence":0.0}'
        "。要求：只输出 JSON，不要解释；数组最多 12 项、去重、中文；confidence 取 0~1。"
    ) % tpl["name"]
    data = llm_client.chat_json(
        [{"role": "system", "content": system}, {"role": "user", "content": raw}],
        api_key=api_key, model=model, temperature=0.2, max_tokens=900,
    )
    if not isinstance(data, dict):
        raise llm_client.LlmError("模型输出不是 JSON 对象")

    def _strs(value, limit=None):
        if not isinstance(value, list):
            return []
        out = []
        for x in value:
            s = x.strip() if isinstance(x, str) else ""
            if s and s not in out:
                out.append(s[:80])
        return out[:limit]

    try:
        conf = float(data.get("confidence") or 0)
    except (TypeError, ValueError):
        conf = 0.0
    return {
        "terms": _strs(data.get("terms")),
        "roles": _strs(data.get("roles")),
        "relations": _strs(data.get("relations"), 8),
        "goals": _strs(data.get("goals")),
        "description": str(data.get("description") or "")[:400],
        "confidence": max(0.0, min(1.0, conf)),
    }


def _ai_blueprint_llm(raw, industry, api_key, model):
    """大模型蓝图抽取：只接受 JSON，供 ai_blueprint 覆盖规则抽取结果。"""
    system = (
        "你是领域本体架构师。根据用户的领域描述（%s）抽取建模要素，输出 JSON："
        '{"terms":["核心术语"],"roles":["业务角色"],'
        '"relations":[{"subj":"主体对象","rel":"关系名","obj":"客体对象"}],'
        '"classes":[{"name":"对象名","comment":"30 字内业务定义"}],'
        '"fields":[{"className":"对象名","name":"字段名","dataType":"xsd:string","comment":"20 字内说明"}],'
        '"rules":[{"name":"规则名","swrl":"Class(?x) ^ prop(?x,?v) -> Conclusion(?x)"}],'
        '"goals":["建模目标"],"boundary":"80 字以内的领域边界说明","confidence":0.0}'
        "。要求：只输出 JSON，不要解释；数组按实际要素输出、去重、中文、勿人为截断或凑数；"
        "classes 必须覆盖 terms 的核心对象；fields 的 className 必须是 classes 中的对象；"
        "rules 的 swrl 必须含 -> 且前后都有原子；confidence 取 0~1。"
    ) % (("行业：" + industry) if industry else "行业未指定")
    data = llm_client.chat_json(
        [{"role": "system", "content": system}, {"role": "user", "content": raw}],
        api_key=api_key, model=model, temperature=0.2, max_tokens=4096,
    )
    if not isinstance(data, dict):
        raise llm_client.LlmError("模型输出不是 JSON 对象")

    def _strs(value, limit):
        if not isinstance(value, list):
            return []
        out = []
        for x in value:
            s = x.strip() if isinstance(x, str) else ""
            if s and s not in out:
                out.append(s[:80])
        return out[:limit]

    def _dicts(value, limit=None):
        if not isinstance(value, list):
            return []
        return [x for x in value if isinstance(x, dict)][:limit]

    relations = []
    for item in (data.get("relations") or []):
        if isinstance(item, str):
            if item.strip():
                relations.append(item.strip()[:80])
            continue
        if not isinstance(item, dict):
            continue
        subj = str(item.get("subj") or item.get("subject") or "").strip()[:40]
        rel = str(item.get("rel") or item.get("name") or "").strip()[:40]
        obj = str(item.get("obj") or item.get("object") or "").strip()[:40]
        if subj and obj:
            relations.append("%s —%s→ %s" % (subj, rel or "关联", obj))

    classes, seen = [], set()
    for item in _dicts(data.get("classes")):
        name = str(item.get("name") or "").strip()[:40]
        if not name or name in seen:
            continue
        seen.add(name)
        classes.append({"name": name, "comment": str(item.get("comment") or "").strip()[:120]})

    fields = []
    for item in _dicts(data.get("fields")):
        cls = str(item.get("className") or "").strip()[:40]
        name = str(item.get("name") or "").strip()[:40]
        if not cls or not name:
            continue
        dtype = str(item.get("dataType") or "xsd:string").strip()
        if not dtype.startswith("xsd:"):
            dtype = "xsd:string"
        fields.append({"className": cls, "name": name, "dataType": dtype,
                       "comment": str(item.get("comment") or "").strip()[:80]})

    rules = []
    for item in _dicts(data.get("rules")):
        name = str(item.get("name") or "").strip()[:60]
        swrl = str(item.get("swrl") or "").strip()[:400]
        if not name or ("->" not in swrl and "→" not in swrl):
            continue
        rules.append({"name": name, "swrl": swrl.replace("→", "->")})

    try:
        conf = float(data.get("confidence") or 0)
    except (TypeError, ValueError):
        conf = 0.0
    return {
        "terms": _strs(data.get("terms"), 14),
        "roles": _strs(data.get("roles"), 8),
        "relations": relations,
        "goals": _strs(data.get("goals"), 6),
        "classes": classes,
        "fields": fields,
        "rules": rules,
        "boundary": str(data.get("boundary") or "")[:300],
        "confidence": max(0.0, min(1.0, conf)),
    }


def _ai_reverse_llm(class_names, relations, rules, gaps, api_key, model):
    """大模型逆向分析：在存量定义基础上补充缺口诊断与摘要。"""
    system = (
        "你是本体治理专家。已知存量本体包含类、关系、规则与当前缺口清单，请给出逆向分析结论，输出 JSON："
        '{"summary":"80 字以内的整体评估","gaps":["仍缺失的关键项"],"confidence":0.0}'
        "。要求：只输出 JSON，不要解释；gaps 最多 8 项、中文、不得与已有定义重复；confidence 取 0~1。"
    )
    payload = json.dumps({
        "classes": class_names[:30], "relations": relations[:15],
        "rules": rules[:15], "known_gaps": gaps,
    }, ensure_ascii=False)
    data = llm_client.chat_json(
        [{"role": "system", "content": system}, {"role": "user", "content": payload}],
        api_key=api_key, model=model, temperature=0.2, max_tokens=600,
    )
    if not isinstance(data, dict):
        raise llm_client.LlmError("模型输出不是 JSON 对象")
    raw_gaps = data.get("gaps")
    llm_gaps = []
    if isinstance(raw_gaps, list):
        for x in raw_gaps:
            s = x.strip() if isinstance(x, str) else ""
            if s and s not in llm_gaps:
                llm_gaps.append(s[:80])
    try:
        conf = float(data.get("confidence") or 0)
    except (TypeError, ValueError):
        conf = 0.0
    return {"summary": str(data.get("summary") or "")[:200], "gaps": llm_gaps[:8],
            "confidence": max(0.0, min(1.0, conf))}


# ========== 阶段 1 AI 架构师：Blueprint 生成 / 预检 / 装配 ==========
# 当前为本地规则引擎：不跨项目调用大模型网关。后续接入网关时只需替换 ai_blueprint 的生成入口，
# 预检 / 装配 / 回执协议保持不变。
_INDUSTRY_SEEDS = {
    "金融": ["交易主体", "金融账户", "交易订单", "支付行为", "风控规则", "结算周期"],
    "医疗": ["患者", "诊疗记录", "医疗机构", "医护人员", "处方", "健康档案"],
    "供应链": ["供应商", "采购订单", "物料", "仓储节点", "物流运单", "库存状态"],
    "电商": ["客户", "商品", "订单", "支付单", "售后工单", "评价"],
    "家族": ["人物", "家族", "亲属关系", "事件", "时间", "地点"],
}
_BP_SECTION_ORDER = ["classes", "properties", "state_transitions", "relations", "constraints",
                     "event_defs", "rules", "test_individuals", "mappings"]


def _bp_field_names(model):
    return set(getattr(model, "model_fields", None) or getattr(model, "__fields__", {}).keys())


def _bp_kwargs(model, item):
    if not isinstance(item, dict):
        return None
    allowed = _bp_field_names(model)
    out = {}
    for k, v in item.items():
        if k not in allowed:
            continue
        # Blueprint 用字符串 id 做前端勾选键；DTO 的 id 是数据库主键，不能混用。
        if k == "id" and not isinstance(v, int):
            continue
        out[k] = v
    return out


def _bp_id(prefix, idx):
    return "%s_%d" % (prefix, idx)


def _industry_terms(industry):
    industry = industry or ""
    for key, terms in _INDUSTRY_SEEDS.items():
        if key in industry or industry in key:
            return list(terms)
    return []


def _bp_scopes(body):
    scopes = [s for s in (body.scopes or []) if s in _BP_SECTION_ORDER]
    return set(scopes or _BP_SECTION_ORDER)


def _build_blueprint_sections(oid, body, terms, roles, relations, goals, extra=None):
    scopes = _bp_scopes(body)
    extra = extra or {}
    llm_classes = [c for c in (extra.get("classes") or []) if c.get("name")]
    class_defs = {c["name"]: (c.get("comment") or "") for c in llm_classes}
    if llm_classes:
        classes = [c["name"] for c in llm_classes]
    else:
        classes = [str(t).strip() for t in (terms or []) if str(t).strip()]
    if not classes:
        classes = _industry_terms(body.industry)

    sec = {k: [] for k in _BP_SECTION_ORDER}

    for i, name in enumerate(classes, 1):
        sec["classes"].append({
            "id": _bp_id("cls", i), "name": name,
            "parentName": body.upper_ontology or "",
            "comment": class_defs.get(name) or "AI 蓝图候选类，待人工复核",
        })

    known = set(classes)
    llm_fields = [f for f in (extra.get("fields") or [])
                  if f.get("className") in known and f.get("name")]
    if llm_fields:
        for i, f in enumerate(llm_fields, 1):
            sec["properties"].append({
                "id": _bp_id("prop", i), "className": f["className"], "name": f["name"],
                "dataType": f.get("dataType") or "xsd:string", "nullable": True,
                "comment": f.get("comment") or "AI 推荐字段",
            })
    else:
        for i, name in enumerate(classes, 1):
            sec["properties"].append({
                "id": _bp_id("prop", i), "className": name, "name": "名称",
                "dataType": "xsd:string", "nullable": True, "comment": "AI 推荐基础属性",
            })
            sec["properties"].append({
                "id": _bp_id("prop", 100 + i), "className": name, "name": "编码",
                "dataType": "xsd:string", "nullable": True, "comment": "AI 推荐业务编码",
            })

    if classes:
        root = classes[0]
        sec["state_transitions"] = [
            {"id": "st_1", "className": root, "fromState": "", "toState": "草稿",
             "isInitial": True, "isTerminal": False, "guardExpr": "创建时进入"},
            {"id": "st_2", "className": root, "fromState": "草稿", "toState": "生效",
             "isInitial": False, "isTerminal": False, "guardExpr": "校验通过后进入"},
            {"id": "st_3", "className": root, "fromState": "生效", "toState": "归档",
             "isInitial": False, "isTerminal": True, "guardExpr": "业务完结后进入"},
        ]

    parsed = [_parse_relation_hint(h) for h in (relations or [])]
    for i, item in enumerate([p for p in parsed if p], 1):
        subj, rel, obj = item
        sec["relations"].append({
            "id": _bp_id("rel", i), "name": rel or "关联", "subjClass": subj, "objClass": obj,
            "cardinality": "many", "nullable": True, "comment": "从需求文本抽取，待复核",
        })
    if not sec["relations"] and len(classes) >= 2:
        sec["relations"].append({
            "id": "rel_1", "name": "关联", "subjClass": classes[0], "objClass": classes[1],
            "cardinality": "many", "nullable": True, "comment": "AI 推荐关系，待复核",
        })

    for i, rel in enumerate(sec["relations"], 1):
        sec["constraints"].append({
            "id": _bp_id("con", i), "name": "%s 基数约束" % (rel.get("name") or "关系"),
            "ctype": "Cardinality", "severity": "Violation", "ok": True,
            "expr": "%s.%s minCount 1" % (rel.get("subjClass") or "Subject", rel.get("name") or "rel"),
        })

    for i, name in enumerate(classes, 1):
        sec["event_defs"].append({
            "id": _bp_id("ev", i), "name": "%s状态变更" % name, "className": name,
            "triggerType": "状态迁移", "timeSemantics": "Instant", "payload": "[]",
            "description": "AI 推荐事件定义，待复核",
        })

    llm_rules = [r for r in (extra.get("rules") or []) if r.get("name") and r.get("swrl")]
    if llm_rules:
        for i, r in enumerate(llm_rules, 1):
            sec["rules"].append({
                "id": _bp_id("rule", i), "name": r["name"], "swrl": r["swrl"],
                "priority": "P1", "enabled": True, "action_json": "{}", "valid_interval_id": 0,
            })
    elif classes:
        root = classes[0]
        sec["rules"].append({
            "id": "rule_1", "name": "%s状态可审计规则" % root,
            "swrl": "%s(?x) ^ 状态(?x, ?s) -> 可审计(?x)" % root,
            "priority": "P1", "enabled": True, "action_json": "{}", "valid_interval_id": 0,
        })

    for i, name in enumerate(classes, 1):
        sec["test_individuals"].append({
            "id": _bp_id("ind_p", i), "iri": "urn:onto:test:%s:positive" % i,
            "type_name": name, "props": "{}", "note": "合规正例",
        })
        sec["test_individuals"].append({
            "id": _bp_id("ind_n", i), "iri": "urn:onto:test:%s:negative" % i,
            "type_name": name, "props": "{}", "note": "故意违规反例，用于验证 SHACL 约束",
        })

    for i, name in enumerate(classes, 1):
        physical = re.sub(r"\W+", "_", name).strip("_").lower() or ("node_%d" % i)
        sec["mappings"].append({
            "id": _bp_id("map", i), "ontoType": name, "physicalType": physical, "kind": "node",
        })

    return {k: (v if k in scopes else []) for k, v in sec.items()}


def _blueprint_precheck(oid, sections):
    errors, warnings, conflicts = [], [], []
    existing_classes = {r["name"] for r in db.rows("SELECT name FROM tb_onto_class WHERE ontology_id=?", (oid,))}
    for item in sections.get("classes") or []:
        name = str((item or {}).get("name") or "").strip()
        if not name:
            errors.append("存在未命名的候选类")
        elif name in existing_classes:
            conflicts.append({"section": "classes", "id": item.get("id"), "message": "同名类已存在：%s" % name})
    for sec in ("properties", "state_transitions", "event_defs"):
        for item in sections.get(sec) or []:
            if not str((item or {}).get("className") or "").strip():
                warnings.append("%s 中有条目未指定所属类，装配后将作为游离配置" % sec)
    for item in sections.get("relations") or []:
        if not (item or {}).get("subjClass") or not (item or {}).get("objClass"):
            warnings.append("关系 %s 缺少域或值域" % ((item or {}).get("name") or "未命名"))
    return {"passed": not errors and not conflicts, "errors": errors, "warnings": warnings, "conflicts": conflicts}


def _bp_overview(oid, body, terms, roles, goals, mode):
    row = db.one("SELECT namespace,name FROM tb_ontology WHERE id=?", (oid,))
    reused = [body.upper_ontology] if body.upper_ontology else ["OWL 2 DL 标准词表"]
    if body.ref_schema:
        reused.append("用户提供的 DDL / Schema")
    if body.ref_kb_ids:
        reused.append("知识库文档 %d 篇" % len(body.ref_kb_ids))
    if body.ref_graph_id:
        reused.append("参考图谱 #%d" % body.ref_graph_id)
    assumptions = [
        "默认采用 OWL 2 DL 语义，类名为稳定业务术语",
        "AI 产物均为候选配置，装配前需人工勾选复核",
    ]
    risks = [
        "规则引擎生成结果不包含真实行业推理，请补充业务描述或接入大模型后重新生成",
    ]
    if mode == "reverse":
        assumptions.append("基于当前本体存量反推，未覆盖文档中的隐式业务规则")
        risks.append("缺口建议只补缺失项，不会覆盖已存在的定义")
    return {
        "industry": body.industry or "通用业务",
        "ontology_name": (row or {}).get("name") or "",
        "namespace": (row or {}).get("namespace") or "",
        "boundary": "围绕「%s」梳理领域边界、角色、核心术语与可执行规则，产物分阶段落库。" % (body.industry or "业务领域"),
        "roles": roles,
        "terms": terms,
        "goals": goals,
        "reusable": reused,
        "assumptions": assumptions,
        "risks": risks,
        "mode": mode,
    }


def ai_blueprint(oid, body, api_key="", llm_model=""):
    """阶段 1：生成贯穿阶段 2/4/5/7 的结构化 Blueprint JSON。

    带 API Key + 模型时由大模型抽取术语/角色/关系/目标并生成边界描述（受控 JSON），
    失败或未选择模型时静默回落本地规则引擎；sections 结构与 id 类型保持不变。
    """
    if not oid:
        raise HTTPException(400, "请先选择本体")
    if body.mode == "reverse" or not (body.text or "").strip():
        if body.mode == "reverse":
            return ai_reverse_analyze(oid, api_key=api_key, llm_model=llm_model)
        if not (body.industry or "").strip():
            raise HTTPException(400, "领域描述 / 行业领域至少填写一项")
    raw = (body.text or "").strip()
    text = raw.replace("，", ",").replace("：", ":").replace("；", ";")
    terms = _ai_extract_terms(text)
    roles = _ai_extract_roles(text)
    relations = _ai_extract_relations(text)
    for term in _industry_terms(body.industry):
        if term not in terms:
            terms.append(term)
    goals_text = _ai_clause(text, ["建模目标", "目标", "目的", "希望", "为了", "需要解决"])
    goals = [x.strip() for x in re.split(r"[,;，；、]", goals_text) if x.strip()][:6] or [
        "明确领域边界与核心术语", "形成可执行规则与验证个体"
    ]

    # 大模型增强：覆盖规则抽取结果，失败静默回落
    boundary, llm_conf, llm_note, extra = "", 0.0, "", {}
    if raw and llm_client.enabled(api_key, llm_model):
        try:
            extra = _ai_blueprint_llm(raw, body.industry or "", api_key, llm_model)
            terms = extra.get("terms") or terms
            roles = extra.get("roles") or roles
            relations = extra.get("relations") or relations
            goals = extra.get("goals") or goals
            boundary = str(extra.get("boundary") or "").strip()
            llm_conf = float(extra.get("confidence") or 0)
            llm_note = "由大模型（%s）抽取并生成蓝图，装配前请人工复核。" % (llm_model or "默认模型")
        except (llm_client.LlmError, ValueError, TypeError):
            extra = {}
            llm_note = "大模型不可用，已回落本地规则引擎，结果仅供评审。"

    sections = _build_blueprint_sections(oid, body, terms, roles, relations, goals, extra)
    precheck = _blueprint_precheck(oid, sections)
    overview = _bp_overview(oid, body, terms, roles, goals, body.mode or "from_scratch")
    if boundary:
        overview["boundary"] = boundary
    confidence = round(min(0.95, 0.45 + 0.04 * len(terms) + 0.03 * len(roles) + 0.03 * len(relations)), 2)
    if llm_conf:
        confidence = round(min(0.98, max(confidence, llm_conf)), 2)
    blueprint = {
        "mode": body.mode or "from_scratch", "industry": overview["industry"],
        "overview": overview, "sections": sections, "precheck": precheck,
        "confidence": confidence,
        "generated_by": "llm" if llm_conf else "local-rule-engine",
        "note": llm_note or "本地规则引擎生成的结构化蓝图，仅供评审；在页面顶栏选择模型后可切换为大模型生成。",
    }

    _ensure_v2_seed(oid)
    row = db.one("SELECT artifacts_json FROM tb_onto_stage WHERE ontology_id=? AND stage_key='domain_analysis'", (oid,))
    art = _jload(row["artifacts_json"] if row else "{}", {})
    art["blueprint"] = blueprint
    art["terms"] = terms
    art["roles"] = roles
    # 新建空白本体此前没有阶段行，直接 UPDATE 会丢草案；这里改为 upsert 保证草案可恢复
    db.run("INSERT INTO tb_onto_stage(ontology_id,stage_key,name,description,deliverables,status,sort_order,artifacts_json,gate_json,updated_at) "
           "VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(ontology_id,stage_key) DO UPDATE SET "
           "artifacts_json=excluded.artifacts_json, status=excluded.status, updated_at=excluded.updated_at",
           (oid, "domain_analysis", "领域分析", "术语 / 角色 / 边界与蓝图草案", "", "AI 蓝图待复核", 10,
            json.dumps(art, ensure_ascii=False), "{}", _now()))

    note = "Blueprint：%d 术语 / %d 角色 / %d 类 / %d 规则" % (
        len(terms), len(roles), len(sections.get("classes") or []), len(sections.get("rules") or []))
    db.run("INSERT INTO tb_onto_ai_analysis(ontology_id,stage_key,input_len,confidence,note) VALUES(?,?,?,?,?)",
           (oid, "domain_analysis", len(raw), confidence, note[:200]))
    _event(oid, "AiBlueprintGenerated", "阶段 1 AI 架构分析", note)
    return blueprint


_CLASS_CATEGORIES = ("核心实体", "主数据", "业务单据", "枚举字典")


def _heuristic_class_meta(name, parent="", comment=""):
    """无模型时的对象建模元数据推荐（按命名语义猜测分类与主键）。"""
    n = str(name or "")
    if any(k in n for k in ("申请", "订单", "单据", "合同", "工单", "审批", "流水", "记录")):
        cat = "业务单据"
    elif any(k in n for k in ("账户", "资金", "余额", "资产", "额度", "额度", "账单")):
        cat = "主数据"
    elif any(k in n for k in ("状态", "类型", "等级", "字典", "枚举", "分类", "码值")):
        cat = "枚举字典"
    else:
        cat = "核心实体"
    slug = re.sub(r"[^A-Za-z0-9]+", "", n)
    pk = ((slug[:1].lower() + slug[1:]) + "Id") if slug else "id"
    desc = comment or ("%s：%s，%s，用于承载该类业务数据。" % (
        n, cat, ("继承自%s" % parent) if parent else "本体核心对象"))
    return {"alias": n, "category": cat, "pkHint": pk, "comment": desc[:120]}


def ai_class_suggest(oid, body, api_key="", llm_model=""):
    """单对象 AI 深化：推荐中文别名 / 对象分类 / 主键提示 / 业务定义。"""
    payload = body or {}
    name = str(payload.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "请提供对象名称 name")
    row = db.one("SELECT * FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, name)) or {}
    parent = row.get("parent_name") or payload.get("parentName") or ""
    base = _heuristic_class_meta(name, parent, row.get("comment") or "")
    if not llm_client.enabled(api_key, llm_model):
        return {**base, "generated_by": "rule", "note": "未选择大模型，已按命名语义推荐"}

    peers = [r.get("name") for r in db.rows(
        "SELECT name FROM tb_onto_class WHERE ontology_id=? ORDER BY id LIMIT 40", (oid,)) if r.get("name") != name]
    system = ("你是本体建模专家。只输出 JSON，不要解释。字段：alias(中文显示别名)、"
              "category(只能是 核心实体/主数据/业务单据/枚举字典 之一)、"
              "pkHint(唯一标识字段名，小驼峰英文)、comment(40 字内业务定义)。")
    user = ("对象名称：%s\n上级父类：%s\n现有定义：%s\n同本体其他对象：%s\n"
            "请给出该对象的建模元数据。" % (
                name, parent or "无", row.get("comment") or "无", "、".join(peers[:20]) or "无"))
    try:
        data = llm_client.chat_json(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            api_key, llm_model, temperature=0.2, max_tokens=400)
        cat = str(data.get("category") or "").strip()
        return {
            "alias": str(data.get("alias") or base["alias"]).strip()[:40],
            "category": cat if cat in _CLASS_CATEGORIES else base["category"],
            "pkHint": str(data.get("pkHint") or base["pkHint"]).strip()[:60],
            "comment": str(data.get("comment") or base["comment"]).strip()[:200],
            "generated_by": "llm",
            "note": "大模型推荐，请复核后保存",
        }
    except Exception as e:
        return {**base, "generated_by": "rule", "note": "模型调用失败，已回落规则推荐：%s" % str(e)[:100]}


def ai_class_fields(oid, body, api_key="", llm_model=""):
    """单对象 AI 补全：推荐字段与关联关系（返回建议，不直接落库）。"""
    payload = body or {}
    name = str(payload.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "请提供对象名称 name")
    peers = [r.get("name") for r in db.rows(
        "SELECT name FROM tb_onto_class WHERE ontology_id=? ORDER BY id LIMIT 40", (oid,))
        if r.get("name") and r.get("name") != name]
    exist = {r.get("name") for r in db.rows(
        "SELECT name FROM tb_onto_prop WHERE ontology_id=? AND class_name=?", (oid, name))}
    other = peers[0] if peers else ""
    fallback_props = [
        {"name": "名称", "dataType": "xsd:string", "required": True, "comment": "%s 的展示名称" % name},
        {"name": "编码", "dataType": "xsd:string", "required": False, "comment": "业务唯一编码"},
        {"name": "状态", "dataType": "xsd:string", "required": False, "comment": "生命周期状态"},
        {"name": "创建时间", "dataType": "xsd:dateTime", "required": False, "comment": "记录创建时间"},
    ]
    fallback_rels = ([{"name": "关联", "objClass": other, "cardinality": "many",
                       "comment": "与%s的业务关联" % other}] if other else [])
    if not llm_client.enabled(api_key, llm_model):
        return {"props": [p for p in fallback_props if p["name"] not in exist],
                "rels": fallback_rels, "generated_by": "rule",
                "note": "未选择大模型，已按通用建模经验推荐"}

    system = ("你是本体建模专家。只输出 JSON：{\"props\":[{\"name\":\"字段名\","
              "\"dataType\":\"xsd:string|xsd:integer|xsd:decimal|xsd:boolean|xsd:dateTime\","
              "\"required\":true/false,\"comment\":\"业务含义\"}],"
              "\"rels\":[{\"name\":\"关系名\",\"objClass\":\"已有对象名\","
              "\"cardinality\":\"one|many\",\"comment\":\"关系含义\"}]}。不要输出解释。")
    user = ("对象：%s\n已有字段：%s\n可关联对象：%s\n请补充 3-6 个关键字段与 0-3 条关系。"
            % (name, "、".join(sorted(exist)) or "无", "、".join(peers[:15]) or "无"))
    try:
        data = llm_client.chat_json(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            api_key, llm_model, temperature=0.25, max_tokens=900)
        allowed = {"xsd:string", "xsd:integer", "xsd:decimal", "xsd:boolean", "xsd:dateTime"}
        props = []
        for x in (data.get("props") or [])[:8]:
            if not isinstance(x, dict):
                continue
            pn = str(x.get("name") or "").strip()
            if not pn or pn in exist:
                continue
            props.append({"name": pn[:40],
                          "dataType": x.get("dataType") if x.get("dataType") in allowed else "xsd:string",
                          "required": bool(x.get("required")),
                          "comment": str(x.get("comment") or "")[:120]})
        rels = []
        for x in (data.get("rels") or [])[:5]:
            if not isinstance(x, dict):
                continue
            rn, obj = str(x.get("name") or "").strip(), str(x.get("objClass") or "").strip()
            if not rn or obj not in peers:
                continue
            rels.append({"name": rn[:40], "objClass": obj,
                         "cardinality": "one" if x.get("cardinality") == "one" else "many",
                         "comment": str(x.get("comment") or "")[:120]})
        return {"props": props or [p for p in fallback_props if p["name"] not in exist],
                "rels": rels or fallback_rels, "generated_by": "llm",
                "note": "大模型推荐，请复核后保存"}
    except Exception as e:
        return {"props": [p for p in fallback_props if p["name"] not in exist],
                "rels": fallback_rels, "generated_by": "rule",
                "note": "模型调用失败，已回落规则推荐：%s" % str(e)[:100]}


def ai_reverse_analyze(oid, api_key="", llm_model=""):
    """存量本体逆向分析：读取现有类/关系/规则，反推领域分析并输出缺口建议。"""
    if not oid:
        raise HTTPException(400, "请先选择本体")
    classes = db.rows("SELECT name,comment FROM tb_onto_class WHERE ontology_id=? ORDER BY id", (oid,))
    class_names = [r["name"] for r in classes if r.get("name")]
    rel_rows = db.rows("SELECT name,subj_class,obj_class FROM tb_onto_rel WHERE ontology_id=?", (oid,))
    rule_rows = rule_list(oid)
    props = prop_list(oid)
    states = state_list(oid)
    event_defs = event_def_list(oid)
    constraints = db.rows("SELECT id FROM tb_onto_constraint WHERE ontology_id=?", (oid,))
    individuals = individual_list(oid)
    mappings = db.rows("SELECT id FROM tb_onto_mapping WHERE ontology_id=?", (oid,))

    body = AiBlueprintIn(mode="reverse", industry="存量本体", upper_ontology="", text="", scopes=[])
    relations = ["%s —%s→ %s" % (r["subj_class"], r["name"] or "关联", r["obj_class"]) for r in rel_rows][:8]
    roles = [r["name"] for r in rule_rows if r.get("name")][:8]
    sections = _build_blueprint_sections(oid, body, class_names, roles, relations, [])
    if classes:
        sections["classes"] = []
    if props:
        sections["properties"] = []
    if states:
        sections["state_transitions"] = []
    if rel_rows:
        sections["relations"] = []
    if constraints:
        sections["constraints"] = []
    if event_defs:
        sections["event_defs"] = []
    if rule_rows:
        sections["rules"] = []
    if individuals:
        sections["test_individuals"] = []
    if mappings:
        sections["mappings"] = []

    gaps = []
    if not props:
        gaps.append("缺少数据属性定义")
    if not states:
        gaps.append("缺少状态迁移定义")
    if not event_defs:
        gaps.append("缺少业务事件定义")
    if not rule_rows:
        gaps.append("缺少可执行规则")
    if not individuals:
        gaps.append("缺少正向 / 负向测试个体")
    if not mappings:
        gaps.append("缺少物理图谱 / 数据源映射")

    precheck = _blueprint_precheck(oid, sections)
    overview = _bp_overview(oid, body, class_names, roles, ["补齐存量本体缺口"], "reverse")
    overview["gaps"] = gaps
    overview["summary"] = "读取 %d 类 / %d 关系 / %d 规则，识别 %d 项缺口。" % (
        len(classes), len(rel_rows), len(rule_rows), len(gaps))
    confidence, llm_note = 0.86, ""
    if llm_client.enabled(api_key, llm_model):
        try:
            extra = _ai_reverse_llm(class_names, relations, roles, gaps, api_key, llm_model)
            if extra.get("gaps"):
                merged = list(gaps)
                for g in extra["gaps"]:
                    if g not in merged:
                        merged.append(g)
                overview["gaps"] = merged[:10]
            if extra.get("summary"):
                overview["summary"] = extra["summary"]
            if extra.get("confidence"):
                confidence = round(max(confidence, min(0.98, extra["confidence"])), 2)
            llm_note = "由大模型（%s）完成缺口诊断，只建议新增，不覆盖已有配置。" % (llm_model or "默认模型")
        except (llm_client.LlmError, ValueError, TypeError):
            llm_note = "大模型不可用，已回落规则逆向分析。"
    blueprint = {
        "mode": "reverse", "industry": "存量本体", "overview": overview, "sections": sections,
        "precheck": precheck, "confidence": confidence,
        "generated_by": "llm" if llm_note.startswith("由大模型") else "local-rule-engine",
        "note": llm_note or "逆向分析基于当前数据库真实定义；只建议新增，不覆盖已有配置。",
    }

    _ensure_v2_seed(oid)
    row = db.one("SELECT artifacts_json FROM tb_onto_stage WHERE ontology_id=? AND stage_key='domain_analysis'", (oid,))
    art = _jload(row["artifacts_json"] if row else "{}", {})
    art["blueprint"] = blueprint
    art["terms"] = class_names
    db.run("UPDATE tb_onto_stage SET artifacts_json=?,status=?,updated_at=? WHERE ontology_id=? AND stage_key='domain_analysis'",
           (json.dumps(art, ensure_ascii=False), "逆向分析待复核", _now(), oid))
    _event(oid, "AiReverseAnalyzed", "阶段 1 逆向分析", overview["summary"])
    return blueprint


def _bp_apply_item(oid, section, item, strategy):
    """把单个蓝图条目写入真实业务表；返回 created/updated/skipped。"""
    if not isinstance(item, dict):
        return "skipped"
    if section == "classes":
        payload = dict(item, ontologyId=oid)
        body = ClassIn(**_bp_kwargs(ClassIn, payload))
        dup = db.one("SELECT id FROM tb_onto_class WHERE ontology_id=? AND name=?", (oid, body.name))
        if dup:
            if strategy == "upsert":
                class_update(dup["id"], body)
                return "updated"
            return "skipped"
        class_add(body)
        return "created"
    if section == "relations":
        payload = dict(item, ontologyId=oid)
        payload.setdefault("cardinality", "many")
        body = RelIn(**_bp_kwargs(RelIn, payload))
        dup = db.one("SELECT id FROM tb_onto_rel WHERE ontology_id=? AND name=? AND subj_class=? AND obj_class=?",
                     (oid, body.name, body.subjClass, body.objClass))
        if dup:
            if strategy == "upsert":
                rel_update(dup["id"], body)
                return "updated"
            return "skipped"
        rel_add(body)
        return "created"
    if section == "properties":
        body = PropIn(**_bp_kwargs(PropIn, item))
        dup = db.one("SELECT id FROM tb_onto_prop WHERE ontology_id=? AND class_name=? AND name=?",
                     (oid, body.className, body.name))
        if dup:
            if strategy == "upsert":
                prop_update(oid, dup["id"], body)
                return "updated"
            return "skipped"
        prop_add(oid, body)
        return "created"
    if section == "state_transitions":
        body = StateTransitionIn(**_bp_kwargs(StateTransitionIn, item))
        dup = db.one("SELECT id FROM tb_onto_state_transition WHERE ontology_id=? AND class_name=? AND from_state=? AND to_state=?",
                     (oid, body.className, body.fromState, body.toState))
        if dup:
            return "skipped"
        state_add(oid, body)
        return "created"
    if section == "constraints":
        body = ConstraintIn(**_bp_kwargs(ConstraintIn, item))
        dup = db.one("SELECT id FROM tb_onto_constraint WHERE ontology_id=? AND name=?", (oid, body.name))
        if dup:
            if strategy == "upsert":
                constraint_update(oid, dup["id"], body)
                return "updated"
            return "skipped"
        constraint_add(oid, body)
        return "created"
    if section == "event_defs":
        body = EventDefIn(**_bp_kwargs(EventDefIn, item))
        dup = db.one("SELECT id FROM tb_onto_event_def WHERE ontology_id=? AND name=?", (oid, body.name))
        if dup:
            return "skipped"
        event_def_add(oid, body)
        return "created"
    if section == "rules":
        body = RuleIn(**_bp_kwargs(RuleIn, item))
        dup = db.one("SELECT id FROM tb_onto_rule WHERE ontology_id=? AND name=?", (oid, body.name))
        if dup:
            if strategy == "upsert":
                rule_update(oid, dup["id"], body)
                return "updated"
            return "skipped"
        rule_add(oid, body)
        return "created"
    if section == "test_individuals":
        body = IndividualIn(**_bp_kwargs(IndividualIn, item))
        dup = db.one("SELECT id FROM tb_onto_individual WHERE ontology_id=? AND iri=?", (oid, body.iri))
        if dup:
            if strategy == "upsert":
                individual_update(oid, dup["id"], body)
                return "updated"
            return "skipped"
        individual_add(oid, body)
        return "created"
    if section == "mappings":
        payload = dict(item, ontologyId=oid)
        body = MapIn(**_bp_kwargs(MapIn, payload))
        dup = db.one("SELECT id FROM tb_onto_mapping WHERE ontology_id=? AND onto_type=? AND physical_type=?",
                     (oid, body.ontoType, body.physicalType))
        if dup:
            return "skipped"
        map_add(body)
        return "created"
    return "skipped"


def ai_assemble(oid, body):
    """按勾选把 Blueprint 装配到真实业务表，并返回回执。"""
    if not oid:
        raise HTTPException(400, "请先选择本体")
    blueprint = body.blueprint or {}
    sections = blueprint.get("sections") or {}
    if not isinstance(sections, dict) or not sections:
        raise HTTPException(400, "蓝图内容为空，请先生成 Blueprint")

    selected = body.selected or {}
    selected_provided = bool(selected)
    chosen = {}
    for section, items in sections.items():
        if not isinstance(items, list):
            continue
        if selected_provided:
            if section not in selected:
                continue
            idset = {str(x) for x in (selected.get(section) or [])}
            picked = [i for i in items if isinstance(i, dict) and str(i.get("id")) in idset]
        else:
            picked = [i for i in items if isinstance(i, dict) and i.get("selected", True)]
        if picked:
            chosen[section] = picked
    if not chosen:
        raise HTTPException(400, "没有勾选任何可装配条目")

    strategy = body.strategy or "merge"
    if strategy not in ("merge", "upsert", "replace"):
        raise HTTPException(400, "strategy 仅支持 merge / upsert / replace")
    errors = []
    snapshot = None
    if body.commit_before:
        try:
            snapshot = version_commit(oid, VersionCommitIn(note=body.note or "AI 蓝图装配前自动快照"))
        except Exception as e:
            errors.append("自动快照失败：%s" % e)

    _ensure_v2_seed(oid)
    if strategy == "replace":
        for section in chosen:
            table = {
                "classes": "tb_onto_class", "relations": "tb_onto_rel", "properties": "tb_onto_prop",
                "state_transitions": "tb_onto_state_transition", "constraints": "tb_onto_constraint",
                "event_defs": "tb_onto_event_def", "rules": "tb_onto_rule",
                "test_individuals": "tb_onto_individual", "mappings": "tb_onto_mapping",
            }.get(section)
            if table:
                db.run("DELETE FROM %s WHERE ontology_id=?" % table, (oid,))
        db.audit("stage", oid, "domain_analysis", "ai_assemble_replace",
                 "全量重建已先创建快照：%s" % ((snapshot or {}).get("version") or "无"))

    created, skipped = {}, {}
    for section, items in chosen.items():
        created[section] = 0
        skipped[section] = 0
        for item in items:
            try:
                result = _bp_apply_item(oid, section, item, strategy)
                if result == "created" or result == "updated":
                    created[section] += 1
                else:
                    skipped[section] += 1
            except Exception as e:
                skipped[section] += 1
                errors.append("%s / %s：%s" % (
                    section, (item or {}).get("name") or (item or {}).get("id") or "未命名", e))

    section_stage = {
        "classes": "concept_modeling", "relations": "concept_modeling",
        "properties": "concept_modeling", "state_transitions": "concept_modeling",
        "constraints": "concept_modeling", "event_defs": "rules_functions",
        "rules": "rules_functions", "test_individuals": "reasoning_verify",
        "mappings": "system_integration",
    }
    touched = {section_stage[s] for s in chosen if s in section_stage}
    row = db.one("SELECT artifacts_json FROM tb_onto_stage WHERE ontology_id=? AND stage_key='domain_analysis'", (oid,))
    art = _jload(row["artifacts_json"] if row else "{}", {})
    art["blueprint"] = blueprint
    art["assembled_at"] = _now()
    art["confirmed"] = {
        "classes": [i.get("name") for i in chosen.get("classes", []) if i.get("name")],
        "rels": [i.get("name") for i in chosen.get("relations", []) if i.get("name")],
    }
    db.run("UPDATE tb_onto_stage SET artifacts_json=?,status=?,updated_at=? WHERE ontology_id=? AND stage_key='domain_analysis'",
           (json.dumps(art, ensure_ascii=False), "已完成", _now(), oid))
    for key in touched:
        db.run("UPDATE tb_onto_stage SET status=?,updated_at=? WHERE ontology_id=? AND stage_key=?",
               ("AI 已装配 · 待复核", _now(), oid, key))

    gates = stage_gate(oid)
    receipt = {
        "ok": not errors, "strategy": strategy, "snapshot": snapshot,
        "created": created, "skipped": skipped, "errors": errors,
        "stage_status": {"domain_analysis": "已完成", **{k: "AI 已装配 · 待复核" for k in sorted(touched)}},
        "gates": {k: gates.get(k, {}) for k in ["domain_analysis"] + sorted(touched)},
    }
    db.audit("stage", oid, "domain_analysis", "ai_assemble", json.dumps(receipt, ensure_ascii=False)[:2000])
    _event(oid, "AiBlueprintAssembled", "阶段 1 蓝图装配",
           "策略 %s：%s" % (strategy, json.dumps(created, ensure_ascii=False)))
    return receipt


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
        db.audit("command", oid, "危险语句", "execute_blocked", "来源 %s：%s" % (source, cmd[:300]))
        return {"ok": False, "blocked": True, "command": cmd, "source": source,
                "message": "危险语句已拦截：不允许 DROP / TRUNCATE / DELETE FROM / INSERT INTO / UPDATE SET 等直接写库操作"}

    parsed = _parse_command(cmd)
    if not parsed:
        db.audit("command", oid, "未识别", "execute_rejected", "来源 %s：%s" % (source, cmd[:300]))
        return {"ok": False, "command": cmd, "source": source,
                "message": "未识别命令。支持：ADD CLASS / REMOVE CLASS / ADD PROPERTY / ADD RELATION / "
                           "ADD RULE / ADD CONSTRAINT / ADD EVENT / VALIDATE / REASON / SHOW"}

    typ = parsed["type"]
    preview = "执行 " + typ + "：" + cmd[:100]
    if parsed["mutating"] and not body.confirmed:
        db.audit("command", oid, typ, "execute_need_confirm", "来源 %s：%s" % (source, cmd[:300]))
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
    db.audit("command", oid, typ, "execute_" + typ, "%s · 来源 %s" % (cmd[:300], source))
    return {"ok": True, "command_type": typ, "command": cmd, "source": source, "message": msg, "data": data}
