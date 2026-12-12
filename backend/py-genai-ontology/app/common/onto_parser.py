# -*- coding: utf-8 -*-
"""本体 DSL 解析（正则简化版）：Turtle 风格 与 YAML 双格式，支持 Class 与 Relation 定义"""
import json
import re

import yaml

# 文本格式一（Turtle）：
# <Person> a :Class ; comment "人员" .
# <worksFor> a :Relation ; domain <Person> ; range <Company> ; cardinality "many" ; nullable false .
# 文本格式二（YAML）：
# classes:
#   - name: Person
#     comment: 人员
# rels:
#   - name: worksFor
#     subj: Person
#     obj: Company
#     cardinality: many
#     nullable: true


def parse_ttl(text):
    """解析为 {classes: [{name, comment}], rels: [{name, subj, obj, cardinality, nullable, comment}]}；解析失败抛 ValueError"""
    classes, rels, prop_items = [], [], []
    # 拆语句（按 " ." 结尾）
    body = re.sub(r"@prefix[^\n]*\n", "", text or "")
    body = re.sub(r"#[^\n]*", "", body)
    for stmt in re.split(r"\s*\.\s*(?=\S|$)", body):
        stmt = stmt.strip()
        if not stmt:
            continue
        m = re.match(r"<([^>]+)>\s+a\s*:?(Class|Relation|Property)\s*(.*)$", stmt, re.S)
        if not m:
            raise ValueError(f"无法解析语句：{stmt[:60]}…（格式：<名称> a :Class ; 属性… ）")
        name, kind, rest = m.group(1), m.group(2), m.group(3)
        props = {}
        for pm in re.finditer(r"(\w+)\s+(?:\"([^\"]*)\"|<([^>]*)>|(\S+))", rest):
            k, v_str, v_ref, v_raw = pm.group(1), pm.group(2), pm.group(3), pm.group(4)
            props[k] = v_str if v_str is not None else (v_ref if v_ref is not None else v_raw)
        if kind == "Class":
            classes.append({"name": name, "comment": props.get("comment", "")})
        elif kind == "Property":
            prop_items.append({
                "name": name, "class": props.get("domain", ""),
                "type": props.get("datatype", props.get("range", "xsd:string")),
                "nullable": str(props.get("nullable", "true")).lower() != "false",
                "default": props.get("default", ""), "enum": props.get("enum", ""),
                "range": "", "stateField": False, "comment": props.get("comment", ""),
            })
        else:
            if "domain" not in props or "range" not in props:
                raise ValueError(f"关系 {name} 缺少 domain 或 range")
            card = props.get("cardinality", "many")
            if card not in ("one", "many"):
                raise ValueError(f"关系 {name} 的 cardinality 只能是 one 或 many，收到 {card}")
            rels.append({
                "name": name, "subj": props["domain"], "obj": props["range"],
                "cardinality": card,
                "nullable": str(props.get("nullable", "true")).lower() != "false",
                "inherits": props.get("inherits", ""),
                "comment": props.get("comment", ""),
            })
    return {"classes": classes, "rels": rels, "props": prop_items,
            "states": [], "constraints": [], "rules": [],
            "event_defs": [], "timeline": [], "individuals": [], "mappings": []}


def parse_yaml(text):
    """解析 YAML 为与 parse_ttl 相同结构；解析失败抛 ValueError

    格式：
    classes:
      - name: Person
        comment: 人员
        parent: 组织        # 可选，父类
    rels:
      - name: worksFor
        subj: Person        # 或 domain
        obj: Company        # 或 range
        cardinality: many   # one / many（默认 many）
        nullable: true      # 默认 true
        inherits: ''        # 可选，继承关系名
        comment: ''
    """
    try:
        doc = yaml.safe_load(text or "")
    except yaml.YAMLError as e:
        raise ValueError(f"YAML 语法错误：{str(e).splitlines()[0][:120]}")
    if doc is None:
        return {"classes": [], "rels": []}
    if not isinstance(doc, dict):
        raise ValueError("YAML 顶层必须是映射（classes / rels）")
    if not isinstance(doc.get("classes"), list) and not isinstance(doc.get("rels"), list):
        keys = "、".join(str(k) for k in list(doc.keys())[:8]) or "空"
        raise ValueError("未识别到 classes / rels（当前顶层字段：%s）。请按 classes[].name、rels[].name/subj/obj 的格式编写" % keys)
    classes, rels = [], []
    for c in doc.get("classes") or []:
        if not isinstance(c, dict) or not str(c.get("name", "")).strip():
            raise ValueError("classes 每项需含 name 字段")
        classes.append({"name": str(c["name"]).strip(), "comment": str(c.get("comment") or ""),
                        "parent": str(c.get("parent") or c.get("parentName") or "")})
    for r in doc.get("rels") or []:
        if not isinstance(r, dict) or not str(r.get("name", "")).strip():
            raise ValueError("rels 每项需含 name 字段")
        subj = r.get("subj", r.get("domain"))
        obj = r.get("obj", r.get("range"))
        if not subj or not obj:
            raise ValueError(f"关系 {r['name']} 缺少 subj/obj（或 domain/range）")
        card = str(r.get("cardinality", "many"))
        if card not in ("one", "many"):
            raise ValueError(f"关系 {r['name']} 的 cardinality 只能是 one 或 many，收到 {card}")
        rels.append({
            "name": str(r["name"]).strip(), "subj": str(subj).strip(), "obj": str(obj).strip(),
            "cardinality": card,
            "nullable": r.get("nullable", True) is not False and str(r.get("nullable", "true")).lower() != "false",
            "inherits": str(r.get("inherits") or r.get("inheritsFrom") or ""),
            "comment": str(r.get("comment") or ""),
        })
    out = {"classes": classes, "rels": rels,
           "props": [], "states": [], "constraints": [], "rules": [],
           "event_defs": [], "timeline": [], "individuals": [], "mappings": []}
    for p in doc.get("props") or []:
        if not isinstance(p, dict) or not str(p.get("name", "")).strip():
            continue
        out["props"].append({
            "class": str(p.get("class") or p.get("className") or ""),
            "name": str(p["name"]).strip(),
            "type": str(p.get("type") or p.get("dataType") or "xsd:string"),
            "nullable": not bool(p.get("required")),
            "default": str(p.get("default") or p.get("defaultVal") or ""),
            "enum": str(p.get("enum") or p.get("enumValues") or ""),
            "range": str(p.get("range") or p.get("valueRange") or ""),
            "stateField": bool(p.get("stateField") or p.get("isStateField")),
            "comment": str(p.get("comment") or ""),
        })
    for s in doc.get("state_transitions") or []:
        if not isinstance(s, dict) or not str(s.get("to", "")).strip():
            continue
        out["states"].append({
            "class": str(s.get("class") or s.get("className") or ""),
            "from": str(s.get("from") or ""), "to": str(s["to"]).strip(),
            "initial": bool(s.get("initial")), "terminal": bool(s.get("terminal")),
            "guard": str(s.get("guard") or ""),
        })
    for c in doc.get("constraints") or []:
        if not isinstance(c, dict) or not str(c.get("name", "")).strip():
            continue
        out["constraints"].append({
            "name": str(c["name"]).strip(), "ctype": str(c.get("ctype") or "Cardinality"),
            "expr": str(c.get("expr") or ""), "severity": str(c.get("severity") or "Violation"),
        })
    for r2 in doc.get("rules") or []:
        if not isinstance(r2, dict) or not str(r2.get("code", "")).strip():
            continue
        out["rules"].append({
            "code": str(r2["code"]).strip(), "name": str(r2.get("name") or ""),
            "swrl": str(r2.get("swrl") or ""), "priority": r2.get("priority"),
            "enabled": r2.get("enabled") is not False,
        })
    for e in doc.get("event_defs") or []:
        if not isinstance(e, dict) or not str(e.get("name", "")).strip():
            continue
        out["event_defs"].append({
            "name": str(e["name"]).strip(), "class": str(e.get("class") or e.get("className") or ""),
            "triggerType": str(e.get("triggerType") or "属性变更"),
            "timeSemantics": str(e.get("timeSemantics") or "Instant"),
            "payload": str(e.get("payload") or "[]"), "description": str(e.get("description") or ""),
        })
    for t in doc.get("timeline") or []:
        if not isinstance(t, dict) or not str(t.get("name", "")).strip():
            continue
        out["timeline"].append({
            "name": str(t["name"]).strip(), "ttype": str(t.get("ttype") or "Instant"),
            "rel": str(t.get("rel") or ""), "owner": str(t.get("owner") or ""),
            "pos": int(t.get("pos") or 0), "width": int(t.get("width") or 10),
        })
    for x in doc.get("individuals") or []:
        if not isinstance(x, dict) or not str(x.get("iri", "")).strip():
            continue
        out["individuals"].append({
            "iri": str(x["iri"]).strip(), "type": str(x.get("type") or x.get("type_name") or ""),
            "props": str(x.get("props") or ""), "note": str(x.get("note") or ""),
        })
    for m in doc.get("mappings") or []:
        if not isinstance(m, dict) or not str(m.get("ontoType", "")).strip():
            continue
        out["mappings"].append({
            "ontoType": str(m["ontoType"]).strip(),
            "physicalType": str(m.get("physicalType") or ""),
            "kind": str(m.get("kind") or "node"),
        })
    return out


# ========== OWL 风格 YAML（TBox + ABox + SWRL 规则）==========
# 结构：
# prefixes: {pao: "https://...#"}
# ontology: {iri: "..."}
# classes: {Customer: {label: 客户, category: 主体, subClassOf: Agent, disjointWith: [...]}}
# datatypeProperties: {customerId: {domain: Customer, range: string, label: 客户编号}}
# objectProperties: {appliesFor: {domain: Customer, range: AccountOpeningApplication, label: 申请开立}}
# accountTypeEnums: {AccountTypeClassI: {type: ClassIAccount, label: Ⅰ类账户类型}}
# rules: {R01: {id, name, type, natural, body, head, executable: false}}
# individuals: {CUST001: {type: AdultChineseCitizen, props: {...}, rels: {holdsDocument: [DOC_IDCARD]}}}
_XSD_MAP = {
    "string": "xsd:string", "text": "xsd:string", "integer": "xsd:integer", "int": "xsd:integer",
    "long": "xsd:long", "decimal": "xsd:decimal", "number": "xsd:decimal", "double": "xsd:double",
    "float": "xsd:float", "boolean": "xsd:boolean", "bool": "xsd:boolean", "date": "xsd:date",
    "datetime": "xsd:dateTime", "time": "xsd:time", "anyuri": "xsd:anyURI",
}


def _xsd_type(value):
    s = str(value or "string").strip()
    if s.lower().startswith("xsd:"):
        return s
    return _XSD_MAP.get(s, _XSD_MAP.get(s.lower(), "xsd:string"))


def _is_owl_yaml_doc(doc):
    """OWL 风格：classes 是「类名 → 定义」的映射，而非简单 YAML 的列表。"""
    return isinstance(doc, dict) and isinstance(doc.get("classes"), dict)


def _section_map(doc, key):
    """取「键 → 定义」映射段；写成列表等非映射结构时给出可读错误，避免 .items() 崩溃。"""
    v = doc.get(key)
    if not v:
        return {}
    if not isinstance(v, dict):
        kind = "列表" if isinstance(v, (list, tuple)) else type(v).__name__
        raise ValueError("%s 需为「键 → 定义」映射（mapping），当前为%s；请按提示词 schema 输出" % (key, kind))
    return v


_FENCE_HEAD = re.compile(r"```[A-Za-z0-9_+-]*")


def strip_yaml_fence(text):
    """剥离 ``` / ```yaml 围栏，返回纯 YAML。

    兼容三种残缺写法：成对围栏、只有开头围栏、只有结尾围栏
    （小模型常漏掉开头围栏只回一个结尾 ```，不能把它当 YAML 正文）。
    """
    s = (text or "").strip()
    if s.startswith("```"):
        nl = s.find("\n")
        if nl < 0:
            return ""
        if _FENCE_HEAD.fullmatch(s[:nl].strip()):
            s = s[nl + 1:]
    while s.rstrip().endswith("```"):
        s = s.rstrip()[:-3]
    return s.strip()


def _as_list(v):
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v]


def _norm_entity_mapping(v):
    """步骤实体映射：[{entity, role, kind, source, props:[...]}]，兼容字符串写法。

    kind（v1.1）：participant=步骤参与者，resource=被处理/引用的要素；缺省时由消费方推断。
    source：actor / entity / mapping，标记角色绑定的证据来源。
    """
    out = []
    for e in _as_list(v):
        if isinstance(e, str):
            name = e.strip()
            if name:
                out.append({"entity": name, "role": "", "kind": "", "source": "", "props": []})
            continue
        if not isinstance(e, dict):
            continue
        name = str(e.get("entity") or e.get("class") or e.get("name") or "").strip()
        if not name:
            continue
        out.append({
            "entity": name,
            "role": str(e.get("role") or ""),
            "kind": str(e.get("kind") or "").strip().lower(),
            "source": str(e.get("source") or "").strip().lower(),
            "props": [str(x).strip() for x in _as_list(e.get("props")) if str(x).strip()],
        })
    return out


def _norm_property_mapping(v):
    """步骤属性映射：[{from, to, relation}]。"""
    out = []
    for m in _as_list(v):
        if not isinstance(m, dict):
            continue
        frm = str(m.get("from") or m.get("source") or "").strip()
        to = str(m.get("to") or m.get("target") or "").strip()
        if not (frm or to):
            continue
        out.append({"from": frm, "to": to, "relation": str(m.get("relation") or "")})
    return out


def _norm_refs(v):
    return [str(x).strip() for x in _as_list(v) if str(x).strip()]


def _parse_enums(doc):
    """枚举个体（accountTypeEnums 等）：{名称: {type, label}} → ABox 个体。"""
    out = []
    for key, x in _section_map(doc, "accountTypeEnums").items():
        x = x if isinstance(x, dict) else {}
        out.append({
            "iri": str(key).strip(),
            "type": str(x.get("type") or "").strip(),
            "props": json.dumps({"props": {"label": x.get("label") or ""}, "rels": {}}, ensure_ascii=False),
            "note": str(x.get("label") or "枚举个体"),
        })
    return out


def _parse_rules(doc):
    """解析规则：优先 dataRules / flowRules（合并 *RuleMappings），回退旧 rules 写法。"""
    out, executable, mapped = [], 0, 0
    for category in ("data", "flow"):
        group = _section_map(doc, category + "Rules")
        maps = _section_map(doc, category + "RuleMappings")
        if not isinstance(group, dict):
            continue
        if not isinstance(maps, dict):
            maps = {}
        for code, r in group.items():
            r = r if isinstance(r, dict) else {}
            body = str(r.get("body") or "").strip()
            head = str(r.get("head") or "").strip()
            natural = str(r.get("natural") or "").strip()
            if not (body or head or natural):
                continue
            rid = str(r.get("id") or code).strip()
            mp = (maps or {}).get(code) or (maps or {}).get(rid) or {}
            mp = mp if isinstance(mp, dict) else {}
            mapping = {}
            if mp:
                mapping = {
                    "rule": str(mp.get("rule") or ""),
                    "constrainedEntity": str(mp.get("constrainedEntity") or ""),
                    "constrainedProps": _norm_refs(mp.get("constrainedProps")),
                    "semantics": str(mp.get("semantics") or ""),
                    "boundStep": str(mp.get("boundStep") or ""),
                    "stepName": str(mp.get("stepName") or ""),
                    "event": str(mp.get("event") or ""),
                    "entities": _norm_refs(mp.get("entities")),
                    "mappedProps": _norm_refs(mp.get("mappedProps")),
                    "outcome": str(mp.get("outcome") or ""),
                }
                mapped += 1
            runnable = bool(r.get("executable"))
            executable += 1 if runnable else 0
            out.append({
                "code": rid or code,
                "name": str(r.get("name") or code),
                "swrl": "%s -> %s" % (body or natural or "—", head or "—"),
                "priority": "P1" if runnable else "P2",
                "enabled": runnable,
                "description": natural or str(mapping.get("semantics") or ""),
                "category": category,
                "level": str(r.get("level") or ""),
                "boundStep": str(r.get("boundStep") or mapping.get("boundStep") or ""),
                "boundEvent": str(r.get("event") or mapping.get("event") or ""),
                "constrainedEntity": str(r.get("constrainedEntity") or mapping.get("constrainedEntity") or ""),
                "constrainedProps": _norm_refs(r.get("constrainedProps") or mapping.get("constrainedProps")),
                "mapping": mapping,
            })
    if out:
        return out, executable, mapped

    # 旧写法：rules: {R01: {id, name, body, head, executable}}
    for code, r in (doc.get("rules") or {}).items():
        r = r if isinstance(r, dict) else {}
        body, head = str(r.get("body") or "").strip(), str(r.get("head") or "").strip()
        if not body or not head:
            continue
        runnable = bool(r.get("executable"))
        executable += 1 if runnable else 0
        out.append({
            "code": str(r.get("id") or code), "name": str(r.get("name") or code),
            "swrl": "%s -> %s" % (body, head),
            "priority": "P1" if runnable else "P2",
            "enabled": runnable,
            "description": str(r.get("natural") or ""),
            "category": str(r.get("category") or ""),
            "level": str(r.get("level") or ""),
            "boundStep": str(r.get("boundStep") or ""),
            "boundEvent": str(r.get("event") or ""),
            "constrainedEntity": str(r.get("constrainedEntity") or ""),
            "constrainedProps": _norm_refs(r.get("constrainedProps")),
            "mapping": {},
        })
    return out, executable, mapped



def _parse_processes(doc, classes, individuals):
    """从 YAML 中抽取业务流程，供建模流水线展示。

    兼容两种写法：
      1) 显式 processes: {code: {name, steps: [{no, name, actor, input, output}]}}
      2) OWL 风格 ABox：个体 type 继承 Process / ProcessStep，流程用 comprises 关联步骤，
         步骤用 stepNo / stepName / actor / input / output 描述。
    """
    def _int(v):
        try:
            return int(str(v).strip())
        except (TypeError, ValueError):
            return 0

    out = []
    explicit = doc.get("processes")
    if isinstance(explicit, dict) and explicit:
        for code, p in explicit.items():
            p = p if isinstance(p, dict) else {}
            steps = []
            for i, s in enumerate(p.get("steps") or []):
                s = s if isinstance(s, dict) else {}
                steps.append({
                    "code": str(s.get("code") or s.get("id") or ("S%d" % (i + 1))),
                    "no": _int(s.get("no") or s.get("stepNo") or (i + 1)),
                    "name": str(s.get("name") or s.get("label") or ""),
                    "actor": str(s.get("actor") or ""),
                    "input": str(s.get("input") or ""),
                    "output": str(s.get("output") or ""),
                    "class_name": str(s.get("type") or ""),
                    "description": str(s.get("description") or s.get("desc") or ""),
                    "purpose": str(s.get("purpose") or s.get("stepPurpose") or ""),
                    "entity_mapping": _norm_entity_mapping(s.get("entityMapping") or s.get("entities")),
                    "property_mapping": _norm_property_mapping(s.get("propertyMapping") or s.get("propMapping")),
                    "rule_refs": _norm_refs(s.get("rules") or s.get("appliesRule")),
                    "entity_refs": _norm_refs(s.get("involves") or s.get("involvesEntity")),
                })
            if steps:
                out.append({
                    "code": str(p.get("id") or code),
                    "name": str(p.get("name") or p.get("label") or p.get("id") or code),
                    "comment": str(p.get("comment") or p.get("description") or ""),
                    "steps": steps,
                })
        if out:
            return out

    parent_of = {c["name"]: (c.get("parent") or "") for c in classes}

    def _is_a(name, target):
        seen = set()
        while name and name not in seen:
            if name == target:
                return True
            seen.add(name)
            name = parent_of.get(name, "")
        return False

    items = {}
    for x in individuals:
        try:
            payload = json.loads(x.get("props") or "{}")
        except (TypeError, ValueError):
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        items[x["iri"]] = {"type": x.get("type") or "",
                           "props": payload.get("props") or {},
                           "rels": payload.get("rels") or {}}

    step_items = {k: v for k, v in items.items()
                  if _is_a(v["type"], "ProcessStep") or "stepNo" in (v["props"] or {})}
    proc_items = {k: v for k, v in items.items()
                  if k not in step_items and (
                      (_is_a(v["type"], "Process") and not _is_a(v["type"], "ProcessStep"))
                      or "comprises" in (v["rels"] or {}))}
    single = len(proc_items) == 1

    def _step(code, it):
        sp = it["props"] or {}
        rel = it["rels"] or {}
        return {
            "code": code,
            "no": _int(sp.get("stepNo") or sp.get("no") or 0),
            "name": str(sp.get("stepName") or sp.get("name") or ""),
            "actor": str(sp.get("actor") or ""),
            "input": str(sp.get("input") or ""),
            "output": str(sp.get("output") or ""),
            "class_name": it["type"],
            "description": str(sp.get("description") or sp.get("desc") or ""),
            "purpose": str(sp.get("stepPurpose") or sp.get("purpose") or ""),
            "entity_mapping": _norm_entity_mapping(sp.get("entityMapping")),
            "property_mapping": _norm_property_mapping(sp.get("propertyMapping")),
            "rule_refs": _norm_refs(rel.get("appliesRule")) + _norm_refs(rel.get("constrainedBy")),
            "entity_refs": _norm_refs(rel.get("involvesEntity")),
        }

    for code, p in proc_items.items():
        members = (p["rels"] or {}).get("comprises") or []
        if isinstance(members, str):
            members = [members]
        pairs = [(m, items[m]) for m in members if m in items]
        if not pairs and single:
            pairs = list(step_items.items())
        steps = [_step(c, it) for c, it in pairs]
        if not steps:
            continue
        steps.sort(key=lambda s: (s["no"] or 0))
        name = str((p["props"] or {}).get("processName") or (p["props"] or {}).get("name") or code)
        out.append({"code": code, "name": name,
                    "comment": str((p["props"] or {}).get("description") or name),
                    "steps": steps})
    return out


def parse_owl_yaml(text):
    """解析 OWL 风格 YAML（TBox/ABox/SWRL）为 import_onto 可消费的统一结构。"""
    try:
        doc = yaml.safe_load(text or "")
    except yaml.YAMLError as e:
        raise ValueError(f"YAML 语法错误：{str(e).splitlines()[0][:120]}")
    if not _is_owl_yaml_doc(doc):
        raise ValueError("不是 OWL 风格 YAML（classes 需为「类名 → 定义」映射）")

    classes = []
    for name, c in (doc.get("classes") or {}).items():
        c = c if isinstance(c, dict) else {}
        classes.append({
            "name": str(name).strip(),
            "comment": str(c.get("label") or ""),
            "alias": str(c.get("label") or ""),
            "category": str(c.get("category") or ""),
            "parent": str(c.get("subClassOf") or ""),
        })

    props = []
    for name, p in _section_map(doc, "datatypeProperties").items():
        p = p if isinstance(p, dict) else {}
        props.append({
            "class": str(p.get("domain") or "").strip(),
            "name": str(name).strip(),
            "type": _xsd_type(p.get("range")),
            "nullable": True, "default": "", "enum": "", "range": "",
            "stateField": False, "comment": str(p.get("label") or ""),
        })

    rels, rel_skipped = [], []
    class_names = {c["name"] for c in classes}
    for name, p in _section_map(doc, "objectProperties").items():
        p = p if isinstance(p, dict) else {}
        subj, obj = str(p.get("domain") or "").strip(), str(p.get("range") or "").strip()
        if not subj:
            # 未声明 domain 的对象属性不丢弃：挂到根类 Thing 上，保留 TBox 完整性
            subj = "Thing" if "Thing" in class_names else ""
        if not subj or not obj:
            rel_skipped.append(str(name))
            continue
        rels.append({
            "name": str(name).strip(), "subj": subj, "obj": obj,
            "cardinality": "many", "nullable": True,
            "inherits": str(p.get("inverseOf") or ""), "comment": str(p.get("label") or ""),
        })

    rules, executable, rule_mappings = _parse_rules(doc)

    individuals = []
    for iri, x in _section_map(doc, "individuals").items():
        x = x if isinstance(x, dict) else {}
        individuals.append({
            "iri": str(iri).strip(),
            "type": str(x.get("type") or "").strip(),
            "props": json.dumps({"props": x.get("props") or {}, "rels": x.get("rels") or {}}, ensure_ascii=False),
            "note": str(x.get("label") or "ABox 实例"),
        })
    enums = _parse_enums(doc)
    known = {x["iri"] for x in individuals}
    individuals.extend(x for x in enums if x["iri"] not in known)

    processes = _parse_processes(doc, classes, individuals)

    stats = {
        "style": "owl",
        "classes": len(classes), "objectProperties": len(rels),
        "datatypeProperties": len(props), "rules": len(rules),
        "executableRules": executable, "ruleMappings": rule_mappings,
        "enums": len(enums), "individuals": len(individuals),
        "processes": len(processes),
        "processSteps": sum(len(p["steps"]) for p in processes),
        "skippedObjectProperties": rel_skipped,
    }
    return {
        "classes": classes, "rels": rels, "props": props,
        "states": [], "constraints": [], "rules": rules,
        "event_defs": [], "timeline": [], "individuals": individuals,
        "processes": processes, "mappings": [],
        "stats": stats,
    }


def parse_yaml_any(text):
    """自动识别 YAML 结构：OWL 风格（TBox/ABox/SWRL）或简单 DSL，返回 (parsed, style)。"""
    try:
        doc = yaml.safe_load(text or "")
    except yaml.YAMLError as e:
        raise ValueError(f"YAML 语法错误：{str(e).splitlines()[0][:120]}")
    if _is_owl_yaml_doc(doc):
        return parse_owl_yaml(text), "owl"
    return parse_yaml(text), "simple"


def to_yaml(oid_data):
    """将本体全量要素导出为 YAML（对象 / 关系 / 字段 / 状态流转 / 约束 / 规则 / 事件 / 时间窗 / 个体 / 映射）"""
    doc = {"classes": [], "rels": []}
    for c in oid_data["classes"]:
        item = {"name": c["name"]}
        if c.get("parent_name"):
            item["parent"] = c["parent_name"]
        if c.get("alias"):
            item["alias"] = c["alias"]
        if c.get("category"):
            item["category"] = c["category"]
        if c.get("pk_hint"):
            item["pkHint"] = c["pk_hint"]
        if c.get("comment"):
            item["comment"] = c["comment"]
        doc["classes"].append(item)
    for r in oid_data["rels"]:
        item = {"name": r["name"], "subj": r["subj_class"], "obj": r["obj_class"],
                "cardinality": r.get("cardinality", "many"), "nullable": bool(r.get("nullable", 1))}
        if r.get("inherits_from"):
            item["inherits"] = r["inherits_from"]
        if r.get("comment"):
            item["comment"] = r["comment"]
        doc["rels"].append(item)

    props = []
    for p in oid_data.get("props") or []:
        item = {"class": p.get("class_name"), "name": p.get("name"), "type": p.get("data_type") or "xsd:string"}
        if not p.get("nullable", 1):
            item["required"] = True
        if p.get("default_val"):
            item["default"] = p["default_val"]
        if p.get("enum_values"):
            item["enum"] = p["enum_values"]
        if p.get("value_range"):
            item["range"] = p["value_range"]
        if p.get("is_state_field"):
            item["stateField"] = True
        if p.get("comment"):
            item["comment"] = p["comment"]
        props.append(item)
    if props:
        doc["props"] = props

    transitions = []
    for s in oid_data.get("states") or []:
        item = {"class": s.get("class_name"), "from": s.get("from_state") or "", "to": s.get("to_state") or ""}
        if s.get("is_initial"):
            item["initial"] = True
        if s.get("is_terminal"):
            item["terminal"] = True
        if s.get("guard_expr"):
            item["guard"] = s["guard_expr"]
        transitions.append(item)
    if transitions:
        doc["state_transitions"] = transitions

    constraints = []
    for c in oid_data.get("constraints") or []:
        item = {"name": c.get("name"), "ctype": c.get("ctype") or "Cardinality"}
        if c.get("expr"):
            item["expr"] = c["expr"]
        if c.get("severity"):
            item["severity"] = c["severity"]
        constraints.append(item)
    if constraints:
        doc["constraints"] = constraints

    rules = []
    for r in oid_data.get("rules") or []:
        item = {"code": r.get("rule_code"), "name": r.get("name") or ""}
        if r.get("swrl"):
            item["swrl"] = r["swrl"]
        if r.get("priority") is not None:
            item["priority"] = r["priority"]
        if r.get("enabled") is not None:
            item["enabled"] = bool(r["enabled"])
        rules.append(item)
    if rules:
        doc["rules"] = rules

    event_defs = []
    for e in oid_data.get("event_defs") or []:
        item = {"name": e.get("name"), "class": e.get("class_name") or "",
                "triggerType": e.get("trigger_type") or "属性变更"}
        if e.get("time_semantics"):
            item["timeSemantics"] = e["time_semantics"]
        if e.get("payload") and e["payload"] not in ("[]", ""):
            item["payload"] = e["payload"]
        if e.get("description"):
            item["description"] = e["description"]
        event_defs.append(item)
    if event_defs:
        doc["event_defs"] = event_defs

    timeline = []
    for t in oid_data.get("timeline") or []:
        item = {"name": t.get("name"), "ttype": t.get("ttype") or "Instant"}
        for src, dst in (("rel", "rel"), ("owner", "owner")):
            if t.get(src):
                item[dst] = t[src]
        if t.get("pos") is not None:
            item["pos"] = t["pos"]
        if t.get("width") is not None:
            item["width"] = t["width"]
        timeline.append(item)
    if timeline:
        doc["timeline"] = timeline

    individuals = []
    for x in oid_data.get("individuals") or []:
        item = {"iri": x.get("iri"), "type": x.get("type_name") or ""}
        if x.get("props"):
            item["props"] = x["props"]
        if x.get("note"):
            item["note"] = x["note"]
        individuals.append(item)
    if individuals:
        doc["individuals"] = individuals

    mappings = []
    for m in oid_data.get("mappings") or []:
        mappings.append({"ontoType": m.get("onto_type"), "physicalType": m.get("physical_type"),
                         "kind": m.get("kind") or "node"})
    if mappings:
        doc["mappings"] = mappings

    return yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, default_flow_style=False)


def to_ttl(oid_data):
    """将本体（对象 / 关系 / 字段）导出为 Turtle；约束、规则、时间窗等请用 YAML 全量导出"""
    lines = ["@prefix : <urn:onto:> .",
             "# 字段、约束、规则、事件、时间窗与映射请使用 YAML 导出/导入", ""]
    for c in oid_data["classes"]:
        seg = f"<{c['name']}> a :Class"
        if c.get("comment"):
            seg += f' ; comment "{c["comment"]}"'
        lines.append(seg + " .")
    for r in oid_data["rels"]:
        seg = (f"<{r['name']}> a :Relation ; domain <{r['subj_class']}> ; "
               f"range <{r['obj_class']}> ; cardinality \"{r['cardinality']}\" ; nullable {'false' if not r['nullable'] else 'true'}")
        if r.get("inherits_from"):
            seg += f" ; inherits <{r['inherits_from']}>"
        if r.get("comment"):
            seg += f' ; comment "{r["comment"]}"'
        lines.append(seg + " .")
    for p in oid_data.get("props") or []:
        seg = (f"<{p.get('name')}> a :Property ; domain <{p.get('class_name')}> ; "
               f"datatype \"{p.get('data_type') or 'xsd:string'}\" ; "
               f"nullable {'true' if p.get('nullable', 1) else 'false'}")
        if p.get("default_val"):
            seg += f' ; default "{p["default_val"]}"'
        if p.get("enum_values"):
            seg += f' ; enum "{p["enum_values"]}"'
        if p.get("comment"):
            seg += f' ; comment "{p["comment"]}"'
        lines.append(seg + " .")
    return "\n".join(lines)
