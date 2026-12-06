# -*- coding: utf-8 -*-
"""金融法律法规入库模块。

职责：
  1) 创建空间「金融法律法规」
  2) 按「地域_法律名」创建知识库（如 中国_证券法、上海_商业保理公司监督管理暂行办法）
  3) 按「地域 → 法律 → 章节 → 条款 → 正文」层级切块入库

分块内容格式（每条分块首行携带完整层级路径，便于检索与展示）：
    【中国 > 中华人民共和国证券法 > 第一章 总则 > 第一条】
    为了规范证券发行和交易行为,保护投资者的合法权益,……

同时把层级写入分块元数据：
    type = "law"
    name = "中国 > 中华人民共和国证券法 > 第一章 总则 > 第一条"
    tags = ["金融法律法规", "中国", "中华人民共和国证券法", "第一章 总则"]

存储：MySQL 侧统一写 tb_kb_chunk 明细（含元数据），并按知识库 db_type
      同步写入 PG（kb_{id}_chunks）/ ES（kb_{id}）供向量与全文检索使用。
"""
import json
import re

from ..mapper import kb_mapper as storage

LEGAL_SPACE_NAME = "金融法律法规"
MARRIAGE_SPACE_NAME = "婚姻法大全"
LEGAL_CHUNK_TYPE = "law"
MARRIAGE_CHUNK_TYPE = "law"


# ===== 层级路径工具 =====
# tb_kb_chunk.name 为 varchar(512)，层级路径超长时需截断（正文 content 不受影响）
MAX_NAME_LEN = 512


def _norm(s):
    """规范化：全角空格→半角、去多余空白。"""
    return re.sub(r"\s+", " ", (s or "").replace("　", " ")).strip()


def build_path(jurisdiction, law, chapter, article_no):
    """构造层级路径：地域 > 法律 > 章节 > 条款。"""
    parts = [p for p in (_norm(jurisdiction), _norm(law), _norm(chapter), _norm(article_no)) if p]
    path = " > ".join(parts)
    if len(path) > MAX_NAME_LEN:
        # 优先保留首尾（地域/法律 与 条号），压缩中间章节
        head, _, tail = path.rpartition(" > ")
        room = MAX_NAME_LEN - len(tail) - 3
        if room > 40 and head:
            path = f"{head[:room]} > {tail}"
        else:
            path = path[:MAX_NAME_LEN]
    return path


def build_chunk_text(path, article_text):
    """分块正文：首行层级路径 + 空行 + 条文原文。"""
    body = (article_text or "").strip()
    return f"【{path}】\n{body}" if body else f"【{path}】"


# ===== 空间与知识库 =====
def ensure_legal_space():
    """确保「金融法律法规」空间存在，返回 space_id。"""
    return ensure_space(LEGAL_SPACE_NAME,
                        "各国家/地区金融法律法规原文，按地域→法律→章节→条款分层入库")


def ensure_marriage_space():
    """确保「婚姻法大全」空间存在，返回 space_id（独立空间，不复用金融法规空间）。"""
    return ensure_space(MARRIAGE_SPACE_NAME,
                        "各国家/地区婚姻家庭法律法规原文（中国/澳门/香港/台湾/法国/美国/德国/新加坡），"
                        "按地域→法律→章节→条款分层入库")


def ensure_space(name, description):
    """确保空间存在，返回 space_id。"""
    row = storage.one("SELECT id FROM tb_kb_space WHERE name=? LIMIT 1", (name,))
    if row:
        return row["id"]
    storage.run("INSERT INTO tb_kb_space(name, description) VALUES(?,?)", (name, description))
    return storage.one("SELECT id FROM tb_kb_space WHERE name=? LIMIT 1", (name,))["id"]


def kb_name_for(jurisdiction, law):
    """知识库名称：地域_法律名（去掉法律名中的「中华人民共和国」等前缀冗余时保留原名）。"""
    j, l = _norm(jurisdiction), _norm(law)
    return f"{j}_{l}"


def ensure_kb(space_id, jurisdiction, law, db_type="pg"):
    """确保知识库存在，返回 (kb_id, created)。

    db_config 复用同空间已有知识库的配置（避免各库重复维护连接串）；
    若无同类库，则沿用系统内任一 pg / es 库的配置。
    """
    name = kb_name_for(jurisdiction, law)
    row = storage.one("SELECT id FROM tb_kb WHERE name=? AND space_id=? LIMIT 1", (name, space_id))
    if row:
        return row["id"], False

    cfg_row = storage.one(
        "SELECT db_config FROM tb_kb WHERE db_type=? AND db_config IS NOT NULL AND db_config<>'' "
        "ORDER BY id LIMIT 1", (db_type,))
    db_config = cfg_row["db_config"] if cfg_row else ""
    storage.run(
        "INSERT INTO tb_kb(name, description, space_id, db_type, db_config, kb_type, chunk_mode, chunk_len) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (name, f"{jurisdiction} · {law}（法规原文分层入库）", space_id, db_type, db_config,
         "doc", "paragraph", 800))
    return storage.one("SELECT id FROM tb_kb WHERE name=? AND space_id=? LIMIT 1", (name, space_id))["id"], True


# ===== 入库 =====
def _chunk_rows(kid, did, doc_name, legal_doc, domain_tag="金融法律法规"):
    """把一部法律展开成分块明细行（不含存储层调用）。"""
    jurisdiction = legal_doc["jurisdiction"]
    law = legal_doc["law"]
    rows = []
    for ch in legal_doc.get("chapters") or []:
        chapter_title = _norm(ch.get("title")) or "正文"
        for art in ch.get("articles") or []:
            art_no = _norm(art.get("no"))
            art_text = (art.get("text") or "").strip()
            if not art_no and not art_text:
                continue
            path = build_path(jurisdiction, law, chapter_title, art_no)
            content = build_chunk_text(path, art_text)
            tags = [domain_tag, jurisdiction, law, chapter_title]
            if art_no:
                tags.append(art_no)
            qa = {"q": f"{jurisdiction}{law}{art_no}规定了什么？",
                  "a": art_text[:500] if art_text else ""}
            rows.append({
                "content": content, "type": LEGAL_CHUNK_TYPE, "name": path,
                "qa": qa, "tags": tags, "doc": doc_name,
            })
    return rows


def _insert_chunk_meta(kid, did, rows):
    """写 MySQL 分块明细（含层级元数据）。"""
    data = []
    for i, r in enumerate(rows):
        data.append((did, kid, i, r["content"], r["type"], r["name"],
                     json.dumps(r["qa"], ensure_ascii=False),
                     json.dumps(r["tags"], ensure_ascii=False),
                     "indexed", 0, 0))
    with storage.connect(storage.DSN) as c:
        with c.cursor() as cur:
            cur.executemany(
                "INSERT INTO tb_kb_chunk(doc_id,kb_id,idx,content,chunk_type,name,qa,tags,chunk_status,use_count,hit_count) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", data)
        c.commit()


def _insert_to_backend(kb, kid, doc_id, doc_name, rows):
    """按知识库 db_type 同步写入 PG / ES（供向量与全文检索）。"""
    t = kb.get("db_type", "pg")
    contents = [r["content"] for r in rows]
    if t == "es":
        storage.es_insert_chunks(kb, kid, doc_id, doc_name, contents)
        return "es"
    if t == "pg":
        storage.pg_insert_chunks(kb, kid, doc_id, doc_name, contents)
        return "pg"
    return "mysql"


def _delete_vectors(kb, kid, doc_id):
    """删除某个文档已写入的向量（保证重复入库时向量表不累积重复行）。"""
    try:
        from . import kb_vector
        with kb_vector._pg_conn_ctx(kb) as c:
            cur = c.cursor()
            cur.execute(f"DELETE FROM {kb_vector.VEC_TABLE % kid} WHERE doc_id=%s", (doc_id,))
            c.commit()
    except Exception as e:
        print(f"[legal_ingest] 旧向量清理跳过（{type(e).__name__}: {e}）")


def _write_vectors(kb, kid, doc_id, rows):
    """写入分块向量（问题 q / 原因 a / 回复 reply 各一个 1024 维向量）。

    返回写入条数；向量服务不可用时不阻断入库。
    """
    try:
        from . import kb_vector
        # 先清掉该文档的旧向量，避免重复入库时产生重复行
        _delete_vectors(kb, kid, doc_id)
        chunk_ids = storage.rows(
            "SELECT id FROM tb_kb_chunk WHERE doc_id=? AND kb_id=? ORDER BY idx",
            (doc_id, kid))
        vrows = []
        for i, r in enumerate(rows):
            qa = r.get("qa") or {}
            vrows.append({
                "doc_id": doc_id,
                "chunk_id": chunk_ids[i]["id"] if i < len(chunk_ids) else None,
                "chunk_type": r.get("type") or "general",
                "name": r.get("name") or "",
                "content": r.get("content") or "",
                "q": qa.get("q") or "",
                "a": qa.get("a") or "",
                "reply": r.get("content") or "",
            })
        return kb_vector.insert_vectors(kb, kid, vrows)
    except Exception as e:
        print(f"[legal_ingest] 向量写入跳过（{type(e).__name__}: {e}）")
        return 0


def ingest_legal_doc(space_id, legal_doc, db_type="pg", domain_tag="金融法律法规"):
    """把一部法律入库。

    返回 dict：{kbId, kbName, docId, chunks, created, backend, vectors}
    """
    jurisdiction = legal_doc["jurisdiction"]
    law = legal_doc["law"]
    kid, created = ensure_kb(space_id, jurisdiction, law, db_type)
    kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))

    doc_name = law
    rows = _chunk_rows(kid, 0, doc_name, legal_doc, domain_tag)
    if not rows:
        return {"kbId": kid, "kbName": kb["name"], "docId": 0, "chunks": 0,
                "created": created, "backend": kb.get("db_type"), "skipped": "无条文"}

    # 同名文档已存在则先清理旧分块与旧向量，保证重跑幂等
    old = storage.one("SELECT id FROM tb_kb_doc WHERE kb_id=? AND name=? LIMIT 1", (kid, doc_name))
    if old:
        storage.delete_doc_chunks(kb, kid, old["id"])
        storage.run("DELETE FROM tb_kb_doc WHERE id=?", (old["id"],))
        # 同步删除旧文档在向量表中的行（否则重跑会残留孤儿向量）
        if kb.get("db_type") == "pg":
            _delete_vectors(kb, kid, old["id"])

    total_text = sum(len(r["content"]) for r in rows)
    did = storage.run(
        "INSERT INTO tb_kb_doc(kb_id, name, source, size, chunk_size, chunks, status, metadata) "
        "VALUES(?,?,?,?,?,?, 'ready', ?)",
        (kid, doc_name, "legal", total_text, 800, len(rows),
         json.dumps({"parse_type": "legal", "jurisdiction": jurisdiction, "law": law,
                     "article_count": len(rows),
                     "source_url": legal_doc.get("source_url", "")}, ensure_ascii=False)))

    try:
        _insert_chunk_meta(kid, did, rows)
        backend = _insert_to_backend(kb, kid, did, doc_name, rows)
        vecs = _write_vectors(kb, kid, did, rows) if kb.get("db_type") == "pg" else 0
    except Exception as e:
        storage.run("DELETE FROM tb_kb_doc WHERE id=?", (did,))
        storage.run("DELETE FROM tb_kb_chunk WHERE doc_id=?", (did,))
        raise RuntimeError(f"{law} 入库失败：{e}")

    return {"kbId": kid, "kbName": kb["name"], "docId": did, "chunks": len(rows),
            "created": created, "backend": backend, "vectors": vecs}


def ingest_all(legal_docs, db_type="pg", space_id=None, domain_tag="金融法律法规", progress=None):
    """批量入库，返回统计与逐条结果。

    space_id 为空时默认使用「金融法律法规」空间。
    progress(done, total, label) 可选：每入库一部法律回调一次，供任务进度展示。
    """
    if space_id is None:
        space_id = ensure_legal_space()
    results, total_chunks, failed = [], 0, []
    total = len(legal_docs)
    for i, doc in enumerate(legal_docs):
        try:
            r = ingest_legal_doc(space_id, doc, db_type, domain_tag)
            results.append(r)
            total_chunks += r["chunks"]
        except Exception as e:
            failed.append((doc.get("law"), f"{type(e).__name__}: {e}"))
        if progress:
            try:
                progress(i + 1, total, doc.get("law") or "")
            except Exception:
                pass
    space_name = storage.one("SELECT name FROM tb_kb_space WHERE id=?", (space_id,))
    return {"spaceId": space_id,
            "spaceName": space_name["name"] if space_name else "",
            "kbCount": len(results), "totalChunks": total_chunks,
            "results": results, "failed": failed}
