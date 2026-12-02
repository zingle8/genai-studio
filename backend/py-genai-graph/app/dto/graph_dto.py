# -*- coding: utf-8 -*-
"""图谱 DTO 层：请求模型（迁移自 main.py 中的 pydantic 定义）"""
from pydantic import BaseModel


class GraphIn(BaseModel):
    name: str
    space_id: int = 0                # 归属图谱空间（必填，创建时校验）
    db_type: str = "postgresql"      # postgresql | neo4j
    db_config: str = ""              # JSON：{"uri":"http://localhost:7474","user":"neo4j","password":"..."}
    description: str = ""


class SpaceIn(BaseModel):
    name: str
    description: str = ""


class EntityIn(BaseModel):
    name: str
    props_schema: str = "[]"         # JSON：[{"name":"属性名","type":"string"}]
    parent_id: int = 0               # 父类实体类型 id，0=顶层类（支持实体类层次）


class NodeIn(BaseModel):
    entity_id: int = 0
    name: str
    props: str = "{}"


class EdgeIn(BaseModel):
    source_id: int
    target_id: int
    rel_type: str
    props: str = "{}"


class VersionIn(BaseModel):
    note: str = ""


class SceneIn(BaseModel):
    """V2 场景：保存当前视图的节点集合与布局/过滤配置"""
    name: str
    node_ids: list = []          # 场景内节点 id 列表（字符串或数字）
    config: dict = {}            # {layout, hidden, zoom, pan, perspective ...}


class QueryIn(BaseModel):
    """V2 Cypher 查询：neo4j 直连执行，postgresql 走轻量 MATCH 解析"""
    cypher: str


class AiCommandIn(BaseModel):
    """V2 编辑器：自然语言意图 → 生成操作命令（只生成不执行）"""
    intent: str
    mode: str = "graph"          # graph=图谱编辑；预留 ontology 等模式


class ExecuteIn(BaseModel):
    """V2 编辑器：预览确认后执行命令

    command      : 待执行语句（由 ai-command 返回的 cypher/sql，或手输语句）
    confirmed    : 必须为 true 才会真正执行
    source       : manual=手动语句 | ai=AI 生成命令
    command_type : AI 命令类型（create_node/delete_node/...）；手动可留空
    params       : AI 命令解析出的结构化参数（PG 模式走 CRUD）
    """
    command: str
    confirmed: bool = False
    source: str = "manual"
    command_type: str = ""
    params: dict = {}
