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
    alias: str = ""
    category: str = ""             # 核心实体 / 主数据 / 业务单据 / 枚举字典
    pkHint: str = ""               # 唯一标识主键提示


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
    mode: str = "merge"            # merge=同名跳过增量合并 / replace=清空后按文件重建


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
    severity: str = ""             # 与 priority 同值（兼容前端提交 severity 的旧约定）
    enabled: bool = True
    hits: int = 0
    trigger_event_id: int = 0
    action_json: str = "{}"
    valid_interval_id: int = 0
    description: str = ""          # 自然语言规则（文档 YAML 的 natural）
    category: str = ""             # data=数据规则 / flow=流程规则
    rule_level: str = ""           # 规则层级（如 L1 / L2）
    bound_step: str = ""           # 流程规则绑定的步骤
    bound_event: str = ""          # 流程规则绑定的触发事件
    mapping_json: str = "{}"       # 规则映射 JSON（含 constrainedEntity / constrainedProps 等）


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
    artifacts_json: str = "{}"
    gate_json: str = "{}"


class PropIn(BaseModel):
    id: int = 0
    classId: int = 0
    className: str = ""
    name: str
    dataType: str = "xsd:string"
    nullable: bool = True
    defaultVal: str = ""
    enumValues: str = ""
    valueRange: str = ""
    isStateField: bool = False
    comment: str = ""


class StateTransitionIn(BaseModel):
    id: int = 0
    classId: int = 0
    className: str = ""
    propId: int = 0
    fromState: str = ""
    toState: str
    isInitial: bool = False
    isTerminal: bool = False
    eventDefId: int = 0
    ruleId: int = 0
    guardExpr: str = ""


class EventDefIn(BaseModel):
    id: int = 0
    eventCode: str = ""
    name: str
    className: str = ""
    triggerType: str = "属性变更"
    timeSemantics: str = "Instant"
    payload: str = "[]"
    description: str = ""
    triggerProps: str = "[]"       # JSON 数组：事件依托的对象字段
    condExpr: str = ""             # 触发条件，如「交易金额 > 50000」
    timeField: str = ""            # 生效时间字段（对象上的时间属性）
    graphNode: str = ""            # 映射到的物理图节点标签（第一个节点，兼容旧版）
    entityName: str = ""           # 属性映射对应的本体实体（第一个节点，兼容旧版）
    propMap: str = "[]"            # JSON 数组：[{eventProp, entityProp}] 事件属性 ⇄ 实体属性（第一个节点）
    nodeMap: str = "[]"            # JSON 数组：[{graphNode, entityName, props:[{eventProp, entityProp}]}] 多图节点映射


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


class AiDocAnalyzeIn(BaseModel):
    """文本分析（流水线步骤 0）：上传业务文档文本 → 大模型生成本体 YAML。"""
    doc_name: str = ""             # 文件名（仅用于提示与日志）
    text: str                      # 文档内容（docx 请先转为纯文本 / md）
    prompt: str = ""               # 完整提示词；非空时覆盖内置本体工程师提示词
    extra_prompt: str = ""         # 追加在提示词之后的补充要求
    ontology_id: int = 0           # 可选，仅用于分析日志上下文


class ExecuteIn(BaseModel):
    command: str
    confirmed: bool = False
    source: str = "manual"         # manual / ai


class AiBlueprintIn(BaseModel):
    """阶段 1 AI 架构蓝图输入：行业 + 需求 + 可选上下文 + 生成范围。"""
    industry: str = ""
    upper_ontology: str = ""
    mode: str = "from_scratch"     # from_scratch / incremental / reverse
    text: str = ""
    ref_schema: str = ""           # 可选：DDL / 图 Schema 文本
    ref_kb_ids: List[int] = []
    ref_graph_id: int = 0
    scopes: List[str] = []         # 空表示全部：classes/props/states/relations/constraints/events/rules/individuals/mappings
    confirm_assumptions: bool = False


class OntoQueryIn(BaseModel):
    """本体全模态检索与分析：8 类要素 + 5 种方式 + 双数据源 + 可选报告。"""
    oid: int = 0
    q: str = ""
    mode: str = "rag"              # rag / semantic / ai_analyze / fulltext / keyword
    top_k: int = 10
    ds: int = 0                    # 实例召回数据源，0 表示按本体映射自动选择
    source_mode: str = "onto"      # onto / file
    element_types: List[str] = []  # 空表示全部 8 类
    files: List[dict] = []         # [{name, text}]
    join_online: bool = False      # 文件源是否联合在线本体
    rerank: bool = True
    min_score: float = 0.0
    link_chains: bool = True
    hops: int = 1                 # 命中对象沿对象关系/继承向外扩展的跳数（1~5）
    max_nodes: int = 200          # 参与扩展与分析的实体类上限，0 表示不限
    report: bool = False
    embed_model: str = ""
    rerank_model: str = ""


class AiAssembleIn(BaseModel):
    """蓝图装配输入：按勾选将结构化产物写入真实业务表。"""
    blueprint: dict
    strategy: str = "merge"        # merge / upsert / replace
    stages: List[str] = []         # 空表示按选中条目自动推断
    selected: dict = {}            # {section: [id, ...]}，空表示全部
    commit_before: bool = True
    note: str = ""
