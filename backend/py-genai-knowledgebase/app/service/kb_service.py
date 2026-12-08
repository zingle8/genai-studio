# -*- coding: utf-8 -*-
"""知识库业务层接口（service）：定义对外业务能力契约（Spring Service 风格）"""
import abc


class KbService(abc.ABC):
    """知识库业务接口——impl 由 service/impl/kb_service_impl.py 提供"""

    @abc.abstractmethod
    def options(self) -> dict: ...

    @abc.abstractmethod
    def ping(self, db_type: str, db_config: str) -> dict: ...

    # 知识空间
    @abc.abstractmethod
    def space_list(self) -> list: ...

    @abc.abstractmethod
    def space_create(self, b) -> dict: ...

    @abc.abstractmethod
    def space_delete(self, sid: int) -> None: ...

    # 知识库
    @abc.abstractmethod
    def kb_list(self, space_id: int = 0) -> list: ...

    @abc.abstractmethod
    def kb_create(self, b) -> dict: ...

    @abc.abstractmethod
    def kb_update(self, kid: int, b) -> dict: ...

    @abc.abstractmethod
    def kb_delete(self, kid: int) -> None: ...

    # 文档
    @abc.abstractmethod
    def doc_add(self, kid: int, name: str, text: str, file_bytes: bytes | None, filename: str = "",
                chunk_mode: str = "", chunk_len: int = 0, overlap: int = -1,
                folder: str = "", sens: str = "") -> dict: ...

    @abc.abstractmethod
    def doc_preview(self, kid: int, name: str, text: str, file_bytes: bytes | None,
                    filename: str = "", chunk_mode: str = "", chunk_len: int = 0,
                    overlap: int = -1, limit: int = 8) -> dict: ...

    @abc.abstractmethod
    def doc_list(self, kid: int, page: int = 1, size: int = 10, status: str = "", q: str = "",
                 source: str = "", tag: str = "", folder: str = "", sens: str = "") -> dict: ...

    @abc.abstractmethod
    def chunk_list(self, kid: int, did: int) -> list: ...

    @abc.abstractmethod
    def doc_delete(self, kid: int, did: int) -> None: ...

    # 检索
    @abc.abstractmethod
    def search(self, kid: int, q: str, top_k: int = 5) -> dict: ...

    @abc.abstractmethod
    def answer(self, kid: int, q: str, top_k: int = 5, api_key: str = "", llm_model: str = "") -> dict: ...

    @abc.abstractmethod
    def semantic_search(self, kid: int, q: str, top_k: int = 5) -> dict: ...

    @abc.abstractmethod
    def keyword_search(self, kid: int, q: str, top_k: int = 5) -> dict: ...

    @abc.abstractmethod
    def search_multi(self, space_id: int = 0, kb_id: int = 0, q: str = "", top_k: int = 5, mode: str = "kw") -> dict: ...

    # ===== v2 增量能力 =====
    @abc.abstractmethod
    def space_update(self, sid: int, b) -> dict: ...

    @abc.abstractmethod
    def kb_detail(self, kid: int) -> dict: ...

    @abc.abstractmethod
    def doc_status(self, kid: int, did: int, status: str) -> dict: ...

    @abc.abstractmethod
    def doc_reparse(self, kid: int, did: int) -> dict: ...

    @abc.abstractmethod
    def doc_metadata(self, kid: int, did: int, b) -> dict: ...

    @abc.abstractmethod
    def chunk_list_ext(self, kid: int, did: int, q: str = "", filter_: str = "all") -> list: ...

    @abc.abstractmethod
    def chunk_update(self, kid: int, did: int, cid: int, b) -> dict: ...

    @abc.abstractmethod
    def chunk_status(self, kid: int, did: int, cid: int, status: str) -> dict: ...

    @abc.abstractmethod
    def chunk_revectorize(self, kid: int, did: int, cid: int) -> dict: ...

    @abc.abstractmethod
    def chunk_delete(self, kid: int, did: int, cid: int) -> None: ...

    @abc.abstractmethod
    def version_list(self, kid: int) -> list: ...

    @abc.abstractmethod
    def version_create(self, kid: int, b) -> dict: ...

    @abc.abstractmethod
    def version_rollback(self, kid: int, vid: int) -> dict: ...

    @abc.abstractmethod
    def hits(self, kid: int) -> dict: ...

    # ===== 金融法律法规（真实抓取官方正文，分层入库）=====
    @abc.abstractmethod
    def legal_sources(self) -> dict: ...

    @abc.abstractmethod
    def legal_ingest(self, scope: str = "cn", db_type: str = "pg", progress=None) -> dict: ...

    @abc.abstractmethod
    def legal_ingest_async(self, scope: str = "cn", db_type: str = "pg") -> dict: ...

    @abc.abstractmethod
    def legal_task(self, tid: str) -> dict: ...

    # ===== 婚姻法大全（独立空间）=====
    @abc.abstractmethod
    def marriage_sources(self) -> dict: ...

    # ===== 向量化（问题/原因/回复 各一个 1024 维向量）=====
    @abc.abstractmethod
    def kb_vectors(self, kid: int) -> dict: ...

    @abc.abstractmethod
    def kb_vectorize(self, kid: int, batch: int = 500, chunk_id: int = 0) -> dict: ...

    @abc.abstractmethod
    def kb_vector_search(self, kid: int, q: str, top_k: int = 5, field: str = "reply") -> dict: ...

    # ===== 黄金答案库（golden_answer）=====
    @abc.abstractmethod
    def answer_create(self, kid: int, b) -> dict: ...

    @abc.abstractmethod
    def answer_batch(self, kid: int, raw: bytes, filename: str) -> dict: ...

    @abc.abstractmethod
    def answer_list(self, kid: int, page: int = 1, size: int = 10) -> dict: ...

    @abc.abstractmethod
    def answer_vectorize(self, kid: int = 0, limit: int = 0) -> dict: ...

    @abc.abstractmethod
    def answer_vector_search(self, kid: int, q: str, top_k: int = 5, field: str = "question") -> dict: ...

    @abc.abstractmethod
    def answer_update(self, kid: int, aid: int, b) -> dict: ...

    @abc.abstractmethod
    def answer_delete(self, kid: int, aid: int) -> None: ...

    # ===== v3 工作台增强：概览趋势 / 空间跨库资产 / 统一混合检索问答 =====
    @abc.abstractmethod
    def overview(self, days: int = 30) -> dict: ...

    @abc.abstractmethod
    def space_assets(self, sid: int, folder: str = "", status: str = "", q: str = "", kb_id: int = 0) -> dict: ...

    @abc.abstractmethod
    def space_folders(self, sid: int, folders: list) -> list: ...

    @abc.abstractmethod
    def docs_deliver(self, target_kb_id: int, doc_ids: list, folder: str = "") -> dict: ...

    @abc.abstractmethod
    def query_unified(self, b, api_key: str = "", llm_model: str = "", reranker_model: str = "") -> dict: ...
