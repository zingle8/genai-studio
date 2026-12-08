"""知识库服务配置（迁移自 app/config.py）"""
import os
from dataclasses import dataclass


@dataclass
class Settings:
    service_id: str = "py-genai-knowledgebase"
    service_name: str = "知识库服务"
    # 网关平台
    gateway_app_id: str = "app-genai-studio"
    gateway_app_name: str = "genai-studio管理平台"
    gateway_server_addr: str = os.environ.get("GATEWAY_SERVER_ADDR", "http://127.0.0.1:28090/api")
    gateway_client_token: str = os.environ.get("GATEWAY_CLIENT_TOKEN", "dev-gateway-token")
    # 知识库业务配置
    db_path: str = os.environ.get("KB_DB", os.path.join(os.path.dirname(__file__), "..", "..", "kb.db"))
    # 语义检索：向量服务（py-genai-rag-embedding）与重排序服务（py-genai-rag-reranker）
    embedding_base: str = os.environ.get("EM_BASE", "http://localhost:38103")
    embedding_model: str = os.environ.get("EM_MODEL", "bge-m3")
    reranker_base: str = os.environ.get("RR_BASE", "http://localhost:38104")
    reranker_model: str = os.environ.get("RR_MODEL", "bge-reranker-v2-m3")


settings = Settings()
