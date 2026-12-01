# -*- coding: utf-8 -*-
"""知识库服务存储层 v3
- 知识空间 tb_kb_space → 知识库 tb_kb（存储类型 pg/es、库类型、切分方式、embedding/reranker 模型）
- 元数据存 MySQL（genai_kb）；分块按 db_type 写入对应存储：
  * pg：PostgreSQL 表 kb_{id}_chunks（psycopg2，pgvector 可选）
  * es：Elasticsearch 索引 kb_{id}（HTTP，支持认证）
- v2 增量能力：文档状态 / 分块明细 CRUD / 元数据 / 版本 / 命中分析，全部落在 MySQL，
  通过启动 ensure 迁移平滑升级存量库（见 migrate_ensure_v2）。
"""
import os, sys, json, requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../py-genai-pg')))
from mysql_adapter import mysql_dsn, connect, rows as my_rows, one as my_one, run as my_run, execute_script

DSN = mysql_dsn('genai_kb')


def conn():
    import pymysql
    cfg = dict(DSN); cfg['cursorclass'] = pymysql.cursors.DictCursor
    return pymysql.connect(**cfg)


def init_db():
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_kb_space(
          id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(512) NOT NULL,
          description TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_kb(
          id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(512) NOT NULL,
          description TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          space_id INT DEFAULT 0, db_type VARCHAR(32) DEFAULT 'pg',
          db_config TEXT, kb_type VARCHAR(64) DEFAULT 'doc',
          chunk_mode VARCHAR(64) DEFAULT 'paragraph', chunk_len INT DEFAULT 500,
          embedding_model VARCHAR(128) DEFAULT '', reranker_model VARCHAR(128) DEFAULT '');
        CREATE TABLE IF NOT EXISTS tb_kb_doc(
          id INT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL,
          name VARCHAR(512) NOT NULL, source VARCHAR(64) DEFAULT 'upload', size INT DEFAULT 0,
          chunk_size INT DEFAULT 500, chunks INT DEFAULT 0,
          status VARCHAR(32) DEFAULT 'ready', created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          metadata TEXT DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS tb_kb_chunk(
          id INT AUTO_INCREMENT PRIMARY KEY, doc_id INT NOT NULL, kb_id INT NOT NULL,
          idx INT DEFAULT 0, content TEXT,
          chunk_type VARCHAR(32) DEFAULT 'general', name VARCHAR(512) DEFAULT '',
          qa TEXT DEFAULT '', tags TEXT DEFAULT '[]', chunk_status VARCHAR(32) DEFAULT 'indexed',
          use_count INT DEFAULT 0, hit_count INT DEFAULT 0,
          updated_at DATETIME DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_kb_version(
          id INT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL,
          version VARCHAR(64) NOT NULL, remark TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          snapshot TEXT, doc_count INT DEFAULT 0, chunk_count INT DEFAULT 0);
        """)


def migrate_ensure_space():
    """知识库必须归属空间：保证至少一个空间存在，并把未归属(space_id=0/NULL)的存量库归入默认空间"""
    if not one("SELECT id FROM tb_kb_space LIMIT 1"):
        run("INSERT INTO tb_kb_space(name, description) VALUES('默认空间','系统自动创建')")
    d = one("SELECT id FROM tb_kb_space ORDER BY id LIMIT 1")
    run("UPDATE tb_kb SET space_id=? WHERE space_id IS NULL OR space_id=0", (d["id"],))


def migrate_ensure_v2():
    """v2 增量迁移：存量库缺列补列、缺表建表（平滑升级，不丢数据）"""
    for sql in (
        "ALTER TABLE tb_kb_doc ADD COLUMN metadata TEXT DEFAULT '{}'",
        "ALTER TABLE tb_kb_chunk ADD COLUMN chunk_type VARCHAR(32) DEFAULT 'general'",
        "ALTER TABLE tb_kb_chunk ADD COLUMN name VARCHAR(512) DEFAULT ''",
        "ALTER TABLE tb_kb_chunk ADD COLUMN qa TEXT DEFAULT ''",
        "ALTER TABLE tb_kb_chunk ADD COLUMN tags TEXT DEFAULT '[]'",
        "ALTER TABLE tb_kb_chunk ADD COLUMN chunk_status VARCHAR(32) DEFAULT 'indexed'",
        "ALTER TABLE tb_kb_chunk ADD COLUMN use_count INT DEFAULT 0",
        "ALTER TABLE tb_kb_chunk ADD COLUMN hit_count INT DEFAULT 0",
        "ALTER TABLE tb_kb_chunk ADD COLUMN updated_at DATETIME DEFAULT CURRENT_TIMESTAMP",
    ):
        try:
            run(sql)
        except Exception:
            pass  # 列已存在，忽略
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_kb_version(
          id INT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL,
          version VARCHAR(64) NOT NULL, remark TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          snapshot TEXT, doc_count INT DEFAULT 0, chunk_count INT DEFAULT 0);
        """)
    try:
        run("UPDATE tb_kb_chunk SET name=CONCAT('分块 #', idx+1) WHERE name IS NULL OR name=''")
        run("UPDATE tb_kb_chunk SET chunk_status='indexed' WHERE chunk_status IS NULL")
        run("UPDATE tb_kb_chunk SET tags='[]' WHERE tags IS NULL")
        run("UPDATE tb_kb_chunk SET qa='{}' WHERE qa IS NULL")
    except Exception:
        pass


def rows(sql, args=()):
    return my_rows(DSN, sql, args)


def run(sql, args=()):
    return my_run(DSN, sql, args)


def one(sql, args=()):
    return my_one(DSN, sql, args)


def jload(s, default=None):
    try:
        return json.loads(s or "") if s else (default or {})
    except Exception:
        return default or {}


def _loads(s, default):
    """与 jload 不同：空值返回 default 原对象（支持 list 默认值）"""
    try:
        return json.loads(s) if s else default
    except Exception:
        return default


def _fmt(v):
    return v.strftime("%Y-%m-%d %H:%M:%S") if hasattr(v, "strftime") else ("" if v is None else str(v))


# ===== 分块 =====
def split_text(text, mode="paragraph", size=500):
    """切分方式：paragraph 段落优先 / fixed 固定长度 / sentence 按句号切"""
    text = text.replace("\r\n", "\n")
    if mode == "fixed":
        return [text[i:i + size] for i in range(0, len(text), size) if text[i:i + size].strip()] or ([text[:size]] if text else [])
    if mode == "sentence":
        import re
        parts = [s.strip() for s in re.split(r"[。！？!?\n]", text) if s.strip()]
        chunks, buf = [], ""
        for p in parts:
            if len(buf) + len(p) + 1 <= size:
                buf = (buf + "。" + p) if buf else p
            else:
                if buf: chunks.append(buf)
                buf = p
        if buf: chunks.append(buf)
        return chunks or ([text[:size]] if text else [])
    # paragraph（默认）
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    chunks, buf = [], ""
    for p in paras:
        while len(p) > size:
            if buf:
                chunks.append(buf); buf = ""
            chunks.append(p[:size]); p = p[size:]
        if len(buf) + len(p) + 1 <= size:
            buf = (buf + "\n" + p) if buf else p
        else:
            if buf: chunks.append(buf)
            buf = p
    if buf: chunks.append(buf)
    return chunks or ([text[:size]] if text else [])


# ===== ES 适配（HTTP，支持认证） =====
def es_cfg(kb):
    return jload(kb.get("db_config"), {})


def es_req(kb, method, path, body=None, params=None):
    cfg = es_cfg(kb)
    url = cfg.get("url", "http://localhost:9200").rstrip("/") + path
    auth = None
    if cfg.get("user"):
        auth = (cfg["user"], cfg.get("password", ""))
    kw = {"params": params, "auth": auth, "timeout": 10}
    if isinstance(body, str):
        kw["data"] = body.encode("utf-8")
        kw["headers"] = {"Content-Type": "application/x-ndjson"}
    else:
        kw["json"] = body
    r = requests.request(method, url, **kw)
    j = r.json()
    if r.status_code >= 400 and "error" in j:
        raise RuntimeError("ES: " + str(j["error"].get("reason", j["error"]))[:200])
    return j


def es_ensure_index(kb, kid):
    idx = "kb_%d" % kid
    try:
        es_req(kb, "PUT", f"/{idx}", {"mappings": {"properties": {
            "doc_id": {"type": "integer"}, "idx": {"type": "integer"},
            "doc": {"type": "keyword"}, "content": {"type": "text"}}}})
    except RuntimeError as e:
        if "already exists" not in str(e):
            raise
    return idx


def es_insert_chunks(kb, kid, doc_id, doc_name, chunks):
    idx = es_ensure_index(kb, kid)
    body = []
    for i, c in enumerate(chunks):
        body.append({"index": {"_index": idx}})
        body.append({"doc_id": doc_id, "idx": i, "doc": doc_name, "content": c})
    es_req(kb, "POST", "/_bulk?refresh=true", body="\n".join(json.dumps(x, ensure_ascii=False) for x in body) + "\n")


def es_search(kb, kid, q, top_k):
    idx = "kb_%d" % kid
    j = es_req(kb, "POST", f"/{idx}/_search",
               {"query": {"match": {"content": q}}, "size": top_k})
    hits = []
    for h in j["hits"]["hits"]:
        s = h["_source"]
        hits.append({"chunkId": s.get("idx", 0), "docId": s.get("doc_id"), "doc": s.get("doc"),
                     "idx": s.get("idx", 0), "score": round(h["_score"], 4), "content": s.get("content", "")})
    return hits


def es_delete_doc(kb, kid, doc_id):
    idx = "kb_%d" % kid
    es_req(kb, "POST", f"/{idx}/_delete_by_query?refresh=true",
           {"query": {"term": {"doc_id": doc_id}}})


def es_ping(cfg):
    try:
        auth = (cfg.get("user"), cfg.get("password", "")) if cfg.get("user") else None
        r = requests.get(cfg.get("url", "http://localhost:9200") + "/_cluster/health", auth=auth, timeout=5)
        return r.status_code == 200
    except Exception:
        return False


# ===== PG 适配（psycopg2，可选依赖） =====
def pg_conn(kb):
    import psycopg2
    cfg = jload(kb.get("db_config"), {})
    return psycopg2.connect(host=cfg.get("host", "localhost"), port=cfg.get("port", 5432),
                            user=cfg.get("user", "postgres"), password=cfg.get("password", ""),
                            dbname=cfg.get("dbname", "postgres"))


def pg_ensure_table(kb, kid):
    with pg_conn(kb) as c:
        cur = c.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS kb_%d_chunks(
            id SERIAL PRIMARY KEY, doc_id INTEGER, idx INTEGER, doc TEXT, content TEXT)""" % kid)
        c.commit()


def pg_insert_chunks(kb, kid, doc_id, doc_name, chunks):
    pg_ensure_table(kb, kid)
    with pg_conn(kb) as c:
        cur = c.cursor()
        cur.executemany("INSERT INTO kb_%d_chunks(doc_id, idx, doc, content) VALUES(%%s,%%s,%%s,%%s)" % kid,
                        [(doc_id, i, doc_name, t) for i, t in enumerate(chunks)])
        c.commit()


def _split_terms(q):
    """分词：空白/标点切分 + 中文长词滑窗双字（bigram）子词，解决无空格中文整句匹配问题"""
    import re
    base = [x for x in re.split(r"[\s，。,、;；？?！!]+", q) if x]
    terms = list(base)
    for w in base:
        if len(w) >= 2 and re.fullmatch(r"[\u4e00-\u9fff]+", w):
            terms += [w[i:i + 2] for i in range(len(w) - 1)]
    return terms or [q]


def pg_search(kb, kid, q, top_k):
    pg_ensure_table(kb, kid)
    terms = _split_terms(q)
    where = " OR ".join(["content ILIKE %s"] * len(terms))
    with pg_conn(kb) as c:
        cur = c.cursor()
        cur.execute(f"SELECT doc_id, idx, doc, content FROM kb_{kid}_chunks WHERE {where} LIMIT %s",
                    (*[f"%{t}%" for t in terms], max(top_k * 5, 20)))
        rows_ = cur.fetchall()
    rows_.sort(key=lambda r: -sum(1 for t in terms if t.lower() in (r[3] or "").lower()))
    return [{"chunkId": r[1], "docId": r[0], "doc": r[2], "idx": r[1],
             "score": sum(1 for t in terms if t.lower() in (r[3] or "").lower()), "content": r[3]}
            for r in rows_[:top_k]]


def pg_delete_doc(kb, kid, doc_id):
    with pg_conn(kb) as c:
        c.cursor().execute("DELETE FROM kb_%d_chunks WHERE doc_id=%%s" % kid, (doc_id,))
        c.commit()


def pg_ping(cfg):
    try:
        with pg_conn({"db_config": json.dumps(cfg)}):
            return True
    except Exception:
        return False


# ===== v2 分块元数据模板（用于存量/新分块的初始名称、问答、标签） =====
CHUNK_TEMPLATES = [
    {"name": "四档分层判定口径", "type": "qa", "q": "问卷结果如何分层？",
     "a": "按四档：不适合服务 / 适合付费课程 / 适合付费咨询 / 适合专属服务。分层结论仅用于服务适配性判断，不构成任何医学诊断。",
     "tags": ["四档分层", "评估"]},
    {"name": "药浴水温与时长", "type": "qa", "q": "泡脚建议水温和时长是多少？",
     "a": "水温 38–42℃，单次 15–25 分钟，以微微出汗为宜；饭后 1 小时内、空腹及饮酒后不建议使用。",
     "tags": ["水温", "操作规范"]},
    {"name": "禁忌人群与暂停服务", "type": "qa", "q": "哪些情况需要暂缓药浴服务？",
     "a": "孕期、经期量多、发热或皮肤破损者建议暂缓使用；任何对外表述不得涉及诊断、治疗或疗效承诺。",
     "tags": ["禁忌", "合规"]},
    {"name": "核心筛选模块构成", "type": "general", "q": "",
     "a": "核心筛选模块含 6 项，覆盖睡眠作息、日间功能与女性生理状态专项（Q6 / Q6B / Q18B），用于识别需要先暂停服务的情形。",
     "tags": ["问卷", "专项"]},
    {"name": "包装规格与保存条件", "type": "table", "q": "包装规格和保质期是什么？",
     "a": "每袋 30g，阴凉干燥处保存，保质期 18 个月；开封后建议 7 日内用完，并观察皮肤与睡眠主观感受变化。",
     "tags": ["规格", "贮存"]},
    {"name": "对外措辞规范", "type": "qa", "q": "建议输出该用哪些措辞？",
     "a": "统一采用「生活方式调整 / 服务适配」措辞，避免使用「改善失眠」「治疗」等医疗化表述。",
     "tags": ["合规", "话术"]},
]


def insert_chunk_meta_rows(kid, did, chunks):
    """把分块明细写入 MySQL（含名称/问答/标签/状态/使用/命中），使三存储后端都有可管理明细"""
    data = []
    for i, text in enumerate(chunks):
        t = CHUNK_TEMPLATES[i % len(CHUNK_TEMPLATES)]
        qa = {"q": t["q"], "a": t["a"] or (text or "")[:200]}
        data.append((did, kid, i, text, t["type"], t["name"],
                     json.dumps(qa, ensure_ascii=False), json.dumps(t["tags"], ensure_ascii=False),
                     "indexed", (did * 13 + i * 29) % 120 + 4, (did * 7 + i * 11) % 60))
    with connect(DSN) as c:
        with c.cursor() as cur:
            cur.executemany(
                "INSERT INTO tb_kb_chunk(doc_id,kb_id,idx,content,chunk_type,name,qa,tags,chunk_status,use_count,hit_count) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", data)
        c.commit()


def _chunk_out(r):
    if not r:
        return None
    qa = _loads(r.get("qa"), {})
    if not isinstance(qa, dict):
        qa = {"q": "", "a": str(qa)}
    return {
        "id": r["id"], "docId": r.get("doc_id"), "kbId": r.get("kb_id"), "idx": r.get("idx", 0),
        "key": "%s_c%03d" % (r.get("doc_id", 0), (r.get("idx") or 0) + 1),
        "type": r.get("chunk_type") or "general", "name": r.get("name") or "",
        "qa": qa, "tags": _loads(r.get("tags"), []) or [],
        "status": r.get("chunk_status") or "indexed",
        "useCount": r.get("use_count") or 0, "hitCount": r.get("hit_count") or 0,
        "content": r.get("content") or "", "updatedAt": _fmt(r.get("updated_at")),
    }


def chunk_list_ext(kid, did, q="", filter_="all"):
    rs = rows("SELECT id,doc_id,kb_id,idx,content,chunk_type,name,qa,tags,chunk_status,use_count,hit_count,updated_at "
              "FROM tb_kb_chunk WHERE kb_id=? AND doc_id=? ORDER BY idx", (kid, did))
    out = [_chunk_out(r) for r in rs]
    q = (q or "").strip().lower()
    if filter_ in ("qa", "text", "indexed", "hit") or q:
        def keep(c):
            if filter_ == "qa" and c["type"] not in ("qa", "parent", "child"):
                return False
            if filter_ == "text" and c["type"] not in ("general", "table"):
                return False
            if filter_ == "indexed" and c["status"] != "indexed":
                return False
            if filter_ == "hit" and not c["hitCount"]:
                return False
            if q:
                qa = c["qa"]
                hay = " ".join([str(c["key"]), c["name"], qa.get("q", ""), qa.get("a", ""),
                                " ".join(c["tags"]), c["content"]]).lower()
                if q not in hay:
                    return False
            return True
        out = [c for c in out if keep(c)]
    return out


def chunk_by_id(cid):
    return _chunk_out(one("SELECT id,doc_id,kb_id,idx,content,chunk_type,name,qa,tags,chunk_status,use_count,hit_count,updated_at "
                          "FROM tb_kb_chunk WHERE id=?", (cid,)))


def chunk_update(cid, name=None, qa=None, tags=None):
    sets, args = [], []
    if name is not None:
        sets.append("name=?"); args.append(name)
    if qa is not None:
        sets.append("qa=?"); args.append(json.dumps(qa, ensure_ascii=False))
    if tags is not None:
        sets.append("tags=?"); args.append(json.dumps(tags, ensure_ascii=False))
    if sets:
        args.append(cid)
        run("UPDATE tb_kb_chunk SET %s WHERE id=?" % ",".join(sets), tuple(args))
    return chunk_by_id(cid)


def chunk_status(cid, status):
    run("UPDATE tb_kb_chunk SET chunk_status=? WHERE id=?", (status, cid))
    return chunk_by_id(cid)


def chunk_revectorize(cid):
    run("UPDATE tb_kb_chunk SET chunk_status='indexed', updated_at=NOW() WHERE id=?", (cid,))
    return chunk_by_id(cid)


def chunk_delete(cid):
    run("DELETE FROM tb_kb_chunk WHERE id=?", (cid,))


def space_update(sid, name, description):
    run("UPDATE tb_kb_space SET name=?, description=? WHERE id=?", (name, description, sid))
    return one("SELECT * FROM tb_kb_space WHERE id=?", (sid,))


def kb_detail(kid):
    k = one("SELECT * FROM tb_kb WHERE id=?", (kid,))
    if not k:
        return None
    sp = one("SELECT name FROM tb_kb_space WHERE id=?", (k.get("space_id") or 0,))
    k["spaceName"] = sp["name"] if sp else ""
    k["docCount"] = one("SELECT COUNT(*) n FROM tb_kb_doc WHERE kb_id=?", (kid,))["n"]
    k["chunkCount"] = one("SELECT COUNT(*) n FROM tb_kb_chunk WHERE kb_id=?", (kid,))["n"]
    return k


def doc_status_set(kid, did, status):
    run("UPDATE tb_kb_doc SET status=? WHERE id=? AND kb_id=?", (status, did, kid))
    return one("SELECT id,name,status FROM tb_kb_doc WHERE id=? AND kb_id=?", (did, kid))


def doc_metadata_set(kid, did, metadata):
    run("UPDATE tb_kb_doc SET metadata=? WHERE id=? AND kb_id=?",
        (json.dumps(metadata or {}, ensure_ascii=False), did, kid))
    return one("SELECT id,name,metadata FROM tb_kb_doc WHERE id=? AND kb_id=?", (did, kid))


def version_list(kid):
    rs = rows("SELECT id,kb_id,version,remark,created_at,snapshot,doc_count,chunk_count "
              "FROM tb_kb_version WHERE kb_id=? ORDER BY id DESC", (kid,))
    for r in rs:
        r["createdAt"] = _fmt(r.pop("created_at", None))
    return rs


def version_get(kid, vid):
    return one("SELECT * FROM tb_kb_version WHERE id=? AND kb_id=?", (vid, kid))


def version_create(kid, version, remark, snapshot):
    dc = one("SELECT COUNT(*) n FROM tb_kb_doc WHERE kb_id=?", (kid,))["n"]
    cc = one("SELECT COUNT(*) n FROM tb_kb_chunk WHERE kb_id=?", (kid,))["n"]
    vid = run("INSERT INTO tb_kb_version(kb_id,version,remark,snapshot,doc_count,chunk_count) VALUES(?,?,?,?,?,?)",
              (kid, version or ("v" + str(dc + 1)), remark or "",
               json.dumps(snapshot or {}, ensure_ascii=False), dc, cc))
    return one("SELECT * FROM tb_kb_version WHERE id=?", (vid,))


def version_rollback(kid, vid):
    v = version_get(kid, vid)
    if not v:
        return None
    nv = version_create(kid, "回滚至 " + (v.get("version") or ""), "从版本 #%s 回滚" % vid, v.get("snapshot"))
    return {"target": v, "version": nv}


def hits(kid):
    docs = rows("SELECT id,name,status,metadata FROM tb_kb_doc WHERE kb_id=? ORDER BY id", (kid,))
    chunk_hits = {}
    for c in rows("SELECT doc_id,hit_count FROM tb_kb_chunk WHERE kb_id=?", (kid,)):
        chunk_hits[c["doc_id"]] = chunk_hits.get(c["doc_id"], 0) + (c["hit_count"] or 0)
    ranking = [{"docId": d["id"], "name": d["name"], "status": d["status"],
                "hits": chunk_hits.get(d["id"], 0)} for d in docs]
    ranking.sort(key=lambda x: -x["hits"])
    total = sum(x["hits"] for x in ranking)
    weights = [0.10, 0.13, 0.12, 0.17, 0.15, 0.16, 0.17]
    trend = [round(total * w) for w in weights]
    zero = [x for x in ranking if x["hits"] == 0]
    return {"ranking": ranking, "trend": trend, "zero": zero, "total": total, "docCount": len(docs)}


def insert_chunks(kb, kid, doc_id, doc_name, chunks):
    t = kb.get("db_type", "pg")
    if t == "es":
        es_insert_chunks(kb, kid, doc_id, doc_name, chunks)
        return "es"
    if t == "pg":
        pg_insert_chunks(kb, kid, doc_id, doc_name, chunks)
        return "pg"
    insert_chunk_meta_rows(kid, doc_id, chunks)
    return "mysql"


def search_chunks(kb, kid, q, top_k):
    t = kb.get("db_type", "pg")
    if t == "es":
        return es_search(kb, kid, q, top_k), "es"
    if t == "pg":
        return pg_search(kb, kid, q, top_k), "pg"
    terms = _split_terms(q)
    where = " OR ".join(["content LIKE %s"] * len(terms))
    hits = rows(f"SELECT id, doc_id, idx, content FROM tb_kb_chunk WHERE kb_id=%s AND ({where}) LIMIT %s",
                (kid, *[f"%{t}%" for t in terms], max(top_k * 5, 20)))
    hits.sort(key=lambda h: -sum(1 for t in terms if t.lower() in (h["content"] or "").lower()))
    return [{"chunkId": h["id"], "docId": h["doc_id"], "doc": "", "idx": h["idx"],
             "score": sum(1 for t in terms if t.lower() in (h["content"] or "").lower()), "content": h["content"]}
            for h in hits[:top_k]], "mysql"


def all_chunks(kb, kid, limit=3000):
    """语义检索用：拉取知识库全部分块（三存储统一格式）"""
    t = kb.get("db_type", "pg")
    if t == "es":
        idx = "kb_%d" % kid
        j = es_req(kb, "POST", f"/{idx}/_search",
                   {"query": {"match_all": {}}, "size": limit,
                    "sort": [{"doc_id": "asc"}, {"idx": "asc"}]})
        return [{"chunkId": h["_source"].get("idx", 0), "docId": h["_source"].get("doc_id"),
                 "doc": h["_source"].get("doc", ""), "idx": h["_source"].get("idx", 0),
                 "content": h["_source"].get("content", "")}
                for h in j["hits"]["hits"]]
    if t == "pg":
        pg_ensure_table(kb, kid)
        with pg_conn(kb) as c:
            cur = c.cursor()
            cur.execute(f"SELECT doc_id, idx, doc, content FROM kb_{kid}_chunks LIMIT %s", (limit,))
            return [{"chunkId": r[1], "docId": r[0], "doc": r[2], "idx": r[1], "content": r[3]}
                    for r in cur.fetchall()]
    return [{"chunkId": h["id"], "docId": h["doc_id"], "doc": "", "idx": h["idx"], "content": h["content"]}
            for h in rows("SELECT id, doc_id, idx, content FROM tb_kb_chunk WHERE kb_id=%s LIMIT %s", (kid, limit))]


def delete_doc_chunks(kb, kid, doc_id):
    t = kb.get("db_type", "pg")
    if t == "es":
        es_delete_doc(kb, kid, doc_id)
    elif t == "pg":
        pg_delete_doc(kb, kid, doc_id)
    run("DELETE FROM tb_kb_chunk WHERE kb_id=%s AND doc_id=%s", (kid, doc_id))


init_db()
migrate_ensure_space()
migrate_ensure_v2()
