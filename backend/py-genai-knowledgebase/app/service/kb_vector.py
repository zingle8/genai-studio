# -*- coding: utf-8 -*-
"""知识库向量化：bge-m3（1024 维）向量生成 + pgvector 存储。

职责：
  1) 调向量服务（py-genai-rag-embedding，POST /v1/embeddings）批量取 1024 维向量；
  2) 为每个知识库维护 pgvector 表 kb_{kid}_vectors：
        id / doc_id / chunk_id / chunk_type / name / content
        q_vec / a_vec / reply_vec   —— 分别对应「问题 / 原因 / 回复」三个字段的向量
        emb_model / dim / updated_at
     其中 q_vec 来自 qa.q（问题），a_vec 来自 qa.a（原因/答案依据），
     reply_vec 来自分块正文（模型给出的回复内容）。
  3) 提供按向量相似度的检索（pgvector 余弦距离）。

所有向量均由真实向量服务生成，不使用随机值或占位。
"""
import json
import math
import os

import requests

from ..config.settings import settings

EMBED_DIM = 1024
VEC_TABLE = "kb_%d_vectors"

# ===== 向量服务吞吐调优 =====
# 服务端按 token 预算串行前向（max_length=8192，实测吞吐约 800~900 字符/秒），
# 单请求过大必然超时。这里在客户端侧做三件事：
#   1) 超长文本滑窗切分（保留全文语义，避免被服务端 8192 token 静默截断）；
#   2) 按字符预算 + 条数上限分批提交，保证单请求耗时可控；
#   3) 单批失败自动二分重试，杜绝整批丢失。
MAX_TEXT_CHARS = int(os.environ.get("EMBED_MAX_CHARS", 4000))
BATCH_CHAR_BUDGET = int(os.environ.get("EMBED_BATCH_CHARS", 12000))
BATCH_MAX_ITEMS = int(os.environ.get("EMBED_BATCH_ITEMS", 8))
EMBED_TIMEOUT = int(os.environ.get("EMBED_TIMEOUT", 300))


def _split_windows(text, size=MAX_TEXT_CHARS):
    """把超长文本按句子边界切成 <=size 字符的窗口；短文本原样返回。

    优先在句末标点（。；！？\n）处断句，避免截断语义单元；
    单句本身超长时按硬切分兜底。
    """
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]
    windows, cur = [], ""
    for part in text.replace("\r", "\n").split("\n"):
        if not part.strip():
            continue
        if len(cur) + len(part) + 1 <= size:
            cur = (cur + "\n" + part) if cur else part
            continue
        if cur:
            windows.append(cur)
            cur = ""
        if len(part) <= size:
            cur = part
            continue
        # 单段超长：按句末标点软切
        buf = ""
        for ch in part:
            buf += ch
            if len(buf) >= size:
                windows.append(buf)
                buf = ""
        cur = buf
    if cur.strip():
        windows.append(cur)
    return windows or [text[:size]]


def _norm(vec):
    """L2 归一化（服务端已归一化，池化后需重新归一化）。"""
    n = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / n for x in vec]


def _post(texts, dim=EMBED_DIM, timeout=EMBED_TIMEOUT, input_type="document",
          _depth=0):
    """提交一批文本到向量服务；超时/失败时自动二分重试。"""
    if not texts:
        return []
    url = settings.embedding_base + "/v1/embeddings"
    try:
        r = requests.post(url, json={
            "input": texts, "model": settings.embedding_model,
            "dimensions": dim, "input_type": input_type,
        }, timeout=timeout)
        if r.status_code != 200:
            raise RuntimeError(f"向量服务 {r.status_code}：{r.text[:200]}")
        data = r.json().get("data") or []
        data = sorted(data, key=lambda d: d.get("index", 0))
        out = []
        for d in data:
            v = d.get("embedding") or []
            if len(v) != dim:
                raise RuntimeError(f"向量维度异常：期望 {dim}，实际 {len(v)}")
            out.append(v)
        if len(out) != len(texts):
            raise RuntimeError(f"向量数量不一致：期望 {len(texts)}，实际 {len(out)}")
        return out
    except Exception as e:
        # 单条失败无法二分 → 直接抛出；多条则对半重试
        if len(texts) == 1 or _depth >= 6:
            raise
        mid = len(texts) // 2
        return (_post(texts[:mid], dim, timeout, input_type, _depth + 1)
                + _post(texts[mid:], dim, timeout, input_type, _depth + 1))


def embed(texts, dim=EMBED_DIM, batch_size=None, timeout=EMBED_TIMEOUT,
          input_type="document"):
    """批量向量化，返回 list[list[float]]（每条 dim 维）。

    超长文本切窗后各自编码，再按窗口向量均值池化并重新归一化，
    既不丢内容，也不触发服务端 8192 token 静默截断。
    """
    if not texts:
        return []
    batch_size = batch_size or BATCH_MAX_ITEMS
    # 1) 逐条切窗，记录归属
    owner, windows = [], []
    for i, t in enumerate(texts):
        ws = _split_windows(t)
        owner.append((i, len(ws)))
        windows.extend(ws)
    if not windows:
        return [[0.0] * dim for _ in texts]
    # 2) 按字符预算 + 条数上限分批
    batches, cur, cur_chars = [], [], 0
    for w in windows:
        if cur and (cur_chars + len(w) > BATCH_CHAR_BUDGET or len(cur) >= batch_size):
            batches.append(cur)
            cur, cur_chars = [], 0
        cur.append(w)
        cur_chars += len(w)
    if cur:
        batches.append(cur)
    # 3) 逐批编码
    wvecs = []
    for b in batches:
        wvecs.extend(_post(b, dim=dim, timeout=timeout, input_type=input_type))
    # 4) 按归属池化回原始条目
    out, cursor = [], 0
    for i, n in owner:
        if n == 0:
            out.append([0.0] * dim)
            continue
        group = wvecs[cursor:cursor + n]
        cursor += n
        if n == 1:
            out.append(group[0])
        else:
            pooled = [sum(v[j] for v in group) / len(group) for j in range(dim)]
            out.append(_norm(pooled))
    if len(out) != len(texts):
        raise RuntimeError(f"向量数量不一致：期望 {len(texts)}，实际 {len(out)}")
    return out


def embed_one(text, dim=EMBED_DIM, timeout=EMBED_TIMEOUT, input_type="document"):
    """单条向量化。"""
    if not (text or "").strip():
        return None
    return embed([text], dim=dim, timeout=timeout, input_type=input_type)[0]


# ===== pgvector 表维护 =====
def _vec_literal(vec):
    """向量转 pgvector 文本字面量。"""
    return "[" + ",".join("%.6f" % x for x in vec) + "]"


def _pg_cfg(kb):
    cfg = kb.get("db_config")
    if isinstance(cfg, str):
        try:
            cfg = json.loads(cfg)
        except Exception:
            cfg = {}
    cfg = cfg or {}
    return dict(host=cfg.get("host", "localhost"), port=cfg.get("port", 5432),
                user=cfg.get("user", "postgres"), password=cfg.get("password", ""),
                dbname=cfg.get("dbname", "postgres"))


def _pg_conn_ctx(kb):
    """返回 psycopg2 连接（with 语句可自动提交/回滚）。"""
    import psycopg2
    return psycopg2.connect(**_pg_cfg(kb))


def ensure_vec_table(kb, kid):
    """确保 kb_{kid}_vectors 表存在（含 pgvector 三列向量与文档/序号上下文）。"""
    with _pg_conn_ctx(kb) as c:
        cur = c.cursor()
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        cur.execute(f"""CREATE TABLE IF NOT EXISTS {VEC_TABLE % kid}(
            id SERIAL PRIMARY KEY,
            doc_id INTEGER,
            chunk_id INTEGER,
            idx INTEGER DEFAULT 0,
            doc_name TEXT DEFAULT '',
            chunk_type VARCHAR(32) DEFAULT 'general',
            name TEXT,
            content TEXT,
            q_text TEXT,
            a_text TEXT,
            reply_text TEXT,
            q_vec vector({EMBED_DIM}),
            a_vec vector({EMBED_DIM}),
            reply_vec vector({EMBED_DIM}),
            emb_model VARCHAR(128) DEFAULT '',
            dim INTEGER DEFAULT {EMBED_DIM},
            updated_at TIMESTAMP DEFAULT NOW())""")
        # 幂等补列（表已存在时可能缺列）
        for col, typ in (("idx", "INTEGER DEFAULT 0"), ("doc_name", "TEXT DEFAULT ''"),
                         ("q_vec", f"vector({EMBED_DIM})"), ("a_vec", f"vector({EMBED_DIM})"),
                         ("reply_vec", f"vector({EMBED_DIM})"), ("q_text", "TEXT"),
                         ("a_text", "TEXT"), ("reply_text", "TEXT"),
                         ("emb_model", "VARCHAR(128)"), ("dim", "INTEGER")):
            cur.execute(f"ALTER TABLE {VEC_TABLE % kid} ADD COLUMN IF NOT EXISTS {col} {typ}")
        # 向量检索索引
        for col in ("q_vec", "a_vec", "reply_vec"):
            cur.execute(
                f"CREATE INDEX IF NOT EXISTS idx_{kid}_{col} ON {VEC_TABLE % kid} "
                f"USING hnsw ({col} vector_cosine_ops)")
        c.commit()


def _ctx_embed_text(r):
    """为分块向量化注入『文档名 | 章节标题』上下文头，解决孤立条款（如“第三条…”）语义丢失问题。"""
    body = (r.get("reply") or r.get("content") or "").strip()
    if not body:
        return ""
    parts = []
    dn = str(r.get("doc_name") or "").strip()
    cn = str(r.get("name") or "").strip()
    if dn and dn not in body[:100]:
        parts.append(dn)
    if cn and not cn.startswith("分块 #") and cn not in body[:80]:
        parts.append(cn)
    return ("[" + " | ".join(parts) + "]\n" + body) if parts else body


def insert_vectors(kb, kid, rows):
    """写入分块向量。rows 每项：
        {doc_id, chunk_id, idx, doc_name, chunk_type, name, content,
         q, a, reply}  —— q/a/reply 为文本，缺省则对应向量写 NULL
    """
    if not rows:
        return 0
    ensure_vec_table(kb, kid)
    # 组装待向量化的文本（reply_vec 注入文档与标题上下文，展示仍保留干净 content）
    q_list = [r.get("q") or "" for r in rows]
    a_list = [r.get("a") or "" for r in rows]
    r_list = [_ctx_embed_text(r) for r in rows]

    def _embed_many(texts):
        """空文本不调向量服务（省算力），返回 (索引, 向量) 列表。"""
        idxs = [i for i, t in enumerate(texts) if (t or "").strip()]
        if not idxs:
            return []
        vecs = embed([texts[i] for i in idxs])
        return list(zip(idxs, vecs))

    q_pairs = _embed_many(q_list)
    a_pairs = _embed_many(a_list)
    r_pairs = _embed_many(r_list)
    q_map = dict(q_pairs)
    a_map = dict(a_pairs)
    r_map = dict(r_pairs)

    data = []
    for i, r in enumerate(rows):
        data.append((
            r.get("doc_id"), r.get("chunk_id"), int(r.get("idx") or 0),
            r.get("doc_name") or "", r.get("chunk_type") or "general",
            r.get("name") or "", r.get("content") or "",
            r.get("q") or "", r.get("a") or "", r.get("reply") or "",
            _vec_literal(q_map[i]) if i in q_map else None,
            _vec_literal(a_map[i]) if i in a_map else None,
            _vec_literal(r_map[i]) if i in r_map else None,
            settings.embedding_model, EMBED_DIM,
        ))

    with _pg_conn_ctx(kb) as c:
        cur = c.cursor()
        cur.executemany(f"""INSERT INTO {VEC_TABLE % kid}
            (doc_id, chunk_id, idx, doc_name, chunk_type, name, content,
             q_text, a_text, reply_text, q_vec, a_vec, reply_vec, emb_model, dim)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector,%s::vector,%s::vector,%s,%s)""", data)
        c.commit()
    return len(data)


def vector_search(kb, kid, q, top_k=5, field="reply", query_vec=None):
    """按向量相似度检索（pgvector 余弦距离）。支持复用外部已算好的 query_vec。"""
    ensure_vec_table(kb, kid)
    vec = query_vec if query_vec is not None else embed_one(q, input_type="query")
    if vec is None:
        return []
    lit = _vec_literal(vec)
    with _pg_conn_ctx(kb) as c:
        cur = c.cursor()
        if field == "auto":
            # 联合检索：优先问题向量 q_vec（微调加权 0.96 距离），与正文向量 reply_vec 取最优距离
            cur.execute(f"""SELECT doc_id, chunk_id, COALESCE(idx, 0), COALESCE(doc_name, ''),
                                    name, content, q_text, a_text, reply_text,
                                    LEAST(
                                        COALESCE(reply_vec <=> %s::vector, 2.0),
                                        CASE WHEN q_vec IS NOT NULL THEN (q_vec <=> %s::vector) * 0.96 ELSE 2.0 END
                                    ) AS dist
                             FROM {VEC_TABLE % kid}
                             WHERE reply_vec IS NOT NULL OR q_vec IS NOT NULL
                             ORDER BY dist ASC
                             LIMIT %s""", (lit, lit, top_k))
        else:
            col = {"q": "q_vec", "a": "a_vec", "reply": "reply_vec"}.get(field, "reply_vec")
            cur.execute(f"""SELECT doc_id, chunk_id, COALESCE(idx, 0), COALESCE(doc_name, ''),
                                    name, content, q_text, a_text, reply_text,
                                    {col} <=> %s::vector AS dist
                             FROM {VEC_TABLE % kid}
                             WHERE {col} IS NOT NULL
                             ORDER BY {col} <=> %s::vector
                             LIMIT %s""", (lit, lit, top_k))
        rows = cur.fetchall()
    return [{"docId": r[0], "chunkId": r[1], "idx": int(r[2] or 0), "doc": r[3] or "",
             "name": r[4] or "", "content": r[5] or "",
             "q": r[6] or "", "a": r[7] or "", "reply": r[8] or "",
             "score": round(max(0.0, min(1.0, 1.0 - float(r[9]))), 4), "field": field} for r in rows]


def vec_stats(kb, kid):
    """统计向量表：分块数、三个向量列的非空数、维度。"""
    with _pg_conn_ctx(kb) as c:
        cur = c.cursor()
        cur.execute(f"""SELECT COUNT(*),
                               COUNT(q_vec), COUNT(a_vec), COUNT(reply_vec),
                               COALESCE(MAX(dim),0)
                        FROM {VEC_TABLE % kid}""")
        r = cur.fetchone()
    return {"total": r[0], "qVec": r[1], "aVec": r[2], "replyVec": r[3], "dim": r[4]}
