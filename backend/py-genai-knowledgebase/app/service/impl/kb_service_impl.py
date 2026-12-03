# -*- coding: utf-8 -*-
"""知识库业务实现（service/impl）：空间/库/文档/检索的编排与多存储后端路由（es/pg）"""
import json

from fastapi import HTTPException

from app.config.settings import settings
from app.mapper import kb_mapper as storage
from app.service.kb_service import KbService


# 历史法规 → 现行法兜底：旧《婚姻法》已被《民法典》婚姻家庭编取代
CURRENT_LAW_TRIGGERS = ("冷静期", "离婚登记", "协议离婚", "撤回离婚登记", "离婚证", "婚姻家庭编")


def _needs_current_law_expansion(q: str, kb_name: str) -> bool:
    if not kb_name or "民法典" in kb_name or "婚姻家庭编" in kb_name:
        return False
    if "婚姻法" not in kb_name:
        return False
    return any(t in (q or "") for t in CURRENT_LAW_TRIGGERS)


class KbServiceImpl(KbService):

    # ===== 选项与连通性 =====
    def options(self) -> dict:
        return {
            "dbTypes": [
                {"value": "es", "label": "Elasticsearch"},
                {"value": "pg", "label": "PostgreSQL"}],
            "kbTypes": [
                {"value": "golden_answer", "label": "黄金答案库（标准问答）"},
                {"value": "file", "label": "文件知识库（按扩展名自动解析）"},
                {"value": "qa", "label": "QA 问答对"},
                {"value": "doc", "label": "文档知识库（兼容）"},
                {"value": "faq", "label": "FAQ"}],
            "chunkModes": [
                {"value": "paragraph", "label": "按段落"},
                {"value": "sentence", "label": "按句子"},
                {"value": "fixed", "label": "固定长度"}],
            "embeddingModels": ["bge-m3", "text-embedding-ada-002", "nomic-embed-text", "bge-large-zh"],
            "rerankerModels": ["bge-reranker-v2-m3", "bge-reranker-large", "（无）"]
        }

    def ping(self, db_type: str, db_config: str) -> dict:
        cfg = storage.jload(db_config, {})
        if db_type == "es":
            ok = storage.es_ping(cfg)
            return {"ok": ok, "message": "ES 连接成功" if ok else "ES 连接失败（检查地址/凭据）"}
        if db_type == "pg":
            ok = storage.pg_ping(cfg)
            return {"ok": ok, "message": "PG 连接成功" if ok else "PG 连接失败（检查地址/凭据/库名）"}
        return {"ok": True, "message": "内置存储无需连接"}

    # ===== 知识空间 =====
    def space_list(self) -> list:
        ss = storage.rows("SELECT * FROM tb_kb_space ORDER BY id")
        for s in ss:
            s["kbCount"] = storage.one("SELECT COUNT(*) n FROM tb_kb WHERE space_id=?", (s["id"],))["n"]
        return ss

    def space_create(self, b) -> dict:
        if not b.name.strip():
            raise HTTPException(400, "空间名不能为空")
        sid = storage.run("INSERT INTO tb_kb_space(name, description) VALUES(?,?)", (b.name.strip(), b.description))
        return storage.one("SELECT * FROM tb_kb_space WHERE id=?", (sid,))

    def space_delete(self, sid: int) -> None:
        if storage.one("SELECT id FROM tb_kb WHERE space_id=?", (sid,)):
            raise HTTPException(400, "空间下还有知识库，先删除")
        storage.run("DELETE FROM tb_kb_space WHERE id=?", (sid,))

    # ===== 知识库 =====
    @staticmethod
    def _chunk_count(k) -> int:
        """按存储后端统计分块总数（内置/ES/PG）"""
        try:
            if k.get("db_type") == "es":
                return storage.es_req(k, "GET", f"/kb_{k['id']}/_count").get("count", 0)
            if k.get("db_type") == "pg":
                conn = storage.pg_conn(k)
                try:
                    with conn.cursor() as cur:
                        cur.execute(f"SELECT COUNT(*) FROM kb_{k['id']}_chunks")
                        return cur.fetchone()[0]
                finally:
                    conn.close()
            return storage.one("SELECT COUNT(*) n FROM tb_kb_chunk WHERE doc_id IN "
                               "(SELECT id FROM tb_kb_doc WHERE kb_id=?)", (k["id"],))["n"]
        except Exception:
            return 0

    def kb_list(self, space_id: int = 0) -> list:
        where, args = "", []
        if space_id:
            where, args = "WHERE space_id=?", [space_id]
        kbs = storage.rows(f"SELECT * FROM tb_kb {where} ORDER BY id DESC", args)
        for k in kbs:
            k["docCount"] = storage.one("SELECT COUNT(*) n FROM tb_kb_doc WHERE kb_id=?", (k["id"],))["n"]
            k["spaceName"] = (storage.one("SELECT name FROM tb_kb_space WHERE id=?", (k.get("space_id", 0),)) or {}).get("name", "")
            k["chunkCount"] = self._chunk_count(k)
            if k.get("db_type") == "es":
                k["dbOk"] = storage.es_ping(storage.es_cfg(k))
            elif k.get("db_type") == "pg":
                k["dbOk"] = storage.pg_ping(storage.jload(k.get("db_config"), {}))
        return kbs

    @staticmethod
    def _require_space(space_id) -> None:
        """知识库必须归属知识空间"""
        if not (space_id and storage.one("SELECT id FROM tb_kb_space WHERE id=?", (space_id,))):
            raise HTTPException(400, "知识库必须归属知识空间，请选择有效空间")

    @staticmethod
    def _require_db_type(b) -> None:
        """存储仅支持 Elasticsearch / PostgreSQL"""
        if b.db_type not in ("es", "pg"):
            raise HTTPException(400, "存储仅支持 Elasticsearch / PostgreSQL")

    @staticmethod
    def _require_kb_type(b) -> None:
        """知识库类型校验：file 为新增，doc/qa/faq 保留兼容"""
        if b.kb_type not in ("golden_answer", "file", "doc", "qa", "faq"):
            raise HTTPException(400, "kb_type 仅支持 golden_answer / file / doc / qa / faq")

    def kb_create(self, b) -> dict:
        if not b.name.strip():
            raise HTTPException(400, "name 不能为空")
        self._require_space(b.space_id)
        self._require_db_type(b)
        self._require_kb_type(b)
        if b.db_type == "es" and not storage.es_ping(storage.jload(b.db_config, {})):
            raise HTTPException(400, "ES 连接失败，请检查地址/凭据")
        if b.db_type == "pg" and not storage.pg_ping(storage.jload(b.db_config, {})):
            raise HTTPException(400, "PG 连接失败，请检查地址/凭据/库名")
        nid = storage.run(
            "INSERT INTO tb_kb(name, description, space_id, db_type, db_config, kb_type, chunk_mode, chunk_len, embedding_model, reranker_model) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (b.name.strip(), b.description, b.space_id, b.db_type, b.db_config, b.kb_type,
             b.chunk_mode, b.chunk_len, b.embedding_model, b.reranker_model))
        if b.db_type == "es":
            try:
                storage.es_ensure_index(storage.one("SELECT * FROM tb_kb WHERE id=?", (nid,)), nid)
            except Exception:
                pass
        return storage.one("SELECT * FROM tb_kb WHERE id=?", (nid,))

    def kb_update(self, kid: int, b) -> dict:
        old = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not old:
            raise HTTPException(404, "知识库不存在")
        self._require_space(b.space_id)
        self._require_db_type(b)
        self._require_kb_type(b)
        storage.run(
            "UPDATE tb_kb SET name=?, description=?, space_id=?, db_type=?, db_config=?, kb_type=?, chunk_mode=?, chunk_len=?, embedding_model=?, reranker_model=? WHERE id=?",
            (b.name.strip(), b.description, b.space_id, b.db_type, b.db_config, b.kb_type,
             b.chunk_mode, b.chunk_len, b.embedding_model, b.reranker_model, kid))
        return storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))

    def kb_delete(self, kid: int) -> None:
        k = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if k:
            storage.run("DELETE FROM tb_kb_chunk WHERE kb_id=?", (kid,))
            storage.run("DELETE FROM tb_kb_doc WHERE kb_id=?", (kid,))
            storage.run("DELETE FROM tb_kb WHERE id=?", (kid,))
            if k.get("db_type") == "es":
                try:
                    storage.es_req(k, "DELETE", "/kb_%d" % kid)
                except Exception:
                    pass

    # ===== 文档 =====
    def doc_add(self, kid: int, name: str, text: str, file_bytes: bytes | None, filename: str = "") -> dict:
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        # 按扩展名解析：txt/md/json/html/csv/excel/pdf；无法解析时降级纯文本并给出说明
        text, parse_type, parse_note = storage.parse_upload(filename or name, file_bytes, text)
        if not text.strip():
            raise HTTPException(400, "文档内容为空（文件解析后无有效文本）")
        chunks = storage.split_text(text, kb.get("chunk_mode") or "paragraph", kb.get("chunk_len") or 500)
        metadata = {"parse_type": parse_type}
        if parse_note:
            metadata["parse_note"] = parse_note
        did = storage.run(
            "INSERT INTO tb_kb_doc(kb_id, name, source, size, chunks, status, metadata) VALUES(?,?,?,?,?, 'ready', ?)",
            (kid, name, "upload", len(text), len(chunks), json.dumps(metadata, ensure_ascii=False)))
        try:
            backend = storage.insert_chunks(kb, kid, did, name, chunks)
        except Exception as e:
            storage.run("DELETE FROM tb_kb_doc WHERE id=?", (did,))
            raise HTTPException(400, f"分块写入 {kb.get('db_type')} 失败：{e}")
        return {"id": did, "name": name, "chunks": len(chunks), "size": len(text),
                "backend": kb.get("db_type"), "parse_type": parse_type,
                "parse_note": parse_note, "parse_backend": backend}

    def doc_list(self, kid: int, page: int = 1, size: int = 10) -> dict:
        """文档列表（分页），并富化 空间ID/空间名、知识库ID/知识库名 字段"""
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        sp = storage.one("SELECT name FROM tb_kb_space WHERE id=?", (kb.get("space_id") or 0,))
        total = storage.one("SELECT COUNT(*) AS c FROM tb_kb_doc WHERE kb_id=?", (kid,))["c"]
        rows = storage.rows(
            "SELECT id, name, source, size, chunk_size, chunks, status, created_at, metadata FROM tb_kb_doc "
            "WHERE kb_id=? ORDER BY id DESC LIMIT ? OFFSET ?", (kid, size, (page - 1) * size))
        enrich = {
            "kbId": kid, "kbName": kb.get("name"),
            "spaceId": kb.get("space_id"), "spaceName": sp.get("name") if sp else "",
        }
        for r in rows:
            r.update(enrich)
            if not r.get("metadata"):
                r["metadata"] = "{}"
        return {"list": rows, "total": total, "page": page, "size": size}

    def chunk_list(self, kid: int, did: int) -> list:
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        t = kb.get("db_type", "pg") if kb else "pg"
        if t == "es":
            j = storage.es_req(kb, "POST", "/kb_%d/_search" % kid,
                               {"query": {"term": {"doc_id": did}}, "size": 200, "sort": [{"idx": "asc"}]})
            return [{"idx": h["_source"]["idx"], "content": h["_source"]["content"]} for h in j["hits"]["hits"]]
        if t == "pg":
            with storage.pg_conn(kb) as c:
                cur = c.cursor()
                cur.execute("SELECT idx, content FROM kb_%d_chunks WHERE doc_id=%%s ORDER BY idx" % kid, (did,))
                return [{"idx": r[0], "content": r[1]} for r in cur.fetchall()]
        return storage.rows("SELECT idx, content FROM tb_kb_chunk WHERE doc_id=? ORDER BY idx", (did,))

    def doc_delete(self, kid: int, did: int) -> None:
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if kb:
            storage.delete_doc_chunks(kb, kid, did)
        storage.run("DELETE FROM tb_kb_doc WHERE id=? AND kb_id=?", (did, kid))

    # ===== 检索 =====
    def search(self, kid: int, q: str, top_k: int = 5) -> dict:
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        hits, backend = self._search_kw_one(kb, q, top_k)
        return {"hits": hits, "backend": backend}

    def _search_kw_one(self, kb, q, top_k):
        """单库关键词检索（分词 OR + 命中词数排序），返回 (hits, backend)"""
        kid = kb["id"]
        t = kb.get("db_type", "pg")
        if t in ("es", "pg"):
            try:
                return storage.search_chunks(kb, kid, q, top_k)
            except Exception as e:
                # 后端不可用时降级到内置 MySQL 分块，保证问答/文档仍可检索
                try:
                    return storage.search_chunks({"db_type": "mysql"}, kid, q, top_k)
                except Exception:
                    raise HTTPException(400, f"{t} 检索失败：{e}")
        # 内置：多词关键词打分
        terms = [x for x in q.replace("，", " ").replace("。", " ").split() if x] or [q.strip()]
        chunks = storage.rows("SELECT id, doc_id, idx, content FROM tb_kb_chunk WHERE kb_id=?", (kid,))
        scored = []
        for c in chunks:
            score = sum(c["content"].lower().count(x.lower()) for x in terms)
            if score > 0:
                doc = storage.one("SELECT name FROM tb_kb_doc WHERE id=?", (c["doc_id"],))
                scored.append({"chunkId": c["id"], "docId": c["doc_id"], "doc": doc["name"] if doc else "",
                               "idx": c["idx"], "score": score, "content": c["content"][:400]})
        scored.sort(key=lambda x: -x["score"])
        return scored[:top_k], "mysql"

    def search_multi(self, space_id: int = 0, kb_id: int = 0, q: str = "", top_k: int = 5, mode: str = "kw") -> dict:
        """跨空间/跨库聚合检索，结果带空间/知识库字段"""
        where, args = "", []
        if kb_id:
            where, args = "WHERE id=?", [kb_id]
        elif space_id:
            where, args = "WHERE space_id=?", [space_id]
        kbs = storage.rows(f"SELECT * FROM tb_kb {where} ORDER BY id DESC", args)
        if mode == "sem":
            return self._search_sem_multi(kbs, q, top_k)
        scored = []
        for kb in kbs:
            try:
                hits, _ = self._search_kw_one(kb, q, top_k)
            except HTTPException:
                continue
            meta = self._kb_meta(kb)
            for h in hits:
                h.update(meta)
                scored.append(h)
        scored.sort(key=lambda x: -x["score"])
        return {"hits": scored[:top_k], "backend": "multi-kw"}

    def _kb_meta(self, kb) -> dict:
        sp = storage.one("SELECT name FROM tb_kb_space WHERE id=?", (kb.get("space_id", 0),))
        return {"kbId": kb["id"], "kbName": kb["name"], "spaceId": kb.get("space_id", 0),
                "spaceName": sp["name"] if sp else ""}

    def _search_sem_multi(self, kbs, q, top_k):
        """跨库语义检索：合并全部库分块一次向量化，余弦排序"""
        pairs = []  # (kb, chunk)
        for kb in kbs:
            try:
                for c in storage.all_chunks(kb, kb["id"]):
                    pairs.append((kb, c))
            except Exception:
                continue
        if not pairs:
            return {"hits": [], "backend": "semantic:" + settings.embedding_model}
        texts = [q] + [(c.get("content") or "")[:512] for _, c in pairs]
        import requests as _rq
        try:
            r = _rq.post(settings.embedding_base + "/v1/embeddings",
                         json={"input": texts, "model": settings.embedding_model}, timeout=180)
            if r.status_code != 200:
                raise RuntimeError(f"向量服务 {r.status_code}：{r.text[:120]}")
            vecs = [d["embedding"] for d in r.json()["data"]]
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(503, f"语义检索不可用（embedding 服务）：{e}")
        qv = self._normalize(vecs[0])
        scored = []
        for (kb, c), v in zip(pairs, vecs[1:]):
            cos = sum(a * b for a, b in zip(qv, self._normalize(v)))
            did = c.get("docId", c.get("doc_id"))
            doc = c.get("doc") or ""
            if not doc and did:
                d = storage.one("SELECT name FROM tb_kb_doc WHERE id=?", (did,))
                doc = d["name"] if d else ""
            hit = {"chunkId": c["chunkId"], "docId": did, "doc": doc,
                   "idx": c["idx"], "score": round(cos, 4), "content": c["content"][:400]}
            hit.update(self._kb_meta(kb))
            scored.append(hit)
        scored.sort(key=lambda x: -x["score"])
        return {"hits": scored[:top_k], "backend": "semantic:" + settings.embedding_model}

    def semantic_search(self, kid: int, q: str, top_k: int = 5) -> dict:
        """语义检索：bge-m3 向量化 query + 全部分块，余弦相似度排序"""
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        r = self._search_sem_multi([kb], q, top_k)
        if not _needs_current_law_expansion(q, kb.get("name") or ""):
            return r

        # 历史《婚姻法》库不含现行冷静期规则，补充同法域《民法典》命中并标注来源
        jurisdiction = (kb.get("name") or "").split("_", 1)[0]
        siblings = storage.rows(
            "SELECT * FROM tb_kb WHERE space_id=? AND id<>? ORDER BY id",
            (kb.get("space_id", 0), kid))
        targets = [s for s in siblings
                   if (s.get("name") or "").startswith(jurisdiction + "_")
                   and ("民法典" in s.get("name", "") or "婚姻家庭编" in s.get("name", ""))][:2]
        extra = []
        for s in targets:
            try:
                sr = self._search_sem_multi([s], q, top_k)
                for h in sr.get("hits", []):
                    h = dict(h)
                    h["meta"] = f"现行法·{s.get('name') or ''} / chunk #{h.get('idx', '?')}"
                    extra.append(h)
            except Exception:
                continue
        if extra:
            extra.sort(key=lambda x: -(x.get("score") or 0))
            r["hits"] = (extra[:top_k] + r.get("hits", []))[:top_k]
            r["backend"] = (r.get("backend") or "semantic") + "+current-law"
        return r

    def keyword_search(self, kid: int, q: str, top_k: int = 5) -> dict:
        """关键词检索：分块名称/标签/QA 结构化字段优先，正文命中次之。"""
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        terms = storage._split_terms(q)
        chunks = storage.rows(
            "SELECT id, doc_id, idx, content, name, qa, tags FROM tb_kb_chunk WHERE kb_id=?", (kid,))
        scored = []
        for c in chunks:
            name = (c.get("name") or "").lower()
            qa = (c.get("qa") or "").lower()
            tags = (c.get("tags") or "").lower()
            content = (c.get("content") or "").lower()
            score = 0
            for t in terms:
                tl = (t or "").lower()
                if not tl:
                    continue
                if tl in name:
                    score += 3
                if tl in tags:
                    score += 2
                if tl in qa:
                    score += 2
                if tl in content:
                    score += 1
            if score <= 0:
                continue
            doc = storage.one("SELECT name FROM tb_kb_doc WHERE id=?", (c["doc_id"],))
            scored.append({"chunkId": c["id"], "docId": c["doc_id"],
                           "doc": doc["name"] if doc else "", "idx": c["idx"],
                           "score": score, "content": (c.get("content") or "")[:400],
                           "meta": "keyword"})
        scored.sort(key=lambda x: -x["score"])
        return {"hits": scored[:top_k], "backend": "keyword"}

    # ===== 向量化：问题/原因/回复 三字段各一个 1024 维向量 =====
    def kb_vectors(self, kid: int) -> dict:
        """知识库向量表统计：分块数、q/a/reply 三个向量列的非空数、维度。"""
        from app.service import kb_vector
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        if kb.get("db_type") != "pg":
            return {"kbId": kid, "kbName": kb["name"], "backend": kb.get("db_type"),
                    "supported": False, "reason": "仅 pg 存储支持 pgvector"}
        try:
            st = kb_vector.vec_stats(kb, kid)
        except Exception as e:
            return {"kbId": kid, "kbName": kb["name"], "backend": "pg", "supported": True,
                    "error": f"{type(e).__name__}: {e}"}
        st.update({"kbId": kid, "kbName": kb["name"], "backend": "pg", "supported": True,
                   "model": settings.embedding_model, "dim": kb_vector.EMBED_DIM})
        return st

    def kb_vectorize(self, kid: int, batch: int = 500) -> dict:
        """为知识库全部分块生成向量（问题 q / 原因 a / 回复 reply 各 1024 维）。

        已存在的向量会跳过（按 chunk_id 幂等），可反复调用增量补齐。
        """
        from app.service import kb_vector
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        if kb.get("db_type") != "pg":
            raise HTTPException(400, "仅 pg 存储支持向量化")

        chunks = storage.rows(
            "SELECT id, doc_id, content, chunk_type, name, qa FROM tb_kb_chunk "
            "WHERE kb_id=? ORDER BY doc_id, idx", (kid,))
        if not chunks:
            return {"kbId": kid, "kbName": kb["name"], "vectors": 0, "skipped": 0,
                    "total": 0, "dim": kb_vector.EMBED_DIM, "model": settings.embedding_model}

        try:
            done = set()
            with kb_vector._pg_conn_ctx(kb) as c:
                cur = c.cursor()
                cur.execute(f"SELECT chunk_id FROM kb_{kid}_vectors WHERE chunk_id IS NOT NULL")
                done = {r[0] for r in cur.fetchall()}
        except Exception:
            done = set()

        todo = [c for c in chunks if c["id"] not in done]
        written, failed = 0, []
        for i in range(0, len(todo), batch):
            part = todo[i:i + batch]
            vrows = []
            for c in part:
                try:
                    qa = json.loads(c.get("qa") or "{}")
                except Exception:
                    qa = {}
                vrows.append({
                    "doc_id": c.get("doc_id"), "chunk_id": c["id"],
                    "chunk_type": c.get("chunk_type") or "general",
                    "name": c.get("name") or "",
                    "content": c.get("content") or "",
                    "q": qa.get("q") or "", "a": qa.get("a") or "",
                    "reply": c.get("content") or "",
                })
            try:
                written += kb_vector.insert_vectors(kb, kid, vrows)
            except Exception as e:
                failed.append(f"{type(e).__name__}: {e}")
        st = kb_vector.vec_stats(kb, kid)
        return {"kbId": kid, "kbName": kb["name"], "vectors": written,
                "skipped": len(done), "total": len(chunks),
                "dim": kb_vector.EMBED_DIM, "model": settings.embedding_model,
                "qVec": st.get("qVec"), "aVec": st.get("aVec"),
                "replyVec": st.get("replyVec"), "failed": failed}

    def kb_vector_search(self, kid: int, q: str, top_k: int = 5,
                         field: str = "reply") -> dict:
        """向量检索：按 q/a/reply 三个向量列之一做 pgvector 余弦相似度检索。"""
        from app.service import kb_vector
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        if kb.get("db_type") != "pg":
            raise HTTPException(400, "仅 pg 存储支持向量检索")
        try:
            hits = kb_vector.vector_search(kb, kid, q, top_k=top_k, field=field)
        except Exception as e:
            raise HTTPException(503, f"向量检索失败：{type(e).__name__}: {e}")
        return {"hits": hits, "field": field, "backend": "pgvector:" + settings.embedding_model,
                "dim": kb_vector.EMBED_DIM}

    @staticmethod
    def _normalize(vec) -> list:
        import math
        n = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / n for x in vec]

    # ===== v2 增量能力：空间更新 / 库详情 / 文档状态 / 分块明细 / 元数据 / 版本 / 命中 =====
    @staticmethod
    def _require_kb(kid):
        k = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not k:
            raise HTTPException(404, "知识库不存在")
        return k

    @staticmethod
    def _require_doc(kid, did):
        d = storage.one("SELECT * FROM tb_kb_doc WHERE id=? AND kb_id=?", (did, kid))
        if not d:
            raise HTTPException(404, "文档不存在")
        return d

    @staticmethod
    def _require_chunk(kid, did, cid):
        c = storage.chunk_by_id(cid)
        if not c or c.get("docId") != did or c.get("kbId") != kid:
            raise HTTPException(404, "分块不存在")
        return c

    def space_update(self, sid, b) -> dict:
        if not storage.one("SELECT id FROM tb_kb_space WHERE id=?", (sid,)):
            raise HTTPException(404, "空间不存在")
        if not b.name.strip():
            raise HTTPException(400, "空间名不能为空")
        return storage.space_update(sid, b.name.strip(), b.description or "")

    def kb_detail(self, kid: int) -> dict:
        k = storage.kb_detail(kid)
        if not k:
            raise HTTPException(404, "知识库不存在")
        return k

    def doc_status(self, kid: int, did: int, status: str) -> dict:
        self._require_doc(kid, did)
        if status not in ("ready", "parsing", "error", "off"):
            raise HTTPException(400, "status 仅支持 ready / parsing / error / off")
        return storage.doc_status_set(kid, did, status)

    def doc_metadata(self, kid: int, did: int, b) -> dict:
        self._require_doc(kid, did)
        return storage.doc_metadata_set(kid, did, b.metadata or {})

    def chunk_list_ext(self, kid: int, did: int, q: str = "", filter_: str = "all") -> list:
        self._require_doc(kid, did)
        return storage.chunk_list_ext(kid, did, q, filter_)

    def chunk_update(self, kid: int, did: int, cid: int, b) -> dict:
        self._require_chunk(kid, did, cid)
        qa = None
        if b.q is not None or b.a is not None:
            qa = {"q": b.q or "", "a": b.a or ""}
        return storage.chunk_update(cid, name=b.name, qa=qa, tags=b.tags)

    def chunk_status(self, kid: int, did: int, cid: int, status: str) -> dict:
        self._require_chunk(kid, did, cid)
        if status not in ("indexed", "pending", "error", "off"):
            raise HTTPException(400, "status 仅支持 indexed / pending / error / off")
        return storage.chunk_status(cid, status)

    def chunk_revectorize(self, kid: int, did: int, cid: int) -> dict:
        self._require_chunk(kid, did, cid)
        return storage.chunk_revectorize(cid)

    def chunk_delete(self, kid: int, did: int, cid: int) -> None:
        self._require_chunk(kid, did, cid)
        storage.chunk_delete(cid)

    def version_list(self, kid: int) -> list:
        self._require_kb(kid)
        return storage.version_list(kid)

    def version_create(self, kid: int, b) -> dict:
        self._require_kb(kid)
        return storage.version_create(kid, b.version, b.remark, {})

    def version_rollback(self, kid: int, vid: int) -> dict:
        self._require_kb(kid)
        r = storage.version_rollback(kid, vid)
        if not r:
            raise HTTPException(404, "版本不存在")
        return r

    def hits(self, kid: int) -> dict:
        self._require_kb(kid)
        return storage.hits(kid)

    # ===== v2 增量能力：黄金答案库（每条问答独立文档 + 分块）=====
    def _insert_answer_doc(self, kb, kid, question, reason, answer):
        """一条问答 = 独立文档 + 分块 + tb_kb_answer 记录"""
        text = "问题：%s\n原因/参考文档：%s\n回复：%s" % (question, reason, answer)
        chunks = storage.split_text(text, kb.get("chunk_mode") or "paragraph", kb.get("chunk_len") or 500)
        doc_name = question[:200] or "未命名问答"
        meta = {"source": "answer", "question": question, "reason": reason, "answer": answer}
        did = storage.run(
            "INSERT INTO tb_kb_doc(kb_id,name,source,size,chunks,status,metadata) VALUES(?,?,?,?,?, 'ready', ?)",
            (kid, doc_name, "answer", len(text), len(chunks), json.dumps(meta, ensure_ascii=False)))
        try:
            storage.insert_answer_chunks(kb, kid, did, doc_name, chunks, question, answer)
        except Exception as e:
            storage.run("DELETE FROM tb_kb_doc WHERE id=?", (did,))
            raise RuntimeError("问答分块写入失败：%s" % e)
        return storage.answer_create(kid, did, question, reason, answer)

    def answer_create(self, kid, b) -> dict:
        kb = self._require_kb(kid)
        question, answer = (b.question or "").strip(), (b.answer or "").strip()
        if not question or not answer:
            raise HTTPException(400, "问题和回复（答案）不能为空")
        return self._insert_answer_doc(kb, kid, question, (b.reason or "").strip(), answer)

    def answer_batch(self, kid, raw, filename) -> dict:
        kb = self._require_kb(kid)
        rows_, parse_type, note = storage.parse_answer_rows(filename or "batch.csv", raw)
        success, failed, errors = 0, 0, []
        for i, r in enumerate(rows_, 1):
            q, a = str(r.get("question") or "").strip(), str(r.get("answer") or "").strip()
            if not q or not a:
                failed += 1
                errors.append("第 %d 条：问题或回复为空" % i)
                continue
            try:
                self._insert_answer_doc(kb, kid, q, str(r.get("reason") or "").strip(), a)
                success += 1
            except Exception as e:
                failed += 1
                errors.append("第 %d 条：%s" % (i, str(e)[:120]))
        return {"total": len(rows_), "success": success, "failed": failed,
                "errors": errors[:20], "parse_type": parse_type, "parse_note": note}

    def answer_list(self, kid, page=1, size=10) -> dict:
        self._require_kb(kid)
        return storage.answer_list(kid, page, size)

    def answer_vectorize(self, kid=0, limit=0) -> dict:
        """补齐历史问答的 question/reason/answer 三字段向量（幂等）。"""
        if kid:
            self._require_kb(kid)
        r = storage.answer_backfill_vectors(kid, limit)
        r["stats"] = storage.answer_vector_stats(kid)
        return r

    def answer_vector_search(self, kid, q, top_k=5, field="question") -> dict:
        """基于 bge-m3 向量的黄金答案检索（question/reason/answer 三选一）。"""
        self._require_kb(kid)
        from app.service import kb_vector
        if field not in ("question", "reason", "answer"):
            raise HTTPException(400, "field 仅支持 question / reason / answer")
        try:
            qv = kb_vector.embed_one(q)
        except Exception as e:
            raise HTTPException(503, f"向量生成失败：{type(e).__name__}: {e}")
        if not qv:
            raise HTTPException(503, "向量服务未返回向量")
        qn = self._normalize(qv)
        col = {"question": "question_vector", "reason": "reason_vector",
               "answer": "answer_vector"}[field]
        hits = []
        for r in storage.answers_for_vector_search(kid, field):
            try:
                v = json.loads(r.get(col) or "[]")
            except Exception:
                continue
            if not v:
                continue
            score = sum(a * b for a, b in zip(qn, self._normalize(v)))
            out = storage.answer_out(r)
            out["score"] = round(score, 4)
            out["matchField"] = field
            hits.append(out)
        hits.sort(key=lambda x: x["score"], reverse=True)
        return {"hits": hits[:top_k], "field": field,
                "backend": "bge-m3:cosine", "dim": kb_vector.EMBED_DIM}

    def answer_update(self, kid, aid, b) -> dict:
        kb = self._require_kb(kid)
        old = storage.answer_get(kid, aid)
        if not old:
            raise HTTPException(404, "问答不存在")
        question, answer = (b.question or "").strip(), (b.answer or "").strip()
        if not question or not answer:
            raise HTTPException(400, "问题和回复（答案）不能为空")
        reason = (b.reason or "").strip()
        updated = storage.answer_update(kid, aid, question, reason, answer)
        # 同步更新文档与分块，保证检索召回的是最新问答
        text = "问题：%s\n原因/参考文档：%s\n回复：%s" % (question, reason, answer)
        chunks = storage.split_text(text, kb.get("chunk_mode") or "paragraph", kb.get("chunk_len") or 500)
        doc_name = question[:200] or "未命名问答"
        meta = {"source": "answer", "question": question, "reason": reason, "answer": answer}
        storage.run("UPDATE tb_kb_doc SET name=?, size=?, chunks=?, metadata=? WHERE id=? AND kb_id=?",
                    (doc_name, len(text), len(chunks), json.dumps(meta, ensure_ascii=False), old["docId"], kid))
        storage.refresh_answer_chunks(kb, kid, old["docId"], doc_name, chunks, question, answer)
        return updated

    def answer_delete(self, kid, aid) -> None:
        old = storage.answer_get(kid, aid)
        if not old:
            raise HTTPException(404, "问答不存在")
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if kb and old.get("docId"):
            try:
                storage.delete_doc_chunks(kb, kid, old["docId"])
            except Exception:
                pass  # 后端不可用不阻断问答删除
            storage.run("DELETE FROM tb_kb_doc WHERE id=? AND kb_id=?", (old["docId"], kid))
        storage.answer_delete(kid, aid)

    # ===== 金融法律法规（真实抓取官方正文，按地域→法律→章节→条款分层入库）=====
    # 各法域的正文模块：模块名 → (导出变量, 法域键)
    _LEGAL_MODULES = (
        ("legal_sources_tw", "TW_LEGAL_DOCS", "tw"),
        ("legal_sources_hk_data", "HK_LEGAL_DOCS", "hk"),
        ("legal_sources_sg_data", "SG_LEGAL_DOCS", "sg"),
        ("legal_sources_mo_data", "MO_LEGAL_DOCS", "mo"),
    )

    # ===== 婚姻法大全（独立空间，中国/澳门/香港/台湾/法国/美国/德国/新加坡）=====
    _MARRIAGE_MODULE = ("legal_sources_marriage_data", "MARRIAGE_LEGAL_DOCS")

    def legal_sources(self) -> dict:
        """列出已配置的法律来源清单（含官方来源 URL 与期望条文数）"""
        from app.service.legal_fetcher_cn import CN_LAW_SOURCES, CN_EXPECT_ARTICLES
        out = {"cn": [{"jurisdiction": j, "law": l, "sourceUrl": u,
                       "expectArticles": CN_EXPECT_ARTICLES.get(l)}
                      for j, l, u in CN_LAW_SOURCES]}
        for mod_name, attr, region in self._LEGAL_MODULES:
            try:
                mod = __import__(f"app.service.{mod_name}", fromlist=[attr])
                docs = getattr(mod, attr, []) or []
                out[region] = [
                    {"jurisdiction": d.get("jurisdiction"), "law": d.get("law"),
                     "articleCount": sum(len(c.get("articles") or []) for c in d.get("chapters") or []),
                     "sourceUrl": d.get("source_url", "")} for d in docs]
            except Exception as e:
                out[region] = {"error": f"{type(e).__name__}: {e}"}
        # 婚姻法大全来源清单
        try:
            mod_name, attr = self._MARRIAGE_MODULE
            mod = __import__(f"app.service.{mod_name}", fromlist=[attr])
            docs = getattr(mod, attr, []) or []
            out["marriage"] = [
                {"jurisdiction": d.get("jurisdiction"), "law": d.get("law"),
                 "articleCount": sum(len(c.get("articles") or []) for c in d.get("chapters") or []),
                 "sourceUrl": d.get("source_url", "")} for d in docs]
        except Exception as e:
            out["marriage"] = {"error": f"{type(e).__name__}: {e}"}
        return out

    def marriage_sources(self) -> dict:
        """列出「婚姻法大全」的来源清单（各法域法律与官方来源 URL、条文数）。"""
        mod_name, attr = self._MARRIAGE_MODULE
        mod = __import__(f"app.service.{mod_name}", fromlist=[attr])
        docs = getattr(mod, attr, []) or []
        by_juris = {}
        for d in docs:
            by_juris.setdefault(d.get("jurisdiction"), []).append({
                "law": d.get("law"),
                "articleCount": sum(len(c.get("articles") or []) for c in d.get("chapters") or []),
                "sourceUrl": d.get("source_url", "")})
        return {"spaceName": "婚姻法大全",
                "lawCount": len(docs),
                "articleCount": sum(sum(len(c.get("articles") or []) for c in d.get("chapters") or [])
                                    for d in docs),
                "jurisdictions": by_juris}

    def legal_ingest(self, scope: str = "cn", db_type: str = "pg") -> dict:
        """抓取法律正文并分层入库，返回统计与逐条结果"""
        from app.service import legal_ingest as ing

        # ===== 婚姻法大全：独立空间，不复用金融法规空间 =====
        if scope in ("marriage", "marriage_all"):
            return self._marriage_ingest(db_type)

        from app.service.legal_fetcher_cn import collect_cn

        docs, failed = [], []
        if scope in ("cn", "all"):
            d, f = collect_cn()
            docs += d
            failed += [("中国/地方", law, err) for law, err in f]

        for mod_name, attr, region in self._LEGAL_MODULES:
            if scope not in ("all", region):
                continue
            try:
                mod = __import__(f"app.service.{mod_name}", fromlist=[attr])
                docs += list(getattr(mod, attr, []) or [])
            except Exception as e:
                failed.append((mod_name, "-", f"{type(e).__name__}: {e}"))

        if not docs:
            return {"spaceName": ing.LEGAL_SPACE_NAME, "kbCount": 0, "totalChunks": 0,
                    "results": [], "failed": failed}
        r = ing.ingest_all(docs, db_type)
        r["failed"] = failed + list(r.get("failed") or [])
        return r

    def _marriage_ingest(self, db_type: str = "pg") -> dict:
        """把「婚姻法大全」各法域法律入库（独立空间 + 三向量写入）。"""
        from app.service import legal_ingest as ing
        mod_name, attr = self._MARRIAGE_MODULE
        failed = []
        try:
            mod = __import__(f"app.service.{mod_name}", fromlist=[attr])
            docs = list(getattr(mod, attr, []) or [])
        except Exception as e:
            return {"spaceName": ing.MARRIAGE_SPACE_NAME, "kbCount": 0, "totalChunks": 0,
                    "results": [], "failed": [(mod_name, "-", f"{type(e).__name__}: {e}")]}
        if not docs:
            return {"spaceName": ing.MARRIAGE_SPACE_NAME, "kbCount": 0, "totalChunks": 0,
                    "results": [], "failed": failed}
        space_id = ing.ensure_marriage_space()
        r = ing.ingest_all(docs, db_type, space_id=space_id, domain_tag="婚姻法大全")
        r["failed"] = failed + list(r.get("failed") or [])
        r["vectorCount"] = sum(x.get("vectors", 0) for x in r.get("results") or [])
        return r
