# -*- coding: utf-8 -*-
"""知识库业务实现（service/impl）：空间/库/文档/检索的编排与多存储后端路由（es/pg）"""
import json
import re
import threading
import time

from fastapi import HTTPException

from app.config.settings import settings
from app.mapper import kb_mapper as storage
from app.common import llm_client
from app.common.security import fill_db_config, mask_db_config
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

    def ping(self, db_type: str, db_config: str, kid: int = 0) -> dict:
        # 编辑场景下前端回传的是掩码配置，先用库里的真实值回填再连
        if kid and db_config:
            old = storage.one("SELECT db_config FROM tb_kb WHERE id=?", (kid,))
            if old:
                db_config = fill_db_config(db_config, old.get("db_config"))
        cfg = storage.jload(db_config, {})
        if db_type == "es":
            ok = storage.es_ping(cfg)
            return {"ok": ok, "message": "ES 连接成功" if ok else "ES 连接失败（检查地址/凭据）"}
        if db_type == "pg":
            ok = storage.pg_ping(cfg)
            return {"ok": ok, "message": "PG 连接成功" if ok else "PG 连接失败（检查地址/凭据/库名）"}
        return {"ok": True, "message": "内置存储无需连接"}

    # ===== 召回过滤：停用的文档 / 分块只退出检索，不删除数据 =====
    def _active_doc_ids(self, kid: int):
        rows = storage.rows(
            "SELECT id FROM tb_kb_doc WHERE kb_id=? AND COALESCE(status,'ready')<>'off'", (kid,))
        return {r["id"] for r in rows}

    def _off_chunk_pairs(self, kid: int):
        rows = storage.rows(
            "SELECT doc_id, idx FROM tb_kb_chunk WHERE kb_id=? AND COALESCE(chunk_status,'indexed')='off'",
            (kid,))
        return {(r["doc_id"], r["idx"]) for r in rows}

    def _off_chunk_ids(self, kid: int):
        rows = storage.rows(
            "SELECT id FROM tb_kb_chunk WHERE kb_id=? AND COALESCE(chunk_status,'indexed')='off'", (kid,))
        return {str(r["id"]) for r in rows}

    def _filter_hits(self, kid: int, hits):
        active = self._active_doc_ids(kid)
        off_pairs = self._off_chunk_pairs(kid)
        off_ids = self._off_chunk_ids(kid)
        out = []
        for h in hits or []:
            did = h.get("docId", h.get("doc_id"))
            if did is not None and did not in active:
                continue
            if (did, h.get("idx")) in off_pairs:
                continue
            if str(h.get("chunkId") or "") in off_ids:
                continue
            out.append(h)
        return out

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
        """分块总数：优先存储后端真实计数（单库场景），失败再用文档表 chunks 汇总兜底"""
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
        except Exception:
            pass
        try:
            return int(storage.one("SELECT COALESCE(SUM(chunks),0) n FROM tb_kb_doc WHERE kb_id=?",
                                   (k["id"],))["n"] or 0)
        except Exception:
            return 0

    def kb_list(self, space_id: int = 0) -> list:
        where, args = "", []
        if space_id:
            where, args = "WHERE space_id=?", [space_id]
        kbs = storage.rows(f"SELECT * FROM tb_kb {where} ORDER BY id DESC", args)
        if not kbs:
            return []
        # 一次聚合查询算出全部计数：逐个 COUNT 每次都会新建 MySQL 连接，
        # 80+ 个库时会拖到数秒；存储连通性改为只在详情页实时探测。
        ids = [k["id"] for k in kbs]
        ph = ",".join("?" * len(ids))
        docs = {}
        for r in storage.rows(
                f"SELECT kb_id, COUNT(*) n, COALESCE(SUM(chunks),0) chunks, COALESCE(SUM(size),0) bytes "
                f"FROM tb_kb_doc WHERE kb_id IN ({ph}) GROUP BY kb_id", tuple(ids)):
            docs[r["kb_id"]] = (r["n"], int(r["chunks"] or 0), int(r["bytes"] or 0))
        ans_counts = {}
        try:
            for r in storage.rows(
                    f"SELECT kb_id, COUNT(*) n FROM tb_kb_answer WHERE kb_id IN ({ph}) GROUP BY kb_id", tuple(ids)):
                ans_counts[r["kb_id"]] = int(r["n"] or 0)
        except Exception:
            pass
        spaces = {r["id"]: r["name"] for r in storage.rows("SELECT id, name FROM tb_kb_space")}
        for k in kbs:
            doc_n, chunk_n, byte_n = docs.get(k["id"], (0, 0, 0))
            k["docCount"] = doc_n
            # 分块数取文档表的 chunks 汇总：MySQL 分块表只存部分元数据，
            # 对 PG/ES 库会明显少算；逐库连存储后端又太慢
            k["chunkCount"] = chunk_n
            k["totalBytes"] = byte_n
            k["answerCount"] = ans_counts.get(k["id"], 0)
            k["spaceName"] = spaces.get(k.get("space_id") or 0, "")
            k["dbOk"] = True   # 列表不做逐库连通性探测（会拖慢整页），详情接口返回真实结果
            # 口令不出后端：下发前统一掩码
            k["db_config"] = mask_db_config(k.get("db_config"))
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
            "INSERT INTO tb_kb(name, description, space_id, db_type, db_config, kb_type, chunk_mode, chunk_len, "
            "overlap, index_method, meta_filter, embedding_model, reranker_model) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (b.name.strip(), b.description, b.space_id, b.db_type, b.db_config, b.kb_type,
             b.chunk_mode, b.chunk_len, b.overlap, b.index_method, 1 if b.meta_filter else 0,
             b.embedding_model, b.reranker_model))
        if b.db_type == "es":
            try:
                storage.es_ensure_index(storage.one("SELECT * FROM tb_kb WHERE id=?", (nid,)), nid)
            except Exception:
                pass
        return self._kb_out(storage.one("SELECT * FROM tb_kb WHERE id=?", (nid,)))

    @staticmethod
    def _kb_out(k):
        """单个知识库出参统一掩码"""
        if k:
            k["db_config"] = mask_db_config(k.get("db_config"))
        return k

    def kb_update(self, kid: int, b) -> dict:
        old = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not old:
            raise HTTPException(404, "知识库不存在")
        self._require_space(b.space_id)
        self._require_db_type(b)
        self._require_kb_type(b)
        # 前端回传的掩码口令用库里真实值回填；切换存储类型时不跨类型复用
        db_config = b.db_config
        if b.db_type == old.get("db_type"):
            db_config = fill_db_config(db_config, old.get("db_config"))
        storage.run(
            "UPDATE tb_kb SET name=?, description=?, space_id=?, db_type=?, db_config=?, kb_type=?, "
            "chunk_mode=?, chunk_len=?, overlap=?, index_method=?, meta_filter=?, "
            "embedding_model=?, reranker_model=? WHERE id=?",
            (b.name.strip(), b.description, b.space_id, b.db_type, db_config, b.kb_type,
             b.chunk_mode, b.chunk_len, b.overlap, b.index_method, 1 if b.meta_filter else 0,
             b.embedding_model, b.reranker_model, kid))
        return self._kb_out(storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,)))

    def kb_delete(self, kid: int) -> None:
        k = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if k:
            storage.delete_kb_storage(k, kid)
            storage.run("DELETE FROM tb_kb_chunk WHERE kb_id=?", (kid,))
            storage.run("DELETE FROM tb_kb_doc WHERE kb_id=?", (kid,))
            storage.run("DELETE FROM tb_kb WHERE id=?", (kid,))

    # ===== 文档 =====
    def _auto_vectorize_async(self, kid: int, chunk_id: int = 0) -> None:
        """后台异步补齐 pgvector 向量：避免文档上传或编辑后因未生成向量导致语义/RAG检索漏召回"""
        kb = storage.one("SELECT id, db_type FROM tb_kb WHERE id=?", (kid,))
        if not kb or kb.get("db_type") != "pg":
            return

        def _job():
            try:
                self.kb_vectorize(kid, batch=120, chunk_id=chunk_id)
            except Exception:
                pass

        threading.Thread(target=_job, daemon=True).start()

    def doc_add(self, kid: int, name: str, text: str, file_bytes: bytes | None, filename: str = "",
                chunk_mode: str = "", chunk_len: int = 0, overlap: int = -1,
                folder: str = "", sens: str = "") -> dict:
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        # 按扩展名解析：txt/md/json/html/csv/excel/pdf；无法解析时降级纯文本并给出说明
        text, parse_type, parse_note = storage.parse_upload(filename or name, file_bytes, text)
        if not text.strip():
            raise HTTPException(400, "文档内容为空（文件解析后无有效文本）")
        mode = (chunk_mode or "").strip() or kb.get("chunk_mode") or "paragraph"
        if mode not in ("paragraph", "fixed", "sentence"):
            mode = "paragraph"
        size = max(50, min(int(chunk_len or kb.get("chunk_len") or 500), 4000))
        ov = int(kb.get("overlap") or 0) if int(overlap) < 0 else int(overlap)
        chunks = storage.split_text(text, mode, size, max(0, min(ov, size - 1)))
        metadata = {"parse_type": parse_type}
        if parse_note:
            metadata["parse_note"] = parse_note
        if (folder or "").strip():
            metadata["folder"] = folder.strip()
        if (sens or "").strip():
            metadata["sens"] = sens.strip()
        did = storage.run(
            "INSERT INTO tb_kb_doc(kb_id, name, source, size, chunks, status, metadata) VALUES(?,?,?,?,?, 'ready', ?)",
            (kid, name, "upload", len(text), len(chunks), json.dumps(metadata, ensure_ascii=False)))
        try:
            backend = storage.insert_chunks(kb, kid, did, name, chunks)
        except Exception as e:
            storage.run("DELETE FROM tb_kb_doc WHERE id=?", (did,))
            raise HTTPException(400, f"分块写入 {kb.get('db_type')} 失败：{e}")
        self._auto_vectorize_async(kid)
        return {"id": did, "name": name, "chunks": len(chunks), "size": len(text),
                "backend": kb.get("db_type"), "parse_type": parse_type,
                "parse_note": parse_note, "parse_backend": backend,
                "chunk_mode": mode, "chunk_len": size,
                "overlap": max(0, min(ov, size - 1))}

    def doc_preview(self, kid: int, name: str, text: str, file_bytes: bytes | None,
                    filename: str = "", chunk_mode: str = "", chunk_len: int = 0,
                    overlap: int = -1, limit: int = 8) -> dict:
        """上传前预览：解析文件 + 按知识库当前切分参数试切，不写库。"""
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        text, parse_type, parse_note = storage.parse_upload(filename or name, file_bytes, text)
        if not text.strip():
            raise HTTPException(400, "文档内容为空（文件解析后无有效文本）")
        mode = (chunk_mode or "").strip() or kb.get("chunk_mode") or "paragraph"
        if mode not in ("paragraph", "fixed", "sentence"):
            mode = "paragraph"
        size = int(chunk_len or kb.get("chunk_len") or 500)
        size = max(50, min(size, 4000))
        ov = int(kb.get("overlap") or 0) if int(overlap) < 0 else int(overlap)
        ov = max(0, min(ov, size - 1))
        chunks = storage.split_text(text, mode, size, ov)
        n = max(1, min(int(limit or 8), 20))
        preview = [{"idx": i, "chars": len(c), "content": c[:400]} for i, c in enumerate(chunks[:n])]
        return {
            "name": name, "parse_type": parse_type, "parse_note": parse_note,
            "chars": len(text), "chunk_count": len(chunks),
            "chunk_mode": mode, "chunk_len": size, "overlap": ov,
            "avg_chars": (len(text) // len(chunks)) if chunks else 0,
            "preview": preview, "truncated": len(chunks) > n,
        }

    def doc_list(self, kid: int, page: int = 1, size: int = 10, status: str = "", q: str = "",
                 source: str = "", tag: str = "", folder: str = "", sens: str = "") -> dict:
        """文档列表（服务端分页 + 状态/关键词/来源/目录/密级/标签筛选），并富化空间与知识库字段"""
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        sp = storage.one("SELECT name FROM tb_kb_space WHERE id=?", (kb.get("space_id") or 0,))
        where, args = ["kb_id=?"], [kid]
        if status:
            where.append("status=?")
            args.append(status)
        if q:
            where.append("(name LIKE ? OR metadata LIKE ?)")
            args.extend([f"%{q}%", f"%{q}%"])
        if source:
            where.append("source=?")
            args.append(source)
        if tag:
            # 标签是 JSON 数组：按元素精确匹配，否则 "复核" 会误命中 "已复核"
            where.append("(JSON_VALID(metadata) AND JSON_CONTAINS(metadata, ?, '$.tags'))")
            args.append(json.dumps(tag, ensure_ascii=False))
        # 目录 / 密级按 JSON 字段值精确比对，避免 "内部" 误命中 "内部-机密"
        for key, value in (("folder", folder), ("sens", sens)):
            if not value:
                continue
            where.append("(JSON_VALID(metadata) AND "
                         "CASE WHEN JSON_VALID(metadata) "
                         "THEN JSON_UNQUOTE(JSON_EXTRACT(metadata, ?)) END = ?)")
            args.extend([f"$.{key}", value])
        clause = " AND ".join(where)
        total = storage.one(f"SELECT COUNT(*) AS c FROM tb_kb_doc WHERE {clause}", tuple(args))["c"]
        rows = storage.rows(
            "SELECT id, name, source, size, chunk_size, chunks, status, created_at, metadata FROM tb_kb_doc "
            f"WHERE {clause} ORDER BY id DESC LIMIT ? OFFSET ?", (*args, size, (max(1, page) - 1) * size))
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
        storage.record_hits(kid, q, hits)
        return {"hits": hits, "backend": backend}

    def _search_kw_one(self, kb, q, top_k):
        """单库关键词检索（分词 OR + 命中词数排序），返回 (hits, backend)"""
        kid = kb["id"]
        t = kb.get("db_type", "pg")
        if t in ("es", "pg"):
            try:
                hits, backend = storage.search_chunks(kb, kid, q, top_k)
                return self._filter_hits(kid, hits), backend
            except Exception as e:
                # 后端不可用时降级到内置 MySQL 分块，保证问答/文档仍可检索
                try:
                    hits, backend = storage.search_chunks({"db_type": "mysql"}, kid, q, top_k)
                    return self._filter_hits(kid, hits), backend
                except Exception:
                    raise HTTPException(400, f"{t} 检索失败：{e}")
        # 内置：多词关键词打分
        terms = [x for x in q.replace("，", " ").replace("。", " ").split() if x] or [q.strip()]
        active = self._active_doc_ids(kid)
        off_pairs = self._off_chunk_pairs(kid)
        chunks = [c for c in storage.rows(
            "SELECT id, doc_id, idx, content FROM tb_kb_chunk WHERE kb_id=?", (kid,))
            if c["doc_id"] in active and (c["doc_id"], c["idx"]) not in off_pairs]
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
        """跨空间/跨库聚合检索：kw / sem / hybrid（兼容 keyword / semantic）"""
        mode = {"keyword": "kw", "semantic": "sem"}.get(mode, mode)
        where, args = "", []
        if kb_id:
            where, args = "WHERE id=?", [kb_id]
        elif space_id:
            where, args = "WHERE space_id=?", [space_id]
        kbs = storage.rows(f"SELECT * FROM tb_kb {where} ORDER BY id DESC", args)
        if mode == "sem":
            return self._search_sem_multi(kbs, q, top_k)
        if mode == "hybrid":
            return self._search_hybrid_multi(kbs, q, top_k)
        return self._search_kw_multi(kbs, q, top_k)

    def _search_kw_multi(self, kbs, q: str, top_k: int) -> dict:
        scored = []
        for kb in kbs:
            try:
                hits, _ = self._search_kw_one(kb, q, top_k)
            except HTTPException:
                continue
            meta = self._kb_meta(kb)
            storage.record_hits(kb["id"], q, hits)
            for h in hits:
                h.update(meta)
                scored.append(h)
        scored.sort(key=lambda x: -x["score"])
        return {"hits": scored[:top_k], "backend": "multi-kw"}

    def _rerank_hits(self, q: str, hits: list, top_k: int, rerank_model: str = "") -> tuple[list, bool, str]:
        """调用重排序服务（38104 /v1/rerank，bge-reranker-v2-m3）对粗召回候选集做 Cross-Encoder 精排"""
        if not hits or len(hits) <= 1:
            return hits[:top_k], False, ""
        import requests as _rq
        model = (rerank_model or "").strip()
        if model in ("", "（无）", "none", "off"):
            model = settings.reranker_model
        docs = [f"[{h.get('doc') or ''}] {h.get('content') or ''}"[:1200] for h in hits]
        try:
            r = _rq.post(
                settings.reranker_base.rstrip("/") + "/v1/rerank",
                json={"query": q, "documents": docs, "model": model,
                      "top_n": min(len(docs), max(top_k, 1)), "normalize": True},
                timeout=8,
            )
            if r.status_code != 200:
                return hits[:top_k], False, f"reranker HTTP {r.status_code}，已保留粗排顺序"
            items = (r.json() or {}).get("results") or []
            if not items:
                return hits[:top_k], False, ""
            out = []
            for item in items:
                idx = int(item.get("index", -1))
                if 0 <= idx < len(hits):
                    h = dict(hits[idx])
                    rr_score = float(item.get("relevance_score", 0.0))
                    base_score = float(h.get("score") or 0.0)
                    h["rerankScore"] = round(rr_score, 4)
                    # 融合 Cross-Encoder 精排得分与检索基础分，保证排序区分度
                    h["score"] = round(0.75 * rr_score + 0.25 * min(1.0, base_score), 4)
                    out.append(h)
            out.sort(key=lambda x: -float(x.get("score") or 0))
            return out[:top_k], True, ""
        except Exception:
            return hits[:top_k], False, "重排序服务未就绪，已使用向量/全文粗排结果"

    def _search_golden_kw(self, kb, q: str, top_k: int) -> list:
        """黄金答案库结构化问题关键词加权匹配（问题精确/子词命中优先于长正文）"""
        kid = kb["id"]
        terms = storage._split_terms(q)
        variants = storage._ts_variants(q.strip().lower())
        ans_rows = storage.rows("SELECT id, doc_id, question, reason, answer FROM tb_kb_answer WHERE kb_id=?", (kid,))
        if not ans_rows:
            return []
        active = self._active_doc_ids(kid)
        scored = []
        for r in ans_rows:
            did = r.get("doc_id")
            if did and did not in active:
                continue
            qt = (r.get("question") or "").strip()
            rt = (r.get("reason") or "").strip()
            at = (r.get("answer") or "").strip()
            ql = qt.lower()
            al = at.lower()
            s = 0.0
            if any(v and (v in ql or ql in v) for v in variants):
                s += 12.0
            for t in terms:
                tl = t.lower()
                w = 3.0 if len(tl) >= 3 else 1.2
                if tl in ql:
                    s += w * 2.5
                elif tl in al:
                    s += w * 1.0
                elif tl in rt.lower():
                    s += w * 0.6
            if s > 0:
                body = f"问题：{qt}\n回复：{at}" + (f"\n依据：{rt}" if rt else "")
                scored.append({
                    "chunkId": f"ans_{r['id']}", "docId": did or 0, "doc": qt[:120],
                    "idx": 0, "score": round(s, 4), "content": body[:800],
                    "meta": "黄金问答·问题匹配",
                })
        scored.sort(key=lambda x: -x["score"])
        return scored[:top_k]

    def _search_hybrid_multi(self, kbs, q: str, top_k: int, rerank: bool = True,
                             rerank_model: str = "", score_threshold: float = 0.0) -> dict:
        """RRF + 归一化融合混合检索（支持 pgvector + 黄金问答向量 + 全文检索 + Reranker 精排）"""
        cand_k = max(top_k * 4, 20)
        kw_res = self._search_kw_multi(kbs, q, cand_k)
        kw = list(kw_res.get("hits") or [])
        # 补充黄金答案库结构化问题匹配与分块标题/QA 关键词命中
        for kb in kbs:
            try:
                if kb.get("kb_type") in ("golden_answer", "qa", "faq"):
                    for gh in self._search_golden_kw(kb, q, cand_k // 2):
                        gh.update(self._kb_meta(kb))
                        kw.append(gh)
            except Exception:
                pass
        degraded = False
        degrade_notes = []
        try:
            sem_res = self._search_sem_multi(kbs, q, cand_k)
            sem = list(sem_res.get("hits") or [])
            sem_backend = sem_res.get("backend") or "semantic"
        except Exception as e:
            sem = []
            sem_backend = "kw-only"
            degraded = True
            msg = getattr(e, "detail", str(e))
            degrade_notes.append(f"向量服务未就绪（{str(msg)[:60]}），已自动降级全文检索")

        def normalized(hits):
            if not hits:
                return []
            scores = [float(h.get("score") or 0) for h in hits]
            lo, hi = min(scores), max(scores)
            span = hi - lo
            return [(i, h, 1.0 if span <= 1e-6 else (s - lo) / span)
                    for i, (h, s) in enumerate(zip(hits, scores))]

        fused = {}
        for origin, hits in (("kw", kw), ("sem", sem)):
            for rank_i, hit, norm_s in normalized(hits):
                key = (hit.get("kbId"), hit.get("docId"), hit.get("idx"),
                       str(hit.get("content") or "")[:64])
                rec = fused.setdefault(key, dict(hit, _kw=0.0, _sem=0.0, _rrf=0.0))
                rec["_" + origin] = max(rec["_" + origin], norm_s)
                rec["_rrf"] += 1.0 / (60.0 + rank_i + 1.0)
                if origin == "sem":
                    rec["vecScore"] = round(float(hit.get("score") or 0), 4)
                    if hit.get("meta"):
                        rec["meta"] = hit["meta"]
                else:
                    rec["kwScore"] = round(float(hit.get("score") or 0), 4)

        for rec in fused.values():
            kw_s = rec.pop("_kw")
            sem_s = rec.pop("_sem")
            rrf_s = rec.pop("_rrf") * 30.0  # 约归一化至 0~1 量纲
            if sem:
                # 向量主导 + 关键词精确加分 + RRF 共识加成
                base = 0.58 * sem_s + 0.30 * kw_s + 0.12 * min(1.0, rrf_s)
                if rec.get("vecScore") and kw_s > 0.2:
                    # 同时被向量与关键词召回时保留真实高置信区间
                    base = max(base, min(0.99, float(rec["vecScore"]) + 0.08 * kw_s))
                elif rec.get("vecScore") and kw_s == 0:
                    base = float(rec["vecScore"])
            else:
                base = min(0.95, 0.75 * kw_s + 0.25 * min(1.0, rrf_s))
            rec["score"] = round(base, 4)

        candidates = sorted(fused.values(), key=lambda x: -float(x.get("score") or 0))
        backend = ("hybrid:" + sem_backend) if sem else "hybrid-kw-degraded"

        if rerank and len(candidates) > 1:
            candidates, rr_ok, rr_note = self._rerank_hits(q, candidates[:max(top_k * 3, 15)], top_k, rerank_model)
            if rr_ok:
                backend += "+rerank"
            elif rr_note:
                degrade_notes.append(rr_note)

        if score_threshold and score_threshold > 0:
            candidates = [h for h in candidates if float(h.get("score") or 0) >= score_threshold]

        final_hits = candidates[:top_k]
        return {
            "hits": final_hits,
            "backend": backend,
            "degraded": degraded,
            "degradeNote": "；".join(degrade_notes),
        }

    def _kb_meta(self, kb) -> dict:
        sp = storage.one("SELECT name FROM tb_kb_space WHERE id=?", (kb.get("space_id", 0),))
        return {"kbId": kb["id"], "kbName": kb["name"], "spaceId": kb.get("space_id", 0),
                "spaceName": sp["name"] if sp else ""}

    def _search_sem_multi(self, kbs, q, top_k):
        """跨库语义检索：优先查询 pgvector 索引表（kb_{id}_vectors）与黄金问答三列向量；
        仅对尚未建向量的增量分块或非 PG 存储做实时上下文向量补算（彻底解决 512 字截断与全表慢编码）。"""
        from app.service import kb_vector
        if not kbs:
            return {"hits": [], "backend": "semantic:" + settings.embedding_model}
        try:
            qv_raw = kb_vector.embed_one(q, input_type="query")
        except Exception as e:
            raise HTTPException(503, f"语义检索不可用（embedding 服务）：{e}")
        if not qv_raw:
            raise HTTPException(503, "向量服务未返回查询向量")
        qv = self._normalize(qv_raw)

        scored = []
        used_pgvec = False
        used_golden = False
        fallback_pairs = []  # 尚未写入 pgvector 或 ES 库的分块：(kb, chunk_dict)

        for kb in kbs:
            kid = kb["id"]
            kb_meta = self._kb_meta(kb)
            active = self._active_doc_ids(kid)
            off_pairs = self._off_chunk_pairs(kid)

            # 1) 黄金答案库向量检索（优先匹配标准问题向量 question_vector + 回复向量 answer_vector）
            try:
                ans_rows = storage.answers_for_vector_search(kid, "question")
                for ar in ans_rows:
                    did = ar.get("doc_id")
                    if did and did not in active:
                        continue
                    q_vec = json.loads(ar.get("question_vector") or "[]")
                    a_vec = json.loads(ar.get("answer_vector") or "[]")
                    cos_q = sum(a * b for a, b in zip(qv, self._normalize(q_vec))) if q_vec else 0.0
                    cos_a = sum(a * b for a, b in zip(qv, self._normalize(a_vec))) if a_vec else 0.0
                    best = max(cos_q, cos_a * 0.92)
                    if best > 0:
                        used_golden = True
                        qt = (ar.get("question") or "").strip()
                        rt = (ar.get("reason") or "").strip()
                        at = (ar.get("answer") or "").strip()
                        body = f"问题：{qt}\n回复：{at}" + (f"\n依据：{rt}" if rt else "")
                        hit = {
                            "chunkId": f"ans_{ar['id']}", "docId": did or 0, "doc": qt[:120],
                            "idx": 0, "score": round(best, 4), "content": body[:1000],
                            "meta": "黄金问答·向量匹配",
                        }
                        hit.update(kb_meta)
                        scored.append(hit)
            except Exception:
                pass

            # 2) PG 知识库：优先直接走 pgvector HNSW 索引（毫秒级，支持 4000 字长分块池化向量）
            if kb.get("db_type") == "pg":
                vectorized_ids = set()
                try:
                    pghits = kb_vector.vector_search(
                        kb, kid, q, top_k=max(top_k * 3, 15), field="auto", query_vec=qv_raw
                    )
                    if pghits:
                        used_pgvec = True
                    with kb_vector._pg_conn_ctx(kb) as c:
                        cur = c.cursor()
                        cur.execute(f"SELECT chunk_id FROM kb_{kid}_vectors WHERE chunk_id IS NOT NULL")
                        vectorized_ids = {r[0] for r in cur.fetchall()}
                    # 补齐早期向量行缺失的文档名与序号
                    missing_doc_ids = {h["docId"] for h in pghits if h.get("docId") and not h.get("doc")}
                    doc_names = {}
                    if missing_doc_ids:
                        ph = ",".join("?" * len(missing_doc_ids))
                        for dr in storage.rows(f"SELECT id, name FROM tb_kb_doc WHERE id IN ({ph})", tuple(missing_doc_ids)):
                            doc_names[dr["id"]] = dr["name"]
                    for h in self._filter_hits(kid, pghits):
                        did = h.get("docId")
                        hit = {
                            "chunkId": h.get("chunkId"), "docId": did,
                            "doc": h.get("doc") or doc_names.get(did, ""),
                            "idx": h.get("idx", 0), "score": h["score"],
                            "content": (h.get("content") or "")[:1000],
                            "meta": "pgvector",
                        }
                        hit.update(kb_meta)
                        scored.append(hit)
                except Exception:
                    vectorized_ids = set()

                # 检查是否存在尚未建向量的遗留/增量分块
                unvec = [
                    c for c in storage.rows(
                        "SELECT id, doc_id, idx, name, content FROM tb_kb_chunk WHERE kb_id=? ORDER BY id DESC LIMIT 300",
                        (kid,),
                    )
                    if c["id"] not in vectorized_ids
                    and c["doc_id"] in active
                    and (c["doc_id"], c.get("idx")) not in off_pairs
                ]
                if unvec:
                    # 触发后台异步全量补齐，本次仅对前 80 条未向量化块实时兜底，避免超时
                    self._auto_vectorize_async(kid)
                    doc_names = {
                        r["id"]: r["name"]
                        for r in storage.rows("SELECT id, name FROM tb_kb_doc WHERE kb_id=?", (kid,))
                    }
                    for c in unvec[:80]:
                        fallback_pairs.append((kb, {
                            "chunkId": c["id"], "docId": c["doc_id"],
                            "doc": doc_names.get(c["doc_id"], ""),
                            "name": c.get("name") or "", "idx": c["idx"],
                            "content": c.get("content") or "",
                        }))
                continue

            # 3) ES / 其他存储：拉取活跃分块做上下文向量计算（放宽至 1500 字符）
            try:
                for c in storage.all_chunks(kb, kid, limit=300):
                    did = c.get("docId", c.get("doc_id"))
                    if did not in active or (did, c.get("idx")) in off_pairs:
                        continue
                    fallback_pairs.append((kb, c))
            except Exception:
                continue

        if fallback_pairs:
            # 限制单次实时编码上限，注入文档标题上下文，长度放宽到 1500 字
            capped = fallback_pairs[:160]
            embed_texts = []
            for _, c in capped:
                dn = (c.get("doc") or "").strip()
                cn = (c.get("name") or "").strip()
                body = (c.get("content") or "")[:1500]
                hdr = " | ".join(x for x in (dn, cn) if x and not x.startswith("分块 #"))
                embed_texts.append(f"[{hdr}]\n{body}" if hdr else body)
            try:
                vecs = kb_vector.embed(embed_texts, timeout=60)
                for (kb, c), v in zip(capped, vecs):
                    cos = sum(a * b for a, b in zip(qv, self._normalize(v)))
                    did = c.get("docId", c.get("doc_id"))
                    doc = c.get("doc") or ""
                    if not doc and did:
                        d = storage.one("SELECT name FROM tb_kb_doc WHERE id=?", (did,))
                        doc = d["name"] if d else ""
                    hit = {
                        "chunkId": c["chunkId"], "docId": did, "doc": doc,
                        "idx": c["idx"], "score": round(cos, 4),
                        "content": (c.get("content") or "")[:1000],
                    }
                    hit.update(self._kb_meta(kb))
                    scored.append(hit)
            except Exception:
                if not scored:
                    raise HTTPException(503, "语义检索实时向量补算超时，请稍后重试或执行向量补齐")

        # 按 (kbId, docId, idx) 去重保留最高分
        dedup = {}
        for h in scored:
            k = (h.get("kbId"), h.get("docId"), h.get("idx"), str(h.get("content") or "")[:64])
            if k not in dedup or h["score"] > dedup[k]["score"]:
                dedup[k] = h
        top = sorted(dedup.values(), key=lambda x: -x["score"])[:top_k]

        by_kb = {}
        for h in top:
            by_kb.setdefault(h.get("kbId") or 0, []).append(h)
        for kbid, hs in by_kb.items():
            if kbid:
                storage.record_hits(kbid, q, hs)
        tag = "pgvector:" + settings.embedding_model if used_pgvec else ("golden+vec:" + settings.embedding_model if used_golden else "semantic:" + settings.embedding_model)
        return {"hits": top, "backend": tag}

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
        active = self._active_doc_ids(kid)
        off_pairs = self._off_chunk_pairs(kid)
        chunks = [c for c in storage.rows(
            "SELECT id, doc_id, idx, content, name, qa, tags FROM tb_kb_chunk WHERE kb_id=?", (kid,))
            if c["doc_id"] in active and (c["doc_id"], c["idx"]) not in off_pairs]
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
        top = scored[:top_k]
        storage.record_hits(kid, q, top)
        return {"hits": top, "backend": "keyword"}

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

    def kb_vectorize(self, kid: int, batch: int = 500, chunk_id: int = 0) -> dict:
        """为知识库全部分块或指定分块生成向量（q / a / reply 各 1024 维）。

        已存在的向量会跳过（按 chunk_id 幂等）；指定 chunk_id 时先删旧向量再重建。
        """
        from app.service import kb_vector
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        if kb.get("db_type") != "pg":
            raise HTTPException(400, "仅 pg 存储支持向量化")

        active = self._active_doc_ids(kid)
        off_pairs = self._off_chunk_pairs(kid)
        chunks = [c for c in storage.rows(
            "SELECT id, doc_id, idx, content, chunk_type, name, qa FROM tb_kb_chunk "
            "WHERE kb_id=? ORDER BY doc_id, idx", (kid,))
            if c["doc_id"] in active and (c["doc_id"], c["idx"]) not in off_pairs]
        if chunk_id:
            chunks = [c for c in chunks if c["id"] == chunk_id]
            try:
                with kb_vector._pg_conn_ctx(kb) as c:
                    c.cursor().execute(f"DELETE FROM kb_{kid}_vectors WHERE chunk_id=%s", (chunk_id,))
                    c.commit()
            except Exception:
                pass
        if not chunks:
            return {"kbId": kid, "kbName": kb["name"], "vectors": 0, "skipped": 0,
                    "total": 0, "dim": kb_vector.EMBED_DIM, "model": settings.embedding_model}

        doc_names = {
            r["id"]: r["name"]
            for r in storage.rows("SELECT id, name FROM tb_kb_doc WHERE kb_id=?", (kid,))
        }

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
                did = c.get("doc_id")
                vrows.append({
                    "doc_id": did, "chunk_id": c["id"], "idx": c.get("idx") or 0,
                    "doc_name": doc_names.get(did, ""),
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
        return {"kbId": kid, "kbName": kb["name"], "chunkId": chunk_id, "vectors": written,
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
        hits = self._filter_hits(kid, hits)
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
        return storage.space_update(sid, b.name.strip(), b.description or "", getattr(b, "folders", None))

    def kb_detail(self, kid: int) -> dict:
        k = storage.kb_detail(kid)
        if not k:
            raise HTTPException(404, "知识库不存在")
        try:
            if k.get("db_type") == "es":
                k["dbOk"] = storage.es_ping(storage.es_cfg(k))
            elif k.get("db_type") == "pg":
                k["dbOk"] = storage.pg_ping(storage.jload(k.get("db_config"), {}))
        except Exception:
            k["dbOk"] = False
        k["chunkCount"] = self._chunk_count(k)
        return self._kb_out(k)

    def doc_status(self, kid: int, did: int, status: str) -> dict:
        self._require_doc(kid, did)
        if status not in ("ready", "parsing", "error", "off"):
            raise HTTPException(400, "status 仅支持 ready / parsing / error / off")
        return storage.doc_status_set(kid, did, status)

    def doc_metadata(self, kid: int, did: int, b) -> dict:
        self._require_doc(kid, did)
        return storage.doc_metadata_set(kid, did, b.metadata or {})

    def doc_reparse(self, kid: int, did: int) -> dict:
        """按知识库当前切分参数重建文档分块（原始文件未留存，用现有分块文本重组后重切）"""
        kb = self._require_kb(kid)
        doc = storage.one("SELECT id,name FROM tb_kb_doc WHERE id=? AND kb_id=?", (did, kid))
        if not doc:
            raise HTTPException(404, "文档不存在")
        texts = storage.doc_chunk_texts(kb, kid, did)
        text = "\n\n".join(t.strip() for t in texts if t and t.strip())
        if not text:
            raise HTTPException(400, "该文档没有可重建的分块内容，请重新上传原件")
        mode = kb.get("chunk_mode") or "paragraph"
        size = max(50, min(int(kb.get("chunk_len") or 500), 4000))
        ov = max(0, min(int(kb.get("overlap") or 0), size - 1))
        chunks = storage.split_text(text, mode, size, ov)
        if not chunks:
            raise HTTPException(400, "按当前规则切分后没有有效分块")
        try:
            storage.delete_doc_chunks(kb, kid, did)
            storage.insert_chunks(kb, kid, did, doc["name"], chunks)
        except Exception as e:
            raise HTTPException(503, "重新切分失败：%s" % e)
        storage.run("UPDATE tb_kb_doc SET chunks=?, chunk_size=?, size=?, status='ready' WHERE id=?",
                    (len(chunks), size, len(text), did))
        self._auto_vectorize_async(kid)
        return {"id": did, "name": doc["name"], "chunks": len(chunks),
                "chunk_len": size, "overlap": ov, "status": "ready"}

    def chunk_list_ext(self, kid: int, did: int, q: str = "", filter_: str = "all") -> list:
        self._require_doc(kid, did)
        return storage.chunk_list_ext(kid, did, q, filter_)

    def chunk_update(self, kid: int, did: int, cid: int, b) -> dict:
        self._require_chunk(kid, did, cid)
        kb = self._require_kb(kid)
        qa = None
        if b.q is not None or b.a is not None:
            qa = {"q": b.q or "", "a": b.a or ""}
        updated = storage.chunk_update(cid, name=b.name, qa=qa, tags=b.tags, content=b.content, kb=kb)
        if (b.content is not None or qa is not None) and kb.get("db_type") == "pg":
            self._auto_vectorize_async(kid, chunk_id=cid)
        return updated

    def chunk_status(self, kid: int, did: int, cid: int, status: str) -> dict:
        self._require_chunk(kid, did, cid)
        if status not in ("indexed", "pending", "error", "off"):
            raise HTTPException(400, "status 仅支持 indexed / pending / error / off")
        return storage.chunk_status(cid, status)

    def chunk_revectorize(self, kid: int, did: int, cid: int) -> dict:
        self._require_chunk(kid, did, cid)
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if kb and kb.get("db_type") == "pg":
            try:
                result = self.kb_vectorize(kid, 1, cid)
                return {"chunk": storage.chunk_revectorize(cid), "vectorize": result}
            except HTTPException:
                raise
            except Exception as e:
                raise HTTPException(503, f"分块向量化失败：{type(e).__name__}: {e}")
        return storage.chunk_revectorize(cid)

    def chunk_delete(self, kid: int, did: int, cid: int) -> None:
        c = self._require_chunk(kid, did, cid)
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        try:
            storage.chunk_delete(kb, kid, did, c.get("idx") or 0, cid)
        except Exception as e:
            raise HTTPException(503, "删除分块失败（存储后端未同步）：%s" % e)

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
        chunks = storage.split_text(text, kb.get("chunk_mode") or "paragraph",
                                    kb.get("chunk_len") or 500, kb.get("overlap") or 0)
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
        created = self._insert_answer_doc(kb, kid, question, (b.reason or "").strip(), answer)
        self._auto_vectorize_async(kid)
        return created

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
        if success:
            self._auto_vectorize_async(kid)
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
        chunks = storage.split_text(text, kb.get("chunk_mode") or "paragraph",
                                    kb.get("chunk_len") or 500, kb.get("overlap") or 0)
        doc_name = question[:200] or "未命名问答"
        meta = {"source": "answer", "question": question, "reason": reason, "answer": answer}
        storage.run("UPDATE tb_kb_doc SET name=?, size=?, chunks=?, metadata=? WHERE id=? AND kb_id=?",
                    (doc_name, len(text), len(chunks), json.dumps(meta, ensure_ascii=False), old["docId"], kid))
        storage.refresh_answer_chunks(kb, kid, old["docId"], doc_name, chunks, question, answer)
        self._auto_vectorize_async(kid)
        return updated

    def _answer_hits(self, kb, q, top_k):
        """为问答做召回加固：优先采用「向量+全文+黄金问答混合检索 + Rerank 精排」，不可用时再降级二元组匹配。"""
        try:
            res = self._search_hybrid_multi([kb], q, top_k, rerank=True,
                                            rerank_model=kb.get("reranker_model") or "")
            if res.get("hits"):
                return res["hits"], res.get("backend") or "hybrid"
        except Exception:
            pass
        hits, backend = self._search_kw_one(kb, q, top_k)
        if hits:
            return hits, backend
        cleaned = re.sub(r"(请问|一下|是什么|是多少|多久|多长时间|怎么样|怎么|如何|为什么|哪些|多少|吗|呢|的|？|\?)", " ", q)
        cleaned = " ".join(cleaned.split())
        if cleaned and cleaned != q:
            hits, backend = self._search_kw_one(kb, cleaned, top_k)
            if hits:
                return hits, backend
        grams = " ".join(q[i:i + 2] for i in range(max(1, len(q) - 1)))
        if grams:
            hits, backend = self._search_kw_one(kb, grams, top_k)
        return hits, backend

    def answer(self, kid: int, q: str, top_k: int = 5, api_key: str = "", llm_model: str = "") -> dict:
        """检索 + 生成：先经混合检索与 Rerank 召回分块，再让大模型基于片段作答（带编号引用）。"""
        kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if not kb:
            raise HTTPException(404, "知识库不存在")
        question = (q or "").strip()
        if not question:
            raise HTTPException(400, "q 不能为空")
        if not llm_client.enabled(api_key, llm_model):
            raise HTTPException(400, "未选择大模型：请在页面顶栏选择 API Key 与模型后重试")
        hits, backend = self._answer_hits(kb, question, max(1, min(int(top_k or 5), 10)))
        storage.record_hits(kid, question, hits)
        if not hits:
            return {"answer": "当前知识库中没有检索到与该问题相关的内容，建议调整问法或先补充文档。",
                    "hits": [], "backend": backend, "model": llm_model, "kbId": kid,
                    "kbName": kb.get("name", ""), "cited": 0}
        blocks = []
        for i, h in enumerate(hits, 1):
            blocks.append("[%d]（文档：%s，分块 #%s）\n%s" % (
                i, h.get("doc") or "未知", (h.get("idx") or 0) + 1, (h.get("content") or "")[:1400]))
        messages = [
            {"role": "system", "content": "你是知识库问答助手。只能依据给定的检索片段回答；片段不足时明确说明缺少什么，不要编造。引用片段时用 [n] 标注来源。"},
            {"role": "user", "content": "检索片段：\n\n%s\n\n问题：%s" % ("\n\n".join(blocks), question)},
        ]
        try:
            text = llm_client.chat(messages, api_key=api_key, model=llm_model,
                                   temperature=0.2, max_tokens=1200)
        except llm_client.LlmError as e:
            raise HTTPException(503, "大模型调用失败：%s" % e)
        return {"answer": text, "hits": hits, "backend": backend, "model": llm_model,
                "kbId": kid, "kbName": kb.get("name", ""), "cited": len(hits)}

    # ===== v3 工作台增强：概览趋势 / 空间跨库资产 / 统一混合检索问答 =====
    def overview(self, days: int = 30) -> dict:
        spaces = self.space_list()
        kbs = self.kb_list(0)
        total_docs = sum(int(k.get("docCount") or 0) for k in kbs)
        total_chunks = sum(int(k.get("chunkCount") or 0) for k in kbs)
        total_bytes = sum(int(k.get("totalBytes") or 0) for k in kbs)
        trend = storage.overview_trends(days)
        return {
            "spaces": spaces,
            "kbs": kbs,
            "totalDocs": total_docs,
            "totalChunks": total_chunks,
            "totalBytes": total_bytes,
            "trend": trend,
        }

    def space_assets(self, sid: int, folder: str = "", status: str = "", q: str = "", kb_id: int = 0) -> dict:
        if not storage.one("SELECT id FROM tb_kb_space WHERE id=?", (sid,)):
            raise HTTPException(404, "空间不存在")
        return storage.space_assets_list(sid, folder=folder, status=status, q=q, kb_id=kb_id)

    def space_folders(self, sid: int, folders: list) -> list:
        if not storage.one("SELECT id FROM tb_kb_space WHERE id=?", (sid,)):
            raise HTTPException(404, "空间不存在")
        return storage.space_folders_set(sid, folders)

    def docs_deliver(self, target_kb_id: int, doc_ids: list, folder: str = "") -> dict:
        """把选定的资产文档复制/投递至目标知识库（保留正文并按目标知识库规则切分与向量化）"""
        target_kb = self._require_kb(target_kb_id)
        delivered, skipped, errors = 0, 0, []
        for raw_id in doc_ids or []:
            try:
                did = int(raw_id)
            except Exception:
                continue
            src_doc = storage.one("SELECT * FROM tb_kb_doc WHERE id=?", (did,))
            if not src_doc:
                skipped += 1
                continue
            if src_doc["kb_id"] == target_kb_id:
                if folder:
                    meta = storage.jload(src_doc.get("metadata"), {})
                    meta["folder"] = folder
                    storage.doc_metadata_set(target_kb_id, did, meta)
                skipped += 1
                continue
            src_kb = storage.one("SELECT * FROM tb_kb WHERE id=?", (src_doc["kb_id"],))
            texts = storage.doc_chunk_texts(src_kb, src_doc["kb_id"], did)
            full_text = "\n\n".join(t.strip() for t in texts if t and t.strip())
            if not full_text:
                skipped += 1
                continue
            src_meta = storage.jload(src_doc.get("metadata"), {})
            try:
                self.doc_add(
                    target_kb_id,
                    src_doc["name"],
                    full_text,
                    None,
                    filename=src_doc["name"],
                    folder=folder or str(src_meta.get("folder") or ""),
                    sens=str(src_meta.get("sens") or ""),
                )
                delivered += 1
            except Exception as e:
                errors.append(f"{src_doc['name']}: {str(e)[:80]}")
        return {"targetKbId": target_kb_id, "targetKbName": target_kb.get("name"),
                "delivered": delivered, "skipped": skipped, "errors": errors}

    def query_unified(self, b, api_key: str = "", llm_model: str = "", reranker_model: str = "") -> dict:
        """统一检索与问答入口：支持单库/按空间/全库，支持 hybrid/rag/semantic/fulltext/keyword + Rerank + 阈值 + LLM 作答"""
        t0 = time.time()
        question = (b.q or "").strip()
        if not question:
            raise HTTPException(400, "q 不能为空")
        top_k = max(1, min(int(b.top_k or 5), 200))
        mode = (b.mode or "hybrid").strip().lower()
        mode = {"ai": "rag", "sem": "semantic", "vector": "semantic", "kw": "keyword", "full": "fulltext"}.get(mode, mode)

        where, args = "", []
        if b.kb_id:
            where, args = "WHERE id=?", [b.kb_id]
        elif b.space_id:
            where, args = "WHERE space_id=?", [b.space_id]
        kbs = storage.rows(f"SELECT * FROM tb_kb {where} ORDER BY id DESC", tuple(args))
        if not kbs:
            return {"hits": [], "backend": mode, "latencyMs": 0, "degraded": False, "degradeNote": "",
                    "answer": "", "model": llm_model, "cited": 0}

        rr_model = reranker_model or (kbs[0].get("reranker_model") if len(kbs) == 1 else "") or ""
        degraded = False
        degrade_note = ""

        if mode in ("hybrid", "rag"):
            res = self._search_hybrid_multi(
                kbs, question, top_k=top_k, rerank=bool(b.rerank),
                rerank_model=rr_model, score_threshold=float(b.score_threshold or 0.0),
            )
            hits = res["hits"]
            backend = res["backend"]
            degraded = bool(res.get("degraded"))
            degrade_note = res.get("degradeNote") or ""
            if len(kbs) == 1 and _needs_current_law_expansion(question, kbs[0].get("name") or ""):
                try:
                    sem_exp = self.semantic_search(kbs[0]["id"], question, top_k)
                    if "+current-law" in (sem_exp.get("backend") or ""):
                        extra = [h for h in sem_exp.get("hits", []) if "现行法" in str(h.get("meta") or "")]
                        if extra:
                            hits = (extra[:2] + hits)[:top_k]
                            backend += "+current-law"
                except Exception:
                    pass
        elif mode == "semantic":
            cand_k = max(top_k * 3, 15) if b.rerank else top_k
            res = self._search_sem_multi(kbs, question, cand_k)
            hits = res["hits"]
            backend = res["backend"]
            if b.rerank and len(hits) > 1:
                hits, rr_ok, rr_note = self._rerank_hits(question, hits, top_k, rr_model)
                if rr_ok:
                    backend += "+rerank"
                elif rr_note:
                    degrade_note = rr_note
            if b.score_threshold and b.score_threshold > 0:
                hits = [h for h in hits if float(h.get("score") or 0) >= float(b.score_threshold)]
            hits = hits[:top_k]
        elif mode == "keyword":
            scored = []
            for kb in kbs:
                try:
                    if kb.get("kb_type") in ("golden_answer", "qa", "faq"):
                        for gh in self._search_golden_kw(kb, question, top_k):
                            gh.update(self._kb_meta(kb))
                            scored.append(gh)
                    r = self.keyword_search(kb["id"], question, top_k)
                    for h in r.get("hits") or []:
                        h.update(self._kb_meta(kb))
                        scored.append(h)
                except Exception:
                    continue
            scored.sort(key=lambda x: -float(x.get("score") or 0))
            hits = scored[:top_k]
            backend = "keyword"
            if b.rerank and len(hits) > 1:
                hits, rr_ok, _ = self._rerank_hits(question, hits, top_k, rr_model)
                if rr_ok:
                    backend += "+rerank"
        else:
            # fulltext
            res = self._search_kw_multi(kbs, question, max(top_k * 2, 10) if b.rerank else top_k)
            hits = res["hits"]
            backend = res["backend"]
            if b.rerank and len(hits) > 1:
                hits, rr_ok, _ = self._rerank_hits(question, hits, top_k, rr_model)
                if rr_ok:
                    backend += "+rerank"
            hits = hits[:top_k]

        # 记录命中日志
        by_kb = {}
        for h in hits:
            by_kb.setdefault(h.get("kbId") or (kbs[0]["id"] if len(kbs) == 1 else 0), []).append(h)
        for kbid, hs in by_kb.items():
            if kbid:
                storage.record_hits(kbid, question, hs)

        latency_ms = int((time.time() - t0) * 1000)
        answer_text = ""
        answer_err = ""
        if b.with_answer:
            if not hits:
                answer_text = "当前选定范围内未检索到与该问题直接相关的条款或知识分块，建议放宽检索范围、调低阈值或补充相关文档。"
            elif not llm_client.enabled(api_key, llm_model):
                answer_err = "未选择 API Key 或大模型，已在上方顶栏选择后即可生成 AI 综述（以下为检索召回原文）。"
            else:
                blocks = []
                for i, h in enumerate(hits[:8], 1):
                    kb_prefix = f"{h.get('kbName')} / " if h.get("kbName") else ""
                    blocks.append("[%d]（来源：%s%s，分块 #%s）\n%s" % (
                        i, kb_prefix, h.get("doc") or "未知文档",
                        int(h.get("idx") or 0) + 1, (h.get("content") or "")[:1400],
                    ))
                messages = [
                    {"role": "system", "content": "你是严谨的企业级知识库问答助手。请严格依据给定的检索片段作答，条理清晰；引用事实时用 [n] 标注对应片段编号；片段未覆盖的部分明确说明，禁止编造。"},
                    {"role": "user", "content": "检索片段：\n\n%s\n\n问题：%s" % ("\n\n".join(blocks), question)},
                ]
                try:
                    answer_text = llm_client.chat(messages, api_key=api_key, model=llm_model,
                                                  temperature=0.2, max_tokens=1200)
                except Exception as e:
                    answer_err = f"大模型生成失败：{e}"

        return {
            "hits": hits,
            "total": len(hits),
            "backend": backend,
            "latencyMs": latency_ms,
            "degraded": degraded,
            "degradeNote": degrade_note,
            "answer": answer_text,
            "answerError": answer_err,
            "model": llm_model,
            "cited": min(len(hits), 8) if answer_text else 0,
        }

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

    def legal_ingest(self, scope: str = "cn", db_type: str = "pg", progress=None) -> dict:
        """抓取法律正文并分层入库，返回统计与逐条结果"""
        from app.service import legal_ingest as ing

        # ===== 婚姻法大全：独立空间，不复用金融法规空间 =====
        if scope in ("marriage", "marriage_all"):
            return self._marriage_ingest(db_type, progress)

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
        r = ing.ingest_all(docs, db_type, progress=progress)
        r["failed"] = failed + list(r.get("failed") or [])
        return r

    def legal_ingest_async(self, scope: str = "cn", db_type: str = "pg") -> dict:
        """异步版：立即返回 taskId，抓取与入库在后台线程执行"""
        from app.service import task_registry as tasks

        def work(tid):
            def progress(done, total, label):
                tasks.update(tid, done=done, total=total, label=label, stage="抓取并入库")
            tasks.update(tid, stage="抓取法条", label="正在抓取来源")
            return self.legal_ingest(scope, db_type, progress)

        tid = tasks.run_async("legal_ingest", work, stage="抓取法条")
        return {"taskId": tid, "status": "running"}

    def legal_task(self, tid: str) -> dict:
        from app.service import task_registry as tasks
        t = tasks.get(tid)
        if not t:
            raise HTTPException(404, "任务不存在或已过期")
        return t

    def _marriage_ingest(self, db_type: str = "pg", progress=None) -> dict:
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
        r = ing.ingest_all(docs, db_type, space_id=space_id, domain_tag="婚姻法大全", progress=progress)
        r["failed"] = failed + list(r.get("failed") or [])
        r["vectorCount"] = sum(x.get("vectors", 0) for x in r.get("results") or [])
        return r
