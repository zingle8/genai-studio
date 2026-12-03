# -*- coding: utf-8 -*-
"""法规知识图谱入库 service（方案 B）。

职责：
  1) 从 KB 法规正文（legal_sources_*_data.py / MARRIAGE_LEGAL_DOCS）读取结构化条文
  2) 写入法规语义层（tb_legal_law/version/article/element/citation）
  3) 投影到图谱：在空间「婚姻法图谱」/「金融法图谱」下建图，
     生成实体类型（法律/法域/编/章/条/条件/后果/罪名）与节点/边
  4) 抽取条件/后果/罪名/罚则（规则化抽取，可复核）

复用 py-genai-graph 现有的 graph_mapper CRUD，不另起炉灶。
"""
import json
import re
import sys
import os

# 允许脚本方式运行
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from app.mapper import graph_mapper as gstore
from app.mapper import legal_mapper as lstore

MARRIAGE_SPACE = "婚姻法图谱"
FINANCE_SPACE = "金融法图谱"
GRAPH_NAME_MARRIAGE = "婚姻法知识图谱"
GRAPH_NAME_FINANCE = "金融法知识图谱"

# 实体类型（与方案设计一致）
ENTITY_TYPES = [
    ("法域", ""),
    ("法律", "法域"),
    ("编", "法律"),
    ("章", "编"),
    ("节", "章"),
    ("条款", "节"),
    ("条件", ""),
    ("后果", ""),
    ("罪名", ""),
    ("罚则", ""),
]

# 条文层级正则
_RE_CN_NUM = "一二三四五六七八九十百千零〇"
_RE_ART = re.compile(rf"^第([0-9{_RE_CN_NUM}]+)条?條?$")

# ===== 条件/后果/罪名规则化抽取（可复核）=====
# 命中形态参考：台湾银行法「違反第X條…者，處…」、婚姻法「有下列情形之一…的」
_RE_VIOLATE = re.compile(r"違反|违反")
_RE_CONDITION = re.compile(r"有下列情形|下列情形之一的|符合下列|具备下列|以.{0,10}为条件")
_RE_PENALTY = re.compile(r"處|处[^理].{0,4}(?:有期徒刑|拘役|罰|罚)|罰鍰|罚金|罰金|沒收|没收")
_RE_OFFENSE = re.compile(r"構成|构成[^，。]{0,8}罪|[犯][^，。]{0,8}罪|罪行")
_RE_CONSEQ = re.compile(r"不得|应当|應當|视为|視為|无效|無效|撤销|撤銷|解除|赔偿责任|賠償責任|给付|給付")


def _cn_to_int(s):
    """中文数字转整数（支持 一千零四十七 / 127-1 / 1049）。"""
    s = (s or "").strip()
    m = re.match(r"^(\d+)", s)
    if m:
        return int(m.group(1))
    digits = {c: i for i, c in enumerate("零〇一二三四五六七八九")}
    total, section, num = 0, 0, 0
    for ch in s:
        if ch in digits:
            num = digits[ch]
        elif ch == "十":
            section += (num or 1) * 10
            num = 0
        elif ch == "百":
            section += (num or 1) * 100
            num = 0
        elif ch == "千":
            section += (num or 1) * 1000
            num = 0
    return total + section + num


def _article_num(article_no):
    m = _RE_ART.match((article_no or "").strip())
    if m:
        return _cn_to_int(m.group(1))
    m = re.search(r"(\d+)", article_no or "")
    return int(m.group(1)) if m else 0


def extract_elements(text):
    """从条文正文抽取结构化要素（规则化，输出待人工复核）。"""
    t = (text or "").strip()
    if not t:
        return []
    out = []
    # 条件：枚举式 / 违反式
    if _RE_CONDITION.search(t):
        out.append({"elem_type": "condition", "text": t[:600], "normalized": "符合条件触发条文适用",
                    "confidence": 0.72})
    if _RE_VIOLATE.search(t):
        out.append({"elem_type": "condition", "text": t[:300], "normalized": "违反前置义务",
                    "confidence": 0.68})
    # 后果
    if _RE_CONSEQ.search(t):
        out.append({"elem_type": "consequence", "text": t[:400], "normalized": "民事/行政法律后果",
                    "confidence": 0.62})
    # 罪名
    if _RE_OFFENSE.search(t):
        out.append({"elem_type": "offense", "text": t[:300], "normalized": "构成罪名",
                    "confidence": 0.60})
    # 罚则：抽刑期/罚金
    if _RE_PENALTY.search(t):
        penalty = {}
        m = re.search(r"(三年以上十年以下|七年以上|三年以下|一年以上七年以下|二年以下|五年以下|拘役)[^，。；]{0,20}", t)
        if m:
            penalty["主刑"] = m.group(0)[:30]
        m = re.search(r"([^，。；]{0,20}(?:罰金|罚金|罰鍰|罚款)[^，。；]{0,40})", t)
        if m:
            penalty["财产刑"] = m.group(1)[:60]
        out.append({"elem_type": "penalty", "text": t[:400], "normalized": "刑事/行政罚则",
                    "penalty": penalty, "confidence": 0.66})
    return out


def _ensure_space(name, description):
    row = gstore.one("SELECT id FROM tb_graph_space WHERE name=?", (name,))
    if row:
        return row["id"]
    return gstore.run("INSERT INTO tb_graph_space(name,description) VALUES(?,?)", (name, description))


def _ensure_graph(name, space_id, description):
    row = gstore.one("SELECT id FROM tb_graph WHERE name=?", (name,))
    if row:
        # 已存在则更新归属（重跑幂等）
        gstore.run("UPDATE tb_graph SET space_id=?, description=?, source_module='legal' WHERE id=?",
                   (space_id, description, row["id"]))
        return row["id"]
    return gstore.run("INSERT INTO tb_graph(name,space_id,db_type,description,source_module) "
                      "VALUES(?,?,?,?,?)", (name, space_id, "postgresql", description, "legal"))


def _ensure_entities(gid):
    out = {}
    for name, parent in ENTITY_TYPES:
        row = gstore.one("SELECT id FROM tb_graph_entity WHERE graph_id=? AND name=?", (gid, name))
        if row:
            eid = row["id"]
        else:
            schema = json.dumps([{"name": "来源", "type": "string"},
                                 {"name": "版本", "type": "string"},
                                 {"name": "生效区间", "type": "string"}], ensure_ascii=False)
            pid = out.get(parent, 0) if parent else 0
            eid = gstore.run("INSERT INTO tb_graph_entity(graph_id,name,props_schema,parent_id) "
                             "VALUES(?,?,?,?)", (gid, name, schema, pid))
        out[name] = eid
    return out


def _node(gid, eid, name, props):
    return gstore.run("INSERT INTO tb_graph_node(graph_id,entity_id,name,props) VALUES(?,?,?,?)",
                      (gid, eid, name, json.dumps(props, ensure_ascii=False)))


def _edge(gid, s, t, rel, props=None):
    return gstore.run("INSERT INTO tb_graph_edge(graph_id,source_id,target_id,rel_type,props) "
                      "VALUES(?,?,?,?,?)",
                      (gid, s, t, rel, json.dumps(props or {}, ensure_ascii=False)))


def _clear_graph(gid):
    """重跑幂等：清空该图谱的节点/边/实体类型（语义表由 upsert 处理）。"""
    gstore.run("DELETE FROM tb_graph_edge WHERE graph_id=?", (gid,))
    gstore.run("DELETE FROM tb_graph_node WHERE graph_id=?", (gid,))
    gstore.run("DELETE FROM tb_graph_entity WHERE graph_id=?", (gid,))


def _kb_binding(jurisdiction, law):
    """从 KB 侧找对应的知识库 id（名称规则：地域_法律名）。"""
    name = f"{jurisdiction}_{law}"
    row = gstore.rows("SELECT id FROM tb_legal_law WHERE title=? AND jurisdiction=? LIMIT 1",
                      (law, jurisdiction))
    # KB 在 MySQL，图谱服务不直连；kb_id 由调用方传入（docs 里提供）
    return row["id"] if row else 0


def ingest_domain(docs, domain, progress=None):
    """把一个法域的法规文档集合写入语义表 + 图谱。

    docs: [{"jurisdiction","law","law_en","source_url","kb_id","doc_id",
            "publish_date","effective_date","rank","issuer","version_tag","chapters":[...]}]
    domain: "marriage" | "finance"
    """
    if domain == "marriage":
        space_name, graph_name = MARRIAGE_SPACE, GRAPH_NAME_MARRIAGE
    else:
        space_name, graph_name = FINANCE_SPACE, GRAPH_NAME_FINANCE

    sid = _ensure_space(space_name, f"{space_name}：法规条文、版本、条件-后果-罪名结构化图谱")
    gid = _ensure_graph(graph_name, sid, f"{domain} 法规语义图谱（方案 B）")
    _clear_graph(gid)
    ents = _ensure_entities(gid)

    stat = {"domain": domain, "spaceId": sid, "graphId": gid,
            "laws": 0, "articles": 0, "elements": 0, "citations": 0, "nodes": 0, "edges": 0}

    # 法域节点（按 jurisdiction 聚合）
    juris_nodes = {}

    for di, doc in enumerate(docs):
        juris = (doc.get("jurisdiction") or "").strip()
        law = (doc.get("law") or "").strip()
        if not law:
            continue
        if juris not in juris_nodes:
            juris_nodes[juris] = _node(gid, ents["法域"], juris,
                                       {"类型": "法域", "来源": "法规语义层"})
            stat["nodes"] += 1

        key = f"{juris}/{law}"
        # 法规主表（幂等）
        law_id = lstore.law_upsert({
            "law_key": key, "jurisdiction": juris, "title": law,
            "title_en": doc.get("law_en", ""),
            "doc_no": doc.get("doc_no", ""), "issuer": doc.get("issuer", ""),
            "rank": doc.get("rank", ""),
            "publish_date": doc.get("publish_date", ""),
            "effective_date": doc.get("effective_date", ""),
            "expire_date": doc.get("expire_date", ""),
            "status": doc.get("status", "有效"),
            "version_tag": doc.get("version_tag", ""),
            "source_url": doc.get("source_url", ""),
            "kb_id": doc.get("kb_id", 0), "doc_id": doc.get("doc_id", 0),
            "meta": {"article_count": doc.get("article_count", 0)},
        })
        stat["laws"] += 1

        # 版本（默认 v1；有 amend_date 则用之）
        vtag = doc.get("version_tag") or "v1"
        version_id = lstore.version_upsert(law_id, {
            "version_no": vtag,
            "publish_date": doc.get("publish_date", ""),
            "effective_date": doc.get("effective_date", ""),
            "expire_date": doc.get("expire_date", ""),
            "status": doc.get("status", "有效"),
            "amendment_basis": doc.get("amendment_basis", ""),
            "source_url": doc.get("source_url", ""),
            "snapshot": {"law": law, "chapters": len(doc.get("chapters") or [])},
        })

        # 法规节点
        law_node = _node(gid, ents["法律"], law, {
            "法域": juris, "文号": doc.get("doc_no", ""), "制定机关": doc.get("issuer", ""),
            "效力位阶": doc.get("rank", ""), "公布日期": doc.get("publish_date", ""),
            "生效日期": doc.get("effective_date", ""), "失效日期": doc.get("expire_date", ""),
            "状态": doc.get("status", "有效"), "版本": vtag,
            "来源": doc.get("source_url", ""), "kb_id": doc.get("kb_id", 0),
        })
        stat["nodes"] += 1
        _edge(gid, law_node, juris_nodes[juris], "applicable_to")
        stat["edges"] += 1

        # 章节节点（编/章/节）与条文
        chap_nodes = {}
        all_article_ids = {}
        for ch in doc.get("chapters") or []:
            title = (ch.get("title") or "正文").strip()
            # 层级判定
            level = "章"
            if "编" in title:
                level = "编"
            elif "节" in title or "節" in title:
                level = "节"
            ent_name = level if level in ents else "章"
            if title not in chap_nodes:
                chap_nodes[title] = _node(gid, ents[ent_name], title,
                                          {"层级": level, "法律": law, "法域": juris})
                stat["nodes"] += 1
                _edge(gid, chap_nodes[title], law_node, "part_of", {"层级": level})
                stat["edges"] += 1

            for art in ch.get("articles") or []:
                no = (art.get("no") or "").strip()
                text = (art.get("text") or "").strip()
                if not no and not text:
                    continue
                # 语义表
                aid = lstore.article_upsert({
                    "law_id": law_id, "version_id": version_id,
                    "article_no": no, "article_no_num": _article_num(no),
                    "level": "条", "parent_no": "",
                    "chapter_path": title, "content": text, "content_norm": text,
                    "is_normative": 1 if text else 0,
                    "kb_id": doc.get("kb_id", 0), "doc_id": doc.get("doc_id", 0),
                    "chunk_id": art.get("chunk_id", 0),
                    "valid_from": doc.get("effective_date", ""),
                    "valid_to": doc.get("expire_date", ""),
                    "status": doc.get("status", "有效"),
                    "source_url": doc.get("source_url", ""),
                    "meta": {"law": law, "jurisdiction": juris},
                })
                stat["articles"] += 1
                all_article_ids[no] = aid

                # 条文节点
                anode = _node(gid, ents["条款"], f"{law} {no}", {
                    "条号": no, "正文": text[:500], "法域": juris, "法律": law,
                    "状态": doc.get("status", "有效"), "版本": vtag,
                    "生效日期": doc.get("effective_date", ""),
                    "失效日期": doc.get("expire_date", ""),
                    "kb_id": doc.get("kb_id", 0), "article_id": aid,
                    "来源": doc.get("source_url", ""),
                })
                stat["nodes"] += 1
                _edge(gid, anode, chap_nodes[title], "part_of")
                stat["edges"] += 1

                # 要素抽取 → 节点
                for el in extract_elements(text):
                    et = el["elem_type"]
                    ent_name = {"condition": "条件", "consequence": "后果",
                                "offense": "罪名", "penalty": "罚则"}[et]
                    eid = lstore.element_insert({
                        "article_id": aid, "elem_type": et, "seq": 0,
                        "text": el["text"], "normalized": el["normalized"],
                        "subject_type": "", "action": "",
                        "condition_expr": el["text"][:200] if et == "condition" else "",
                        "consequence_type": et,
                        "severity": "", "penalty": el.get("penalty", {}),
                        "legal_basis": "", "confidence": el["confidence"],
                        "review_state": "pending", "extractor_version": "rule-v1",
                    })
                    stat["elements"] += 1
                    enode = _node(gid, ents[ent_name], el["normalized"], {
                        "要素类型": et, "原文": el["text"][:300],
                        "置信度": el["confidence"], "复核状态": "pending",
                        "article_id": aid, "element_id": eid,
                        "罚则": el.get("penalty", {}),
                    })
                    stat["nodes"] += 1
                    _edge(gid, anode, enode, f"has_{et}", {"element_id": eid})
                    stat["edges"] += 1

                # 引用关系（违反第X条 / 依第X条）
                for m in re.finditer(r"(?:違反|违反|依|準用|准用|依據|依据)第([0-9一二三四五六七八九十百千零]+)条?條?",
                                     text):
                    ref = m.group(0)
                    lstore.citation_insert({
                        "from_article_id": aid, "to_article_id": all_article_ids.get(ref, 0),
                        "to_article_no": ref, "cite_type": "引用/违反", "quote": ref,
                    })
                    stat["citations"] += 1
                    if ref in all_article_ids:
                        _edge(gid, anode,
                              _node(gid, ents["条款"], f"{law} {ref}",
                                    {"条号": ref, "法律": law, "引用": True}),
                              "cites")
                        stat["nodes"] += 1
                        stat["edges"] += 1

        if progress:
            progress(di + 1, len(docs), law)

    gstore.save_version(gid, "legal_ingest", f"{domain}: {stat['laws']} 部法律，"
                        f"{stat['articles']} 条文，{stat['nodes']} 节点")
    gstore.audit("legal_graph", gid, graph_name, "ingest", json.dumps(stat, ensure_ascii=False)[:500],
                 module="legal")
    return stat


def ingest_marriage(docs, progress=None):
    return ingest_domain(docs, "marriage", progress)


def ingest_finance(docs, progress=None):
    return ingest_domain(docs, "finance", progress)


def domain_stats():
    out = {"legal": lstore.stats(), "graphs": []}
    for name in (GRAPH_NAME_MARRIAGE, GRAPH_NAME_FINANCE):
        g = gstore.one("SELECT id,name,space_id FROM tb_graph WHERE name=?", (name,))
        if g:
            out["graphs"].append({
                "graphId": g["id"], "name": g["name"], "spaceId": g["space_id"],
                "nodes": gstore.one("SELECT COUNT(*) c FROM tb_graph_node WHERE graph_id=?",
                                    (g["id"],))["c"],
                "edges": gstore.one("SELECT COUNT(*) c FROM tb_graph_edge WHERE graph_id=?",
                                    (g["id"],))["c"],
                "entities": gstore.rows("SELECT name FROM tb_graph_entity WHERE graph_id=?",
                                        (g["id"],)),
            })
    return out
