# -*- coding: utf-8 -*-
"""流程参与关系派生（参与者 ↔ 流程步骤）

参与不是类继承：只有当流程步骤定义了执行主体 / 实体角色后，实体类才成为该步骤的
参与者。本模块是只读聚合，不改本体公理，供概念图谱画「参与者 → 步骤」边：

证据优先级
  1) entity_map[].kind == participant  显式声明（最高置信）
  2) role 关键词推断                    参与者词优先于资源词（中置信）
  3) 步骤 actor 文本归一化              客户/银行 → Customer + BankOrganization
  4) 事件定义 payload.actor             仅补强，不单独造边

资源类角色（凭证、材料、申请、账户、限额、规则、介质、功能）不产生参与边，
避免把「被开立的账户」误画成流程参与者。
"""
import json
import re

from app.mapper import onto_mapper as db

PARTICIPANT_STRONG = (
    "申请人", "账户所有人", "受理机构", "经办", "审批", "代理人", "监护人",
    "签约方", "开户人", "操作员", "柜员", "复核",
)
PARTICIPANT_WEAK = (
    "客户", "未成年人", "银行", "网点", "机构", "渠道", "系统", "军人",
    "居民", "公民", "边民",
)
RESOURCE_WORDS = (
    "凭证", "材料", "证明", "申请", "账户", "限额", "规则", "功能", "介质",
    "条件", "协议", "单据", "证件",
)

_ACTOR_SPLIT = re.compile(r"[\/、,，;；+＋]")
_SPACE = re.compile(r"\s+")

CONFIDENCE_RANK = {"low": 1, "medium": 2, "high": 3}


def _plain(s):
    return _SPACE.sub("", str(s or ""))


def classify_role(role):
    """按角色词判断是参与者还是被处理要素；返回 participant / resource / ''。"""
    text = _plain(role)
    if not text:
        return ""
    score = 0
    for w in PARTICIPANT_STRONG:
        if w in text:
            score += 3
    for w in PARTICIPANT_WEAK:
        if w in text:
            score += 1
    for w in RESOURCE_WORDS:
        if w in text:
            score -= 2
    if score > 0:
        return "participant"
    if score < 0:
        return "resource"
    return ""


def _classes(oid):
    rows = db.rows("SELECT name, parent_name, alias FROM tb_onto_class WHERE ontology_id=?", (oid,))
    return rows


def _ancestors(name, parent_of):
    out = []
    cur = name
    seen = set()
    while cur and cur not in seen:
        seen.add(cur)
        out.append(cur)
        cur = parent_of.get(cur, "")
    return out


def _agent_classes(classes):
    parent_of = {c["name"]: c.get("parent_name") or "" for c in classes}
    out = []
    for c in classes:
        chain = _ancestors(c["name"], parent_of)
        if "Agent" in chain:
            out.append({**c, "depth": chain.index("Agent")})
    return out


def _alias_segments(c):
    segs = [s.strip() for s in re.split(r"[\/、,，]", str(c.get("alias") or "")) if s.strip()]
    return [s for s in segs if s]


def match_actor(fragment, agents):
    """把 actor 文本片段归一化到 Agent 子树中的实体类，返回 (class, conf)。"""
    frag = _plain(fragment)
    if not frag:
        return None, None
    exact, part, contains = [], [], []
    for c in agents:
        name = c["name"]
        aliases = _alias_segments(c)
        if _plain(name).lower() == frag.lower():
            exact.append(c)
            continue
        if _plain(c.get("alias")) == frag:
            exact.append(c)
            continue
        if frag in [ _plain(a) for a in aliases ]:
            part.append(c)
            continue
        hit_start, hit_mid = False, False
        for a in aliases:
            pa = _plain(a)
            if not pa:
                continue
            if pa.startswith(frag):
                hit_start = True
            elif frag in pa or pa in frag:
                hit_mid = True
        if hit_start or hit_mid:
            contains.append((0 if hit_start else 1, c))
    if exact:
        return exact[0], "high"
    if part:
        return part[0], "medium"
    if contains:
        contains.sort(key=lambda x: (x[0], x[1].get("depth", 99), len(x[1]["name"])))
        return contains[0][1], "medium"
    return None, None


def _actor_fragments(actor):
    return [x.strip() for x in _ACTOR_SPLIT.split(str(actor or "")) if x.strip()]


def _load_steps(oid):
    procs = db.rows("SELECT id, code, name FROM tb_onto_process WHERE ontology_id=? ORDER BY id", (oid,))
    steps = db.rows(
        "SELECT id, process_id, step_no, code, name, actor, class_name, entity_map "
        "FROM tb_onto_process_step WHERE ontology_id=? ORDER BY step_no, id", (oid,))
    pmap = {p["id"]: p for p in procs}
    out = []
    for s in steps:
        p = pmap.get(s["process_id"]) or {}
        try:
            entity_map = json.loads(s.get("entity_map") or "[]")
        except (TypeError, ValueError):
            entity_map = []
        if not isinstance(entity_map, list):
            entity_map = []
        out.append({**s, "process_code": p.get("code") or "", "process_name": p.get("name") or "",
                    "entity_map": entity_map})
    return procs, out


def _event_actors(oid):
    """事件定义 payload 中的 actor，按步骤序号归集，用于补强证据。"""
    rows = db.rows("SELECT payload FROM tb_onto_event_def WHERE ontology_id=?", (oid,))
    out = {}
    for r in rows:
        try:
            payload = json.loads(r.get("payload") or "{}")
        except (TypeError, ValueError):
            payload = {}
        no = payload.get("stepNo")
        actor = payload.get("actor") or ""
        if no is None or not actor:
            continue
        out.setdefault(str(no), []).append(str(actor))
    return out


def build(oid):
    classes = _classes(oid)
    if not classes:
        return {"ontologyId": oid, "participations": [], "unbound": [],
                "totals": {"processes": 0, "steps": 0, "participants": 0, "classes": 0, "unbound": 0}}
    by_name = {c["name"]: c for c in classes}
    agents = _agent_classes(classes)
    procs, steps = _load_steps(oid)
    actors_by_step = _event_actors(oid)

    participations = []
    unbound = []

    for s in steps:
        step_no = s.get("step_no")
        target_name = s.get("class_name") or ""
        if not target_name or target_name not in by_name:
            continue
        baseline = {
            "target": {
                "type": "step",
                "className": target_name,
                "alias": by_name[target_name].get("alias") or "",
                "stepNo": step_no,
                "stepName": s.get("name") or "",
                "processCode": s.get("process_code") or "",
                "processName": s.get("process_name") or "",
            }
        }
        found = {}  # className -> entry

        def add(cls_name, role, conf, source, evidence):
            if cls_name not in by_name or cls_name == target_name:
                return
            ent = found.get(cls_name)
            if ent is None:
                ent = {
                    **baseline,
                    "className": cls_name,
                    "alias": by_name[cls_name].get("alias") or "",
                    "role": role or "",
                    "confidence": conf,
                    "sources": [source],
                    "evidence": evidence,
                    "stage": s.get("name") or "",
                }
                found[cls_name] = ent
                return
            if role and not ent["role"]:
                ent["role"] = role
            if source not in ent["sources"]:
                ent["sources"].append(source)
            if CONFIDENCE_RANK.get(conf, 0) > CONFIDENCE_RANK.get(ent["confidence"], 0):
                ent["confidence"] = conf
            if evidence and evidence not in ent["evidence"]:
                ent["evidence"] = ent["evidence"] + "；" + evidence

        for e in s["entity_map"]:
            cls_name = str(e.get("entity") or "").strip()
            role = str(e.get("role") or "").strip()
            explicit_kind = str(e.get("kind") or "").strip().lower()
            kind = explicit_kind or classify_role(role)
            source = str(e.get("source") or "").strip().lower() or "entity"
            if not cls_name or cls_name not in by_name:
                continue
            if kind != "participant":
                continue
            conf = "high" if explicit_kind else "medium"
            add(cls_name, role, conf, "entity_map" if source == "entity" else source,
                "STEP%s · %s" % (step_no, role or cls_name))

        fragments = _actor_fragments(s.get("actor"))
        fragments += _actor_fragments("、".join(actors_by_step.get(str(step_no), [])))
        seen_frag = set()
        for frag in fragments:
            if frag in seen_frag:
                continue
            seen_frag.add(frag)
            cls, conf = match_actor(frag, agents)
            if cls:
                add(cls["name"], "", conf or "medium", "actor",
                    "STEP%s · actor「%s」→ %s" % (step_no, frag, cls["name"]))
            else:
                unbound.append({
                    "actor": frag,
                    "stepNo": step_no,
                    "stepName": s.get("name") or "",
                    "processCode": s.get("process_code") or "",
                    "reason": "actor 文本未匹配到 Agent 子树中的实体类",
                })

        participations.extend(found.values())

    participations.sort(key=lambda x: (x["target"]["stepNo"] or 0, x["className"]))
    dedup, seen = [], set()
    for p in participations:
        key = (p["className"], p["target"]["className"], p["target"]["stepNo"])
        if key in seen:
            continue
        seen.add(key)
        dedup.append(p)

    return {
        "ontologyId": oid,
        "participations": dedup,
        "unbound": unbound,
        "totals": {
            "processes": len(procs),
            "steps": len(steps),
            "participants": len({p["className"] for p in dedup}),
            "classes": len(classes),
            "unbound": len(unbound),
        },
    }
