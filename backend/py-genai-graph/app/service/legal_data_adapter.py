# -*- coding: utf-8 -*-
"""法规数据适配层：把 KB 侧的法规数据源（Python 模块）转成
legal_graph_service.ingest_domain 需要的 docs 结构。

设计取舍：
  - 不跨服务 HTTP 调用（避免端口依赖与超时），直接读数据模块文件
  - kb_id / doc_id / chunk_id 从 KB 的 MySQL 按「地域_法律名」回查（只读）
  - 法规元数据（公布日/生效日/位阶/文号）优先取数据源字段，缺失时留空并标注待补
"""
import json
import os
import sys
import importlib.util

# 本文件位于 backend/py-genai-graph/app/service/，上溯三级到 backend/
_KB_DIR = os.path.abspath(os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "py-genai-knowledgebase"))

# KB 的 app.mapper.kb_mapper 与本服务的 app 包同名，用独立模块名加载，避免命名空间冲突
_KB_MAPPER = None
_KB_MODULES = {}


def load_kb_module(name):
    """用独立模块名加载 KB 的数据模块（避免 app 包同名冲突）。"""
    if name in _KB_MODULES:
        return _KB_MODULES[name]
    path = os.path.join(_KB_DIR, "app", "service", name + ".py")
    spec = importlib.util.spec_from_file_location("kbext_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _KB_MODULES[name] = mod
    return mod


def kb_mapper():
    """延迟加载 KB 的 mapper（独立模块名，不污染本服务 app 包）。"""
    global _KB_MAPPER
    if _KB_MAPPER is not None:
        return _KB_MAPPER
    path = os.path.join(_KB_DIR, "app", "mapper", "kb_mapper.py")
    spec = importlib.util.spec_from_file_location("kb_mapper_external", path)
    mod = importlib.util.module_from_spec(spec)
    # kb_mapper 内部用相对路径 sys.path 找 mysql_adapter，执行时会自动注入
    spec.loader.exec_module(mod)
    _KB_MAPPER = mod
    return mod


def _kb_meta():
    """从 KB MySQL 回查法规的 kb_id/doc_id/chunk_id（只读）。"""
    try:
        kb = kb_mapper()
        doc_rows = kb.rows("SELECT id,kb_id,name,metadata FROM tb_kb_doc WHERE source='legal'")
        out = {}
        for d in doc_rows:
            try:
                m = json.loads(d.get("metadata") or "{}")
            except Exception:
                m = {}
            jur = m.get("jurisdiction", "")
            law = m.get("law", d.get("name", ""))
            out[f"{jur}/{law}"] = {"kb_id": d["kb_id"], "doc_id": d["id"], "meta": m}
        return out
    except Exception:
        return {}


def _chunk_ids(kb_id, doc_id):
    """取该文档的 chunk_id 列表（按 idx 顺序），与条文一一对应。"""
    try:
        kb = kb_mapper()
        rows = kb.rows("SELECT id FROM tb_kb_chunk WHERE kb_id=? AND doc_id=? ORDER BY idx",
                       (kb_id, doc_id))
        return [r["id"] for r in rows]
    except Exception:
        return []


def _law_meta(doc, meta):
    """抽取法规元数据（数据源已有字段优先）。"""
    return {
        "doc_no": doc.get("law_no", ""),
        "issuer": doc.get("issuer", "") or _issuer_from_juris(doc.get("jurisdiction", "")),
        "rank": doc.get("rank", "") or "法律",
        "publish_date": doc.get("gbrq", "") or doc.get("publish_date", ""),
        "effective_date": doc.get("sxrq", "") or doc.get("effective_date", ""),
        "expire_date": doc.get("expire_date", ""),
        "status": doc.get("status", "有效"),
        "version_tag": doc.get("amend_date", "") or doc.get("version_tag", "") or "v1",
        "amendment_basis": doc.get("amendment_basis", ""),
    }


def _issuer_from_juris(j):
    return {
        "中国": "全国人民代表大会", "香港": "香港特别行政区立法会",
        "澳門": "澳门特别行政区立法会", "澳门": "澳门特别行政区立法会",
        "台灣": "中华民国立法院", "台湾": "中华民国立法院",
        "新加坡": "新加坡国会", "法国": "法国议会", "德國": "德国联邦议院",
        "德国": "德国联邦议院", "美國": "美国国会", "美国": "美国国会",
    }.get(j, "")


def marriage_docs():
    """婚姻法大全：22 部法律（已有真实抓取数据）。"""
    mod = load_kb_module("legal_sources_marriage_data")
    MARRIAGE_LEGAL_DOCS = mod.MARRIAGE_LEGAL_DOCS
    kbmap = _kb_meta()
    out = []
    for d in MARRIAGE_LEGAL_DOCS:
        jur, law = d.get("jurisdiction", ""), d.get("law", "")
        bind = kbmap.get(f"{jur}/{law}", {})
        kb_id, doc_id = bind.get("kb_id", 0), bind.get("doc_id", 0)
        cids = _chunk_ids(kb_id, doc_id) if kb_id else []
        chapters = []
        ci = 0
        for ch in d.get("chapters") or []:
            arts = []
            for a in ch.get("articles") or []:
                arts.append({"no": a.get("no", ""), "text": a.get("text", ""),
                             "chunk_id": cids[ci] if ci < len(cids) else 0})
                ci += 1
            chapters.append({"title": ch.get("title", ""), "articles": arts})
        item = {"jurisdiction": jur, "law": law, "law_en": d.get("law_en", ""),
                "source_url": d.get("source_url", ""), "article_count": d.get("article_count", 0),
                "kb_id": kb_id, "doc_id": doc_id, "chapters": chapters}
        item.update(_law_meta(d, bind.get("meta", {})))
        out.append(item)
    return out


def finance_docs():
    """金融法律法规：优先用 MySQL 里已入库的条文（含 chunk_id 绑定）。"""
    try:
        kb = kb_mapper()
    except Exception:
        return []
    # 金融法律法规空间 id 从 KB 查（固定名称）
    space = kb.one("SELECT id FROM tb_kb_space WHERE name='金融法律法规'")
    if not space:
        return []
    kbs = kb.rows("SELECT id,name FROM tb_kb WHERE space_id=? ORDER BY id", (space["id"],))
    out = []
    for k in kbs:
        docs = kb.rows("SELECT id,name,metadata FROM tb_kb_doc WHERE kb_id=? AND source='legal'",
                       (k["id"],))
        for d in docs:
            try:
                m = json.loads(d.get("metadata") or "{}")
            except Exception:
                m = {}
            chunks = kb.rows("SELECT id,idx,name,content,qa FROM tb_kb_chunk "
                             "WHERE kb_id=? AND doc_id=? ORDER BY idx", (k["id"], d["id"]))
            if not chunks:
                continue
            # 从 chunk.name 还原层级路径（"地域 > 法律 > 章 > 条"）
            chapters, cur_title = [], None
            for c in chunks:
                parts = [p.strip() for p in (c.get("name") or "").split(">")]
                title = " > ".join(parts[2:-1]) or "正文"
                no = parts[-1] if parts else ""
                if title != cur_title:
                    chapters.append({"title": title, "articles": []})
                    cur_title = title
                chapters[-1]["articles"].append({
                    "no": no, "text": (c.get("content") or "").split("\n", 1)[-1].strip(),
                    "chunk_id": c["id"],
                })
            jur = m.get("jurisdiction", "中国")
            law = m.get("law", d["name"])
            item = {"jurisdiction": jur, "law": law, "law_en": "",
                    "source_url": m.get("source_url", ""),
                    "article_count": len(chunks), "kb_id": k["id"], "doc_id": d["id"],
                    "chapters": chapters}
            item.update(_law_meta(m, m))
            out.append(item)
    return out
