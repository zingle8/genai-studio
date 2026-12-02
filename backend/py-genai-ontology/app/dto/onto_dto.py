# -*- coding: utf-8 -*-
"""本体知识服务请求模型（DTO 层，迁移自 app/main.py）"""
from typing import List

from pydantic import BaseModel


class OntoIn(BaseModel):
    name: str
    space_id: int = 0              # 归属本体空间（必填，创建时校验）
    scope: str = "domain"          # domain=领域 / personal=个人
    namespace: str = ""
    authority: str = "normal"      # high/normal
    comment: str = ""


class SpaceIn(BaseModel):
    name: str
    comment: str = ""


class ClassIn(BaseModel):
    ontologyId: int
    name: str
    parentName: str = ""
    comment: str = ""


class RelIn(BaseModel):
    ontologyId: int
    name: str
    subjClass: str
    objClass: str
    cardinality: str = "many"      # one / many
    nullable: bool = True
    inheritsFrom: str = ""
    comment: str = ""


class MapIn(BaseModel):
    ontologyId: int
    ontoType: str
    physicalType: str
    kind: str = "node"             # node / edge


class ImportIn(BaseModel):
    ontologyId: int
    text: str
    format: str = "ttl"            # ttl / yaml


# ===== V2 本体工作台：推理 / SHACL / SWRL / 版本管道 =====
class ReasonIn(BaseModel):
    onto_id: int
    reasoner: str = "HermiT"


class ConstraintIn(BaseModel):
    ontologyId: int = 0            # 更新 / 删除时定位所属本体
    name: str
    ctype: str = "Cardinality"     # Cardinality / Dependency / Disjoint / Value Range
    expr: str = ""
    severity: str = "Violation"    # Violation / Warning
    ok: bool = True


class RuleIn(BaseModel):
    rule_code: str = ""            # r1 / r2 ...，空则按序生成
    name: str = ""                 # 自然语言描述
    swrl: str = ""                 # SWRL 表达式（前因 → 后果）
    priority: str = "P1"           # P0 / P1 / P2
    enabled: bool = True
    hits: int = 0


class VersionCommitIn(BaseModel):
    note: str = ""                 # 提交说明 / 变更摘要


# ===== V2 编辑能力：事件 / 个体 / 时间 / 阶段 / 定义 / AI 命令 =====
class EventIn(BaseModel):
    name: str
    kind: str = "属性变化"
    description: str = ""
    rule_ref: str = ""
    severity: str = "info"         # info / ok / warn
    occurred_at: str = ""          # 空则取当前时间


class IndividualIn(BaseModel):
    iri: str
    type_name: str = ""
    props: str = ""
    note: str = ""


class TimelineIn(BaseModel):
    name: str
    ttype: str = "Instant"         # Instant / Interval
    rel: str = ""
    owner: str = ""
    pos: int = 0
    width: int = 10


class StageItem(BaseModel):
    stage_key: str
    name: str = ""
    description: str = ""
    deliverables: str = ""
    status: str = "未开始"


class StagesIn(BaseModel):
    stages: List[StageItem]


class DefItem(BaseModel):
    def_key: str
    title: str = ""
    content: str = ""
    points: str = ""               # 要点，每行一条


class DefsIn(BaseModel):
    defs: List[DefItem]


class AiCommandIn(BaseModel):
    intent: str
    mode: str = "onto"             # onto / graph


class AiAnalyzeIn(BaseModel):
    """阶段 AI 分析生成：输入领域描述，返回结构化阶段产物（只生成不落库）"""
    stage_key: str                 # domain_analysis / concept_modeling / ... 7 阶段
    text: str                      # 领域描述 / 需求文本
    ontology_id: int = 0           # 可选，仅用于分析日志上下文
    mode: str = "onto"             # onto / graph


class ExecuteIn(BaseModel):
    command: str
    confirmed: bool = False
    source: str = "manual"         # manual / ai
