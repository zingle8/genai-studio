# -*- coding: utf-8 -*-
"""法规语义层存储（方案 B 第 1 层）。

与通用图谱（tb_graph_*）分离：法规条文需要状态、版本、生效区间、
条件/后果/罪名等结构化字段，塞进 tb_graph_node.props 会退化为 JSON 屎山。
本模块把这些要素沉淀为独立关系表，同时通过 article.kb_chunk_id 与
知识库向量（kb_{kid}_vectors）双向绑定。

库：genai_graph（与图谱同实例，便于跨表 JOIN / 图投影）
"""
import json

from . import graph_mapper as db

LAW_TABLES = """
CREATE TABLE IF NOT EXISTS tb_legal_law(
  id SERIAL PRIMARY KEY,
  law_key TEXT NOT NULL UNIQUE,
  jurisdiction TEXT DEFAULT '',
  title TEXT NOT NULL,
  title_en TEXT DEFAULT '',
  doc_no TEXT DEFAULT '',
  issuer TEXT DEFAULT '',
  rank TEXT DEFAULT '',
  publish_date TEXT DEFAULT '',
  effective_date TEXT DEFAULT '',
  expire_date TEXT DEFAULT '',
  status TEXT DEFAULT '有效',
  version_tag TEXT DEFAULT '',
  source_url TEXT DEFAULT '',
  kb_id INTEGER DEFAULT 0,
  doc_id INTEGER DEFAULT 0,
  meta TEXT DEFAULT '{}',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tb_legal_version(
  id SERIAL PRIMARY KEY,
  law_id INTEGER NOT NULL,
  version_no TEXT NOT NULL,
  publish_date TEXT DEFAULT '',
  effective_date TEXT DEFAULT '',
  expire_date TEXT DEFAULT '',
  status TEXT DEFAULT '有效',
  amendment_basis TEXT DEFAULT '',
  source_url TEXT DEFAULT '',
  snapshot TEXT DEFAULT '{}',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(law_id, version_no)
);

CREATE TABLE IF NOT EXISTS tb_legal_article(
  id SERIAL PRIMARY KEY,
  law_id INTEGER NOT NULL,
  version_id INTEGER DEFAULT 0,
  article_no TEXT NOT NULL,
  article_no_num INTEGER DEFAULT 0,
  level TEXT DEFAULT '条',
  parent_no TEXT DEFAULT '',
  chapter_path TEXT DEFAULT '',
  content TEXT DEFAULT '',
  content_norm TEXT DEFAULT '',
  is_normative INTEGER DEFAULT 1,
  kb_id INTEGER DEFAULT 0,
  doc_id INTEGER DEFAULT 0,
  chunk_id INTEGER DEFAULT 0,
  valid_from TEXT DEFAULT '',
  valid_to TEXT DEFAULT '',
  status TEXT DEFAULT '有效',
  source_url TEXT DEFAULT '',
  meta TEXT DEFAULT '{}',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(law_id, version_id, article_no, chapter_path)
);

CREATE TABLE IF NOT EXISTS tb_legal_element(
  id SERIAL PRIMARY KEY,
  article_id INTEGER NOT NULL,
  elem_type TEXT NOT NULL,
  seq INTEGER DEFAULT 0,
  text TEXT DEFAULT '',
  normalized TEXT DEFAULT '',
  subject_type TEXT DEFAULT '',
  action TEXT DEFAULT '',
  condition_expr TEXT DEFAULT '',
  consequence_type TEXT DEFAULT '',
  severity TEXT DEFAULT '',
  penalty TEXT DEFAULT '{}',
  legal_basis TEXT DEFAULT '',
  confidence REAL DEFAULT 0,
  review_state TEXT DEFAULT 'pending',
  extractor_version TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tb_legal_citation(
  id SERIAL PRIMARY KEY,
  from_article_id INTEGER NOT NULL,
  to_article_id INTEGER DEFAULT 0,
  to_article_no TEXT DEFAULT '',
  cite_type TEXT DEFAULT '引用',
  quote TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_legal_article_law ON tb_legal_article(law_id, chapter_path);
CREATE INDEX IF NOT EXISTS idx_legal_article_chunk ON tb_legal_article(kb_id, chunk_id);
CREATE INDEX IF NOT EXISTS idx_legal_element_article ON tb_legal_element(article_id, elem_type);
CREATE INDEX IF NOT EXISTS idx_legal_cite_from ON tb_legal_citation(from_article_id);
"""


def init_db():
    db.execute_script(db.DSN, LAW_TABLES)


def _j(obj):
    return json.dumps(obj or {}, ensure_ascii=False)


# ===== 法规 =====
def law_upsert(d):
    """按 law_key 幂等写入法规主表，返回行 id。"""
    old = db.one("SELECT id FROM tb_legal_law WHERE law_key=?", (d["law_key"],))
    fields = ("law_key", "jurisdiction", "title", "title_en", "doc_no", "issuer", "rank",
              "publish_date", "effective_date", "expire_date", "status", "version_tag",
              "source_url", "kb_id", "doc_id", "meta")
    vals = [d.get(k) if k not in ("meta",) else _j(d.get(k)) for k in fields]
    if old:
        sets = ",".join(f"{k}=?" for k in fields)
        db.run(f"UPDATE tb_legal_law SET {sets}, updated_at=CURRENT_TIMESTAMP WHERE id=?",
               vals + [old["id"]])
        return old["id"]
    cols = ",".join(fields)
    ph = ",".join("?" for _ in fields)
    return db.run(f"INSERT INTO tb_legal_law({cols}) VALUES({ph})", vals)


def version_upsert(law_id, d):
    old = db.one("SELECT id FROM tb_legal_version WHERE law_id=? AND version_no=?",
                 (law_id, d["version_no"]))
    fields = ("version_no", "publish_date", "effective_date", "expire_date",
              "status", "amendment_basis", "source_url", "snapshot")
    vals = [d.get(k) if k != "snapshot" else _j(d.get(k)) for k in fields]
    if old:
        sets = ",".join(f"{k}=?" for k in fields)
        db.run(f"UPDATE tb_legal_version SET {sets} WHERE id=?", vals + [old["id"]])
        return old["id"]
    cols = ",".join(("law_id",) + fields)
    ph = ",".join("?" for _ in range(len(fields) + 1))
    return db.run(f"INSERT INTO tb_legal_version({cols}) VALUES({ph})", [law_id] + vals)


def article_upsert(d):
    """按 (law_id, version_id, article_no, chapter_path) 幂等写入条文。"""
    old = db.one("SELECT id FROM tb_legal_article WHERE law_id=? AND version_id=? "
                 "AND article_no=? AND chapter_path=?",
                 (d["law_id"], d.get("version_id", 0), d.get("article_no", ""),
                  d.get("chapter_path", "")))
    fields = ("law_id", "version_id", "article_no", "article_no_num", "level", "parent_no",
              "chapter_path", "content", "content_norm", "is_normative", "kb_id", "doc_id",
              "chunk_id", "valid_from", "valid_to", "status", "source_url", "meta")
    vals = [d.get(k) if k != "meta" else _j(d.get(k)) for k in fields]
    if old:
        sets = ",".join(f"{k}=?" for k in fields)
        db.run(f"UPDATE tb_legal_article SET {sets} WHERE id=?", vals + [old["id"]])
        return old["id"]
    cols = ",".join(fields)
    ph = ",".join("?" for _ in fields)
    return db.run(f"INSERT INTO tb_legal_article({cols}) VALUES({ph})", vals)


def element_insert(d):
    fields = ("article_id", "elem_type", "seq", "text", "normalized", "subject_type",
              "action", "condition_expr", "consequence_type", "severity", "penalty",
              "legal_basis", "confidence", "review_state", "extractor_version")
    vals = [d.get(k) if k != "penalty" else _j(d.get(k)) for k in fields]
    cols = ",".join(fields)
    ph = ",".join("?" for _ in fields)
    return db.run(f"INSERT INTO tb_legal_element({cols}) VALUES({ph})", vals)


def citation_insert(d):
    return db.run("INSERT INTO tb_legal_citation(from_article_id,to_article_id,to_article_no,"
                  "cite_type,quote) VALUES(?,?,?,?,?)",
                  (d["from_article_id"], d.get("to_article_id", 0),
                   d.get("to_article_no", ""), d.get("cite_type", "引用"), d.get("quote", "")))


# ===== 查询 =====
def laws(jurisdiction="", q=""):
    sql = "SELECT * FROM tb_legal_law WHERE 1=1"
    args = []
    if jurisdiction:
        sql += " AND jurisdiction=?"
        args.append(jurisdiction)
    if q:
        sql += " AND (title ILIKE ? OR title_en ILIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY jurisdiction, id"
    out = db.rows(sql, args)
    for r in out:
        r["articleCount"] = db.one("SELECT COUNT(*) c FROM tb_legal_article WHERE law_id=?",
                                   (r["id"],))["c"]
    return out


def articles(law_id=0, q="", chapter="", limit=100):
    sql = "SELECT * FROM tb_legal_article WHERE 1=1"
    args = []
    if law_id:
        sql += " AND law_id=?"
        args.append(law_id)
    if chapter:
        sql += " AND chapter_path ILIKE ?"
        args.append(f"%{chapter}%")
    if q:
        sql += " AND (content ILIKE ? OR article_no ILIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY law_id, article_no_num, id LIMIT ?"
    args.append(limit)
    return db.rows(sql, args)


def elements(article_id=0, elem_type="", review_state="", limit=200):
    sql = "SELECT * FROM tb_legal_element WHERE 1=1"
    args = []
    if article_id:
        sql += " AND article_id=?"
        args.append(article_id)
    if elem_type:
        sql += " AND elem_type=?"
        args.append(elem_type)
    if review_state:
        sql += " AND review_state=?"
        args.append(review_state)
    sql += " ORDER BY article_id, seq LIMIT ?"
    args.append(limit)
    return db.rows(sql, args)


def article_by_chunk(kb_id, chunk_id):
    return db.one("SELECT * FROM tb_legal_article WHERE kb_id=? AND chunk_id=? LIMIT 1",
                  (kb_id, chunk_id))


def stats():
    def c(t):
        return db.one(f"SELECT COUNT(*) c FROM {t}")["c"]
    return {"laws": c("tb_legal_law"), "versions": c("tb_legal_version"),
            "articles": c("tb_legal_article"), "elements": c("tb_legal_element"),
            "citations": c("tb_legal_citation"),
            "byJurisdiction": db.rows("SELECT jurisdiction, COUNT(*) c FROM tb_legal_law "
                                      "GROUP BY jurisdiction ORDER BY jurisdiction"),
            "byElementType": db.rows("SELECT elem_type, COUNT(*) c FROM tb_legal_element "
                                     "GROUP BY elem_type ORDER BY elem_type")}


init_db()
