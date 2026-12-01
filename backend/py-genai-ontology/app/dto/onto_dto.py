# -*- coding: utf-8 -*-
"""本体知识服务请求模型（DTO 层，迁移自 app/main.py）"""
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
