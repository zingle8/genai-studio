# -*- coding: utf-8 -*-
"""Palantir Foundry 风格本体元模型服务。

把 OntoV2 的 class/rel/事实表映射成 Foundry 风格：
  - Object Type：实体类型（主键、来源表、必填属性）
  - Link Type：对象间链接（基数、反向关系、必填）
  - Property Type：数据类型属性（数据类型、来源列、必填）
  - Action Type：对对象执行的动作（状态迁移、副作用、规则引用）
  - Lineage：源表字段 → 对象/属性/链接的血缘
"""
import json
from datetime import datetime

from app.mapper import onto_mapper as db

OBJECT_TABLE = "tb_foundry_object_type"
LINK_TABLE = "tb_foundry_link_type"
PROPERTY_TABLE = "tb_foundry_property_type"
ACTION_TABLE = "tb_foundry_action_type"
LINEAGE_TABLE = "tb_foundry_lineage"


def clear(oid):
    for table in (LINEAGE_TABLE, ACTION_TABLE, PROPERTY_TABLE, LINK_TABLE, OBJECT_TABLE):
        db.run(f"DELETE FROM {table} WHERE ontology_id=?", (oid,))


def seed_from_ontology(oid, object_map=None, pk_map=None, action_specs=None,
                       lineage_specs=None, source_tables=None, comment=""):
    """从现有本体 TBox 生成 Foundry 元模型（幂等覆盖）。"""
    object_map = object_map or {}
    pk_map = pk_map or {}
    source_tables = source_tables or {}
    action_specs = action_specs or []
    lineage_specs = lineage_specs or []
    clear(oid)

    classes = db.rows("SELECT * FROM tb_onto_class WHERE ontology_id=? ORDER BY id", (oid,))
    rels = db.rows("SELECT * FROM tb_onto_rel WHERE ontology_id=? ORDER BY id", (oid,))
    rules = db.rows("SELECT rule_code FROM tb_onto_rule WHERE ontology_id=?", (oid,))
    rule_codes = {r["rule_code"] for r in rules}

    for c in classes:
        cls = c["name"]
        api = object_map.get(cls, "dts:" + cls)
        required = [r["name"] for r in rels if r["subj_class"] == cls and not r.get("nullable")]
        meta = {"className": cls, "source": comment or "onto_v2"}
        db.run(
            f"INSERT INTO {OBJECT_TABLE}(ontology_id,api_name,label,primary_key,source_table,description,required_props,meta) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (oid, api, cls, pk_map.get(cls, ""), source_tables.get(cls, ""), c.get("comment") or "",
             json.dumps(required, ensure_ascii=False), json.dumps(meta, ensure_ascii=False)))

    for r in rels:
        name = r["name"]
        is_datatype = str(r["obj_class"]).startswith("xsd:")
        meta = {"relationId": r["id"], "className": r["subj_class"], "comment": r.get("comment") or ""}
        if is_datatype:
            api_obj = object_map.get(r["subj_class"], "dts:" + r["subj_class"])
            db.run(
                f"INSERT INTO {PROPERTY_TABLE}(ontology_id,api_name,object_type,data_type,cardinality,required,"
                "source_column,description,meta) VALUES(?,?,?,?,?,?,?,?,?)",
                (oid, name, api_obj, r["obj_class"], r.get("cardinality") or "one",
                 0 if r.get("nullable") else 1, "", r.get("comment") or "", json.dumps(meta, ensure_ascii=False)))
        else:
            subj = object_map.get(r["subj_class"], "dts:" + r["subj_class"])
            obj = object_map.get(r["obj_class"], "dts:" + r["obj_class"])
            inverse = ""
            m = re_inverse(r.get("comment") or "")
            if m:
                inverse = object_map.get(m, "dts:" + m)
            db.run(
                f"INSERT INTO {LINK_TABLE}(ontology_id,api_name,label,source_object,target_object,cardinality,"
                "inverse_name,required,description,meta) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (oid, name, name, subj, obj, r.get("cardinality") or "many", inverse,
                 0 if r.get("nullable") else 1, r.get("comment") or "", json.dumps(meta, ensure_ascii=False)))

    # 主键列注册为 Property Type（即使 TBox 未显式建模该字段）
    registered_props = {(p["object_type"], p["api_name"])
                        for p in db.rows(f"SELECT object_type, api_name FROM {PROPERTY_TABLE} WHERE ontology_id=?", (oid,))}
    for c in classes:
        api_obj = object_map.get(c["name"], "dts:" + c["name"])
        pk = pk_map.get(c["name"], "")
        if pk and (api_obj, pk) not in registered_props:
            db.run(
                f"INSERT INTO {PROPERTY_TABLE}(ontology_id,api_name,object_type,data_type,cardinality,required,"
                "source_column,description,meta) VALUES(?,?,?,?,?,?,?,?,?)",
                (oid, pk, api_obj, "string", "one", 1, pk, "Foundry 主键字段",
                 json.dumps({"source": "primary_key"}, ensure_ascii=False)))
            registered_props.add((api_obj, pk))

    for spec in action_specs:
        vals = list(spec) + [""] * (10 - len(spec))
        api, label, obj, status_from, status_to, side_effect, rule_ref, desc = vals[:8]
        if rule_ref and rule_ref not in rule_codes:
            rule_ref = ""
        db.run(
            f"INSERT INTO {ACTION_TABLE}(ontology_id,api_name,label,object_type,status_from,status_to,"
            "side_effect,rule_ref,description,meta) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (oid, api, label or api, obj, status_from, status_to, side_effect, rule_ref, desc,
             json.dumps({"source": comment or "onto_v2"}, ensure_ascii=False)))

    for spec in lineage_specs:
        vals = list(spec) + [""] * (7 - len(spec))
        src_kind, src_name, src_field, tgt_kind, tgt_name, tgt_field, transform = vals[:7]
        db.run(
            f"INSERT INTO {LINEAGE_TABLE}(ontology_id,source_kind,source_name,source_field,target_kind,"
            "target_name,target_field,transform) VALUES(?,?,?,?,?,?,?,?)",
            (oid, src_kind or "table", src_name, src_field, tgt_kind or "property", tgt_name, tgt_field, transform))

    db.audit("foundry", oid, "ontology", "seed_foundry", f"{len(classes)} object / {len(rels)} link+property",
             module="ontology")
    return model(oid)


def re_inverse(comment):
    """从 comment 中解析 inverseOf(ClassName) 或 inverse=ClassName。"""
    import re as _re
    m = _re.search(r"inverseOf\s*\(\s*([\w\u4e00-\u9fa5:]+)\s*\)", comment, _re.I)
    m = m or _re.search(r"inverse\s*=\s*([\w\u4e00-\u9fa5:]+)", comment, _re.I)
    return m.group(1) if m else ""


def model(oid):
    def load(table):
        return db.rows(f"SELECT * FROM {table} WHERE ontology_id=? ORDER BY id", (oid,))
    objects = load(OBJECT_TABLE)
    object_names = {o["api_name"] for o in objects}
    links = load(LINK_TABLE)
    props = load(PROPERTY_TABLE)
    prop_by_obj = {}
    for p in props:
        prop_by_obj.setdefault(p["object_type"], set()).add(p["api_name"])
    for o in objects:
        try:
            o["required_props"] = json.loads(o.get("required_props") or "[]")
        except Exception:
            o["required_props"] = []
    return {
        "objectTypes": objects, "linkTypes": links, "propertyTypes": props,
        "actionTypes": load(ACTION_TABLE), "lineage": load(LINEAGE_TABLE),
        "totals": {
            "objectTypes": len(objects), "linkTypes": len(links), "propertyTypes": len(props),
            "actionTypes": len(db.rows(f"SELECT id FROM {ACTION_TABLE} WHERE ontology_id=?", (oid,))),
            "lineage": len(db.rows(f"SELECT id FROM {LINEAGE_TABLE} WHERE ontology_id=?", (oid,))),
        },
        "_objectNames": object_names, "_propByObj": prop_by_obj,
    }


def check(oid):
    """Foundry 风格元模型一致性校验。"""
    m = model(oid)
    issues = []
    obj_names = m["_objectNames"]
    prop_names = {p["api_name"] for p in m["propertyTypes"]}
    link_names = {l["api_name"] for l in m["linkTypes"]}

    def add(level, code, message):
        issues.append({"level": level, "code": code, "category": "Foundry", "message": message})

    for o in m["objectTypes"]:
        if not o.get("primary_key"):
            add("warning", "FOUNDRY_NO_PK", f"对象 {o['api_name']} 未声明主键")
        elif o["primary_key"] not in m["_propByObj"].get(o["api_name"], set()):
            add("error", "FOUNDRY_BAD_PK", f"对象 {o['api_name']} 的主键 {o['primary_key']} 未注册为属性")
    for l in m["linkTypes"]:
        for side in ("source_object", "target_object"):
            if l.get(side) not in obj_names:
                add("error", "FOUNDRY_BAD_LINK_END", f"链接 {l['api_name']} 的 {side} 未注册：{l.get(side)}")
        if l.get("inverse_name") and l["inverse_name"] not in obj_names:
            add("warning", "FOUNDRY_BAD_INVERSE", f"链接 {l['api_name']} 的反向对象未注册：{l['inverse_name']}")
    for p in m["propertyTypes"]:
        if p.get("object_type") not in obj_names:
            add("error", "FOUNDRY_BAD_PROPERTY_OWNER", f"属性 {p['api_name']} 的所属对象未注册：{p['object_type']}")
    for a in m["actionTypes"]:
        if a.get("object_type") and a["object_type"] not in obj_names:
            add("error", "FOUNDRY_BAD_ACTION_OBJECT", f"动作 {a['api_name']} 的对象未注册：{a['object_type']}")
    for ln in m["lineage"]:
        if ln.get("target_kind") in ("property", "object", "link") and ln.get("target_name") not in (obj_names | prop_names | link_names):
            add("warning", "FOUNDRY_BAD_LINEAGE", f"血缘目标未注册：{ln.get('target_name')}")

    errors = [x for x in issues if x["level"] == "error"]
    warnings = [x for x in issues if x["level"] == "warning"]
    return {
        "consistent": not errors, "errors": len(errors), "warnings": len(warnings),
        "issues": issues, "totals": m["totals"],
        "checkedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
