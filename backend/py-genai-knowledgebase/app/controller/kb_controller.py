# -*- coding: utf-8 -*-
"""知识库接口层（controller）：路由定义，业务委托 service（create_routers 工厂，风格同 infer）"""
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.dto.kb_dto import (
    KbIn, PingIn, SpaceIn, SpaceUpdateIn, SpaceFoldersIn, DocStatusIn, DocMetadataIn,
    DocDeliverIn, ChunkUpdateIn, ChunkStatusIn, VersionIn, AnswerIn, KbQueryIn,
)



def _mount_v2_alias(router, base):
    """把 router 内 base 前缀的全部路由挂一份 /v2 别名（v2 优先注册，避免 {id} 吞掉 v2 段）"""
    v2 = APIRouter()
    for r in router.routes:
        p = getattr(r, "path", "")
        if p.startswith(base + "/"):
            vp = base + "/v2" + p[len(base):]
        elif p == base:
            vp = base + "/v2"
        else:
            continue
        v2.add_api_route(vp, r.endpoint, methods=r.methods, name=(r.name or "route") + "_v2", include_in_schema=False)
    out = APIRouter()
    out.include_router(v2)
    out.include_router(router)
    return out

def create_routers(service):
    router = APIRouter()

    # ===== 选项与连通性 =====
    @router.get("/api/kb/options")
    async def kb_options():
        return {"code": 0, "data": service.options()}

    @router.get("/api/kb/overview")
    async def kb_overview(days: int = 30):
        """工作台概览聚合：空间/库/文档/分块汇总 + 近 N 日真实检索与新增趋势"""
        return {"code": 0, "data": service.overview(days)}

    @router.post("/api/kb/query")
    def kb_query_unified(b: KbQueryIn, request: Request):
        """统一检索与问答入口：支持单库/跨库、混合(RRF)+pgvector+黄金问答+Rerank精排+阈值+LLM引用综述"""
        return {"code": 0, "data": service.query_unified(
            b,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
            reranker_model=request.headers.get("x-genai-reranker-model", ""),
        )}

    @router.post("/api/kb/docs/deliver")
    async def kb_docs_deliver(b: DocDeliverIn):
        """跨知识库投递/同步资产文档"""
        return {"code": 0, "data": service.docs_deliver(b.target_kb_id, b.doc_ids, b.folder)}

    @router.get("/api/kb/search_multi")
    async def kb_search_multi(space_id: int = 0, kb_id: int = 0, q: str = "", top_k: int = 5, mode: str = "kw"):
        """跨空间/跨库聚合检索：kw/keyword、sem/semantic、hybrid，结果带 spaceName/kbName"""
        if not q.strip():
            raise HTTPException(400, "q 不能为空")
        mode = {"keyword": "kw", "semantic": "sem", "hybrid": "hybrid"}.get(mode, mode)
        if mode not in ("kw", "sem", "hybrid"):
            raise HTTPException(400, "mode 仅支持 kw / sem / hybrid（兼容 semantic / keyword）")
        r = service.search_multi(space_id, kb_id, q, top_k, mode)
        return {"code": 0, "data": r["hits"], "total": len(r["hits"]), "backend": r["backend"]}

    @router.post("/api/kb/ping")
    async def kb_ping(b: PingIn):
        r = service.ping(b.db_type, b.db_config, b.kid)
        ok = r["ok"]
        return {"code": 0 if ok else 1, "data": {"ok": ok}, "message": r["message"]}

    # ===== 知识空间 =====
    @router.get("/api/kb/spaces")
    async def space_list():
        return {"code": 0, "data": service.space_list()}

    @router.post("/api/kb/spaces")
    async def space_create(b: SpaceIn):
        return {"code": 0, "data": service.space_create(b)}

    @router.get("/api/kb/spaces/{sid}/assets")
    async def space_assets(sid: int, folder: str = "", status: str = "", q: str = "", kb_id: int = 0):
        """空间级跨知识库资产与路径目录树"""
        return {"code": 0, "data": service.space_assets(sid, folder, status, q, kb_id)}

    @router.put("/api/kb/spaces/{sid}/folders")
    async def space_folders(sid: int, b: SpaceFoldersIn):
        """保存空间路径目录树与挂接知识库"""
        return {"code": 0, "data": service.space_folders(sid, b.folders)}

    @router.put("/api/kb/spaces/{sid}")
    async def space_update(sid: int, b: SpaceUpdateIn):
        """v2: 空间更新（名称 / 描述）"""
        return {"code": 0, "data": service.space_update(sid, b)}

    @router.delete("/api/kb/spaces/{sid}")
    async def space_delete(sid: int):
        service.space_delete(sid)
        return {"code": 0, "data": "deleted"}

    # ===== 知识库 =====
    @router.get("/api/kb/list")
    async def kb_list(space_id: int = 0):
        return {"code": 0, "data": service.kb_list(space_id)}

    @router.post("/api/kb")
    async def kb_create(b: KbIn):
        return {"code": 0, "data": service.kb_create(b)}

    @router.get("/api/kb/legal/sources")
    async def legal_sources():
        """列出已配置的法律来源与抓取自检结果"""
        return {"code": 0, "data": service.legal_sources()}

    @router.post("/api/kb/legal/ingest")
    async def legal_ingest(scope: str = "cn", db_type: str = "pg"):
        """抓取并入库法律正文（同步，几分钟级，前端应优先用 /ingest/async）。

        scope: cn（中国大陆+上海+深圳）/ all（含港澳台新澳）/ marriage（婚姻法大全，独立空间）
        """
        return {"code": 0, "data": service.legal_ingest(scope, db_type)}

    @router.post("/api/kb/legal/ingest/async")
    async def legal_ingest_async(scope: str = "cn", db_type: str = "pg"):
        """异步抓取入库：立即返回 taskId，用 /legal/tasks/{tid} 轮询进度与结果"""
        return {"code": 0, "data": service.legal_ingest_async(scope, db_type)}

    @router.get("/api/kb/legal/tasks/{tid}")
    async def legal_task(tid: str):
        """查询法规抓取任务：status=running/done/failed，含 done/total/label/result/error"""
        return {"code": 0, "data": service.legal_task(tid)}

    @router.get("/api/kb/legal/marriage/sources")
    async def marriage_sources():
        """列出「婚姻法大全」各法域法律来源清单"""
        return {"code": 0, "data": service.marriage_sources()}

    # ===== 向量化（问题/原因/回复 各一个 1024 维向量）=====
    # 需注册在 /api/kb/{kid} 之前，避免 kid 抢占路径
    @router.get("/api/kb/{kid}/vectors")
    async def kb_vectors(kid: int):
        """向量表统计：分块数、q/a/reply 三个向量列非空数、维度"""
        return {"code": 0, "data": service.kb_vectors(kid)}

    @router.post("/api/kb/{kid}/vectorize")
    async def kb_vectorize(kid: int, batch: int = 500, chunk_id: int = 0):
        """为全部分块或指定分块生成向量（幂等，可增量补齐）"""
        return {"code": 0, "data": service.kb_vectorize(kid, batch, chunk_id)}

    @router.get("/api/kb/{kid}/vector_search")
    async def kb_vector_search(kid: int, q: str, top_k: int = 5, field: str = "reply"):
        """向量检索：按 q/a/reply 向量列做 pgvector 余弦相似度检索"""
        return {"code": 0, "data": service.kb_vector_search(kid, q, top_k, field)}

    @router.put("/api/kb/{kid}")
    async def kb_update(kid: int, b: KbIn):
        return {"code": 0, "data": service.kb_update(kid, b)}

    @router.delete("/api/kb/{kid}")
    async def kb_delete(kid: int):
        service.kb_delete(kid)
        return {"code": 0, "data": "deleted"}

    @router.get("/api/kb/{kid}")
    async def kb_detail(kid: int):
        """v2: 知识库详情（含空间名 / 文档数 / 分块数）"""
        return {"code": 0, "data": service.kb_detail(kid)}

    # ===== 文档 =====
    @router.post("/api/kb/{kid}/docs/preview")
    async def doc_preview(kid: int, name: str = Form(""), text: str = Form(""),
                          file: Optional[UploadFile] = File(None),
                          chunk_mode: str = Form(""), chunk_len: int = Form(0),
                          overlap: int = Form(-1), limit: int = Form(8)):
        """上传前预览：解析 + 试切分，不写库；参数留空时沿用知识库当前切分配置。"""
        raw = await file.read() if file is not None else None
        fname = (file.filename if file is not None else "") or name
        return {"code": 0, "data": service.doc_preview(
            kid, name or fname, text, raw, fname, chunk_mode, chunk_len, overlap, limit)}

    @router.post("/api/kb/{kid}/docs")
    async def doc_add(kid: int, name: str = Form(...), text: str = Form(""),
                      file: Optional[UploadFile] = File(None),
                      chunk_mode: str = Form(""), chunk_len: int = Form(0),
                      overlap: int = Form(-1), folder: str = Form(""), sens: str = Form("")):
        raw = await file.read() if file is not None else None
        fname = (file.filename if file is not None else "") or name
        return {"code": 0, "data": service.doc_add(kid, name, text, raw, fname,
                                                   chunk_mode, chunk_len, overlap, folder, sens)}

    @router.get("/api/kb/{kid}/docs")
    async def doc_list(kid: int, page: int = 1, size: int = 10, status: str = "",
                       q: str = "", source: str = "", tag: str = "", folder: str = "", sens: str = ""):
        return {"code": 0, "data": service.doc_list(kid, page, size, status, q, source, tag, folder, sens)}

    @router.put("/api/kb/{kid}/docs/{did}/status")
    async def doc_status(kid: int, did: int, b: DocStatusIn):
        """v2: 文档状态管理（ready / parsing / error / off）"""
        return {"code": 0, "data": service.doc_status(kid, did, b.status)}

    @router.put("/api/kb/{kid}/docs/{did}/metadata")
    async def doc_metadata(kid: int, did: int, b: DocMetadataIn):
        """v2: 文档元数据（密级 / 负责人 / 标签 / 生效日期）"""
        return {"code": 0, "data": service.doc_metadata(kid, did, b)}

    @router.post("/api/kb/{kid}/docs/{did}/reparse")
    async def doc_reparse(kid: int, did: int):
        """v2: 按当前切分参数重建该文档的分块（状态回到 ready）"""
        return {"code": 0, "data": service.doc_reparse(kid, did)}

    @router.get("/api/kb/{kid}/docs/{did}/chunks")
    async def chunk_list(kid: int, did: int, q: str = "", filter: str = "all"):
        """分块明细（v2 增强）：idx/type/name/qa/tags/status/useCount/hitCount/content"""
        return {"code": 0, "data": service.chunk_list_ext(kid, did, q, filter)}

    @router.put("/api/kb/{kid}/docs/{did}/chunks/{cid}")
    async def chunk_update(kid: int, did: int, cid: int, b: ChunkUpdateIn):
        """v2: 编辑分块名称 / 问答 / 标签"""
        return {"code": 0, "data": service.chunk_update(kid, did, cid, b)}

    @router.put("/api/kb/{kid}/docs/{did}/chunks/{cid}/status")
    async def chunk_status(kid: int, did: int, cid: int, b: ChunkStatusIn):
        """v2: 分块启停（indexed / pending / error / off）"""
        return {"code": 0, "data": service.chunk_status(kid, did, cid, b.status)}

    @router.post("/api/kb/{kid}/docs/{did}/chunks/{cid}/revectorize")
    async def chunk_revectorize(kid: int, did: int, cid: int):
        """v2: 分块重新向量化（pg 存储真实重建三字段向量，其他存储仅刷新索引状态）"""
        return {"code": 0, "data": service.chunk_revectorize(kid, did, cid)}

    @router.delete("/api/kb/{kid}/docs/{did}/chunks/{cid}")
    async def chunk_delete(kid: int, did: int, cid: int):
        service.chunk_delete(kid, did, cid)
        return {"code": 0, "data": "deleted"}

    @router.delete("/api/kb/{kid}/docs/{did}")
    async def doc_delete(kid: int, did: int):
        service.doc_delete(kid, did)
        return {"code": 0, "data": "deleted"}

    # ===== 黄金答案库（golden_answer）=====
    @router.post("/api/kb/{kid}/answers")
    async def answer_add(kid: int, b: AnswerIn):
        """单条录入问答：落独立文档 + 分块，可被检索"""
        return {"code": 0, "data": service.answer_create(kid, b)}

    @router.post("/api/kb/{kid}/answers/batch")
    async def answer_batch_upload(kid: int, file: UploadFile = File(...)):
        """Excel / CSV 批量录入问答（openpyxl 优先，缺库可用 CSV/文本兜底）"""
        raw = await file.read()
        return {"code": 0, "data": service.answer_batch(kid, raw, file.filename or "")}

    @router.get("/api/kb/{kid}/answers")
    async def answer_list(kid: int, page: int = 1, size: int = 20):
        return {"code": 0, "data": service.answer_list(kid, page, size)}

    @router.post("/api/kb/{kid}/answers/vectorize")
    async def answer_vectorize(kid: int, limit: int = 0):
        """补齐历史问答的 question/reason/answer 三字段 1024 维向量（幂等）"""
        return {"code": 0, "data": service.answer_vectorize(kid, limit)}

    @router.get("/api/kb/{kid}/answers/vector_search")
    async def answer_vector_search(kid: int, q: str, top_k: int = 5, field: str = "question"):
        """基于向量的黄金答案检索；field=question|reason|answer"""
        return {"code": 0, "data": service.answer_vector_search(kid, q, top_k, field)}

    @router.put("/api/kb/{kid}/answers/{aid}")
    async def answer_update(kid: int, aid: int, b: AnswerIn):
        return {"code": 0, "data": service.answer_update(kid, aid, b)}

    @router.delete("/api/kb/{kid}/answers/{aid}")
    async def answer_delete(kid: int, aid: int):
        service.answer_delete(kid, aid)
        return {"code": 0, "data": "deleted"}

    # ===== 版本与命中 =====
    @router.get("/api/kb/{kid}/versions")
    async def version_list(kid: int):
        """v2: 版本历史"""
        return {"code": 0, "data": service.version_list(kid)}

    @router.post("/api/kb/{kid}/versions")
    async def version_create(kid: int, b: VersionIn):
        """v2: 新建版本快照"""
        return {"code": 0, "data": service.version_create(kid, b)}

    @router.post("/api/kb/{kid}/versions/{vid}/rollback")
    async def version_rollback(kid: int, vid: int):
        """v2: 回滚到指定版本"""
        return {"code": 0, "data": service.version_rollback(kid, vid)}

    @router.get("/api/kb/{kid}/hits")
    async def kb_hits(kid: int):
        """v2: 命中分析（排行 / 近 7 日趋势 / 零命中文档）"""
        return {"code": 0, "data": service.hits(kid)}

    # ===== 检索 =====
    @router.post("/api/kb/{kid}/answer")
    def kb_answer(kid: int, q: str, request: Request, top_k: int = 5):
        """检索 + 大模型生成：用召回分块作答（需顶栏选择 API Key 与模型）"""
        if not q.strip():
            raise HTTPException(400, "q 不能为空")
        return {"code": 0, "data": service.answer(
            kid, q, top_k,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    @router.get("/api/kb/{kid}/search")
    async def kb_search(kid: int, q: str, top_k: int = 5):
        if not q.strip():
            raise HTTPException(400, "q 不能为空")
        r = service.search(kid, q, top_k)
        return {"code": 0, "data": r["hits"], "total": len(r["hits"]), "backend": r["backend"]}

    @router.get("/api/kb/{kid}/semantic_search")
    async def kb_semantic_search(kid: int, q: str, top_k: int = 5):
        """语义检索：bge-m3 向量 + 余弦相似度（依赖向量服务 38103）"""
        if not q.strip():
            raise HTTPException(400, "q 不能为空")
        r = service.semantic_search(kid, q, top_k)
        return {"code": 0, "data": r["hits"], "total": len(r["hits"]), "backend": r["backend"]}

    @router.get("/api/kb/{kid}/keyword_search")
    async def kb_keyword_search(kid: int, q: str, top_k: int = 5):
        """关键词检索：名称/标签/QA 结构化字段优先，区别于正文全文检索"""
        if not q.strip():
            raise HTTPException(400, "q 不能为空")
        r = service.keyword_search(kid, q, top_k)
        return {"code": 0, "data": r["hits"], "total": len(r["hits"]), "backend": r["backend"]}

    return _mount_v2_alias(router, "/api/kb")
