# -*- coding: utf-8 -*-
"""本体全模态检索与分析中心（OntoQuery v2）

检索范围覆盖 8 类本体要素：
业务对象 / 字段属性 / 对象关系 / 状态机 / 防呆约束 / 推导规则 / 事件与时间窗 / 物理映射与个体。

检索方式：
- rag         混合召回（关键词 + 全文 + bge-m3 向量，RRF 融合）+ 38104 精排 + LLM 带引用综述
- semantic    仅向量语义召回（跨术语近义）
- ai_analyze  混合召回 + 影响链梳理（对象→属性→关系→约束→规则）+ LLM 深度分析
- fulltext    词频加权全文匹配
- keyword     名称 / 编号 / IRI 精确与前缀匹配

数据源：
- onto        读取在线本体
- file        解析上传文件（.ttl/.yaml/.json/.csv/.md/.txt），可 join_online 联合检索

输出：5 阶段真实耗时、命中要素（含类型标签与定位步骤）、引用编号、AI 综述、
结构化分析报告（Markdown）。
"""
import asyncio
import json
import os
import re
import time
from collections import deque

import httpx
from fastapi import HTTPException

from app.common import llm_client
from app.mapper import onto_mapper as db

EM_BASE = os.environ.get("EM_BASE", "http://localhost:38103").rstrip("/")
RR_BASE = os.environ.get("RR_BASE", "http://localhost:38104").rstrip("/")
DEFAULT_EM_MODEL = os.environ.get("EM_MODEL", "bge-m3")
DEFAULT_RR_MODEL = os.environ.get("RR_MODEL", "bge-reranker-v2-m3")

# 要素类型 → (展示名, 对应建模流水线步骤)
ELEMENTS = {
    "class": ("业务对象", 0),
    "prop": ("字段属性", 1),
    "rel": ("对象关系", 1),
    "state": ("状态机", 1),
    "constraint": ("防呆约束", 2),
    "rule": ("推导规则", 2),
    "event": ("事件与时间窗", 4),
    "mapping": ("物理映射与个体", 3),
    "instance": ("图谱实例", 3),
    "file": ("上传文件片段", 3),
}

# 关系语义反转：A --rel--> B 时，B 相对 A 的称呼（正向）与 A 相对 B 的称呼（反向）。
# 只做「名字对不上但语义等价」的映射，例如问题问「儿子」而图里存的是「父子」边。
_REL_FWD = {
    "父子": "儿子", "父女": "女儿", "母子": "儿子", "母女": "女儿",
    "夫妻": "配偶", "祖孙": "孙辈", "兄弟姐妹": "兄弟姐妹",
    "男女朋友": "伴侣", "属于辈分": "辈分",
}
_REL_INV = {
    "父子": "父亲", "父女": "父亲", "母子": "母亲", "母女": "母亲",
    "夫妻": "配偶", "祖孙": "祖辈", "兄弟姐妹": "兄弟姐妹",
    "男女朋友": "伴侣", "属于辈分": "所属辈分",
}
_REL_ORDER = ["父亲", "母亲", "儿子", "女儿", "妻子", "丈夫", "配偶", "前妻", "前夫",
              "女朋友", "男朋友", "伴侣", "兄弟", "姐妹", "祖辈", "孙辈", "辈分"]
# 按对方性别决定称呼的关系：夫妻 → 妻子/丈夫，男女朋友 → 女朋友/男朋友
_GENDERED_REL = {"夫妻": ("妻子", "丈夫"), "男女朋友": ("女朋友", "男朋友")}

MODES = {
    "rag": "RAG 混合检索",
    "semantic": "AI 语义检索",
    "ai_analyze": "AI 深度分析",
    "fulltext": "全文检索",
    "keyword": "关键词检索",
}

_MODE_ALIAS = {
    "hybrid": "rag", "ai": "rag", "r": "rag",
    "sem": "semantic", "vector": "semantic", "embed": "semantic",
    "analyze": "ai_analyze", "analysis": "ai_analyze", "deep": "ai_analyze",
    "full": "fulltext", "text": "fulltext",
    "kw": "keyword", "key": "keyword",
}

MAX_CORPUS = 4000
SEM_MAX = 260
STAGE_LABELS = {
    "load": "查询解析与数据源装载",
    "recall": "多路要素召回",
    "rerank": "Cross-Encoder 语义精排",
    "link": "本体拓扑与规则链路关联",
    "synth": "AI 综述分析 / 报告合成",
}


def _norm_mode(mode):
    m = (mode or "rag").strip().lower()
    return _MODE_ALIAS.get(m, m)


def _now_text():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _terms(q):
    """查询词切分：标点 + 中文 2~4 字 n-gram + 英文/数字。"""
    q = (q or "").strip()
    if not q:
        return []
    out, seen = [], set()

    def add(t):
        t = (t or "").strip().lower()
        if t and t not in seen:
            seen.add(t)
            out.append(t)

    for x in re.split(r"[\s，。,、;；:：!！?？()（）\[\]「」【】\"'“”]+", q):
        if x:
            add(x)
    for seg in re.findall(r"[\u4e00-\u9fff]{2,}", q):
        for n in (2, 3, 4):
            if len(seg) < n:
                continue
            for i in range(len(seg) - n + 1):
                add(seg[i:i + n])
    for x in re.findall(r"[A-Za-z][A-Za-z0-9_]*|\d+", q):
        add(x)
    return out


def _safe_rows(sql, args):
    try:
        return db.rows(sql, args) or []
    except Exception:
        return []


def _s(v):
    return "" if v is None else str(v)


def _level(v):
    """规则级别归一：兼容早期把 P0/P1/P2 写成 0/1/2 的历史数据"""
    s = _s(v).strip().upper()
    return {"0": "P0", "1": "P1", "2": "P2"}.get(s, s if s in ("P0", "P1", "P2") else "P1")


def _item(type_key, rid, title, subtitle, content, raw, extra_text=""):
    label, step = ELEMENTS[type_key]
    text = " ".join([_s(title), _s(subtitle), _s(content), _s(extra_text), json.dumps(raw, ensure_ascii=False, default=str)])
    return {
        "type": type_key,
        "typeLabel": label,
        "step": step,
        "id": rid,
        "title": _s(title) or ("%s #%s" % (label, rid)),
        "subtitle": _s(subtitle),
        "content": _s(content) or "（无描述）",
        "raw": raw,
        "search": text.lower(),
    }


def build_corpus(oid, types=None):
    """读取在线本体的 8 类要素，返回统一检索条目。"""
    if not oid:
        raise HTTPException(400, "请先选择本体（oid）")
    wanted = set(types or [])
    want = lambda t: (not wanted) or t in wanted
    items = []

    if want("class"):
        for c in _safe_rows("SELECT * FROM tb_onto_class WHERE ontology_id=? ORDER BY id", (oid,)):
            items.append(_item(
                "class", c.get("id"), c.get("name"),
                "父类：%s" % (c.get("parent_name") or "根对象"),
                c.get("comment"), c))

    if want("prop"):
        for p in _safe_rows("SELECT * FROM tb_onto_prop WHERE ontology_id=? ORDER BY class_name, id", (oid,)):
            meta = "类型 %s · %s" % (p.get("data_type") or "xsd:string",
                                    "必填" if not p.get("nullable") else "可空")
            if p.get("enum_values") or p.get("value_range"):
                meta += " · 取值 %s" % (p.get("enum_values") or p.get("value_range"))
            if p.get("is_state_field"):
                meta += " · 状态机字段"
            items.append(_item(
                "prop", p.get("id"), "%s.%s" % (p.get("class_name") or "?", p.get("name")),
                meta, p.get("comment"), p, p.get("default_val") or ""))

    if want("rel"):
        for r in _safe_rows("SELECT * FROM tb_onto_rel WHERE ontology_id=? ORDER BY id", (oid,)):
            items.append(_item(
                "rel", r.get("id"), r.get("name"),
                "%s → %s · %s" % (r.get("subj_class") or "?", r.get("obj_class") or "?",
                                  "1:1" if r.get("cardinality") == "one" else "1:N"),
                r.get("comment"), r, r.get("inherits_from") or ""))

    if want("state"):
        for s in _safe_rows("SELECT * FROM tb_onto_state_transition WHERE ontology_id=? ORDER BY class_name, id", (oid,)):
            marks = []
            if s.get("is_initial"):
                marks.append("初始")
            if s.get("is_terminal"):
                marks.append("终态")
            items.append(_item(
                "state", s.get("id"),
                "%s：%s → %s" % (s.get("class_name") or "?", s.get("from_state") or "（初始）", s.get("to_state")),
                " / ".join(marks) or "普通流转", s.get("guard_expr"), s))

    if want("constraint"):
        for c in _safe_rows("SELECT * FROM tb_onto_constraint WHERE ontology_id=? ORDER BY id", (oid,)):
            items.append(_item(
                "constraint", c.get("id"), c.get("name"),
                "%s · %s" % (c.get("ctype") or "Cardinality", c.get("severity") or "Warning"),
                c.get("expr"), c))

    if want("rule"):
        for r in _safe_rows("SELECT * FROM tb_onto_rule WHERE ontology_id=? ORDER BY id", (oid,)):
            items.append(_item(
                "rule", r.get("id"), "%s %s" % (r.get("rule_code") or ("R" + _s(r.get("id"))), r.get("name")),
                "优先级 %s · %s" % (_level(r.get("priority") or r.get("severity")),
                                   "已启用" if r.get("enabled") else "已停用"),
                r.get("swrl"), r))

    if want("event"):
        for e in _safe_rows("SELECT * FROM tb_onto_event_def WHERE ontology_id=? ORDER BY id", (oid,)):
            items.append(_item(
                "event", e.get("id"), e.get("name"),
                "%s · %s · %s" % (e.get("class_name") or "不限对象", e.get("trigger_type") or "属性变更",
                                  e.get("time_semantics") or "Instant"),
                e.get("description"), e))
        for t in _safe_rows("SELECT * FROM tb_onto_temporal WHERE ontology_id=? ORDER BY pos", (oid,)):
            items.append(_item(
                "event", "tl%s" % t.get("id"), t.get("name"),
                "%s · %s · %s" % (t.get("ttype") or "Interval", t.get("rel") or "", t.get("owner") or ""),
                "时间窗：pos=%s width=%s" % (t.get("pos"), t.get("width")), t))
        for e in _safe_rows("SELECT * FROM tb_onto_event WHERE ontology_id=? ORDER BY id DESC LIMIT 200", (oid,)):
            items.append(_item(
                "event", "ev%s" % e.get("id"), e.get("name"),
                "%s · %s" % (e.get("kind") or "事件", e.get("severity") or "info"),
                e.get("description"), e, e.get("rule_ref") or ""))

    if want("mapping"):
        for m in _safe_rows("SELECT * FROM tb_onto_mapping WHERE ontology_id=? ORDER BY id", (oid,)):
            items.append(_item(
                "mapping", m.get("id"), m.get("onto_type"),
                "%s映射 → %s" % ("关系" if m.get("kind") == "edge" else "节点", m.get("physical_type")),
                "本体要素 %s 绑定物理%s %s" % (m.get("onto_type"), "边" if m.get("kind") == "edge" else "节点",
                                              m.get("physical_type")), m))
        for i in _safe_rows("SELECT * FROM tb_onto_individual WHERE ontology_id=? ORDER BY id LIMIT 300", (oid,)):
            items.append(_item(
                "mapping", "ind%s" % i.get("id"), i.get("iri") or ("个体 #%s" % i.get("id")),
                "所属对象 %s · %s" % (i.get("type_name") or "未分类", i.get("check_result") or "未检查"),
                i.get("props"), i, i.get("note") or ""))

    return items[:MAX_CORPUS]


# ---------------- 图谱实例召回 ----------------
# 本体要素只能回答「模型怎么建的」，回答不了「万坤龙的儿子是谁」这类数据问题：
# 人物、交易等实例只存在于绑定图谱里，9 类要素语料里没有它们的名字。
# 这里按问题中出现的节点名称直接匹配图谱节点，展开一度关系并把关系名转成提问口径
# （父子 → 儿子 / 父亲，父女 → 女儿 / 父亲），作为强命中参与检索与作答。

def _json_obj(s):
    try:
        v = json.loads(s or "{}")
    except Exception:
        return {}
    return v if isinstance(v, dict) else {}


def _graph_id_of(src):
    """数据源 → 图谱 id（内置示例与 graph-ref 都指向真实图谱）"""
    from app.service import onto_service
    try:
        if src.get("type") == "builtin-demo":
            return onto_service._demo_graph_id()
        return int(_json_obj(src.get("config")).get("graphId") or 0)
    except Exception:
        return 0


def _graph_entity_counts(gid):
    """图谱内各实体类型的节点数，用于判断本体映射落在哪个数据源"""
    from adapter import connect as pg_connect
    from app.service.onto_service import GRAPH_DSN
    from psycopg2.extras import RealDictCursor
    try:
        with pg_connect(GRAPH_DSN) as con:
            with con.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT e.name AS name, COUNT(*) AS n FROM tb_graph_node n "
                            "JOIN tb_graph_entity e ON e.id = n.entity_id "
                            "WHERE n.graph_id=%s GROUP BY e.name", (gid,))
                return {_s(r["name"]): int(r["n"] or 0) for r in cur.fetchall()}
    except Exception:
        return {}


def _graph_node_names(gid):
    """只取节点 id/名称：先判断问题里是否真的出现实例名，命中后再加载整图"""
    from adapter import connect as pg_connect
    from app.service.onto_service import GRAPH_DSN
    from psycopg2.extras import RealDictCursor
    try:
        with pg_connect(GRAPH_DSN) as con:
            with con.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT id, name FROM tb_graph_node WHERE graph_id=%s", (gid,))
                return [dict(r) for r in cur.fetchall()]
    except Exception:
        return []


def _load_graph(gid):
    """读取图谱节点（含实体类型名）与边"""
    from adapter import connect as pg_connect
    from app.service.onto_service import GRAPH_DSN
    from psycopg2.extras import RealDictCursor
    with pg_connect(GRAPH_DSN) as con:
        with con.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT n.id, n.entity_id, n.name, n.props, e.name AS type "
                        "FROM tb_graph_node n LEFT JOIN tb_graph_entity e ON e.id = n.entity_id "
                        "WHERE n.graph_id=%s", (gid,))
            nodes = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT id, source_id, target_id, rel_type, props "
                        "FROM tb_graph_edge WHERE graph_id=%s", (gid,))
            edges = [dict(r) for r in cur.fetchall()]
    return nodes, edges


def _pick_instance_ds(oid, ds_hint=0):
    """选实例数据源：显式指定优先，否则取与本体物理映射重合最多的数据源"""
    from app.service import onto_service
    sources = onto_service.datasources()
    if not sources:
        return 0, {}
    by_id = {int(d["id"]): d for d in sources}
    if ds_hint and int(ds_hint) in by_id:
        return int(ds_hint), by_id
    want = {_s(m.get("physical_type")) for m in
            _safe_rows("SELECT physical_type FROM tb_onto_mapping WHERE ontology_id=? AND kind='node'", (oid,))
            if m.get("physical_type")}
    best, best_n, first_with_data = 0, 0, 0
    for d in sources:
        gid = _graph_id_of(d)
        if not gid:
            continue
        counts = _graph_entity_counts(gid)
        total = sum(counts.values())
        if total and not first_with_data:
            first_with_data = int(d["id"])
        score = sum(counts.get(t, 0) for t in want) if want else total
        if score > best_n:
            best, best_n = int(d["id"]), score
    return (best or first_with_data or int(sources[0]["id"])), by_id


def _edge_label(rel, direction, other, note=""):
    """边两端视角的称呼：direction=out 表示 other 是边的终点（正向称呼），in 为反向。"""
    label = (_REL_FWD if direction == "out" else _REL_INV).get(rel, rel)
    # 夫妻 / 男女朋友按对方性别给称呼：妻子 / 丈夫、女朋友 / 男朋友
    if rel in _GENDERED_REL:
        female, male = _GENDERED_REL[rel]
        gender = _s(_json_obj(other.get("props")).get("性别"))
        if gender == "女":
            label = female
        elif gender == "男":
            label = male
    # 注意用前缀判断：「当前妻子」里也含「前妻」，不能用子串匹配
    if rel == "夫妻" and note.startswith("前妻"):
        label = "前妻"
    elif rel == "夫妻" and note.startswith("前夫"):
        label = "前夫"
    return label


# 节点属性里可能声明亲属/伴侣关系的键：属性关系与图边同样参与推理与检索
_REL_PROP_KEYS = ("父亲", "母亲", "儿子", "女儿", "配偶", "丈夫", "妻子", "前妻", "前夫",
                  "男女朋友", "女朋友", "男朋友", "兄弟姐妹", "哥哥", "弟弟", "姐姐", "妹妹",
                  "爷爷", "奶奶", "外公", "外婆", "孙子", "孙女")


def _virtual_prop_edges(by_nid, edges):
    """把节点属性里声明的亲属/伴侣关系转成虚拟边，与图边同等参与多跳推理。

    属性值可含多个姓名（、，/ 分隔）；指向图中真实人物且已有等价实边时跳过，
    指向的人物不在图中时生成悬空虚拟边（target_id=None，_virtual_name 供渲染，
    可作为路径终点，不可继续扩展）。
    """
    name_index = {}
    for n in by_nid.values():
        nm = _s(n.get("name"))
        if nm and nm not in name_index:
            name_index[nm] = n.get("id")
    real_pairs = {(_s(e.get("source_id")), _s(e.get("target_id"))) for e in edges}
    extra = []
    for nid, n in by_nid.items():
        props = _json_obj(n.get("props"))
        for k in _REL_PROP_KEYS:
            v = _s(props.get(k))
            if not v:
                continue
            for one in re.split(r"[、,，;；/]", v):
                one = one.strip()
                if not one or one == _s(n.get("name")):
                    continue
                tid = name_index.get(one)
                if tid is not None and (_s(nid), _s(tid)) in real_pairs:
                    continue  # 已有实边覆盖，避免重复路径
                extra.append({"rel_type": k, "source_id": nid, "target_id": tid,
                              "props": "{}", "_virtual_name": one, "_virtual": True})
    return extra


def _instance_item(node, by_nid, edges, gid):
    """把图谱节点连同其一跳关系整理成一条检索条目（关系名按提问口径反转）"""
    name = _s(node.get("name")).strip()
    rels, seen = [], set()
    for e in edges:
        rel = _s(e.get("rel_type"))
        if e.get("source_id") == node.get("id"):
            other_id, direction = e.get("target_id"), "out"
        elif e.get("target_id") == node.get("id"):
            other_id, direction = e.get("source_id"), "in"
        else:
            continue
        other = by_nid.get(other_id)
        if not other or not _s(other.get("name")):
            continue
        meta = _json_obj(e.get("props"))
        note = _s(meta.get("说明") or meta.get("状态"))
        label = _edge_label(rel, direction, other, note)
        if note == label:
            note = ""
        key = (label, _s(other.get("name")))
        if key in seen:
            continue
        seen.add(key)
        rels.append({
            "label": label, "rel": rel, "name": _s(other.get("name")),
            "type": _s(other.get("type")), "direction": direction,
            "note": note,
        })
    order = {lab: i for i, lab in enumerate(_REL_ORDER)}
    rels.sort(key=lambda r: (order.get(r["label"], 99), r["name"]))

    props = _json_obj(node.get("props"))
    # 属性里声明、但没有对应图边的亲属关系，单独列出（虚拟关系，同样可被推理引用）
    edge_names = {r["name"] for r in rels}
    prop_rels = []
    for k in _REL_PROP_KEYS:
        v = _s(props.get(k))
        if not v:
            continue
        for one in re.split(r"[、,，;；/]", v):
            one = one.strip()
            if one and one != name and one not in edge_names:
                prop_rels.append("%s %s" % (k, one))
    px = "、".join("%s %s" % (k, props[k]) for k in list(props)[:4]) if props else ""
    subtitle = " · ".join(x for x in [_s(node.get("type")), px] if x) or "图谱节点"
    if rels:
        content = "关系：" + "；".join(
            "%s %s%s" % (r["label"], r["name"], ("（%s）" % r["note"]) if r["note"] else "") for r in rels)
    else:
        content = "该实例在图谱中暂无关联关系"
    if prop_rels:
        content += "。属性关系（图中无对应实体/边）：" + "；".join(prop_rels)
    if props:
        content += "。属性：" + json.dumps(props, ensure_ascii=False)
    item = _item("instance", node.get("id"), name, subtitle, content,
                 {"node_id": node.get("id"), "type": _s(node.get("type")),
                  "props": props, "relations": rels, "graph_id": gid},
                 " ".join([r["label"] + r["name"] for r in rels] +
                          ["%s %s" % (k, props[k]) for k in props]))
    item["pin"] = True
    return item


def _walk_instance_paths(seed_ids, by_nid, edges, hops, max_paths=300):
    """从种子实例节点枚举 ≤hops 跳的简单关系路径（带称呼），供多跳问答与推理使用。

    返回 [{"ids": [节点id…], "line": "万坤龙 —女儿→ 万某 —女朋友→ 张某"}]，
    按（起点, 节点序列）去重；路径数达到 max_paths 即停，避免稠密图爆量。
    「辈分」等属性型枢纽节点只作为路径终点，不向外扩展（否则会把整个家族串成噪音路径）。
    """
    adj = {}
    for e in list(edges) + _virtual_prop_edges(by_nid, edges):
        if e.get("_virtual"):
            # 属性虚拟边只按声明方向注册：属性键本身就是主语视角的称呼（如 父亲/儿子/女朋友），
            # 反向称呼无法可靠推导，注册反向会产生「父亲=儿子」式的颠倒路径并挤掉正确实边路径
            s = _s(e.get("source_id"))
            if s:
                adj.setdefault(s, []).append((e, "out"))
            continue
        s, t = _s(e.get("source_id")), _s(e.get("target_id"))
        if s and t and s != t:
            adj.setdefault(s, []).append((e, "out"))
            adj.setdefault(t, []).append((e, "in"))
    hub = {k for k, n in by_nid.items()
           if _s(n.get("type")) in ("辈分", "代际", "分组") or _s(n.get("name")).endswith("辈")}

    def _other_of(e, raw_other):
        """真实节点优先；悬空虚拟边的终点用属性值合成节点（只有姓名）。"""
        real = by_nid.get(raw_other)
        if real:
            return real
        if raw_other is None:
            return {"name": _s(e.get("_virtual_name")), "props": "{}"}
        return None

    def render(start_name, chain):
        line = start_name
        for e, direction, other_id in chain:
            other = _other_of(e, other_id) or {}
            meta = _json_obj(e.get("props"))
            note = _s(meta.get("说明") or meta.get("状态"))
            label = _edge_label(_s(e.get("rel_type")), direction, other, note)
            line += " —%s→ %s" % (label, _s(other.get("name")) or _s(e.get("_virtual_name")) or other_id)
        return line

    paths = []
    queue = deque()
    for sid in seed_ids:
        root = by_nid.get(sid)
        if not root or not _s(root.get("name")):
            continue
        start_name = _s(root.get("name"))
        # BFS：短路径优先、实边（先注册）先于虚拟边被探索，避免配额被深分支吃光
        queue.append((_s(sid), [], frozenset([_s(sid)]), [sid]))
        while queue and len(paths) < max_paths:
            cur, chain, seen, raw_ids = queue.popleft()
            if chain:
                paths.append({"ids": list(raw_ids), "line": render(start_name, chain)})
            if len(chain) >= max(1, hops):
                continue
            for e, direction in adj.get(cur, ()):
                raw_other = e.get("target_id") if direction == "out" else e.get("source_id")
                other = _other_of(e, raw_other)
                if direction == "out" and raw_other is None:
                    other_key = "@" + _s(e.get("_virtual_name"))  # 悬空虚拟终点
                else:
                    other_key = _s(raw_other)
                if not other_key or other_key in seen:
                    continue
                if not other or not _s(other.get("name")):
                    continue
                # 辈分等枢纽节点可作为终点收录，但不再从它向外扩展
                if raw_ids[-1] in hub and len(chain) >= 1:
                    continue
                queue.append((other_key, chain + [(e, direction, raw_other)],
                              seen | frozenset([other_key]), raw_ids + [raw_other]))
    uniq, seen_key = [], set()
    for p in paths:
        k = tuple(p["ids"])
        if k not in seen_key:
            seen_key.add(k)
            uniq.append(p)
    return uniq[:max_paths]


def instance_items(oid, ds_hint, q, hops=1):
    """按问题中出现的节点名称召回图谱实例（hops>1 时枚举多跳关系路径），返回 (条目, 元信息)"""
    if not oid or not (q or "").strip():
        return [], {}
    ds, by_id = _pick_instance_ds(oid, ds_hint)
    src = by_id.get(ds) or {}
    gid = _graph_id_of(src)
    if not gid:
        return [], {}
    meta = {"ds": ds, "name": _s(src.get("name")), "graphId": gid}
    ql = q.lower()
    matched = [r for r in _graph_node_names(gid)
               if len(_s(r.get("name")).strip()) >= 2 and _s(r.get("name")).strip().lower() in ql]
    if not matched:
        # 属性值兜底：问题不含人名但含属性值（职业 / 状态 / 出生年等）时按属性召回，
        # 否则属性永远进不了实例通道的关键词匹配（条目只有在命中节点后才生成）
        terms = [t for t in _terms(q) if len(t) >= 2]
        if terms:
            nodes_full, _ = _load_graph(gid)  # 名称列表查询不带 props，属性匹配需整图
            scored = []
            for r in nodes_full:
                pj = _json_obj(r.get("props"))
                if not pj:
                    continue
                ptext = json.dumps(pj, ensure_ascii=False).lower()
                sc = sum(1 for t in terms if t.lower() in ptext)
                if sc:
                    scored.append((sc, len(_s(r.get("name"))), r))
            scored.sort(key=lambda x: (-x[0], -x[1]))
            matched = [r for _, _, r in scored[:3]]
            if matched:
                meta["matchedBy"] = "props"
    if not matched:
        return [], meta
    nodes, edges = _load_graph(gid)
    by_nid = {n.get("id"): n for n in nodes}
    matched.sort(key=lambda x: -len(_s(x.get("name"))))
    seeds = matched[:3]
    items = [_instance_item(by_nid.get(m["id"]) or m, by_nid, edges, gid) for m in seeds]

    # 多跳：从命中节点枚举 ≤hops 跳的关系路径，写进条目内容并展开途经节点
    if hops > 1:
        paths = []
        try:
            paths = _walk_instance_paths([m["id"] for m in seeds], by_nid, edges, hops)
        except Exception:
            paths = []
        if paths:
            per_seed = {m["id"]: [] for m in seeds}
            for p in paths:
                head = per_seed.get(p["ids"][0])
                if head is not None:
                    head.append(p)
            for it in items:
                # 先按跳数升序、再按路径文本稳定排序：短链优先进上下文，避免被 DFS 顺序挤出
                mine = sorted(per_seed.get(it["id"]) or [], key=lambda x: (len(x["ids"]), x["line"]))[:24]
                if mine:
                    it["content"] = ("多跳路径（≤%d 跳）：%s。%s" % (
                        hops, "；".join(p["line"] for p in mine), it["content"] or ""))
                    it["raw"]["paths"] = [p["line"] for p in mine]
            meta["paths"] = [p["line"] for p in paths[:40]]
            # 途经节点（第 2 跳及以后）也生成实例条目，供 AI 引用具体人物
            on_path, seen = [], set()
            for p in paths:
                for nid in p["ids"][1:]:
                    if nid not in seen:
                        seen.add(nid)
                        on_path.append(nid)
            have = {it["id"] for it in items}
            for nid in on_path[:12]:
                node = by_nid.get(nid)
                if node and nid not in have:
                    items.append(_instance_item(node, by_nid, edges, gid))
                    have.add(nid)

    meta["matched"] = [_s(by_nid.get(m["id"], {}).get("name")) or _s(m.get("name")) for m in seeds]
    meta["expanded"] = len(items) - len(seeds)
    return items, meta


def _chunk_text(name, text):
    """把上传文本切成检索片段：按空行/标题切，过长再按行窗口切。"""
    raw = (text or "").replace("\r\n", "\n").strip()
    if not raw:
        return []
    parts = re.split(r"\n\s*\n+", raw)
    chunks, buf = [], ""
    for p in parts:
        if len(buf) + len(p) > 900 and buf.strip():
            chunks.append(buf.strip())
            buf = p
        else:
            buf = (buf + "\n\n" + p) if buf else p
    if buf.strip():
        chunks.append(buf.strip())
    out = []
    for c in chunks:
        if len(c) <= 1600:
            out.append(c)
            continue
        lines = c.split("\n")
        cur = ""
        for ln in lines:
            if len(cur) + len(ln) > 1200 and cur:
                out.append(cur)
                cur = ln
            else:
                cur = (cur + "\n" + ln) if cur else ln
        if cur.strip():
            out.append(cur)
    return out


def parse_files(files, types):
    """把上传文件切成片段。

    types 仅用于过滤在线本体要素；上传文件本身没有本体类型，
    不能因为用户只勾选了「推导规则」等在线类型就把文件整体丢弃。
    """
    items = []
    for idx, f in enumerate(files or []):
        if not isinstance(f, dict):
            continue
        name = _s(f.get("name") or f.get("filename") or ("上传文件 %d" % (idx + 1)))
        text = _s(f.get("text") or f.get("content") or "")
        for n, chunk in enumerate(_chunk_text(name, text), 1):
            items.append(_item(
                "file", "f%d_%d" % (idx, n), "%s · 片段 %d" % (name, n),
                "%d 字" % len(chunk), chunk, {"name": name, "chunk": n, "size": len(text)}))
    return items


def _keyword_hits(corpus, q, terms):
    ql = (q or "").strip().lower()
    out = []
    for it in corpus:
        name = (it["title"] or "").lower()
        score = 0.0
        if ql and len(name) >= 2 and (name == ql or name in ql or ql in name):
            score = 1.0
        elif any(len(t) >= 2 and name.startswith(t) for t in terms):
            score = 0.92
        else:
            hits = [t for t in terms if len(t) >= 2 and t in it["search"]]
            if hits:
                score = min(0.86, 0.42 + 0.11 * len(hits))
        if score > 0:
            out.append({**it, "score": round(score, 4), "kwScore": round(score, 4)})
    out.sort(key=lambda x: -x["score"])
    return out


def _fulltext_hits(corpus, terms):
    scored = []
    for it in corpus:
        title = (it["title"] or "").lower()
        s = 0
        for t in terms:
            s += 3 * title.count(t) + it["search"].count(t)
        if s > 0:
            scored.append({**it, "tf": s})
    if not scored:
        return []
    mx = max(x["tf"] for x in scored) or 1
    out = [{**x, "score": round(0.45 + 0.55 * x["tf"] / mx, 4)} for x in scored]
    out.sort(key=lambda x: -x["score"])
    return out


def _norm_vec(v):
    vals = [float(x) for x in (v or [])]
    n = sum(x * x for x in vals) ** 0.5
    return [x / n for x in vals] if n else [0.0] * len(vals)


async def _semantic_hits(cli, corpus, q, top_k, model, note):
    if not corpus:
        return [], note
    cand = corpus
    if len(cand) > SEM_MAX:
        # 规模较大时先用词法分预筛，避免一次 embedding 请求过大
        terms = _terms(q)
        lex = {id(x): 0.0 for x in cand}
        for h in _keyword_hits(cand, q, terms)[:SEM_MAX]:
            lex[id(h)] = h["score"]
        cand = sorted(cand, key=lambda x: -lex.get(id(x), 0.0))[:SEM_MAX]
    texts = [q] + [(it["title"] + " " + it["content"])[:512] for it in cand]
    try:
        r = await cli.post(EM_BASE + "/v1/embeddings", json={"input": texts, "model": model or DEFAULT_EM_MODEL})
        if r.status_code != 200:
            raise RuntimeError("HTTP %d %s" % (r.status_code, (r.text or "")[:120]))
        vecs = [d["embedding"] for d in (r.json().get("data") or [])]
        if len(vecs) != len(texts):
            raise RuntimeError("向量数量不一致")
    except Exception as e:
        return [], ("语义模型不可用，已跳过向量召回：%s" % str(e)[:120])
    qv = _norm_vec(vecs[0])
    out = []
    for it, v in zip(cand, vecs[1:]):
        vv = _norm_vec(v)
        cos = sum(a * b for a, b in zip(qv, vv))
        if cos > 0.02:
            out.append({**it, "score": round(cos, 4), "vecScore": round(cos, 4)})
    out.sort(key=lambda x: -x["score"])
    return out[:max(top_k * 3, 30)], note


def _key(it):
    return "%s:%s" % (it["type"], it["id"])


def _rrf(lists, k=60):
    """Reciprocal Rank Fusion：多路召回按名次融合，避免不同分数量纲不可比。"""
    acc, store = {}, {}
    for lst in lists:
        for rank, it in enumerate(lst, 1):
            key = _key(it)
            acc[key] = acc.get(key, 0.0) + 1.0 / (k + rank)
            if key not in store:
                store[key] = dict(it)
            else:
                for f in ("kwScore", "vecScore"):
                    if it.get(f) is not None:
                        store[key][f] = it[f]
    if not acc:
        return []
    mx = max(acc.values()) or 1
    out = []
    for key, v in acc.items():
        item = store[key]
        item["score"] = round(v / mx, 4)
        out.append(item)
    out.sort(key=lambda x: -x["score"])
    return out


async def _rerank_hits(cli, q, hits, top_k, model):
    if len(hits) <= 1:
        return hits[:top_k], False, "候选不足 2 条，跳过精排"
    docs = [("[%s] %s\n%s" % (h.get("typeLabel"), h.get("title"), h.get("content")))[:1200] for h in hits]
    try:
        r = await cli.post(RR_BASE + "/v1/rerank", json={
            "query": q, "documents": docs, "model": model or DEFAULT_RR_MODEL,
            "top_n": min(len(docs), max(top_k, 1)), "normalize": True,
        }, timeout=10)
        if r.status_code != 200:
            return hits[:top_k], False, "精排服务返回 %d，保留融合排序" % r.status_code
        res = (r.json() or {}).get("results") or []
        if not res:
            return hits[:top_k], False, "精排服务无结果，保留融合排序"
        out = []
        for it in res:
            idx = int(it.get("index", -1))
            if not (0 <= idx < len(hits)):
                continue
            row = dict(hits[idx])
            rs = float(it.get("relevance_score", 0.0) or 0.0)
            row["rerankScore"] = round(rs, 4)
            row["score"] = round(0.75 * rs + 0.25 * float(row.get("score") or 0), 4)
            out.append(row)
        out.sort(key=lambda x: -float(x.get("score") or 0))
        return out[:top_k], True, "已完成 Cross-Encoder 精排"
    except Exception as e:
        return hits[:top_k], False, "精排服务不可达，已降级：%s" % str(e)[:100]


def _expand_names(corpus, hits, hops=1, cap=200):
    """按对象关系与继承关系把命中对象向外扩展 N 跳，供多跳分析使用。"""
    classes = {it["title"] for it in corpus if it["type"] == "class"}
    adj = {}

    def link(a, b):
        if not a or not b or a == b or a not in classes or b not in classes:
            return
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)

    for it in corpus:
        raw = it.get("raw") or {}
        if it["type"] == "rel":
            link(_s(raw.get("subj_class")), _s(raw.get("obj_class")))
        elif it["type"] == "class":
            link(it["title"], _s(raw.get("parent_name")))

    seeds = []
    for h in hits:
        raw = h.get("raw") or {}
        if h["type"] == "rel":
            for n in (_s(raw.get("subj_class")), _s(raw.get("obj_class"))):
                if n in classes and n not in seeds:
                    seeds.append(n)
        else:
            n = h["title"] if h["type"] == "class" else _s(raw.get("class_name"))
            if n in classes and n not in seeds:
                seeds.append(n)

    out = list(seeds)
    frontier = list(seeds)
    for _ in range(max(0, hops - 1)):
        nxt = []
        for k in frontier:
            for nb in adj.get(k, ()):
                if nb not in out:
                    out.append(nb)
                    nxt.append(nb)
                    if len(out) >= cap:
                        return out
        frontier = nxt
        if not frontier:
            break
    return out


def _chains(corpus, hits, limit=6, extra_names=None):
    """按命中对象串联：字段 → 出入关系 → 状态机 → 约束 → 规则 → 事件 → 映射。"""
    classes = {it["title"]: it for it in corpus if it["type"] == "class"}
    names = []
    for h in hits:
        if h["type"] == "class" and h["title"] in classes:
            names.append(h["title"])
    for h in hits:
        if h["type"] in ("prop", "state", "event"):
            n = _s((h.get("raw") or {}).get("class_name"))
            if n in classes and n not in names:
                names.append(n)
        if h["type"] == "rel":
            for n in (_s((h.get("raw") or {}).get("subj_class")), _s((h.get("raw") or {}).get("obj_class"))):
                if n in classes and n not in names:
                    names.append(n)
    for n in (extra_names or []):
        if n in classes and n not in names:
            names.append(n)
    out = []
    for name in names[:limit]:
        props = [it for it in corpus if it["type"] == "prop" and _s((it["raw"] or {}).get("class_name")) == name]
        out_rels = [it for it in corpus if it["type"] == "rel" and _s((it["raw"] or {}).get("subj_class")) == name]
        in_rels = [it for it in corpus if it["type"] == "rel" and _s((it["raw"] or {}).get("obj_class")) == name]
        states = [it for it in corpus if it["type"] == "state" and _s((it["raw"] or {}).get("class_name")) == name]
        events = [it for it in corpus if it["type"] == "event" and _s((it["raw"] or {}).get("class_name")) == name]
        # 规则/SWRL 多用英文类名与关系名，用「类名 + 字段名 + 关系名」多关键词匹配
        keys = {name} | {p["title"].split(".")[-1] for p in props}
        keys |= {r["title"] for r in out_rels} | {r["title"] for r in in_rels}
        keys = {k for k in keys if len(k) >= 2}

        def _mention(it):
            low = it["search"]
            return any(k.lower() in low for k in keys)

        cons = [it for it in corpus if it["type"] == "constraint" and _mention(it)]
        rules = [it for it in corpus if it["type"] == "rule" and _mention(it)]
        maps = [it for it in corpus if it["type"] == "mapping" and
                _s((it["raw"] or {}).get("onto_type")) == name]
        issues = []
        if not props:
            issues.append("对象尚无字段属性定义")
        if not out_rels and not in_rels:
            issues.append("对象尚未与其他对象建立关系")
        if not cons:
            issues.append("缺少防呆约束（无数据底线）")
        if not rules:
            issues.append("缺少推导/触发规则")
        if not maps:
            issues.append("未绑定物理映射（无法落地数据）")
        out.append({
            "object": name,
            "parent": _s((classes[name]["raw"] or {}).get("parent_name")),
            "props": [p["title"] for p in props],
            "outRels": [{"name": r["title"], "target": _s((r["raw"] or {}).get("obj_class")),
                         "cardinality": "1:1" if (r["raw"] or {}).get("cardinality") == "one" else "1:N"}
                        for r in out_rels],
            "inRels": [{"name": r["title"], "source": _s((r["raw"] or {}).get("subj_class")),
                        "cardinality": "1:1" if (r["raw"] or {}).get("cardinality") == "one" else "1:N"}
                       for r in in_rels],
            "states": ["%s → %s" % ((s["raw"] or {}).get("from_state") or "（初始）", (s["raw"] or {}).get("to_state"))
                       for s in states],
            "constraints": [{"name": c["title"], "expr": _s((c["raw"] or {}).get("expr")),
                             "severity": _s((c["raw"] or {}).get("severity"))} for c in cons],
            "rules": [{"code": _s((r["raw"] or {}).get("rule_code")), "name": r["title"],
                       "swrl": _s((r["raw"] or {}).get("swrl")),
                       "priority": _level((r["raw"] or {}).get("priority") or (r["raw"] or {}).get("severity"))}
                      for r in rules],
            "events": [e["title"] for e in events],
            "mappings": [{"onto": _s((m["raw"] or {}).get("onto_type")),
                          "physical": _s((m["raw"] or {}).get("physical_type"))} for m in maps],
            "issues": issues,
        })
    return out


def _context_block(hits, limit=12):
    lines = []
    for i, h in enumerate(hits[:limit], 1):
        cap = 900 if h.get("type") == "instance" else 400
        lines.append("[%d] (%s) %s — %s" % (i, h["typeLabel"], h["title"], h["content"][:cap]))
        if h.get("subtitle"):
            lines.append("    属性：%s" % h["subtitle"][:200])
    return "\n".join(lines)


def _rel_phrase(rel):
    return "%s %s%s" % (rel.get("label"), rel.get("name"),
                        ("（%s）" % rel["note"]) if rel.get("note") else "")


def _fallback_answer(q, hits, chains):
    # 命中图谱实例时直接按实例关系作答：这类问题的答案就是「谁」，不需要本体建模摘要
    inst = [h for h in hits if h.get("type") == "instance"]
    if inst:
        h = inst[0]
        raw = h.get("raw") or {}
        rels = raw.get("relations") or []
        paths = raw.get("paths") or []
        head = "「%s」" % h["title"]
        if raw.get("type"):
            head += "（%s）" % raw["type"]
        if paths:
            # 选与问题词重合最多的路径作代表（如问「女儿的女朋友」优先含这两个词的链）
            terms_low = [t for t in _terms(q) if t not in [h["title"].lower()]]
            def _score(line):
                low = line.lower()
                return sum(1 for t in terms_low if t in low)
            best = max(paths, key=lambda p: _score(p)) if paths else ""
            parts = [head + "沿图谱实例的多跳路径：%s。" % "；".join(paths[:6])]
            tail = best.split("→")[-1].strip() if "→" in best else ""
            if tail and best.count("→") >= 2:
                parts.append("与问题最相关的链路终点为「%s」（%s）。" % (tail, best))
        else:
            parts = [head + ("在实例数据中：%s。" % "；".join(_rel_phrase(r) for r in rels)
                             if rels else "在实例数据中没有关联关系。")]
        props = raw.get("props") or {}
        if props:
            parts.append("属性：%s。" % "、".join("%s %s" % (k, props[k]) for k in list(props)[:4]))
        others = [x for x in hits if x.get("type") != "instance"][:3]
        if others:
            parts.append("同时命中本体要素：%s。" % "、".join(
                "%s(%s)" % (x["title"], x["typeLabel"]) for x in others))
        return "".join(parts)
    if not hits:
        return "未在本体中找到与「%s」匹配的要素。可尝试切换检索方式，或先在建模流水线补齐相关对象与规则。" % q
    parts = ["围绕「%s」共召回 %d 条本体要素，主要命中：%s。" % (
        q, len(hits), "、".join("%s(%s)" % (h["title"], h["typeLabel"]) for h in hits[:5]))]
    if chains:
        c = chains[0]
        bits = []
        if c["props"]:
            bits.append("字段 %d 个（%s）" % (len(c["props"]), "、".join(c["props"][:4])))
        if c["outRels"] or c["inRels"]:
            bits.append("关联关系 %d 条" % (len(c["outRels"]) + len(c["inRels"])))
        if c["constraints"]:
            bits.append("防呆约束 %d 条" % len(c["constraints"]))
        if c["rules"]:
            bits.append("推导规则 %d 条" % len(c["rules"]))
        if bits:
            parts.append("其中对象「%s」%s。" % (c["object"], "、".join(bits)))
        if c["issues"]:
            parts.append("待完善：%s。" % "；".join(c["issues"]))
    return "".join(parts)


_MATH_ARROW = re.compile(r"\\xrightarrow\{\\text\{([^{}]*)\}\}")
_MATH_TEXT = re.compile(r"\\text\{([^{}]*)\}")
_MATH_SYMBOLS = [
    (re.compile(r"\\xrightarrow\b"), " → "),
    (re.compile(r"\\rightarrow\b|\\to\b"), "→"),
    (re.compile(r"\\leftarrow\b"), "←"),
    (re.compile(r"\\land\b|\\wedge\b"), "∧"),
    (re.compile(r"\\lor\b|\\vee\b"), "∨"),
    (re.compile(r"\\neg\b"), "¬"),
    (re.compile(r"\\forall\b"), "∀"),
    (re.compile(r"\\exists\b"), "∃"),
    (re.compile(r"\\subseteq\b|\\sqsubseteq\b"), "⊑"),
    (re.compile(r"\\in\b"), "∈"),
    (re.compile(r"\\geq\b|\\ge\b"), "≥"),
    (re.compile(r"\\leq\b|\\le\b"), "≤"),
    (re.compile(r"\\times\b"), "×"),
    (re.compile(r"\\cdot\b"), "·"),
    (re.compile(r"\\mathrm\{([^{}]*)\}"), r"\1"),
    (re.compile(r"\\mathit\{([^{}]*)\}"), r"\1"),
    (re.compile(r"\\left|\\right"), ""),
]


def _plain_math(s):
    """把大模型输出里的 LaTeX 片段转成可读纯文本，避免 Markdown 报告出现原始公式。"""
    if not s:
        return s
    s = _MATH_ARROW.sub(lambda m: " → " + m.group(1).replace("\\_", "_"), s)
    s = _MATH_TEXT.sub(lambda m: m.group(1).replace("\\_", "_"), s)
    for pat, rep in _MATH_SYMBOLS:
        s = pat.sub(rep, s)
    s = re.sub(r"\$([^$\n]{1,600})\$", lambda m: m.group(1).strip(), s)
    s = s.replace("\\_", "_").replace("\\%", "%").replace("\\{", "{").replace("\\}", "}")
    s = re.sub(r"(?<!\\)\\[a-zA-Z]{2,}", "", s)
    return re.sub(r"[ \t]{2,}", " ", s)


async def _llm_answer(q, hits, chains, api_key, model, mode, max_chains=3):
    if not llm_client.enabled(api_key, model):
        return "", "未选择大模型或缺少 API Key，已输出规则摘要（可选择模型后重试）"
    system = (
        "你是本体图谱分析专家。只能依据给定的本体要素与图谱实例回答，不得编造。"
        "回答中使用 [1][2] 标注引用的要素编号，先给结论，再列影响链与风险。"
        "命中「图谱实例」时，先用实例关系直接回答具体问题（如某人的儿子是谁、某笔交易走了哪个渠道），"
        "再补充本体要素层面的说明。"
        "问题涉及多跳关系（如「A 的女儿的伴侣是谁」）时，沿实例条目中的「多跳路径」逐段推理："
        "先写出完整的路径链（A —女儿→ X —女朋友→ Y），再给出最终指向的人物或结论。"
        "语言精炼，面向业务与建模人员。"
    )
    if mode == "ai_analyze":
        system += "本次为深度分析：请梳理「对象→属性→关联关系→约束底线→触发规则」完整推理链，并指出潜在冲突与建模缺口。"
    inst = [h for h in hits if h.get("type") == "instance"]
    inst_block = ""
    if inst:
        inst_block = "\n\n图谱实例（关键事实，优先作为结论依据）：\n" + "\n".join(
            "- %s（%s）：%s" % (h["title"], h.get("subtitle") or "图谱节点", (h.get("content") or "")[:900])
            for h in inst[:8])
    user = "问题：%s%s\n\n命中要素：\n%s\n\n影响链（结构化）：\n%s" % (
        q, inst_block, _context_block(hits),
        json.dumps(chains[:max_chains], ensure_ascii=False)[:3000 if max_chains <= 3 else 6000])
    try:
        text = await asyncio.to_thread(
            llm_client.chat,
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            api_key, model, 0.2, 1600)
        return _plain_math((text or "").strip()), ""
    except Exception as e:
        return "", "大模型调用失败：%s" % str(e)[:160]


def _md_cell(s):
    return _s(s).replace("|", "／").replace("\n", " ")[:120]


def build_report(q, mode, hits, chains, answer, totals, source_mode, files):
    title = "《本体图谱检索与深度分析报告》"
    lines = ["# " + title, "",
             "> 查询：%s ｜ 检索方式：%s ｜ 数据源：%s ｜ 生成时间：%s" % (
                 q or "（无查询词）", MODES.get(mode, mode),
                 "上传文件 + 在线本体" if source_mode == "file" else "在线本体", _now_text()),
             "",
             "## ① 执行摘要与核心结论", ""]
    if answer:
        lines.append(answer)
    else:
        lines.append(_fallback_answer(q, hits, chains))
    lines += ["", "本次共召回 **%d** 条要素，覆盖：%s。" % (
        len(hits), "、".join("%s %d 条" % (v[0], sum(1 for h in hits if h["type"] == k))
                            for k, v in ELEMENTS.items() if k != "file" and any(h["type"] == k for h in hits)) or "无"),
        "", "## ② 命中的核心业务对象与属性清单", "",
        "| # | 类型 | 名称 | 相关度 | 说明 |", "| --- | --- | --- | --- | --- |"]
    for i, h in enumerate(hits[:20], 1):
        lines.append("| %d | %s | %s | %.2f | %s |" % (
            i, h["typeLabel"], _md_cell(h["title"]), float(h.get("score") or 0), _md_cell(h["content"])))
    if not hits:
        lines.append("| — | — | 无命中 | 0 | 建议换用关键词或全文检索 |")

    lines += ["", "## ③ 关联拓扑路径分析", ""]
    if chains:
        for c in chains:
            lines.append("### %s%s" % (c["object"], ("（父类：%s）" % c["parent"]) if c["parent"] else ""))
            for r in c["outRels"]:
                lines.append("- 出边：%s ─(%s · %s)→ %s" % (c["object"], r["name"], r["cardinality"], r["target"]))
            for r in c["inRels"]:
                lines.append("- 入边：%s ─(%s · %s)→ %s" % (r["source"], r["name"], r["cardinality"], c["object"]))
            if not (c["outRels"] or c["inRels"]):
                lines.append("- 暂无关联关系")
            if c["states"]:
                lines.append("- 状态流转：%s" % " → ".join(c["states"]))
            lines.append("")
    else:
        lines += ["未命中可串联的业务对象，无法形成拓扑路径。", ""]

    lines += ["## ④ 涉及的防呆约束与推导规则影响面", ""]
    cons = [h for h in hits if h["type"] == "constraint"]
    rules = [h for h in hits if h["type"] == "rule"]
    if cons:
        lines.append("**防呆约束（%d 条）**" % len(cons))
        for c in cons[:10]:
            lines.append("- %s（%s）：`%s`" % (c["title"], c["subtitle"], (c["content"] or "")[:200]))
    else:
        lines.append("- 命中范围内没有防呆约束，建议补充字段取值范围与必填规则。")
    lines.append("")
    if rules:
        lines.append("**推导规则（%d 条）**" % len(rules))
        for r in rules[:10]:
            lines.append("- %s（%s）：`%s`" % (r["title"], r["subtitle"], (r["content"] or "")[:220]))
    else:
        lines.append("- 命中范围内没有推导规则，建议补充自动标记/事件触发规则。")
    lines.append("")

    lines += ["## ⑤ 模型缺口与优化建议", ""]
    gap = []
    for c in chains:
        for it in c["issues"]:
            gap.append("「%s」%s" % (c["object"], it))
    if not gap:
        gap.append("命中对象的结构相对完整，可继续补充事件与时间窗约束。")
    for g in gap[:12]:
        lines.append("- " + g)
    lines += ["", "---", "统计口径：对象 %s · 关系 %s · 字段 %s · 约束 %s · 规则 %s" % (
        totals.get("classes", 0), totals.get("rels", 0), totals.get("props", 0),
        totals.get("constraints", 0), totals.get("rules", 0))]
    md = _plain_math("\n".join(lines))
    return {
        "title": title,
        "generatedAt": _now_text(),
        "markdown": md,
        "sections": [
            {"no": "①", "heading": "执行摘要与核心结论", "body": answer or _fallback_answer(q, hits, chains)},
            {"no": "②", "heading": "命中的核心业务对象与属性清单", "body": ""},
            {"no": "③", "heading": "关联拓扑路径分析", "body": ""},
            {"no": "④", "heading": "防呆约束与推导规则影响面", "body": ""},
            {"no": "⑤", "heading": "模型缺口与优化建议", "body": ""},
        ],
        "hitCount": len(hits),
        "sources": [{"name": f.get("name"), "size": len(_s(f.get("text") or ""))} for f in (files or [])
                    if isinstance(f, dict)],
    }


async def search(body, api_key="", llm_model=""):
    t_all = time.perf_counter()
    mode = _norm_mode(body.mode)
    if mode not in MODES:
        raise HTTPException(400, "mode 仅支持 %s" % " / ".join(MODES))
    q = (body.q or "").strip()
    source_mode = (body.source_mode or "onto").strip().lower()
    if source_mode not in ("onto", "file"):
        raise HTTPException(400, "source_mode 仅支持 onto / file")
    files = [f for f in (body.files or []) if isinstance(f, dict)]
    if source_mode == "file" and not files and not q:
        raise HTTPException(400, "上传文件检索需要提供文件内容或查询词")
    if not q and source_mode == "onto":
        raise HTTPException(400, "查询词不能为空")
    top_k = max(1, min(50, int(body.top_k or 10)))
    hops = max(1, min(5, int(getattr(body, "hops", 1) or 1)))
    max_nodes = int(getattr(body, "max_nodes", 200) or 0)
    max_nodes = 500 if max_nodes <= 0 else max(1, min(500, max_nodes))
    types = [t for t in (body.element_types or []) if t in ELEMENTS]
    terms = _terms(q)
    min_score = max(0.0, min(1.0, float(body.min_score or 0.0)))
    stages = []

    def stage(key, state, ms, hint):
        stages.append({"key": key, "label": STAGE_LABELS[key], "state": state,
                       "ms": int(ms), "hint": hint})

    # ---------- 阶段 1：数据源装载 ----------
    t0 = time.perf_counter()
    online = []
    notes = []
    inst_hits, inst_meta = [], {}
    if source_mode == "onto" or body.join_online:
        online = build_corpus(body.oid, types)
        # 图谱实例是独立召回通道：默认开启，仅在用户明确勾选了要素类型且不含「图谱实例」时跳过
        if q and (not types or "instance" in types):
            try:
                inst_hits, inst_meta = instance_items(
                    body.oid, int(getattr(body, "ds", 0) or 0), q, hops)
            except Exception as e:  # 图谱不可读时不影响本体要素检索
                notes.append("图谱实例召回不可用：%s" % str(e)[:120])
    file_items = parse_files(files, types) if (source_mode == "file" or files) else []
    corpus = inst_hits + online + file_items
    if inst_meta.get("matched"):
        notes.append("实例召回：%s 命中 %s（数据源 %s%s）" % (
            q, "、".join(inst_meta["matched"]), inst_meta.get("name") or "内置示例",
            "，按属性值匹配" if inst_meta.get("matchedBy") == "props" else ""))
    if inst_meta.get("paths"):
        notes.append("实例多跳路径 %d 条（≤%d 跳），已写入 AI 上下文%s" % (
            len(inst_meta["paths"]), hops,
            ("，展开 %d 个途经节点" % inst_meta["expanded"]) if inst_meta.get("expanded") else ""))
    if not corpus:
        notes.append("没有可检索的要素：请确认本体已装载要素或上传文件内容")
    stage("load", "done", (time.perf_counter() - t0) * 1000,
          "在线要素 %d 条 · 实例 %d 条 · 文件片段 %d 条" % (len(online), len(inst_hits), len(file_items)))

    # ---------- 阶段 2：多路要素召回 ----------
    t1 = time.perf_counter()
    kw_hits, ft_hits, sem_hits = [], [], []
    degraded = False
    degrade_note = ""
    if mode == "keyword":
        kw_hits = _keyword_hits(corpus, q, terms)
        hits = kw_hits
        hint = "名称/编号精确与前缀匹配，命中 %d 条" % len(hits)
    elif mode == "fulltext":
        ft_hits = _fulltext_hits(corpus, terms)
        hits = ft_hits
        hint = "全量定义与表达式词频扫描，命中 %d 条" % len(hits)
    else:
        kw_hits = _keyword_hits(corpus, q, terms)
        ft_hits = _fulltext_hits(corpus, terms)
        async with httpx.AsyncClient(timeout=60) as cli:
            sem_hits, sem_note = await _semantic_hits(
                cli, corpus, q, top_k,
                getattr(body, "embed_model", "") or DEFAULT_EM_MODEL, "")
        if sem_note:
            degraded = True
            degrade_note = sem_note
        if mode == "semantic":
            hits = sem_hits or kw_hits
            if not sem_hits and kw_hits:
                hint = "向量召回不可用，已回落关键词匹配 %d 条" % len(hits)
            else:
                hint = "bge-m3 向量相似度召回 %d 条" % len(hits)
        else:
            hits = _rrf([kw_hits, ft_hits, sem_hits])
            hint = "关键词 %d · 全文 %d · 向量 %d → RRF 融合 %d 条" % (
                len(kw_hits), len(ft_hits), len(sem_hits), len(hits))
    if not terms and file_items:
        # 未输入查询词：按片段信息量（长度）优先全量扫描，避免 0 命中空报告
        hits = sorted(file_items, key=lambda x: len(x.get("content") or ""), reverse=True)[:top_k]
        for i, h in enumerate(hits):
            h["score"] = round(max(0.55, 0.95 - 0.03 * i), 4)
        notes.append("未输入查询词，已按上传文件的全部片段扫描")
        hint = "未输入查询词 · 全文件片段扫描 %d 条" % len(hits)
    stage("recall", "done", (time.perf_counter() - t1) * 1000, hint)

    # ---------- 阶段 3：精排 ----------
    reranked = False
    t2 = time.perf_counter()
    if mode in ("rag", "ai_analyze") and q:
        if body.rerank is False:
            hits = hits[:top_k]
            stage("rerank", "skip", 0, "已关闭精排，保留融合排序")
        else:
            cand = hits[:max(top_k * 3, 15)]
            async with httpx.AsyncClient(timeout=20) as cli:
                hits, reranked, rr_note = await _rerank_hits(
                    cli, q, cand, top_k,
                    getattr(body, "rerank_model", "") or DEFAULT_RR_MODEL)
            if not reranked and rr_note:
                degraded = True
                degrade_note = (degrade_note + "；" if degrade_note else "") + rr_note
            stage("rerank", "done" if reranked else "skip",
                  (time.perf_counter() - t2) * 1000, rr_note)
    else:
        hits = hits[:top_k]
        stage("rerank", "skip", 0,
              "未输入查询词，跳过 Cross-Encoder 精排" if not q
              else "当前检索方式不启用 Cross-Encoder 精排")

    if min_score > 0:
        hits = [h for h in hits if float(h.get("score") or 0) >= min_score]
    # 名称直命中的图谱实例置顶：这类命中回答的是「具体是谁」，不应被精排分数压下去
    if inst_hits:
        pinned = [dict(it) for it in inst_hits]
        for i, h in enumerate(pinned):
            h["score"] = round(max(float(h.get("score") or 0), 0.95 - 0.03 * i), 4)
        keys = {_key(h) for h in pinned}
        hits = pinned + [h for h in hits if _key(h) not in keys]
    hits = hits[:top_k]

    # ---------- 阶段 4：拓扑与规则链路 ----------
    t3 = time.perf_counter()
    want_chain = body.link_chains is not False and (mode in ("rag", "ai_analyze") or body.report)
    expanded = _expand_names(corpus, hits, hops, max_nodes) if (want_chain and hops > 1) else []
    chain_limit = max(6, min(max_nodes, 24)) if hops > 1 else 6
    chains = _chains(corpus, hits, limit=chain_limit, extra_names=expanded) if want_chain else []
    stage("link", "done" if want_chain else "skip", (time.perf_counter() - t3) * 1000,
          ("串联 %d 个对象%s" % (
              len(chains),
              ("（%d 跳扩展 %d 个对象）" % (hops, len(expanded))) if hops > 1 else ""
          )) if chains
          else ("未命中可串联对象" if want_chain else "已关闭链路串联"))

    # ---------- 阶段 5：AI 综述 / 报告 ----------
    t4 = time.perf_counter()
    answer, answer_error, llm_used = "", "", False
    if mode in ("rag", "ai_analyze"):
        answer, answer_error = await _llm_answer(
            q or "请对上传文件的核心要素、结构与风险点做完整解读", hits, chains, api_key, llm_model, mode,
            max_chains=(min(6, len(chains)) if hops > 1 else 3))
        llm_used = bool(answer)
        if not answer:
            answer = _fallback_answer(q, hits, chains)
        stage("synth", "done" if llm_used else "skip",
              (time.perf_counter() - t4) * 1000,
              ("大模型 %s 已生成综述" % (llm_model or "默认")) if llm_used else (answer_error or "已输出规则摘要"))
    elif body.report:
        stage("synth", "done", 0, "已按模板合成分析报告")
    else:
        stage("synth", "skip", 0, "当前检索方式不生成 AI 综述")

    report = None
    if body.report:
        totals = {
            "classes": sum(1 for x in corpus if x["type"] == "class"),
            "rels": sum(1 for x in corpus if x["type"] == "rel"),
            "props": sum(1 for x in corpus if x["type"] == "prop"),
            "constraints": sum(1 for x in corpus if x["type"] == "constraint"),
            "rules": sum(1 for x in corpus if x["type"] == "rule"),
        }
        report = build_report(q or "上传文件整体解读", mode, hits, chains, answer, totals, source_mode, files)

    clean = []
    for i, h in enumerate(hits, 1):
        clean.append({
            "no": i,
            "type": h["type"],
            "typeLabel": h["typeLabel"],
            "step": h["step"],
            "id": h["id"],
            "title": h["title"],
            "subtitle": h["subtitle"],
            "content": h["content"],
            "score": round(float(h.get("score") or 0), 4),
            "kwScore": h.get("kwScore"),
            "vecScore": h.get("vecScore"),
            "rerankScore": h.get("rerankScore"),
        })

    return {
        "backend": "ontology-%s" % mode,
        "mode": mode,
        "modeLabel": MODES.get(mode, mode),
        "sourceMode": source_mode,
        "query": q,
        "topK": top_k,
        "hops": hops,
        "maxNodes": max_nodes,
        "degraded": degraded,
        "degradeNote": degrade_note,
        "reranked": reranked,
        "latencyMs": int((time.perf_counter() - t_all) * 1000),
        "stages": stages,
        "hits": clean,
        "hitCount": len(clean),
        "answer": answer,
        "answerError": answer_error,
        "chains": chains,
        "report": report,
        "llm": {"used": llm_used, "model": llm_model or ""},
        "notes": notes,
        "totals": {
            "online": len(online),
            "instances": len(inst_hits),
            "files": len(file_items),
            "corpus": len(corpus),
        },
        "generatedAt": _now_text(),
    }
