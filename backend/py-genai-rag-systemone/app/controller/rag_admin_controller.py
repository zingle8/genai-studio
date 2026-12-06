# -*- coding: utf-8 -*-
"""RAG 管理 API（38109 增量路由）：检索管道配置 / 索引统计 / 检索测试（联动 kb 38106 与 reranker 38104）"""
import os, time, sys, httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import Optional

KB_BASE = os.environ.get("KB_BASE", "http://localhost:38126")
RR_BASE = os.environ.get("RR_BASE", "http://localhost:38104")
EM_BASE = os.environ.get("EM_BASE", "http://localhost:38103")
GRAPH_BASE = os.environ.get("GRAPH_BASE", "http://localhost:38137")
ONTO_BASE = os.environ.get("ONTO_BASE", "http://localhost:38105")

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../py-genai-pg')))
from mysql_adapter import mysql_dsn, connect, rows as my_rows, one as my_one, run as my_run, execute_script

DSN = mysql_dsn('genai_rag')


def _conn():
    import pymysql
    cfg = dict(DSN); cfg['cursorclass'] = pymysql.cursors.DictCursor
    return pymysql.connect(**cfg)


def init_db():
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_rag_pipeline(
          id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(512) NOT NULL,
          kb_id INT DEFAULT 0, kb_name VARCHAR(512) DEFAULT '',
          strategy VARCHAR(32) DEFAULT 'keyword',
          embed_model VARCHAR(128) DEFAULT 'bge-m3', rerank_model VARCHAR(128) DEFAULT 'bge-reranker-v2-m3',
          rerank_on INT DEFAULT 0, top_k INT DEFAULT 5, chunk_size INT DEFAULT 500,
          created_at DATETIME DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_rag_eval(
          id INT AUTO_INCREMENT PRIMARY KEY, run_id VARCHAR(128) NOT NULL,
          source_type VARCHAR(32) DEFAULT 'kb', source_id INT, source_name VARCHAR(512) DEFAULT '',
          q TEXT NOT NULL, expect TEXT, top_k INT DEFAULT 5,
          hit INT DEFAULT 0, rank INT DEFAULT 0, score DOUBLE DEFAULT 0,
          latency_ms INT DEFAULT 0,
          created_at DATETIME DEFAULT CURRENT_TIMESTAMP);
        """)


def rows(sql, args=()):
    return my_rows(DSN, sql, args)


def run(sql, args=()):
    return my_run(DSN, sql, args)


def one(sql, args=()):
    return my_one(DSN, sql, args)


init_db()


def _query_terms(q: str) -> list:
    """把自然语言查询切成可匹配的关键词。

    纯标点切分对「谁与孙悟空是师徒关系？」这类整句无效（整串作为一个 term 永远匹配不上），
    因此在标点切分之外，额外抽取中文 2~4 字 n-gram 与英文/数字单词，
    保证「孙悟空」「师徒」等实体/关系词能独立参与匹配。
    """
    import re as _re
    q = (q or "").strip()
    if not q:
        return []
    terms = []
    seen = set()

    def _add(t):
        t = (t or "").strip().lower()
        if len(t) >= 1 and t not in seen:
            seen.add(t)
            terms.append(t)

    # 1) 标点切分（保留原始短语，如 "Customer" / "怎么请假"）
    for x in _re.split(r"[\s，。,、;；:：!！?？()（）\[\]「」【】]+", q):
        if x:
            _add(x)
    # 2) 中文连续片段的 n-gram（覆盖整句中的实体名 / 关系词）
    for seg in _re.findall(r"[\u4e00-\u9fff]{2,}", q):
        for n in (2, 3, 4):
            if len(seg) < n:
                continue
            for i in range(len(seg) - n + 1):
                _add(seg[i:i + n])
    # 3) 英文 / 数字词
    for x in _re.findall(r"[A-Za-z][A-Za-z0-9_]*|\d+", q):
        _add(x)
    return terms


# 历史法规 → 现行法兜底：旧《婚姻法》已被《民法典》婚姻家庭编取代，
# 涉及协议离婚/冷静期等现行制度的问题需要补充同法域现行法召回。
CURRENT_LAW_TRIGGERS = ("冷静期", "离婚登记", "协议离婚", "撤回离婚登记", "离婚证", "婚姻家庭编")


def _needs_current_law_expansion(q: str, kb_name: str) -> bool:
    if not kb_name or "民法典" in kb_name or "婚姻家庭编" in kb_name:
        return False
    if "婚姻法" not in kb_name:
        return False
    return any(t in (q or "") for t in CURRENT_LAW_TRIGGERS)


SEARCH_MODES = ("fulltext", "semantic", "rag", "keyword")
SEM_MAX_ITEMS = 500


def _normalize_mode(mode):
    m = (mode or "rag").strip().lower()
    return {"full": "fulltext", "kw": "keyword", "sem": "semantic", "ai": "rag"}.get(m, m)


def _norm_vec(v):
    vals = [float(x) for x in (v or [])]
    n = sum(x * x for x in vals) ** 0.5
    return [x / n for x in vals] if n else [0.0] * len(vals)


async def _semantic_rank(cli, q, items, text_of, hit_of, top_k, model="bge-m3"):
    """对任意候选集合做 embedding 余弦排序（供 graph / onto 语义模式复用）。"""
    if not items:
        return []
    texts = [q] + [(text_of(x) or "")[:512] for x in items]
    try:
        r = await cli.post(EM_BASE + "/v1/embeddings",
                           json={"input": texts, "model": model})
        if r.status_code != 200:
            raise RuntimeError(r.text[:120])
        vecs = [d["embedding"] for d in r.json()["data"]]
    except Exception as e:
        raise HTTPException(503, f"语义检索不可用（embedding 服务）：{e}")
    qv = _norm_vec(vecs[0])
    scored = []
    for item, v in zip(items, vecs[1:]):
        vv = _norm_vec(v)
        cos = sum(a * b for a, b in zip(qv, vv))
        scored.append(hit_of(item, round(cos, 4)))
    scored.sort(key=lambda h: -h["score"])
    return scored[:top_k]


class PipelineIn(BaseModel):
    name: str
    kb_id: int = 0
    kb_name: str = ""
    strategy: str = "keyword"
    embed_model: str = "bge-m3"
    rerank_model: str = "bge-reranker-v2-m3"
    rerank_on: bool = False
    top_k: int = 5
    chunk_size: int = 500


class QueryIn(BaseModel):
    source_type: str = "kb"          # kb | graph | onto
    source_id: int
    q: str
    top_k: int = 5
    mode: str = "rag"                # fulltext | semantic | rag | keyword


class EvalCase(BaseModel):
    q: str
    expect: str = ""                 # 期望关键词（空则仅要求有结果）


class EvalIn(BaseModel):
    source_type: str = "kb"
    source_id: int
    source_name: str = ""
    top_k: int = 5
    cases: list  # [{q, expect}]


async def _svc_ok(base):
    try:
        async with httpx.AsyncClient(timeout=2) as cli:
            r = await cli.get(base + "/health")
            return r.status_code == 200
    except Exception:
        return False


def create_router():
    r = APIRouter()

    @r.get("/api/rag/pipelines")
    async def list_pipelines():
        return {"code": 0, "data": rows("SELECT * FROM tb_rag_pipeline ORDER BY id DESC")}

    @r.post("/api/rag/pipelines")
    async def create_pipeline(b: PipelineIn):
        if not b.name.strip():
            raise HTTPException(400, "name 不能为空")
        nid = run("INSERT INTO tb_rag_pipeline(name, kb_id, kb_name, strategy, embed_model, rerank_model, rerank_on, top_k, chunk_size) "
                  "VALUES(?,?,?,?,?,?,?,?,?)",
                  (b.name.strip(), b.kb_id, b.kb_name, b.strategy, b.embed_model, b.rerank_model,
                   1 if b.rerank_on else 0, b.top_k, b.chunk_size))
        return {"code": 0, "data": one("SELECT * FROM tb_rag_pipeline WHERE id=?", (nid,))}

    @r.put("/api/rag/pipelines/{pid}")
    async def update_pipeline(pid: int, b: PipelineIn):
        if not one("SELECT id FROM tb_rag_pipeline WHERE id=?", (pid,)):
            raise HTTPException(404, "管道不存在")
        run("UPDATE tb_rag_pipeline SET name=?, kb_id=?, kb_name=?, strategy=?, embed_model=?, rerank_model=?, rerank_on=?, top_k=?, chunk_size=? WHERE id=?",
            (b.name.strip(), b.kb_id, b.kb_name, b.strategy, b.embed_model, b.rerank_model,
             1 if b.rerank_on else 0, b.top_k, b.chunk_size, pid))
        return {"code": 0, "data": one("SELECT * FROM tb_rag_pipeline WHERE id=?", (pid,))}

    @r.delete("/api/rag/pipelines/{pid}")
    async def delete_pipeline(pid: int):
        run("DELETE FROM tb_rag_pipeline WHERE id=?", (pid,))
        return {"code": 0, "data": "deleted"}

    @r.get("/api/rag/stats")
    async def stats():
        """索引统计：知识库列表 + 依赖服务健康"""
        kbs, kb_ok, em_ok, rr_ok = [], False, False, False
        async with httpx.AsyncClient(timeout=3) as cli:
            async def healthy(url, is_kb=False):
                # 每个服务独立判活：某个服务不可达不能连带把其他服务也判红
                try:
                    r = await cli.get(url)
                    if r.status_code != 200:
                        return False, None
                    body = r.json()
                    if is_kb:
                        return body.get("code") == 0, body.get("data") or []
                    return body.get("status") != "degraded", None
                except Exception:
                    return False, None
            kb_ok, kbs = await healthy(KB_BASE + "/api/kb/list", True)
            em_ok, _ = await healthy(EM_BASE + "/health")
            rr_ok, _ = await healthy(RR_BASE + "/health")
        return {"code": 0, "data": {
            "kbs": [{"id": k["id"], "name": k["name"], "docCount": k.get("docCount", 0),
                     "chunkCount": k.get("chunkCount", 0)} for k in kbs],
            "services": {"knowledgebase(38126)": kb_ok, "embedding(38103)": em_ok,
                         "reranker(38104)": rr_ok, "systemone(38109)": True},
            "totalChunks": sum(k.get("chunkCount", 0) for k in kbs)}}

    @r.post("/api/rag/test")
    async def test_retrieve(pid: int, q: str):
        """检索测试：按管道配置执行——keyword 走 kb 检索；rerank_on 且 reranker 在线则尝试重排"""
        p = one("SELECT * FROM tb_rag_pipeline WHERE id=?", (pid,))
        if not p:
            raise HTTPException(404, "管道不存在")
        t0 = time.time()
        if not p["kb_id"]:
            raise HTTPException(400, "管道未绑定知识库")
        hits, reranked, note = [], False, ""
        try:
            async with httpx.AsyncClient(timeout=5) as cli:
                res = await cli.get(f"{KB_BASE}/api/kb/{p['kb_id']}/search", params={"q": q, "top_k": p["top_k"]})
                hits = res.json().get("data", []) if res.status_code == 200 else []
            if p["rerank_on"]:
                if await _svc_ok(RR_BASE):
                    note = "reranker 在线，可执行重排"
                else:
                    note = "reranker(38104) 未运行，重排降级跳过"
        except Exception as e:
            note = "检索链路异常: " + str(e)
        return {"code": 0, "data": {"pipeline": p["name"], "strategy": p["strategy"], "topK": p["top_k"],
                                    "hits": hits, "hitCount": len(hits), "rerankOn": bool(p["rerank_on"]),
                                    "reranked": reranked, "note": note, "costMs": int((time.time() - t0) * 1000)}}

    @r.get("/api/rag/kbs")
    async def kbs_for_bind():
        """供管道绑定下拉：kb 列表"""
        try:
            async with httpx.AsyncClient(timeout=3) as cli:
                res = await cli.get(KB_BASE + "/api/kb/list")
                return {"code": 0, "data": res.json().get("data", [])}
        except Exception:
            return {"code": 0, "data": []}

    # ===== RAG 查询（多源：知识库 / 知识图谱 / 本体图谱） =====
    @r.get("/api/rag/sources")
    async def rag_sources():
        """三类知识源实例列表：kb / graph / onto"""
        out = {"kb": [], "graph": [], "onto": []}
        try:
            async with httpx.AsyncClient(timeout=5) as cli:
                res = await cli.get(KB_BASE + "/api/kb/list")
                if res.status_code == 200:
                    out["kb"] = [{"id": x["id"], "name": x["name"], "chunkCount": x.get("chunkCount", 0),
                                  "meta": (x.get("db_type") or "") + "/" + (x.get("kb_type") or "")}
                                 for x in res.json().get("data", [])]
                res = await cli.get(GRAPH_BASE + "/api/graphs")
                if res.status_code == 200:
                    out["graph"] = [{"id": x["id"], "name": x["name"], "chunkCount": x.get("nodeCount", 0),
                                     "meta": x.get("db_type") or ""} for x in res.json().get("data", [])]
                res = await cli.get(ONTO_BASE + "/api/onto/ontologies")
                if res.status_code == 200:
                    items = res.json().get("data", [])
                    if isinstance(items, dict):
                        items = items.get("data", items.get("list", []))
                    out["onto"] = [{"id": x.get("id"), "name": x.get("name"),
                                    "chunkCount": x.get("classCount", 0), "meta": "ontology"}
                                   for x in items if isinstance(x, dict)]
        except Exception:
            pass
        return {"code": 0, "data": out}

    @r.post("/api/rag/query")
    async def rag_query(b: QueryIn, request: Request):
        """统一查询：kb / graph / onto 均支持 fulltext / semantic / rag / keyword 四种模式。"""
        import re as _re, json as _json
        if not b.q.strip():
            raise HTTPException(400, "q 不能为空")
        mode = _normalize_mode(b.mode)
        if mode not in SEARCH_MODES:
            raise HTTPException(400, f"mode 仅支持 {', '.join(SEARCH_MODES)}")
        terms = _query_terms(b.q)
        # 下游 KB/图谱/本体服务都开了鉴权，这里把调用方的 Authorization 透传下去，
        # 否则 RAG 作为中间层会被下游以 401 拒绝。
        fwd = {}
        auth = request.headers.get("authorization")
        if auth:
            fwd["Authorization"] = auth
        try:
            async with httpx.AsyncClient(timeout=60, headers=fwd) as cli:
                if b.source_type == "kb":
                    kb_name, space_id = "", 0
                    try:
                        dres = await cli.get(f"{KB_BASE}/api/kb/v2/{b.source_id}")
                        if dres.status_code == 200:
                            d = dres.json().get("data") or {}
                            kb_name, space_id = d.get("name", ""), d.get("space_id", 0)
                    except Exception:
                        pass

                    def _to_hits(items, prefix=""):
                        return [{"title": h.get("doc") or h.get("title") or "",
                                 "content": h.get("content", ""),
                                 "score": h.get("score", 0),
                                 "meta": h.get("meta") or f"{prefix}chunk #{h.get('idx', '?')}"}
                                for h in items]

                    async def _fetch(path):
                        res = await cli.get(path, params={"q": b.q, "top_k": b.top_k})
                        if res.status_code != 200:
                            raise RuntimeError(res.text[:120])
                        j = res.json()
                        return j.get("data") or [], j.get("backend") or "kb"

                    semantic_ok = False
                    if mode == "rag":
                        # RAG：语义优先，向量服务异常时降级为全文；现行法问题补充同法域《民法典》
                        try:
                            raw_hits, backend = await _fetch(
                                f"{KB_BASE}/api/kb/v2/{b.source_id}/semantic_search")
                            semantic_ok = True
                        except Exception:
                            raw_hits, backend = await _fetch(
                                f"{KB_BASE}/api/kb/v2/{b.source_id}/search")
                    elif mode == "semantic":
                        raw_hits, backend = await _fetch(
                            f"{KB_BASE}/api/kb/v2/{b.source_id}/semantic_search")
                    elif mode == "fulltext":
                        raw_hits, backend = await _fetch(
                            f"{KB_BASE}/api/kb/v2/{b.source_id}/search")
                    else:
                        try:
                            raw_hits, backend = await _fetch(
                                f"{KB_BASE}/api/kb/v2/{b.source_id}/keyword_search")
                        except Exception:
                            raw_hits, backend = await _fetch(
                                f"{KB_BASE}/api/kb/v2/{b.source_id}/search")
                            backend = "keyword-fallback:" + backend

                    hits = _to_hits(raw_hits)
                    if (mode == "rag" and semantic_ok and "+current-law" not in backend
                            and _needs_current_law_expansion(b.q, kb_name)):
                        try:
                            lres = await cli.get(f"{KB_BASE}/api/kb/v2/list", params={"space_id": space_id})
                            siblings = lres.json().get("data", []) if lres.status_code == 200 else []
                        except Exception:
                            siblings = []
                        jurisdiction = kb_name.split("_", 1)[0]
                        targets = [s for s in siblings
                                   if s.get("id") != b.source_id
                                   and s.get("name", "").startswith(jurisdiction + "_")
                                   and ("民法典" in s.get("name", "") or "婚姻家庭编" in s.get("name", ""))][:2]
                        extra = []
                        for s in targets:
                            try:
                                xres = await cli.get(f"{KB_BASE}/api/kb/v2/{s['id']}/semantic_search",
                                                     params={"q": b.q, "top_k": b.top_k})
                                if xres.status_code != 200:
                                    continue
                                extra.extend(_to_hits(xres.json().get("data") or [],
                                                      f"现行法·{s['name']} / "))
                            except Exception:
                                continue
                        if extra:
                            extra.sort(key=lambda h: -h["score"])
                            hits = extra[:b.top_k] + hits
                            backend += "+current-law"

                    return {"code": 0, "data": {"backend": backend, "hits": hits[:b.top_k]}}
                if b.source_type == "graph":
                    async def _graph_list(path, key):
                        out = []
                        for params in ({"page": 1, "size": 500, "q": b.q},
                                       {"page": 1, "size": 500}):
                            r = await cli.get(path, params=params)
                            d = r.json().get("data")
                            items = d.get(key, []) if isinstance(d, dict) else (d or [])
                            items = [x for x in items if isinstance(x, dict)]
                            out.extend(items)
                            if len(items) >= 50:
                                break
                        seen, uniq = set(), []
                        for x in out:
                            k = x.get("id")
                            if k in seen:
                                continue
                            seen.add(k)
                            uniq.append(x)
                        return uniq

                    nodes = await _graph_list(f"{GRAPH_BASE}/api/graphs/{b.source_id}/nodes", "nodes")
                    edges = await _graph_list(f"{GRAPH_BASE}/api/graphs/{b.source_id}/edges", "edges")
                    nm = {n["id"]: n.get("name", "?") for n in nodes}
                    ql = (b.q or "").lower()

                    def _node_content(n):
                        rels = [e for e in edges
                                if e.get("source_id") == n.get("id") or e.get("target_id") == n.get("id")][: 8]
                        return "\n".join(f"{nm.get(e.get('source_id'), '?')} -[{e.get('rel_type')}]-> "
                                         f"{nm.get(e.get('target_id'), '?')}" for e in rels) or "（无关系边）"

                    hits = []
                    if mode in ("keyword", "rag"):
                        for n in nodes:
                            name = str(n.get("name") or "")
                            blob = _json.dumps(n, ensure_ascii=False).lower()
                            hit_name = name.strip().lower() in ql
                            hit_kw = any(t in blob for t in terms)
                            if not (hit_name or hit_kw):
                                continue
                            hits.append({"title": name, "content": _node_content(n),
                                         "score": 1.0 if hit_name else 0.8,
                                         "meta": f"graph node #{n['id']}"})
                        for e in edges:
                            rt = str(e.get("rel_type") or "")
                            if not rt or rt.strip().lower() not in ql:
                                continue
                            src, tgt = nm.get(e.get("source_id"), "?"), nm.get(e.get("target_id"), "?")
                            hits.append({"title": f"{src} -[{rt}]-> {tgt}",
                                         "content": _json.dumps(e.get("props") or {}, ensure_ascii=False),
                                         "score": 0.9, "meta": f"graph relation #{e.get('id')}"})
                    elif mode == "fulltext":
                        for n in nodes:
                            blob = _json.dumps(n, ensure_ascii=False).lower()
                            score = sum(blob.count(t) for t in terms)
                            if score:
                                hits.append({"title": str(n.get("name") or "?"), "content": _node_content(n),
                                             "score": round(score, 4), "meta": f"graph node #{n['id']}"})
                        for e in edges:
                            blob = _json.dumps(e, ensure_ascii=False).lower()
                            score = sum(blob.count(t) for t in terms)
                            if score:
                                src, tgt = nm.get(e.get("source_id"), "?"), nm.get(e.get("target_id"), "?")
                                hits.append({"title": f"{src} -[{e.get('rel_type')}]-> {tgt}",
                                             "content": _json.dumps(e.get("props") or {}, ensure_ascii=False),
                                             "score": round(score, 4), "meta": f"graph relation #{e.get('id')}"})
                    else:
                        candidates = nodes[:SEM_MAX_ITEMS]
                        hits = await _semantic_rank(
                            cli, b.q, candidates,
                            lambda n: str(n.get("name") or "") + " " + _json.dumps(n.get("props") or {}, ensure_ascii=False),
                            lambda n, s: {"title": str(n.get("name") or "?"), "content": _node_content(n),
                                          "score": s, "meta": f"semantic · graph node #{n['id']}"},
                            b.top_k)
                    hits.sort(key=lambda h: -h["score"])
                    return {"code": 0, "data": {"backend": f"graph-{mode}", "hits": hits[: b.top_k]}}
                if b.source_type == "onto":
                    res = await cli.get(f"{ONTO_BASE}/api/onto/{b.source_id}/full",
                                        params={"limit": SEM_MAX_ITEMS})
                    data = res.json().get("data") or {}
                    classes = data.get("classes", [])
                    rels = data.get("rels") or data.get("relations") or []
                    ql = (b.q or "").lower()
                    hits = []
                    if mode in ("keyword", "rag"):
                        for c in classes:
                            name = str(c.get("name") or "")
                            desc = (c.get("comment") or "") + (c.get("description") or "")
                            blob = (name + " " + desc).lower()
                            hit_name = name.strip().lower() in ql
                            hit_kw = any(t in blob for t in terms)
                            if not (hit_name or hit_kw):
                                continue
                            hits.append({"title": name, "content": desc or "（无描述）",
                                         "score": 1.0 if hit_name else 0.8,
                                         "meta": f"onto class #{c.get('id')}"})
                        for rel in rels:
                            rt = str(rel.get("name") or "")
                            if not rt or rt.strip().lower() not in ql:
                                continue
                            hits.append({"title": rt, "content": rel.get("comment") or "（无描述）",
                                         "score": 0.9, "meta": f"onto relation #{rel.get('id')}"})
                    elif mode == "fulltext":
                        for c in classes:
                            blob = _json.dumps(c, ensure_ascii=False).lower()
                            score = sum(blob.count(t) for t in terms)
                            if score:
                                hits.append({"title": str(c.get("name") or "?"),
                                             "content": (c.get("comment") or c.get("description") or "（无描述）"),
                                             "score": round(score, 4), "meta": f"onto class #{c.get('id')}"})
                        for rel in rels:
                            blob = _json.dumps(rel, ensure_ascii=False).lower()
                            score = sum(blob.count(t) for t in terms)
                            if score:
                                hits.append({"title": str(rel.get("name") or "?"),
                                             "content": rel.get("comment") or "（无描述）",
                                             "score": round(score, 4), "meta": f"onto relation #{rel.get('id')}"})
                    else:
                        hits = await _semantic_rank(
                            cli, b.q, classes,
                            lambda c: str(c.get("name") or "") + " " + str(c.get("comment") or "")
                                      + " " + str(c.get("description") or ""),
                            lambda c, s: {"title": str(c.get("name") or "?"),
                                          "content": c.get("comment") or c.get("description") or "（无描述）",
                                          "score": s, "meta": f"semantic · onto class #{c.get('id')}"},
                            b.top_k)
                    hits.sort(key=lambda h: -h["score"])
                    return {"code": 0, "data": {"backend": f"ontology-{mode}", "hits": hits[: b.top_k]}}
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(400, f"查询失败：{str(e)[:160]}")
        raise HTTPException(400, f"未知源类型 {b.source_type}（kb / graph / onto）")

    # ===== RAG 评估（测试集检索 → hit@k / MRR / 平均分 / 时延，结果落库留痕） =====
    @r.post("/api/rag/evaluate")
    async def rag_evaluate(b: EvalIn):
        import uuid as _uuid
        if not b.cases:
            raise HTTPException(400, "cases 不能为空")
        rid = _uuid.uuid4().hex[:10]
        details = []
        try:
            async with httpx.AsyncClient(timeout=10) as cli:
                for cse in b.cases:
                    q = cse.get("q") if isinstance(cse, dict) else cse.q
                    expect = (cse.get("expect") or "") if isinstance(cse, dict) else (cse.expect or "")
                    if not (q or "").strip():
                        continue
                    ts = time.time()
                    res = await cli.get(f"{KB_BASE}/api/kb/{b.source_id}/search",
                                        params={"q": q, "top_k": b.top_k})
                    latency = int((time.time() - ts) * 1000)
                    hits = res.json().get("data", []) if res.status_code == 200 else []
                    expect = (expect or "").strip()
                    rank = 0
                    if expect:
                        for i, h in enumerate(hits, 1):
                            blob = (h.get("content", "") + h.get("doc", "")).lower()
                            if expect.lower() in blob:
                                rank = i
                                break
                    hit = (rank > 0) if expect else bool(hits)
                    score = hits[0].get("score", 0) if hits else 0
                    run("INSERT INTO tb_rag_eval(run_id, source_type, source_id, source_name, q, expect, top_k, hit, rank, score, latency_ms) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (rid, b.source_type, b.source_id, b.source_name, q, expect, b.top_k,
                         1 if hit else 0, rank, score, latency))
                    details.append({"q": q, "expect": expect, "hit": hit, "rank": rank,
                                    "score": score, "latencyMs": latency,
                                    "topContent": (hits[0].get("content", "")[:120] if hits else "")})
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(400, f"评估执行失败：{str(e)[:160]}")
        n = len(details) or 1
        summary = {"cases": len(details),
                   "hitRate": round(sum(1 for d in details if d["hit"]) / n, 3),
                   "mrr": round(sum(1 / d["rank"] for d in details if d["rank"] > 0) / n, 3),
                   "avgScore": round(sum(d["score"] for d in details) / n, 2),
                   "avgLatencyMs": round(sum(d["latencyMs"] for d in details) / n)}
        return {"code": 0, "data": {"runId": rid, "summary": summary, "details": details}}

    @r.get("/api/rag/evals")
    async def rag_eval_history(limit: int = 30):
        rows_ = rows("SELECT * FROM tb_rag_eval ORDER BY id DESC LIMIT ?", (limit,))
        runs = {}
        for x in rows_:
            g = runs.setdefault(x["run_id"], {"runId": x["run_id"], "sourceType": x["source_type"],
                                              "sourceId": x["source_id"], "sourceName": x["source_name"],
                                              "createdAt": x["created_at"], "cases": 0, "hits": 0,
                                              "avgLatencyMs": 0, "mrr": 0.0})
            g["cases"] += 1
            g["hits"] += 1 if x["hit"] else 0
            g["avgLatencyMs"] += x["latency_ms"]
            g["mrr"] += (1 / x["rank"]) if x["rank"] else 0
        for g in runs.values():
            g["hitRate"] = round(g["hits"] / max(1, g["cases"]), 3)
            g["mrr"] = round(g["mrr"] / max(1, g["cases"]), 3)
            g["avgLatencyMs"] = round(g["avgLatencyMs"] / max(1, g["cases"]))
        return {"code": 0, "data": list(runs.values())}

    return r
