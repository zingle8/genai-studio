# -*- coding: utf-8 -*-
"""OWL 2 架构检查器（结构化 profile + TBox/ABox 一致性）。

不依赖 owlready2 / rdflib，使用平台本体表做确定性结构检查：
  - 类层次 / punning / 保留名
  - 对象属性 / 数据属性 / 值域 facet / 属性特征
  - DisjointClasses / 个体类型互斥 / 必填属性
  - SWRL 前因后果结构
  - OWL 2 EL/QL/RL/DL profile 适用性
检查结果写入 tb_owl_check_report，供 OntoV2 / 接口读取。
"""
import json
import re
from datetime import datetime

from app.mapper import onto_mapper as db

DATATYPES = {
    "xsd:string", "xsd:boolean", "xsd:decimal", "xsd:integer", "xsd:long", "xsd:int",
    "xsd:double", "xsd:float", "xsd:dateTime", "xsd:date", "xsd:time", "xsd:anyURI",
    "xsd:nonNegativeInteger", "xsd:positiveInteger",
}

_CHAR_TAGS = (
    "functional", "inverseFunctional", "transitive", "symmetric",
    "asymmetric", "irreflexive", "reflexive", "intransitive",
)

_RESERVED = {"thing", "nothing", "topobjectproperty", "bottomobjectproperty", "owl:thing", "owl:nothing"}
# Thing 是 OWL 顶层类，作为本体的唯一根类使用是合法写法，不按保留名报错
_RESERVED_CLASS = _RESERVED - {"thing", "owl:thing"}


def _issue(level, code, category, message, suggestion=""):
    return {"level": level, "code": code, "category": category, "message": message, "suggestion": suggestion}


def _chars(rel):
    text = str(rel.get("comment") or "")
    return {tag for tag in _CHAR_TAGS if re.search(r"[\[(]?\b" + re.escape(tag) + r"\b[\])]?", text, re.I)}


def _datatype_ok(dtype):
    return dtype in DATATYPES or dtype.startswith("xsd:")


def _local(name):
    return str(name or "").split(":")[-1].strip()


def _value_ok(dtype, value):
    v = str(value or "").strip()
    if not v:
        return False
    try:
        if dtype in ("xsd:boolean",):
            return v.lower() in ("true", "false", "1", "0")
        if dtype in ("xsd:integer", "xsd:long", "xsd:int", "xsd:nonNegativeInteger", "xsd:positiveInteger"):
            n = int(v)
            if dtype == "xsd:nonNegativeInteger":
                return n >= 0
            if dtype == "xsd:positiveInteger":
                return n > 0
            return True
        if dtype in ("xsd:decimal", "xsd:double", "xsd:float"):
            float(v)
            return True
        if dtype in ("xsd:dateTime", "xsd:date", "xsd:time"):
            return bool(re.match(r"^\d{4}-\d{2}-\d{2}", v))
    except Exception:
        return False
    return True


def _parse_disjoint(expr):
    """从 DisjointClasses(A, B, C) 抽取类名。"""
    m = re.search(r"DisjointClasses\s*\(([^)]*)\)", expr or "", re.I)
    if not m:
        return []
    return [x.strip() for x in re.split(r"[,，]", m.group(1)) if x.strip()]


def _prop_pairs(text):
    """从 individual.props 文本抽取 key=value。"""
    return re.findall(r"([A-Za-z_][\w:]*)\s*=\s*([^·\n]+)", text or "")


def check(oid, persist=True):
    """执行完整结构化 OWL 架构检查并返回报告。"""
    issues = []
    add = issues.append

    onto = db.one("SELECT * FROM tb_ontology WHERE id=?", (oid,))
    classes = db.rows("SELECT * FROM tb_onto_class WHERE ontology_id=? ORDER BY id", (oid,))
    rels = db.rows("SELECT * FROM tb_onto_rel WHERE ontology_id=? ORDER BY id", (oid,))
    maps = db.rows("SELECT * FROM tb_onto_mapping WHERE ontology_id=? ORDER BY id", (oid,))
    constraints = db.rows("SELECT * FROM tb_onto_constraint WHERE ontology_id=? ORDER BY id", (oid,))
    rules = db.rows("SELECT * FROM tb_onto_rule WHERE ontology_id=? ORDER BY id", (oid,))
    data_props = db.rows("SELECT * FROM tb_onto_prop WHERE ontology_id=? ORDER BY id", (oid,))
    individuals = db.rows("SELECT * FROM tb_onto_individual WHERE ontology_id=? ORDER BY id", (oid,))

    class_names = [c["name"] for c in classes]
    class_set = set(class_names)
    rel_names = [r["name"] for r in rels]
    rel_set = set(rel_names)
    individual_locals = {_local(i.get("iri")) for i in individuals if i.get("iri")}

    # 1) 类结构：保留名 / 重复 / 父类缺失 / 继承环
    seen_classes = set()
    for c in classes:
        name = c["name"]
        if name in seen_classes:
            add(_issue("error", "OWL_DUP_CLASS", "TBox", f"类 {name} 重复定义"))
        seen_classes.add(name)
        if _local(name).lower() in _RESERVED_CLASS:
            add(_issue("error", "OWL_RESERVED_NAME", "TBox", f"类 {name} 使用了 OWL 保留名"))
        parent = c.get("parent_name")
        if parent and parent not in class_set:
            add(_issue("error", "OWL_MISSING_PARENT", "TBox", f"类 {name} 的父类 {parent} 未定义"))
    for c in classes:
        seen, cur = set(), c["name"]
        while cur and cur in class_set:
            if cur in seen:
                add(_issue("error", "OWL_CLASS_CYCLE", "TBox", f"类 {c['name']} 的父链存在环：{cur}",
                           "断开 SubClassOf 循环"))
                break
            seen.add(cur)
            cur = next((x["parent_name"] for x in classes if x["name"] == cur), "")

    # 2) 属性结构：重复 / 端点 / 值域 / 基数 / punning
    seen_rels = set()
    for r in rels:
        name = r["name"]
        key = (r["subj_class"], name, r["obj_class"])
        if key in seen_rels:
            add(_issue("error", "OWL_DUP_PROPERTY", "Property", f"属性 {name} 的定义重复"))
        seen_rels.add(key)
        if r["subj_class"] not in class_set:
            add(_issue("error", "OWL_MISSING_DOMAIN", "Property", f"属性 {name} 的定义域 {r['subj_class']} 未定义"))
        is_datatype = str(r["obj_class"]).startswith("xsd:")
        if not is_datatype and r["obj_class"] not in class_set:
            add(_issue("error", "OWL_MISSING_RANGE", "Property", f"属性 {name} 的值域 {r['obj_class']} 未定义"))
        if is_datatype and not _datatype_ok(r["obj_class"]):
            add(_issue("error", "OWL_BAD_DATATYPE", "Datatype", f"属性 {name} 使用未知数据类型 {r['obj_class']}"))
        if r.get("cardinality") not in ("one", "many"):
            add(_issue("error", "OWL_BAD_CARDINALITY", "Property", f"属性 {name} 的基数只能是 one/many"))
        if name in class_set:
            add(_issue("error", "OWL_PUNNING", "Punning", f"名称 {name} 同时被用作类和属性"))
        if _local(name).lower() in _RESERVED:
            add(_issue("error", "OWL_RESERVED_PROPERTY", "Property", f"属性 {name} 使用了 OWL 保留名"))

    # 3) 属性特征一致性（从 comment 的 [tag] 解析）
    for r in rels:
        chars = _chars(r)
        name = r["name"]
        if "functional" in chars and r.get("cardinality") != "one":
            add(_issue("error", "OWL_FUNCTIONAL_CARD", "Property", f"函数属性 {name} 必须声明 one 基数"))
        if "inverseFunctional" in chars and r.get("cardinality") != "one":
            add(_issue("error", "OWL_INVERSE_FUNCTIONAL_CARD", "Property", f"逆函数属性 {name} 必须声明 one 基数"))
        if "symmetric" in chars and "asymmetric" in chars:
            add(_issue("error", "OWL_SYM_ASYM_CONFLICT", "Property", f"属性 {name} 不能同时 symmetric 与 asymmetric"))
        if "transitive" in chars and "intransitive" in chars:
            add(_issue("error", "OWL_TRANS_INTRANS_CONFLICT", "Property", f"属性 {name} 不能同时 transitive 与 intransitive"))
        if "asymmetric" in chars and "reflexive" in chars:
            add(_issue("error", "OWL_ASYM_REFLEXIVE", "Property", f"属性 {name} 不能同时 asymmetric 与 reflexive"))
        if "transitive" in chars and "irreflexive" in chars and r.get("cardinality") == "one":
            add(_issue("warning", "OWL_TRANS_IRREFLEXIVE", "Property", f"属性 {name} 是传递且非自反，建议检查实例链是否成环"))

    # 4) 继承放宽 + 同对象对基数冲突
    strict = {("one", 0): 3, ("one", 1): 2, ("many", 0): 1, ("many", 1): 0}
    for r in rels:
        src = r.get("inherits_from")
        if not src:
            continue
        base = next((x for x in rels if x["name"] == src and
                     (x["subj_class"], x["obj_class"]) == (r["subj_class"], r["obj_class"])), None)
        base = base or next((x for x in rels if x["name"] == src), None)
        if not base:
            add(_issue("error", "OWL_MISSING_INHERIT", "Property", f"属性 {r['name']} 继承的 {src} 不存在"))
        elif strict.get((r.get("cardinality"), 1 if r.get("nullable") else 0), 0) < \
                strict.get((base.get("cardinality"), 1 if base.get("nullable") else 0), 0):
            add(_issue("error", "OWL_RELAX_INHERIT", "Property", f"属性 {r['name']} 的继承放宽了 {src} 的约束"))
    pairs = {}
    for r in rels:
        if str(r["obj_class"]).startswith("xsd:"):
            continue
        pairs.setdefault((r["subj_class"], r["obj_class"]), []).append(r)
    for (s, o), rs in pairs.items():
        vals = {strict.get((x.get("cardinality"), 1 if x.get("nullable") else 0), 0) for x in rs}
        if len(rs) > 1 and len(vals) > 1:
            add(_issue("warning", "OWL_PAIR_CARD_CONFLICT", "Property",
                       f"{s} 与 {o} 之间多个属性基数严格度不一致"))

    # 5) DisjointClasses：类定义与 ABox 实例互斥
    disjoint_groups = []
    for c in constraints:
        if c.get("ctype") != "Disjoint":
            continue
        group = _parse_disjoint(c.get("expr") or "")
        if len(group) < 2:
            add(_issue("warning", "OWL_DISJOINT_EMPTY", "Disjointness", f"约束 {c['name']} 未声明有效互斥类"))
            continue
        disjoint_groups.append(group)
        for cls in group:
            if cls not in class_set:
                add(_issue("error", "OWL_DISJOINT_MISSING", "Disjointness",
                           f"互斥约束 {c['name']} 引用未定义类 {cls}"))
    for group in disjoint_groups:
        for i in individuals:
            hits = [cls for cls in group if cls == i.get("type_name") or
                    re.search(r"\b" + re.escape(cls) + r"\s*=", i.get("props") or "")]
            if len(hits) > 1:
                add(_issue("error", "OWL_ABOX_DISJOINT", "ABox",
                           f"个体 {i.get('iri')} 同时属于互斥类 {hits}"))

    # 6) 映射一致性
    seen_map = set()
    for m in maps:
        k = (m["onto_type"], m["physical_type"])
        if k in seen_map:
            add(_issue("warning", "OWL_DUP_MAPPING", "Mapping", f"映射 {m['onto_type']} -> {m['physical_type']} 重复"))
        seen_map.add(k)

    # 7) ABox：个体类型 / 必填属性 / 值域 facet
    for i in individuals:
        tname = i.get("type_name")
        if tname and tname not in class_set:
            add(_issue("error", "OWL_ABOX_BAD_TYPE", "ABox", f"个体 {i.get('iri')} 的类型 {tname} 未定义"))
        props = dict(_prop_pairs(i.get("props")))
        for key, val in props.items():
            r = next((x for x in rels if x["name"] == key), None)
            if not r:
                add(_issue("warning", "OWL_ABOX_UNKNOWN_PROP", "ABox", f"个体 {i.get('iri')} 的属性 {key} 未定义"))
                continue
            dtype = r["obj_class"]
            if str(dtype).startswith("xsd:") and not _value_ok(dtype, val):
                add(_issue("error", "OWL_ABOX_FACET", "Datatype",
                           f"个体 {i.get('iri')} 的属性 {key}={val} 不符合 {dtype}"))
        for r in rels:
            if (r["subj_class"] == tname and not r.get("nullable")
                    and str(r["obj_class"]).startswith("xsd:") and r["name"] not in props):
                add(_issue("error", "OWL_ABOX_REQUIRED", "ABox",
                           f"个体 {i.get('iri')} 缺少必填数据属性 {r['name']}"))

    # 8) SWRL 结构（外部推断类作为 info，不阻断 OWL DL 一致性）
    rule_atoms = re.compile(r"([A-Za-z_][\w:]*)\s*\(")
    variable_atom = re.compile(r"[A-Za-z_][\w:]*\s*\(\s*\?")
    swrl_external = []
    prose_rules = []
    for r in rules:
        swrl = (r.get("swrl") or "").strip()
        if not swrl:
            add(_issue("warning", "OWL_SWRL_EMPTY", "Rule", f"规则 {r.get('rule_code')} 的 SWRL 为空"))
            continue
        parts = re.split(r"→|->", swrl, maxsplit=1)
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            add(_issue("error", "OWL_SWRL_SHAPE", "Rule", f"规则 {r.get('rule_code')} 缺少 → 或前因/后果"))
            continue
        # 自然语言 / 表达式规则（不含 Class(?x) 这类变量原子）属文档级规则，不参与本体推理
        if not variable_atom.search(swrl):
            prose_rules.append(r.get("rule_code"))
            continue
        atoms = rule_atoms.findall(swrl)
        if len(atoms) < 2:
            add(_issue("warning", "OWL_SWRL_ATOMS", "Rule", f"规则 {r.get('rule_code')} 原子数不足"))
        for atom in atoms:
            if atom not in class_set and atom not in rel_set and atom not in swrl_external:
                swrl_external.append(atom)
    if prose_rules:
        add(_issue("info", "OWL_SWRL_PROSE", "Rule",
                   "以下规则为自然语言/表达式描述（非 SWRL 原子），不参与本体推理：" + "、".join(prose_rules),
                   "如需参与推理，请改写为 Class(?x) ∧ prop(?x,?v) → Class2(?x) 形式"))
    if swrl_external:
        add(_issue("info", "OWL_SWRL_EXTERNAL", "Rule",
                   "SWRL 使用 TBox 之外的推断类型：" + "、".join(swrl_external[:20]),
                   "SWRL 属规则层，不影响 OWL DL TBox 一致性"))

    # 9) OWL 2 Profile 适用性
    has_disjoint = any(c.get("ctype") == "Disjoint" for c in constraints)
    has_cardinality = any(r.get("cardinality") in ("one", "many") for r in rels)
    has_datatype = any(str(r["obj_class"]).startswith("xsd:") for r in rels)
    has_swrl = bool(rules)
    errors = [x for x in issues if x["level"] == "error"]
    warnings = [x for x in issues if x["level"] == "warning"]
    profiles = {
        "OWL 2 DL": {"eligible": not errors, "reason": "通过结构化 DL 检查" if not errors else "存在 DL 结构错误"},
        "OWL 2 EL": {"eligible": not has_disjoint and not has_cardinality,
                     "reason": "EL 不支持 DisjointClasses/基数约束" if has_disjoint or has_cardinality else "满足 EL 约束"},
        "OWL 2 QL": {"eligible": not has_cardinality and not has_swrl,
                     "reason": "QL 不支持 SWRL/复杂基数" if has_cardinality or has_swrl else "满足 QL 约束"},
        "OWL 2 RL": {"eligible": not has_cardinality and not has_disjoint,
                     "reason": "RL 不支持 DisjointClasses/基数约束" if has_cardinality or has_disjoint else "满足 RL 约束"},
    }
    profile = "OWL 2 DL" if not errors else "OWL 2 Full（检查未通过）"

    report = {
        "engine": "structural-owl-architecture-checker-v1",
        "engineNote": "自包含结构化检查；未调用外部 HermiT/Pellet/FaCT++ 推理机",
        "ontologyId": oid,
        "ontology": (onto or {}).get("name", ""),
        "namespace": (onto or {}).get("namespace", ""),
        "consistent": not errors,
        "profile": profile,
        "profiles": profiles,
        "counts": {
            "classes": len(classes), "objectProperties": len([r for r in rels if not str(r["obj_class"]).startswith("xsd:")]),
            "datatypeProperties": len([r for r in rels if str(r["obj_class"]).startswith("xsd:")]) + len(data_props),
            "individuals": len(individuals), "rules": len(rules),
            "errors": len(errors), "warnings": len(warnings),
        },
        "issues": issues,
        "checkedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    if persist and onto:
        db.run("INSERT INTO tb_owl_check_report(ontology_id,profile,consistent,errors,warnings,report) "
               "VALUES(?,?,?,?,?,?)",
               (oid, profile, 1 if not errors else 0, len(errors), len(warnings),
                json.dumps(report, ensure_ascii=False)))
        db.audit("owl_check", oid, onto["name"], "owl_check",
                 f"{profile}: {len(errors)} errors / {len(warnings)} warnings", module="ontology")
    return report


def latest(oid):
    row = db.one("SELECT * FROM tb_owl_check_report WHERE ontology_id=? ORDER BY id DESC LIMIT 1", (oid,))
    if not row:
        return None
    try:
        return json.loads(row["report"] or "{}")
    except Exception:
        return row
