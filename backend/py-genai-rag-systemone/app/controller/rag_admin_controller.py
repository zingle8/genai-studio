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
        CREATE TABLE IF NOT EXISTS tb_rag_eval_set(
          id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(256) NOT NULL,
          kb_id INT DEFAULT 0, kb_name VARCHAR(512) DEFAULT '',
          mode VARCHAR(32) DEFAULT 'hybrid', top_k INT DEFAULT 5,
          cases_json MEDIUMTEXT,
          last_run_id VARCHAR(128) DEFAULT '', last_pass_rate DOUBLE DEFAULT 0,
          last_mrr DOUBLE DEFAULT 0, last_run_at DATETIME DEFAULT NULL,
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


SEARCH_MODES = ("hybrid", "fulltext", "semantic", "rag", "keyword")
SEM_MAX_ITEMS = 500


def _normalize_mode(mode):
    m = (mode or "rag").strip().lower()
    return {"full": "fulltext", "kw": "keyword", "sem": "semantic", "vector": "semantic", "ai": "rag"}.get(m, m)


async def _rerank_docs(cli, q: str, hits: list, top_k: int, model: str = "bge-reranker-v2-m3"):
    """调用 38104 /v1/rerank 执行真实 Cross-Encoder 重排；服务未就绪时优雅回退。"""
    if not hits or len(hits) <= 1:
        return hits[:top_k], False, ""
    docs = [f"[{h.get('title') or h.get('doc') or ''}] {h.get('content') or ''}"[:1200] for h in hits]
    try:
        r = await cli.post(
            RR_BASE.rstrip("/") + "/v1/rerank",
            json={"query": q, "documents": docs, "model": model or "bge-reranker-v2-m3",
                  "top_n": min(len(docs), max(top_k, 1)), "normalize": True},
            timeout=8,
        )
        if r.status_code != 200:
            return hits[:top_k], False, f"reranker({r.status_code}) 未生效，保留粗排"
        res = (r.json() or {}).get("results") or []
        if not res:
            return hits[:top_k], False, ""
        out = []
        for it in res:
            idx = int(it.get("index", -1))
            if 0 <= idx < len(hits):
                item = dict(hits[idx])
                rr_s = float(it.get("relevance_score", 0.0))
                item["rerankScore"] = round(rr_s, 4)
                item["score"] = round(0.75 * rr_s + 0.25 * min(1.0, float(item.get("score") or 0)), 4)
                out.append(item)
        out.sort(key=lambda x: -float(x.get("score") or 0))
        return out[:top_k], True, "已完成 Cross-Encoder 重排"
    except Exception:
        return hits[:top_k], False, "reranker(38104) 未运行，重排降级跳过"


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
    source_id: int = 0
    source_name: str = ""
    eval_set_id: int = 0
    mode: str = "hybrid"
    top_k: int = 5
    cases: list = []  # [{q, expect}]


class EvalSetIn(BaseModel):
    name: str
    kb_id: int = 0
    kb_name: str = ""
    mode: str = "hybrid"
    top_k: int = 5
    cases: list = []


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
    async def test_retrieve(pid: int, q: str, request: Request):
        """检索测试：按管道配置执行——支持 keyword / semantic / hybrid；rerank_on 时真实调用 38104 重排"""
        p = one("SELECT * FROM tb_rag_pipeline WHERE id=?", (pid,))
        if not p:
            raise HTTPException(404, "管道不存在")
        t0 = time.time()
        if not p["kb_id"]:
            raise HTTPException(400, "管道未绑定知识库")
        fwd = {}
        if request.headers.get("authorization"):
            fwd["Authorization"] = request.headers["authorization"]
        hits, reranked, note = [], False, ""
        strat = (p.get("strategy") or "keyword").lower()
        cand_k = max(int(p["top_k"] or 5) * 3, 15) if p["rerank_on"] else int(p["top_k"] or 5)
        try:
            async with httpx.AsyncClient(timeout=15, headers=fwd) as cli:
                qres = await cli.post(
                    f"{KB_BASE}/api/kb/v2/query",
                    json={"kb_id": p["kb_id"], "q": q, "mode": strat, "top_k": cand_k, "rerank": False},
                )
                if qres.status_code == 200:
                    hits = (qres.json().get("data") or {}).get("hits") or []
                else:
                    res = await cli.get(f"{KB_BASE}/api/kb/{p['kb_id']}/search", params={"q": q, "top_k": cand_k})
                    hits = res.json().get("data", []) if res.status_code == 200 else []
                if p["rerank_on"] and hits:
                    hits, reranked, note = await _rerank_docs(cli, q, hits, int(p["top_k"] or 5), p.get("rerank_model") or "")
                else:
                    hits = hits[:int(p["top_k"] or 5)]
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
                    def _to_hits(items, prefix=""):
                        return [{"title": h.get("doc") or h.get("title") or "",
                                 "content": h.get("content", ""),
                                 "score": h.get("score", 0),
                                 "docId": h.get("docId"),
                                 "chunkId": h.get("chunkId"),
                                 "idx": h.get("idx", 0),
                                 "kbId": h.get("kbId", b.source_id),
                                 "kbName": h.get("kbName", ""),
                                 "rerankScore": h.get("rerankScore"),
                                 "vecScore": h.get("vecScore"),
                                 "kwScore": h.get("kwScore"),
                                 "meta": h.get("meta") or f"{prefix}chunk #{int(h.get('idx') or 0) + 1}"}
                                for h in items]

                    # 优先走知识库 v3 统一混合检索 + pgvector + Rerank 接口
                    qres = await cli.post(
                        f"{KB_BASE}/api/kb/v2/query",
                        json={
                            "kb_id": b.source_id,
                            "q": b.q,
                            "mode": "hybrid" if mode == "rag" else mode,
                            "top_k": b.top_k,
                            "rerank": mode in ("rag", "hybrid", "semantic"),
                        },
                    )
                    if qres.status_code == 200 and qres.json().get("code") == 0:
                        qd = qres.json().get("data") or {}
                        return {"code": 0, "data": {
                            "backend": qd.get("backend") or mode,
                            "degraded": bool(qd.get("degraded")),
                            "degradeNote": qd.get("degradeNote") or "",
                            "latencyMs": qd.get("latencyMs") or 0,
                            "hits": _to_hits(qd.get("hits") or []),
                        }}

                    # 兼容回退路径（旧版 KB 服务未升级时）
                    async def _fetch(path):
                        res = await cli.get(path, params={"q": b.q, "top_k": b.top_k})
                        if res.status_code != 200:
                            raise RuntimeError(res.text[:120])
                        j = res.json()
                        return j.get("data") or [], j.get("backend") or "kb"

                    if mode in ("rag", "hybrid", "semantic"):
                        try:
                            raw_hits, backend = await _fetch(f"{KB_BASE}/api/kb/v2/{b.source_id}/semantic_search")
                        except Exception:
                            raw_hits, backend = await _fetch(f"{KB_BASE}/api/kb/v2/{b.source_id}/search")
                            backend = "degraded-kw:" + backend
                    elif mode == "fulltext":
                        raw_hits, backend = await _fetch(f"{KB_BASE}/api/kb/v2/{b.source_id}/search")
                    else:
                        raw_hits, backend = await _fetch(f"{KB_BASE}/api/kb/v2/{b.source_id}/keyword_search")
                    hits = _to_hits(raw_hits)
                    if mode in ("rag", "hybrid", "semantic") and len(hits) > 1:
                        hits, rr_ok, _ = await _rerank_docs(cli, b.q, hits, b.top_k)
                        if rr_ok:
                            backend += "+rerank"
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
                    # 复用本体服务的全模态检索（覆盖类/字段/关系/状态机/约束/规则/事件/映射/个体），
                    # 不再自行只读 classes/rels，避免属性、约束与规则检索缺失。
                    if not b.source_id:
                        raise HTTPException(400, "onto 数据源需要 source_id")
                    onto_mode = {"hybrid": "rag"}.get(mode, mode)
                    body = {
                        "oid": int(b.source_id),
                        "q": b.q,
                        "mode": onto_mode,
                        "top_k": b.top_k,
                        "source_mode": "onto",
                        "rerank": mode in ("rag", "hybrid", "semantic"),
                        "link_chains": mode in ("rag", "hybrid"),
                    }
                    qres = await cli.post(f"{ONTO_BASE}/api/onto/v2/query", json=body)
                    if qres.status_code != 200:
                        detail = ""
                        try:
                            detail = str(qres.json().get("detail") or "")
                        except Exception:
                            detail = qres.text[:120]
                        raise HTTPException(400, f"本体检索失败：{detail[:160]}")
                    qd = qres.json().get("data") or {}
                    hits = [{
                        "title": h.get("title") or h.get("id") or "",
                        "content": h.get("content") or h.get("subtitle") or "",
                        "score": h.get("score") or 0,
                        "meta": "%s · %s" % (h.get("typeLabel") or h.get("type") or "onto",
                                             h.get("id") or ""),
                    } for h in (qd.get("hits") or [])]
                    hits.sort(key=lambda h: -(h.get("score") or 0))
                    return {"code": 0, "data": {
                        "backend": qd.get("backend") or f"ontology-{onto_mode}",
                        "latencyMs": qd.get("latencyMs") or 0,
                        "hits": hits[: b.top_k],
                    }}
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(400, f"查询失败：{str(e)[:160]}")
        raise HTTPException(400, f"未知源类型 {b.source_type}（kb / graph / onto）")

    # ===== RAG 评估集模板与评估执行（测试集检索 → hit@k / MRR / 平均分 / 时延，结果落库留痕） =====
    def _eval_set_out(row):
        import json as _json
        if not row:
            return None
        try:
            cases = _json.loads(row.get("cases_json") or "[]")
        except Exception:
            cases = []
        lra = row.get("last_run_at")
        return {
            "id": row["id"],
            "name": row["name"],
            "kbId": row.get("kb_id") or 0,
            "kbName": row.get("kb_name") or "全部知识库",
            "mode": row.get("mode") or "hybrid",
            "topK": row.get("top_k") or 5,
            "cases": cases if isinstance(cases, list) else [],
            "caseCount": len(cases) if isinstance(cases, list) else 0,
            "lastRunId": row.get("last_run_id") or "",
            "passRate": round(float(row.get("last_pass_rate") or 0) * 100, 1),
            "mrr": round(float(row.get("last_mrr") or 0), 3),
            "lastRunAt": lra.strftime("%Y-%m-%d %H:%M") if hasattr(lra, "strftime") else (str(lra)[:16] if lra else "未运行"),
        }

    @r.get("/api/rag/eval_sets")
    async def list_eval_sets():
        rs = rows("SELECT * FROM tb_rag_eval_set ORDER BY id DESC")
        return {"code": 0, "data": [_eval_set_out(x) for x in rs]}

    @r.post("/api/rag/eval_sets")
    async def create_eval_set(b: EvalSetIn):
        import json as _json
        if not b.name.strip():
            raise HTTPException(400, "评估集名称不能为空")
        esid = run(
            "INSERT INTO tb_rag_eval_set(name, kb_id, kb_name, mode, top_k, cases_json) VALUES(?,?,?,?,?,?)",
            (b.name.strip(), b.kb_id, b.kb_name or "", b.mode or "hybrid", b.top_k or 5,
             _json.dumps(b.cases or [], ensure_ascii=False)),
        )
        return {"code": 0, "data": _eval_set_out(one("SELECT * FROM tb_rag_eval_set WHERE id=?", (esid,)))}

    @r.put("/api/rag/eval_sets/{esid}")
    async def update_eval_set(esid: int, b: EvalSetIn):
        import json as _json
        if not one("SELECT id FROM tb_rag_eval_set WHERE id=?", (esid,)):
            raise HTTPException(404, "评估集不存在")
        run(
            "UPDATE tb_rag_eval_set SET name=?, kb_id=?, kb_name=?, mode=?, top_k=?, cases_json=? WHERE id=?",
            (b.name.strip(), b.kb_id, b.kb_name or "", b.mode or "hybrid", b.top_k or 5,
             _json.dumps(b.cases or [], ensure_ascii=False), esid),
        )
        return {"code": 0, "data": _eval_set_out(one("SELECT * FROM tb_rag_eval_set WHERE id=?", (esid,)))}

    @r.delete("/api/rag/eval_sets/{esid}")
    async def delete_eval_set(esid: int):
        run("DELETE FROM tb_rag_eval_set WHERE id=?", (esid,))
        return {"code": 0, "data": "deleted"}

    @r.post("/api/rag/evaluate")
    async def rag_evaluate(b: EvalIn, request: Request):
        import uuid as _uuid, json as _json
        cases = list(b.cases or [])
        source_id = b.source_id
        source_name = b.source_name
        mode = b.mode or "hybrid"
        top_k = b.top_k or 5
        if b.eval_set_id:
            es = one("SELECT * FROM tb_rag_eval_set WHERE id=?", (b.eval_set_id,))
            if not es:
                raise HTTPException(404, "评估集不存在")
            if not cases:
                try:
                    cases = _json.loads(es.get("cases_json") or "[]")
                except Exception:
                    cases = []
            if not source_id:
                source_id = es.get("kb_id") or 0
            if not source_name:
                source_name = es.get("kb_name") or es.get("name") or ""
            mode = es.get("mode") or mode
            top_k = es.get("top_k") or top_k
        if not cases:
            raise HTTPException(400, "cases 不能为空，请先添加至少 1 条评估问题")
        rid = _uuid.uuid4().hex[:10]
        details = []
        fwd = {}
        if request.headers.get("authorization"):
            fwd["Authorization"] = request.headers["authorization"]
        try:
            async with httpx.AsyncClient(timeout=30, headers=fwd) as cli:
                for cse in cases:
                    q = cse.get("q") if isinstance(cse, dict) else getattr(cse, "q", "")
                    expect = (cse.get("expect") or "") if isinstance(cse, dict) else (getattr(cse, "expect", "") or "")
                    if not (q or "").strip():
                        continue
                    ts = time.time()
                    qres = await cli.post(
                        f"{KB_BASE}/api/kb/v2/query",
                        json={"kb_id": source_id, "q": q, "mode": mode, "top_k": top_k, "rerank": True},
                    )
                    latency = int((time.time() - ts) * 1000)
                    if qres.status_code == 200 and qres.json().get("code") == 0:
                        hits = (qres.json().get("data") or {}).get("hits") or []
                    elif source_id:
                        res = await cli.get(f"{KB_BASE}/api/kb/{source_id}/search", params={"q": q, "top_k": top_k})
                        hits = res.json().get("data", []) if res.status_code == 200 else []
                    else:
                        hits = []
                    expect = (expect or "").strip()
                    rank = 0
                    if expect:
                        # 支持以 | 分隔多个期望关键词（命中任一即通过）
                        exp_parts = [p.strip().lower() for p in expect.split("|") if p.strip()]
                        for i, h in enumerate(hits, 1):
                            blob = (str(h.get("content", "")) + " " + str(h.get("doc", ""))).lower()
                            if any(ep in blob for ep in exp_parts):
                                rank = i
                                break
                    else:
                        rank = 1 if hits else 0
                    hit = (rank > 0) if expect else bool(hits)
                    score = float(hits[0].get("score", 0)) if hits else 0.0
                    run("INSERT INTO tb_rag_eval(run_id, source_type, source_id, source_name, q, expect, top_k, hit, rank, score, latency_ms) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (rid, b.source_type, source_id, source_name, q, expect, top_k,
                         1 if hit else 0, rank, score, latency))
                    details.append({"q": q, "expect": expect, "hit": hit, "rank": rank,
                                    "score": round(score, 4), "latencyMs": latency,
                                    "topContent": (hits[0].get("content", "")[:160] if hits else "")})
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(400, f"评估执行失败：{str(e)[:160]}")
        n = len(details) or 1
        hit_rate = round(sum(1 for d in details if d["hit"]) / n, 3)
        mrr_val = round(sum(1 / d["rank"] for d in details if d["rank"] > 0) / n, 3)
        summary = {"cases": len(details),
                   "hitRate": hit_rate,
                   "mrr": mrr_val,
                   "avgScore": round(sum(d["score"] for d in details) / n, 3),
                   "avgLatencyMs": round(sum(d["latencyMs"] for d in details) / n)}
        if b.eval_set_id:
            run("UPDATE tb_rag_eval_set SET last_run_id=?, last_pass_rate=?, last_mrr=?, last_run_at=NOW() WHERE id=?",
                (rid, hit_rate, mrr_val, b.eval_set_id))
        return {"code": 0, "data": {"runId": rid, "summary": summary, "details": details}}

    @r.get("/api/rag/evals/{run_id}")
    async def rag_eval_detail(run_id: str):
        rs = rows("SELECT * FROM tb_rag_eval WHERE run_id=? ORDER BY id ASC", (run_id,))
        return {"code": 0, "data": [
            {"id": x["id"], "q": x["q"], "expect": x.get("expect") or "",
             "hit": bool(x.get("hit")), "rank": x.get("rank") or 0,
             "score": round(float(x.get("score") or 0), 4), "latencyMs": x.get("latency_ms") or 0}
            for x in rs
        ]}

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
