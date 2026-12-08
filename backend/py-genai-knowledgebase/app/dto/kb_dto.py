# -*- coding: utf-8 -*-
"""知识库 DTO 层：请求模型（迁移自 main.py 中的 pydantic 定义）"""
from pydantic import BaseModel
from typing import Optional


class PingIn(BaseModel):
    db_type: str
    db_config: str = ""
    kid: int = 0                     # 编辑已有知识库时用于回填掩码口令


class SpaceIn(BaseModel):
    name: str
    description: str = ""


class KbIn(BaseModel):
    name: str
    description: str = ""
    space_id: int = 0
    db_type: str = "pg"
    db_config: str = ""              # ES: {"url","user","password"} / PG: {"host","port","user","password","dbname"}
    kb_type: str = "doc"             # golden_answer | file | doc | qa | faq
    chunk_mode: str = "paragraph"    # paragraph | sentence | fixed
    chunk_len: int = 500
    overlap: int = 50                # 分块重叠字符数
    index_method: str = "high"       # high | balanced | fast（pgvector HNSW 的 UI 预设）
    meta_filter: bool = True         # 是否启用元数据过滤
    embedding_model: str = ""
    reranker_model: str = ""


# ===== v2 增量能力请求模型 =====
class SpaceUpdateIn(BaseModel):
    name: str = ""
    description: str = ""
    folders: Optional[list] = None


class SpaceFoldersIn(BaseModel):
    folders: list = []


class DocStatusIn(BaseModel):
    status: str = "ready"            # ready | parsing | error | off


class DocMetadataIn(BaseModel):
    metadata: dict = {}


class DocDeliverIn(BaseModel):
    target_kb_id: int
    doc_ids: list = []
    folder: str = ""


class ChunkUpdateIn(BaseModel):
    name: Optional[str] = None
    content: Optional[str] = None
    q: Optional[str] = None
    a: Optional[str] = None
    tags: Optional[list] = None


class KbQueryIn(BaseModel):
    space_id: int = 0
    kb_id: int = 0                   # 0 表示跨库（按 space_id 或全库）
    q: str = ""
    mode: str = "hybrid"             # hybrid | rag | semantic | fulltext | keyword
    top_k: int = 5
    rerank: bool = True
    score_threshold: float = 0.0
    with_answer: bool = False


class ChunkStatusIn(BaseModel):
    status: str = "indexed"          # indexed | pending | error | off


class VersionIn(BaseModel):
    version: str = ""
    remark: str = ""

# ===== 黄金答案库 v2 请求模型 =====
class AnswerIn(BaseModel):
    question: str = ""
    reason: str = ""       # 原因 / 参考文档
    answer: str = ""       # 回复（答案）

