
# -*- coding: utf-8 -*-
"""本体知识服务存储层（PostgreSQL：本体空间/本体/类/关系规则/映射/数据源）

迁移自 app/storage.py；目录层级对齐 py-genai-rag-reranker 分层结构。
"""
import base64
import json, time, os, sys
from contextvars import ContextVar

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../py-genai-pg')))
from adapter import pg_dsn, to_pg, connect, rows as pg_rows, one as pg_one, run as pg_run, execute_script

DSN = pg_dsn('genai_ontology')

# ===== 审计上下文：从请求头 Authorization(JWT) 解析操作人 =====
_operator_ctx = ContextVar("onto_operator", default="system")


def current_operator():
    return _operator_ctx.get()


def _jwt_sub(auth: str) -> str:
    try:
        token = auth.split()[-1]
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        sub = json.loads(base64.urlsafe_b64decode(payload)).get("sub")
        return sub or "system"
    except Exception:
        return "system"


class AuditContextMiddleware:
    """纯 ASGI 中间件：在同一 task 内设置/清理操作人上下文"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            auth = headers.get(b"authorization", b"").decode("utf-8", "ignore")
            token = _operator_ctx.set(_jwt_sub(auth))
            try:
                await self.app(scope, receive, send)
            finally:
                _operator_ctx.reset(token)
        else:
            await self.app(scope, receive, send)


def conn():
    import psycopg2
    from psycopg2.extras import RealDictCursor
    c = psycopg2.connect(DSN)
    c.cursor_factory = RealDictCursor
    return c


# ===== 维度表种子数据：领域分类 + 枚举值（UI 下拉与后端校验共用唯一数据源） =====
DIM_DOMAINS = [
    ("structural",      "结构关系",   "类与类之间的结构关系，保存于 tb_onto_rel.rel_kind", "tb_onto_rel.rel_kind"),
    ("person_relation", "人物关系",   "人物之间的亲属/社会关系，用于家族族谱类本体", "tb_onto_rel.rel_kind"),
    ("belonging",       "所属关系",   "对象归属家族/辈分/组织/地点等的关系", "tb_onto_rel.rel_kind"),
    ("semantic",        "业务语义关系", "关系在业务上的语义分类，用于图展示与检索", "tb_onto_rel.semantic_kind"),
    ("mapping",         "映射关系",   "本体到物理数据的映射类型，保存于 tb_onto_mapping.kind", "tb_onto_mapping.kind"),
    ("event_flow",      "事件流关系", "事件类型之间的时序/因果/触发关系", "tb_onto_event_flow.rel_type"),
    ("time_stauts",        "时间关系",   "时间点/时间区间之间的关系（Allen 区间代数）及有效期约束", "tb_onto_temporal.rel_type"),
    ("status_relation", "状态关系",   "状态之间的迁移/依赖/互斥，以及对象对状态的依赖", "tb_onto_status_rel.rel_type"),
    ("dependency",      "依赖与规则关系", "规则、版本、对象之间的依赖与约束关系", "tb_onto_link.rel_kind"),
    ("rule_kind",       "规则类型",   "规则自身的种类（约束/推理/触发/校验等）", "tb_onto_rule.kind"),
    ("rule_relation",   "规则关系",   "规则与规则之间的组合/互斥/优先/推导关系", "tb_onto_rule_rel.rel_type"),
    ("cardinality",     "基数",       "关系两端允许的实例数量，保存于 tb_onto_rel.cardinality", "tb_onto_rel.cardinality"),
    ("version_relation", "版本谱系关系", "本体版本之间的分支/取代/兼容关系", "tb_onto_version_link.rel_kind"),
    ("status",          "生命周期状态", "本体及各对象的发布状态", "各对象 status"),
    ("scope",           "归属范围",   "本体归属领域或个人", "tb_ontology.scope"),
    ("authority",       "权威等级",   "跨本体合并冲突时的优先级", "tb_ontology.authority"),
    ("datasource_type", "数据源类型", "本体绑定的物理数据来源类型", "tb_data_source.type"),
    ("data_type",       "数据类型",     "属性/字段的数据类型，含日期/时间/日期时间等时间类型", "tb_onto_attr.data_type"),
    ("nullability",     "空值约束",     "定义层：属性是否允许为空（必填/可空/不适用）", "tb_onto_attr.required"),
    ("value_presence",  "值存在性",     "实例层：实际数据的值是否存在（有值/空串/null/默认值）", "实例数据校验"),
    ("uniqueness",      "唯一性约束",   "属性值的唯一性规则（唯一/主键/外键/可重复）", "tb_onto_attr.unique"),
]

DIM_ITEMS = [
    # structural
    ("structural", "inheritance", "继承", "is-a，子类继承父类的属性与关系，对应存量 parent_name", "子类→父类", 1, ""),
    ("structural", "association", "关联", "普通结构连接，无生命周期依赖", "双向/单向", 1, ""),
    ("structural", "composition", "组合", "强拥有，部分随整体创建与销毁", "整体→部分", 1, ""),
    ("structural", "aggregation", "聚合", "弱拥有，部分可独立存在", "整体→部分", 1, ""),
    ("structural", "dependency",  "依赖", "源的变更会影响目标", "依赖方→被依赖方", 1, ""),
    ("structural", "realization", "实现", "类实现接口或契约规则", "实现方→契约", 1, ""),
    # person_relation（人物关系：家族族谱/社会关系）
    ("person_relation", "father_of",       "父亲",     "主体是客体的父亲",           "父→子", 1, "存量值"),
    ("person_relation", "mother_of",       "母亲",     "主体是客体的母亲",           "母→子", 1, "存量值"),
    ("person_relation", "parent_of",       "父母",     "主体是客体的父或母（泛化）", "父母→子女", 1, ""),
    ("person_relation", "son_of",          "儿子",     "主体是客体的儿子",           "子→父母", 1, ""),
    ("person_relation", "daughter_of",     "女儿",     "主体是客体的女儿",           "女→父母", 1, ""),
    ("person_relation", "child_of",        "子女",     "主体是客体的子女（泛化）",   "子女→父母", 1, ""),
    ("person_relation", "spouse_of",       "配偶",     "主体与客体为夫妻",           "双向", 1, "存量值"),
    ("person_relation", "husband_of",      "丈夫",     "主体是客体的丈夫",           "夫→妻", 1, ""),
    ("person_relation", "wife_of",         "妻子",     "主体是客体的妻子",           "妻→夫", 1, ""),
    ("person_relation", "sibling_of",      "兄弟姐妹", "主体与客体为同辈手足",       "双向", 1, "存量值"),
    ("person_relation", "brother_of",      "兄弟",     "主体是客体的兄弟",           "双向", 1, ""),
    ("person_relation", "sister_of",       "姐妹",     "主体是客体的姐妹",           "双向", 1, ""),
    ("person_relation", "grandparent_of",  "祖辈",     "主体是客体的祖父母（泛化）", "祖→孙", 1, "存量值"),
    ("person_relation", "grandfather_of",  "祖父",     "主体是客体的祖父",           "祖→孙", 1, ""),
    ("person_relation", "grandmother_of",  "祖母",     "主体是客体的祖母",           "祖→孙", 1, ""),
    ("person_relation", "grandson_of",     "孙子",     "主体是客体的孙子",           "孙→祖", 1, ""),
    ("person_relation", "granddaughter_of","孙女",     "主体是客体的孙女",           "孙→祖", 1, ""),
    ("person_relation", "uncle_of",        "叔伯",     "主体是客体的叔伯",           "叔伯→侄", 1, ""),
    ("person_relation", "aunt_of",         "姑姨",     "主体是客体的姑姨",           "姑姨→侄", 1, ""),
    ("person_relation", "nephew_of",       "侄子",     "主体是客体的侄子",           "侄→叔伯", 1, ""),
    ("person_relation", "niece_of",        "侄女",     "主体是客体的侄女",           "侄→叔伯", 1, ""),
    ("person_relation", "cousin_of",       "堂表兄弟姐妹", "主体与客体为堂表同辈",   "双向", 1, ""),
    ("person_relation", "ancestor_of",     "祖先",     "主体是客体的直系祖先",       "祖→后", 1, ""),
    ("person_relation", "descendant_of",   "后代",     "主体是客体的直系后代",       "后→祖", 1, ""),
    ("person_relation", "mentor_of",       "师徒",     "主体是客体的师父/导师",      "师→徒", 1, ""),
    ("person_relation", "friend_of",       "朋友",     "主体与客体为朋友",           "双向", 1, ""),
    ("person_relation", "colleague_of",    "同事",     "主体与客体为同事",           "双向", 1, ""),
    # belonging（所属关系：家族/辈分/组织/地点归属）
    ("belonging", "belongs_to",              "属于",     "通用归属关系",                 "对象→所属", 1, "存量值"),
    ("belonging", "belongs_to_family",       "属于家族", "人物属于某家族",               "人→家族", 1, ""),
    ("belonging", "belongs_to_generation",   "属于辈分", "人物属于某辈分，如家族族谱",   "人→辈分", 1, "存量值"),
    ("belonging", "belongs_to_household",    "属于家庭", "人物属于某户/家庭",           "人→家庭", 1, ""),
    ("belonging", "belongs_to_clan",         "属于宗族", "人物属于某宗族/姓氏分支",     "人→宗族", 1, ""),
    ("belonging", "belongs_to_org",          "属于组织", "人物属于某公司/机构",         "人→组织", 1, ""),
    ("belonging", "belongs_to_dept",         "属于部门", "人物属于某部门",               "人→部门", 1, ""),
    ("belonging", "belongs_to_team",         "属于团队", "人物属于某项目团队",           "人→团队", 1, ""),
    ("belonging", "member_of",               "成员",     "个体是某群体的成员",           "成员→群体", 1, ""),
    ("belonging", "leader_of",               "领导",     "主体领导某组织或团队",         "领导→组织", 1, ""),
    ("belonging", "subordinate_of",          "下属",     "主体是某人的下属",             "下属→上级", 1, ""),
    ("belonging", "founder_of",              "创立",     "主体创立了某组织",             "人→组织", 1, ""),
    ("belonging", "owner_of",                "拥有",     "主体拥有某对象或资产",         "拥有者→物", 1, ""),
    ("belonging", "affiliated_with",         "隶属",     "机构之间的隶属/挂靠关系",     "下级→上级", 1, ""),
    ("belonging", "located_in",              "位于",     "对象位于某地点",               "对象→地点", 1, ""),
    ("belonging", "resident_of",             "居住于",   "人物居住于某地",               "人→地点", 1, ""),
    ("belonging", "native_of",               "祖籍",     "人物祖籍某地",                 "人→地点", 1, ""),
    ("belonging", "generation_of",           "辈分包含", "辈分包含成员（反向 belongs_to_generation）", "辈分→人", 1, "存量值"),
    ("belonging", "join_project",            "参与项目", "人员参与项目，如组织管理本体 a1→b1", "人→项目", 1, "存量值"),
    ("belonging", "participant_of",          "参与者",   "对象参与某活动/事件/项目",     "参与者→活动", 1, ""),
    # person_relation 补充（存量 + 常见姻亲/继养）
    ("person_relation", "head_of",           "族长管辖", "族长管辖族人",                 "族长→族人", 1, "存量值"),
    ("person_relation", "inherits_rank",     "继承爵位", "族长爵位继承",                 "继承者→前任", 1, "存量值"),
    ("person_relation", "married_in",        "嫁入",     "人物通过婚姻加入某婚姻/家族", "人→婚姻", 1, "存量值"),
    ("person_relation", "father_in_law_of",  "岳父/公公", "主体是客体的岳父或公公",       "长辈→晚辈", 1, ""),
    ("person_relation", "mother_in_law_of",  "岳母/婆婆", "主体是客体的岳母或婆婆",       "长辈→晚辈", 1, ""),
    ("person_relation", "son_in_law_of",     "女婿",     "主体是客体的女婿",             "女婿→岳家", 1, ""),
    ("person_relation", "daughter_in_law_of","儿媳",     "主体是客体的儿媳",             "儿媳→婆家", 1, ""),
    ("person_relation", "stepfather_of",     "继父",     "主体是客体的继父",             "继父→继子", 1, ""),
    ("person_relation", "stepmother_of",     "继母",     "主体是客体的继母",             "继母→继子", 1, ""),
    ("person_relation", "adopted_child_of",  "养子女",   "主体是客体的养子女",           "养子女→养父母", 1, ""),
    ("person_relation", "twin_of",           "双胞胎",   "主体与客体为双胞胎",           "双向", 1, ""),
    # 历史婚姻/关系（便捷枚举：直接可选；规范建模=spouse_of + valid_to 终止 + status_relation.terminates）
    ("person_relation", "ex_spouse_of",      "前配偶",   "主体与客体曾为配偶，现已终止（泛化）", "双向", 1, "规范:spouse_of+ended"),
    ("person_relation", "ex_wife_of",        "前妻",     "主体是客体的前妻",                 "前妻→前夫", 1, "规范:wife_of+ended"),
    ("person_relation", "ex_husband_of",     "前夫",     "主体是客体的前夫",                 "前夫→前妻", 1, "规范:husband_of+ended"),
    ("person_relation", "divorced_from",     "离婚",     "主体与客体已解除婚姻关系",         "双向", 1, ""),
    ("person_relation", "separated_from",    "分居",     "主体与客体分居但婚姻未解除",       "双向", 1, ""),
    ("person_relation", "remarried_with",    "再婚",     "主体与客体在各自前段婚姻结束后再婚", "双向", 1, ""),
    ("person_relation", "ex_father_in_law_of","前岳父/公公", "主体曾是客体的岳父或公公",      "长辈→晚辈", 1, ""),
    ("person_relation", "ex_mother_in_law_of","前岳母/婆婆", "主体曾是客体的岳母或婆婆",      "长辈→晚辈", 1, ""),
    # semantic
    ("semantic", "kinship",     "亲属",    "父子/配偶等亲属语义，如 father_of、spouse_of", "主体→客体", 1, ""),
    ("semantic", "part_of",     "组成",    "部分属于整体", "部分→整体", 1, ""),
    ("semantic", "ownership",   "归属",    "拥有者与被拥有物", "拥有者→物", 1, ""),
    ("semantic", "membership",  "成员",    "个体属于组织或群体", "成员→组织", 1, ""),
    ("semantic", "location",    "位置",    "对象或事件位于某地", "对象→地点", 1, ""),
    ("semantic", "causal",      "因果",    "原因导致结果", "因→果", 1, ""),
    ("semantic", "time_stauts",    "时序",    "时间先后关系", "先→后", 1, ""),
    ("semantic", "provenance",  "来源派生", "结论派生自证据或数据", "派生→来源", 1, ""),
    ("semantic", "reference",   "引用",    "弱语义引用，不蕴含生命周期依赖", "引用方→被引用方", 1, ""),
    # mapping
    ("mapping", "node",     "实体映射",  "本体类映射到物理表/图节点", "本体→物理", 1, "存量值"),
    ("mapping", "edge",     "关系映射",  "关系映射到外键或边表", "本体→物理", 1, "存量值"),
    ("mapping", "property", "属性映射",  "属性映射到字段", "本体→物理", 0, "待开放"),
    ("mapping", "event",    "事件映射",  "事件类型映射到事件表", "本体→物理", 0, "待开放"),
    ("mapping", "rule",     "规则映射",  "规则映射到校验逻辑或触发器", "本体→物理", 0, "待开放"),
    ("mapping", "alias",    "别名映射",  "同名异义消歧", "本体→物理", 0, "待开放"),
    # event_flow
    ("event_flow", "before",    "早于",       "事件严格先于另一事件",    "前→后", 1, ""),
    ("event_flow", "after",     "晚于",       "事件严格晚于另一事件",    "后→前", 1, ""),
    ("event_flow", "overlaps",  "时间重叠",   "两事件区间部分交叉",      "双向", 1, ""),
    ("event_flow", "during",    "期间",       "事件发生在另一事件期间",  "子→父", 1, ""),
    ("event_flow", "contains",  "包含",       "事件包含另一事件",        "父→子", 1, ""),
    ("event_flow", "meets",     "紧接",       "前事件结束即后事件开始",  "前→后", 1, ""),
    ("event_flow", "causes",    "导致",       "因果驱动，前事件是原因",  "因→果", 1, ""),
    ("event_flow", "triggers",  "触发",       "条件满足后触发事件",      "条件→事件", 1, ""),
    ("event_flow", "enables",   "允许",       "前置事件使后置事件可执行", "允许方→被执行方", 1, ""),
    ("event_flow", "prevents",  "阻止",       "前置事件阻止后置事件",    "阻止方→被阻止方", 1, ""),
    ("event_flow", "part_of",   "子事件",     "组合事件中的子步骤",      "子→父", 1, ""),
    # time_stauts（时间关系：Allen 区间代数 13 种 + 有效期语义）
    ("time_stauts", "before",          "早于",     "区间A结束早于区间B开始（不接触）", "A→B", 1, ""),
    ("time_stauts", "after",           "晚于",     "区间A开始晚于区间B结束",         "A→B", 1, ""),
    ("time_stauts", "meets",           "紧接",     "A结束时刻等于B开始时刻",         "A→B", 1, ""),
    ("time_stauts", "met_by",          "被紧接",   "A开始时刻等于B结束时刻",         "A→B", 1, ""),
    ("time_stauts", "overlaps",        "重叠",     "A开始早于B且部分覆盖B",          "A→B", 1, ""),
    ("time_stauts", "overlapped_by",   "被重叠",   "B开始早于A且部分覆盖A",          "A→B", 1, ""),
    ("time_stauts", "during",          "期间",     "A完全位于B的时间区间内",         "A→B", 1, ""),
    ("time_stauts", "contains",        "包含",     "A的时间区间完全包含B",           "A→B", 1, ""),
    ("time_stauts", "starts",          "同时开始", "A与B开始时刻相同但A先结束",       "A→B", 1, ""),
    ("time_stauts", "started_by",      "被同时开始", "B与A开始时刻相同但B先结束",   "A→B", 1, ""),
    ("time_stauts", "finishes",        "同时结束", "A与B结束时刻相同但A开始更晚",     "A→B", 1, ""),
    ("time_stauts", "finished_by",     "被同时结束", "B与A结束时刻相同但B开始更晚", "A→B", 1, ""),
    ("time_stauts", "equal",           "相等",     "A与B时间区间完全相同",           "双向", 1, ""),
    ("time_stauts", "same_time",       "同时",     "两时间点相同",                   "双向", 1, ""),
    ("time_stauts", "concurrent_with", "并发",     "时间上并行发生，无先后因果",     "双向", 1, ""),
    ("time_stauts", "valid_during",    "有效于",   "数据在该时间段内有效（valid_from/to）", "对象→时间段", 1, ""),
    ("time_stauts", "valid_before",    "先于生效", "对象在另一对象生效之前有效",     "A→B", 1, ""),
    ("time_stauts", "valid_after",     "后于生效", "对象在另一对象生效之后有效",     "A→B", 1, ""),
    ("time_stauts", "supersedes_time", "时效取代", "新有效期覆盖旧有效期（同实体）", "新→旧", 1, ""),
    ("time_stauts", "overlaps_valid",  "有效期重叠", "两对象有效期存在交叉（检查告警）", "双向", 1, ""),
    ("time_stauts", "starts_at",       "开始时间", "对象/事件的起始时刻（对应 valid_from / start_time 字段）", "对象→时间点", 1, ""),
    ("time_stauts", "ends_at",         "结束时间", "对象/事件的终止时刻（对应 valid_to / end_time 字段）", "对象→时间点", 1, ""),
    ("time_stauts", "between",         "介于…之间", "时间点/对象落在指定的起止时间之间（需配置上下界）", "对象→[起,止]", 1, ""),
    # status_relation（状态关系：迁移/依赖/互斥）
    ("status_relation", "transitions_to",    "迁移至",     "状态A可转移到状态B",             "A→B", 1, ""),
    ("status_relation", "requires_state",    "状态前提",   "对象生效要求另一对象处于某状态", "对象→对象状态", 1, ""),
    ("status_relation", "depends_on_state",  "状态依赖",   "本对象状态依赖另一对象状态",     "对象→对象", 1, ""),
    ("status_relation", "gated_by_state",    "状态门控",   "另一对象的状态作为开关门控",     "门控→被门控", 1, ""),
    ("status_relation", "excludes_state",    "状态互斥",   "两个状态不能同时成立",           "双向", 1, ""),
    ("status_relation", "coexists_with",     "状态共存",   "两个状态可以同时成立",           "双向", 1, ""),
    ("status_relation", "precedes_state",    "状态先于",   "状态A必须先于状态B出现",         "A→B", 1, ""),
    ("status_relation", "invalidates",       "使失效",     "进入状态A导致对象B失效",         "A→B", 1, ""),
    ("status_relation", "activates",         "激活",       "状态A触发对象B进入生效状态",     "A→B", 1, ""),
    ("status_relation", "suspends",          "暂停",       "状态A使对象B临时停止",           "A→B", 1, ""),
    ("status_relation", "restores",          "恢复",       "状态A使对象B恢复到先前状态",     "A→B", 1, ""),
    ("status_relation", "supersedes_state",  "状态取代",   "新状态覆盖旧状态定义",           "新→旧", 1, ""),
    ("status_relation", "inherits_state",    "状态继承",   "子类状态定义继承父类",           "子→父", 1, ""),
    ("status_relation", "conflicts_state",   "状态冲突",   "两状态定义存在语义冲突",         "双向", 1, ""),
    ("status_relation", "terminates",        "终止",       "对象A的生效导致关系B终止，如离婚终止婚姻（配 valid_to）", "A→B", 1, ""),
    ("status_relation", "terminated_by",     "被终止",     "关系B因对象A而终止（terminates 反向）", "B→A", 1, ""),
    ("status_relation", "expires",           "到期",       "有效期届满后关系自动失效",       "对象→关系", 1, ""),
    ("status_relation", "revokes",           "撤销",       "显式撤销先前生效的关系/授权",     "撤销方→被撤销", 1, ""),
    # dependency
    ("dependency", "depends_on",    "依赖于",   "当前对象生效依赖另一对象",   "依赖方→被依赖方", 1, ""),
    ("dependency", "derives_from",  "派生自",   "结论或数据来源于另一对象",   "派生→来源", 1, ""),
    ("dependency", "conflicts_with","冲突",    "两个对象语义互斥，不能同时生效", "双向", 1, ""),
    ("dependency", "supersedes",    "取代",     "新版本覆盖旧版本",           "新→旧", 1, ""),
    ("dependency", "replaces",      "替换",     "等价替换，语义不变",         "替代→原", 1, ""),
    ("dependency", "validates",     "校验",     "规则校验某类或属性",         "规则→被校验对象", 1, ""),
    ("dependency", "references",    "引用",     "弱依赖，仅引用不约束",       "引用方→被引用方", 1, ""),
    ("dependency", "blocks",        "阻断",     "不满足则流程不能继续",       "阻断方→被阻断方", 1, ""),
    ("dependency", "enables",       "启用",     "满足后启用另一对象",         "启用方→被启用方", 1, ""),
    ("dependency", "requires",      "必需依赖", "强依赖：缺少则当前对象无法生效（区别于 depends_on 弱依赖）", "依赖方→被依赖方", 1, ""),
    ("dependency", "constrains",    "约束",     "限制另一对象的取值范围或行为", "约束方→被约束方", 1, ""),
    ("dependency", "triggers",      "触发",     "条件满足时触发另一对象执行", "触发方→被触发方", 1, ""),
    ("dependency", "inhibits",      "抑制",     "压制或降低另一对象的生效", "抑制方→被抑制方", 1, ""),
    ("dependency", "guards",        "守卫",     "作为前置守卫条件，通过后才继续", "守卫→被守卫", 1, ""),
    ("dependency", "overrides",     "覆盖",     "运行时覆盖另一对象的定义（区别于版本 supersedes）", "覆盖方→被覆盖方", 1, ""),
    ("dependency", "co_depends_on", "互相依赖", "两个对象互相依赖，形成环需检查", "双向", 1, ""),
    ("dependency", "affects",       "影响",     "源变化会影响目标，弱于 depends_on", "影响方→被影响方", 1, ""),
    ("dependency", "governs",       "支配",     "规则/策略支配某对象的行为", "规则→对象", 1, ""),
    ("dependency", "implements",    "实现契约", "对象实现某接口/契约规则", "实现方→契约", 1, ""),
    ("dependency", "consumes",      "消费",     "对象消费另一对象提供的资源", "消费方→资源", 1, ""),
    ("dependency", "provides",      "提供",     "对象向另一对象提供资源/能力", "提供方→消费方", 1, ""),
    # rule_kind（规则类型）
    ("rule_kind", "constraint",     "约束规则", "限制类/属性/关系的取值或基数，违反则报错", "—", 1, ""),
    ("rule_kind", "inference",      "推理规则", "IF-THEN 推导出新结论或新关系",       "—", 1, ""),
    ("rule_kind", "trigger",        "触发规则", "条件满足时触发动作或状态变更",       "—", 1, ""),
    ("rule_kind", "validation",     "校验规则", "校验数据合法性（格式/范围/枚举）",   "—", 1, ""),
    ("rule_kind", "derivation",     "派生规则", "由源属性计算出派生属性",             "—", 1, ""),
    ("rule_kind", "access_control", "权限规则", "控制对象的读写访问权限",             "—", 1, ""),
    ("rule_kind", "quality",        "质量规则", "数据质量标准（完整/一致/唯一）",     "—", 1, ""),
    ("rule_kind", "temporal_rule",  "时效规则", "基于有效时间范围的规则",             "—", 1, ""),
    # rule_relation（规则之间的关系）
    ("rule_relation", "composes",       "组合",     "多条规则组合成一条复合规则",           "部分→整体", 1, ""),
    ("rule_relation", "part_of",        "子规则",   "本规则是某复合规则的一部分",           "子→父", 1, ""),
    ("rule_relation", "mutually_exclusive","互斥",  "两规则不能同时生效",                   "双向", 1, ""),
    ("rule_relation", "has_priority",   "优先级",   "规则B的优先级高于规则A",               "低→高", 1, ""),
    ("rule_relation", "overrides",      "覆盖",     "高优先级规则覆盖低优先级规则",         "覆盖方→被覆盖方", 1, ""),
    ("rule_relation", "derives",        "推导",     "本规则由另一规则推导而来",             "派生→来源", 1, ""),
    ("rule_relation", "conflicts",      "冲突",     "两规则结论矛盾，需一致性检查告警",     "双向", 1, ""),
    ("rule_relation", "depends_on",     "依赖",     "本规则生效依赖另一规则",               "依赖方→被依赖方", 1, ""),
    ("rule_relation", "validates",      "校验",     "本规则校验另一规则的输入/输出",         "校验方→被校验方", 1, ""),
    ("rule_relation", "supersedes",     "取代",     "新版本规则取代旧版本",                 "新→旧", 1, ""),
    ("rule_relation", "refines",        "细化",     "本规则是另一规则的细化特例",           "细化→被细化", 1, ""),
    ("rule_relation", "generalizes",    "泛化",     "本规则是另一规则的泛化",               "泛化→被泛化", 1, ""),
    # cardinality
    ("cardinality", "one",          "1..1",     "一对一，存量 one",             "—", 1, "存量值"),
    ("cardinality", "many",         "1..N",     "一对多，存量 many",            "—", 1, "存量值"),
    ("cardinality", "zero_or_one",  "0..1",     "零或一，等价于 one 且 nullable=1", "—", 0, "用 one+nullable 表达"),
    ("cardinality", "zero_or_many", "0..N",     "零或多，等价于 many 且 nullable=1", "—", 0, "用 many+nullable 表达"),
    # version_relation
    ("version_relation", "based_on",        "基于",     "当前版本基于某版本创建",   "新→旧", 1, ""),
    ("version_relation", "supersedes",      "取代",     "当前版本取代前一版本",     "新→旧", 1, ""),
    ("version_relation", "forked_from",     "分叉自",   "从某版本分出独立分支",     "分支→主干", 1, ""),
    ("version_relation", "merges",          "合并自",   "由多个分支合并而来",       "合并→分支", 1, ""),
    ("version_relation", "compatible_with", "兼容",     "跨版本可互操作",           "双向", 1, ""),
    # status
    ("status", "new",        "新建",     "刚创建，尚未正式提交或编辑",   "—", 1, ""),
    ("status", "draft",      "草稿",     "编辑中，不对外生效",           "—", 1, ""),
    ("status", "active",     "生效",     "正常可用，默认状态",           "—", 1, "存量值"),
    ("status", "frozen",     "冻结",     "只读锁定，不可编辑",           "—", 1, ""),
    ("status", "deprecated", "废弃",     "不推荐新引用，检查时告警",     "—", 1, ""),
    ("status", "archived",   "归档",     "历史保留，不参与查询",         "—", 1, ""),
    ("status", "disabled",   "停用",     "规则保留定义但不执行",         "—", 1, ""),
    ("status", "broken",     "失效",     "映射指向的物理对象已不存在",   "—", 1, ""),
    # scope
    ("scope", "domain",   "领域本体", "领域级共享本体，对全空间可见", "—", 1, "存量值"),
    ("scope", "personal", "个人本体", "个人私有本体，仅创建者可见",   "—", 1, ""),
    # authority
    ("authority", "normal", "普通",   "默认权威等级",                       "—", 1, "存量值"),
    ("authority", "high",   "高权威", "跨本体合并冲突时优先采用该本体定义", "—", 1, "存量值"),
    # datasource_type
    ("datasource_type", "builtin-demo", "内置示例", "内置演示数据（非真实图谱）", "—", 1, "存量值"),
    ("datasource_type", "graph-ref",    "图谱引用", "引用知识图谱实例（按被引用图谱 db_type 决定 SQL/N4）", "—", 1, "存量值"),
    ("datasource_type", "neo4j",        "Neo4j",    "直连 Neo4j 图数据库", "—", 1, ""),
    ("datasource_type", "sql",          "SQL",      "直连关系数据库",       "—", 1, ""),
    ("datasource_type", "postgresql",   "PostgreSQL", "知识图谱 db_type 的实际取值（SQL 关系库）", "—", 1, "alias:sql"),
    # data_type（数据类型：标量 / 时间 / 复合 / 引用）
    ("data_type", "string",           "字符串",     "定长/变长文本",                   "—", 1, ""),
    ("data_type", "text",             "长文本",     "不限长度文本，如备注、正文",       "—", 1, ""),
    ("data_type", "integer",          "整数",       "整数类型",                        "—", 1, ""),
    ("data_type", "decimal",          "小数",       "定点小数，金额/精度敏感场景",     "—", 1, ""),
    ("data_type", "float",            "浮点数",     "单精度浮点",                      "—", 1, ""),
    ("data_type", "double",           "双精度",     "双精度浮点",                      "—", 1, ""),
    ("data_type", "boolean",          "布尔",       "true/false",                      "—", 1, ""),
    ("data_type", "date",             "日期",       "仅日期，ISO 8601 YYYY-MM-DD",     "—", 1, "ISO8601"),
    ("data_type", "time",             "时间",       "仅时刻，ISO 8601 HH:mm:ss，无日期", "—", 1, "ISO8601"),
    ("data_type", "datetime",         "日期时间",   "日期+时间，无时区，YYYY-MM-DD HH:mm:ss", "—", 1, "ISO8601"),
    ("data_type", "timestamp",        "时间戳",     "日期+时间+时区，绝对时刻",        "—", 1, "ISO8601"),
    ("data_type", "duration",         "时长",       "时间段，如 P1D / 3 小时",         "—", 1, "ISO8601"),
    ("data_type", "year",             "年份",       "仅年份，如 2026",                "—", 1, ""),
    ("data_type", "year_month",       "年月",       "YYYY-MM，如 2026-11",            "—", 1, ""),
    ("data_type", "enum",             "枚举",       "从维度表/枚举集中取值",           "—", 1, ""),
    ("data_type", "ref",              "引用",       "引用另一个类的实例（外键语义）",  "—", 1, ""),
    ("data_type", "json",             "JSON",       "结构化 JSON 对象/数组",           "—", 1, ""),
    ("data_type", "array",            "数组",       "同类型值列表",                    "—", 1, ""),
    ("data_type", "blob",             "二进制",     "字节流/文件",                     "—", 1, ""),
    ("data_type", "uuid",             "UUID",       "全局唯一标识符",                  "—", 1, ""),
    # nullability（定义层空值约束）
    ("nullability", "required",       "必填",       "不允许为空，必须提供值",          "—", 1, "nullable=0"),
    ("nullability", "optional",       "可选",       "允许为空，但非空时必须合法",      "—", 1, "nullable=1"),
    ("nullability", "not_null",       "非空",       "显式 NOT NULL 约束",             "—", 1, ""),
    ("nullability", "nullable",       "可空",       "显式允许 NULL",                  "—", 1, ""),
    ("nullability", "not_applicable", "不适用",     "该属性在特定上下文无意义",        "—", 1, ""),
    ("nullability", "conditionally_required", "条件必填", "满足特定条件时必填",        "—", 1, ""),
    # value_presence（实例层值存在性）
    ("value_presence", "present",      "有值",       "字段存在且包含有效值",           "—", 1, ""),
    ("value_presence", "absent",       "缺失",       "字段未出现在数据中",             "—", 1, ""),
    ("value_presence", "null",         "空值NULL",   "字段存在但值为 NULL",            "—", 1, ""),
    ("value_presence", "empty_string", "空字符串",   "字段存在但为空字符串",           "—", 1, ""),
    ("value_presence", "empty_collection", "空集合", "字段存在但数组/集合为空",        "—", 1, ""),
    ("value_presence", "defaulted",    "取默认值",   "未提供值，采用定义中的默认值",    "—", 1, ""),
    ("value_presence", "unknown",      "未知",       "值来源不明或尚未采集",           "—", 1, ""),
    # uniqueness（唯一性约束）
    ("uniqueness", "unique",       "唯一",       "取值在范围内不重复",              "—", 1, ""),
    ("uniqueness", "non_unique",   "可重复",     "允许重复值",                      "—", 1, ""),
    ("uniqueness", "primary_key",  "主键",       "唯一且非空，标识实体",            "—", 1, ""),
    ("uniqueness", "foreign_key",  "外键",       "引用另一实体的主键",              "—", 1, ""),
    ("uniqueness", "business_key", "业务键",     "业务上唯一标识，可能非物理主键",   "—", 1, ""),
    ("uniqueness", "scoped_unique","范围内唯一", "在特定范围（如父对象内）唯一",     "—", 1, ""),
    ("uniqueness", "compound_unique", "联合唯一", "多属性组合唯一",                 "—", 1, ""),
]


def _seed_dims_pg():
    """维度种子（PG）：UPSERT 保留用户改过的 label/description，仅校准 sort_order"""
    for i, (code, name, desc, applies) in enumerate(DIM_DOMAINS):
        pg_run(DSN, "INSERT INTO tb_dim_onto_domain(code,name,description,applies_to,sort_order) VALUES(?,?,?,?,?) "
                    "ON CONFLICT(code) DO UPDATE SET sort_order=excluded.sort_order",
               (code, name, desc, applies, i))
    for i, (domain, code, label, desc, direction, supported, extra) in enumerate(DIM_ITEMS):
        pg_run(DSN, "INSERT INTO tb_dim_onto_item(domain_code,code,label,description,direction,supported,extra,sort_order) "
                    "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(domain_code,code) DO UPDATE SET sort_order=excluded.sort_order",
               (domain, code, label, desc, direction, supported, extra or '{}', i))


def _seed_dims(c):
    """兼容旧签名"""
    _seed_dims_pg()


def init_db():
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_onto_space(
          id SERIAL PRIMARY KEY, name TEXT NOT NULL,
          description TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_ontology(
          id SERIAL PRIMARY KEY, name TEXT NOT NULL, scope TEXT DEFAULT 'domain',
          namespace TEXT DEFAULT '', authority TEXT DEFAULT 'normal', version TEXT DEFAULT 'v1',
          status TEXT DEFAULT 'active', comment TEXT DEFAULT '', space_id INTEGER DEFAULT 0,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_onto_class(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          name TEXT NOT NULL, parent_name TEXT DEFAULT '', comment TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS tb_onto_rel(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          name TEXT NOT NULL, subj_class TEXT NOT NULL, obj_class TEXT NOT NULL,
          cardinality TEXT DEFAULT 'many',
          nullable INTEGER DEFAULT 1, inherits_from TEXT DEFAULT '', comment TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS tb_onto_mapping(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          onto_type TEXT NOT NULL, physical_type TEXT NOT NULL, kind TEXT DEFAULT 'node');
        CREATE TABLE IF NOT EXISTS tb_data_source(
          id SERIAL PRIMARY KEY, name TEXT NOT NULL, type TEXT DEFAULT 'builtin-demo',
          config TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_onto_version(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL, version_no INTEGER NOT NULL,
          op TEXT NOT NULL, note TEXT DEFAULT '', snapshot TEXT DEFAULT '{}',
          label TEXT DEFAULT '', env TEXT DEFAULT '测试环境', state TEXT DEFAULT '验证中',
          commit_note TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_onto_constraint(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL, name TEXT NOT NULL,
          ctype TEXT DEFAULT 'Cardinality', expr TEXT DEFAULT '', severity TEXT DEFAULT 'warning',
          ok INTEGER DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_onto_rule(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL, rule_code TEXT DEFAULT '',
          name TEXT NOT NULL, swrl TEXT DEFAULT '', priority TEXT DEFAULT 'P1', severity TEXT DEFAULT 'P1',
          enabled INTEGER DEFAULT 1, hits INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_onto_event(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL, event_code TEXT DEFAULT '',
          name TEXT NOT NULL, kind TEXT DEFAULT '', description TEXT DEFAULT '',
          rule_ref TEXT DEFAULT '', severity TEXT DEFAULT 'info', occurred_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_onto_individual(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL, iri TEXT DEFAULT '',
          type_name TEXT DEFAULT '', props TEXT DEFAULT '{}', check_result TEXT DEFAULT '通过',
          note TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_onto_temporal(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL, name TEXT NOT NULL,
          ttype TEXT DEFAULT 'Interval', rel TEXT DEFAULT '', owner TEXT DEFAULT '',
          pos INTEGER DEFAULT 0, width INTEGER DEFAULT 10, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_foundry_object_type(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          api_name TEXT NOT NULL, label TEXT DEFAULT '', primary_key TEXT DEFAULT '',
          source_table TEXT DEFAULT '', description TEXT DEFAULT '',
          required_props TEXT DEFAULT '[]', meta TEXT DEFAULT '{}',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(ontology_id, api_name));
        CREATE TABLE IF NOT EXISTS tb_foundry_link_type(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          api_name TEXT NOT NULL, label TEXT DEFAULT '',
          source_object TEXT NOT NULL, target_object TEXT NOT NULL,
          cardinality TEXT DEFAULT 'many', inverse_name TEXT DEFAULT '',
          required INTEGER DEFAULT 0, description TEXT DEFAULT '', meta TEXT DEFAULT '{}',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(ontology_id, api_name));
        CREATE TABLE IF NOT EXISTS tb_foundry_property_type(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          api_name TEXT NOT NULL, object_type TEXT NOT NULL,
          data_type TEXT DEFAULT 'string', cardinality TEXT DEFAULT 'one',
          required INTEGER DEFAULT 0, source_column TEXT DEFAULT '',
          description TEXT DEFAULT '', meta TEXT DEFAULT '{}',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(ontology_id, api_name, object_type));
        CREATE TABLE IF NOT EXISTS tb_foundry_action_type(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          api_name TEXT NOT NULL, label TEXT DEFAULT '', object_type TEXT DEFAULT '',
          status_from TEXT DEFAULT '', status_to TEXT DEFAULT '',
          side_effect TEXT DEFAULT '', rule_ref TEXT DEFAULT '',
          description TEXT DEFAULT '', meta TEXT DEFAULT '{}',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(ontology_id, api_name));
        CREATE TABLE IF NOT EXISTS tb_foundry_lineage(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          source_kind TEXT DEFAULT 'table', source_name TEXT DEFAULT '', source_field TEXT DEFAULT '',
          target_kind TEXT DEFAULT 'property', target_name TEXT DEFAULT '', target_field TEXT DEFAULT '',
          transform TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_owl_check_report(
          id SERIAL PRIMARY KEY, ontology_id INTEGER NOT NULL,
          profile TEXT DEFAULT 'OWL 2 DL', consistent INTEGER DEFAULT 1,
          errors INTEGER DEFAULT 0, warnings INTEGER DEFAULT 0,
          report TEXT DEFAULT '{}', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_foundry_obj_onto ON tb_foundry_object_type(ontology_id);
        CREATE INDEX IF NOT EXISTS idx_foundry_link_onto ON tb_foundry_link_type(ontology_id);
        CREATE INDEX IF NOT EXISTS idx_owl_report_onto ON tb_owl_check_report(ontology_id, id DESC);
        CREATE TABLE IF NOT EXISTS tb_audit_log(
          id SERIAL PRIMARY KEY,
          module TEXT NOT NULL DEFAULT 'ontology',
          target_type TEXT NOT NULL,
          target_id INTEGER DEFAULT 0,
          target_name TEXT DEFAULT '',
          op TEXT NOT NULL,
          detail TEXT DEFAULT '',
          operator TEXT DEFAULT 'system',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_audit_target ON tb_audit_log(module, target_id, id DESC);
        CREATE TABLE IF NOT EXISTS tb_dim_onto_domain(
          id SERIAL PRIMARY KEY,
          code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
          description TEXT DEFAULT '', applies_to TEXT DEFAULT '',
          sort_order INTEGER DEFAULT 0, enabled INTEGER DEFAULT 1,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_dim_onto_item(
          id SERIAL PRIMARY KEY,
          domain_code TEXT NOT NULL, code TEXT NOT NULL, label TEXT NOT NULL,
          description TEXT DEFAULT '', direction TEXT DEFAULT '',
          supported INTEGER DEFAULT 1, extra TEXT DEFAULT '{}',
          sort_order INTEGER DEFAULT 0, enabled INTEGER DEFAULT 1,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(domain_code, code));
        CREATE INDEX IF NOT EXISTS idx_dim_onto_item_domain ON tb_dim_onto_item(domain_code, sort_order);
        CREATE INDEX IF NOT EXISTS idx_onto_class ON tb_onto_class(ontology_id);
        CREATE INDEX IF NOT EXISTS idx_onto_rel ON tb_onto_rel(ontology_id);
        CREATE INDEX IF NOT EXISTS idx_onto_version ON tb_onto_version(ontology_id, version_no);
        """)
    _seed_dims_pg()



def migrate_ensure_space():
    """本体必须归属本体空间：保证至少一个空间存在，并把未归属的存量本体归入默认空间"""
    if not one("SELECT id FROM tb_onto_space LIMIT 1"):
        run("INSERT INTO tb_onto_space(name, description) VALUES('默认空间','系统自动创建')")
    d = one("SELECT id FROM tb_onto_space ORDER BY id LIMIT 1")
    run("UPDATE tb_ontology SET space_id=? WHERE space_id IS NULL OR space_id=0", (d["id"],))


def migrate_ensure_v2():
    """v2 增量迁移：存量库 tb_onto_version 缺列补齐（新表由 init_db 的 CREATE IF NOT EXISTS 保证）"""
    for table, col, ddl in (
        ("tb_onto_version", "label", "ALTER TABLE tb_onto_version ADD COLUMN label TEXT DEFAULT ''"),
        ("tb_onto_version", "env", "ALTER TABLE tb_onto_version ADD COLUMN env TEXT DEFAULT '测试环境'"),
        ("tb_onto_version", "state", "ALTER TABLE tb_onto_version ADD COLUMN state TEXT DEFAULT '验证中'"),
        ("tb_onto_version", "commit_note", "ALTER TABLE tb_onto_version ADD COLUMN commit_note TEXT DEFAULT ''"),
        ("tb_onto_rule", "severity", "ALTER TABLE tb_onto_rule ADD COLUMN severity TEXT DEFAULT 'P1'"),
        ("tb_onto_rule", "updated_at", "ALTER TABLE tb_onto_rule ADD COLUMN updated_at TEXT DEFAULT CURRENT_TIMESTAMP"),
    ):
        exists = one("SELECT 1 FROM information_schema.columns WHERE table_name=? AND column_name=?", (table, col))
        if not exists:
            try:
                run(ddl)
            except Exception:
                pass


def rows(sql, args=()):
    return pg_rows(DSN, sql, args)


def run(sql, args=()):
    return pg_run(DSN, sql, args)


def one(sql, args=()):
    return pg_one(DSN, sql, args)


def exec_many(sql_list):
    with connect(DSN) as c:
        with c.cursor() as cur:
            for s, a in sql_list:
                cur.execute(to_pg(s), a)
            c.commit()


# ===== 版本快照（对齐图谱模块 tb_graph_version） =====
# 快照/回滚/差异覆盖 10 类要素，避免只存类与关系导致属性/约束/规则/状态机丢失。
# 不含 tb_onto_stage（artifacts_json 体积大且属流程态，回滚不应重置流水线进度）。
SNAPSHOT_TABLES = (
    ("classes", "tb_onto_class"),
    ("props", "tb_onto_prop"),
    ("rels", "tb_onto_rel"),
    ("states", "tb_onto_state_transition"),
    ("constraints", "tb_onto_constraint"),
    ("rules", "tb_onto_rule"),
    ("eventDefs", "tb_onto_event_def"),
    ("timeline", "tb_onto_temporal"),
    ("mappings", "tb_onto_mapping"),
    ("individuals", "tb_onto_individual"),
    ("processes", "tb_onto_process"),
    ("processSteps", "tb_onto_process_step"),
)


def snapshot(oid):
    """本体全量快照：本体定义 + 10 类要素（类/属性/关系/状态机/约束/规则/事件/时间窗/映射/个体）"""
    snap = {"ontology": one("SELECT * FROM tb_ontology WHERE id=?", (oid,))}
    for key, table in SNAPSHOT_TABLES:
        snap[key] = rows(f"SELECT * FROM {table} WHERE ontology_id=? ORDER BY id", (oid,))
    return snap


def reset_sequences(tables=None):
    """回滚后把显式 id 写回的行与 PG 自增序列对齐，避免后续 INSERT 主键冲突"""
    for _, table in (SNAPSHOT_TABLES if tables is None else tables):
        try:
            m = one(f"SELECT COALESCE(MAX(id),0) AS m FROM {table}") or {}
            n = int(m.get("m") or 0)
            if n:
                one(f"SELECT setval(pg_get_serial_sequence('{table}','id'), {n}, true)")
            else:
                one(f"SELECT setval(pg_get_serial_sequence('{table}','id'), 1, false)")
        except Exception:
            pass


def _insert_snapshot_rows(table, oid, items):
    """按快照行内的列名动态回写，兼容不同版本快照的列差异"""
    n = 0
    for it in items or []:
        cols = [k for k in it.keys() if k != "ontology_id"]
        if not cols:
            continue
        sql = "INSERT INTO %s(ontology_id,%s) VALUES(?%s)" % (
            table, ",".join(cols), ",?" * len(cols))
        run(sql, [oid] + [it[k] for k in cols])
        n += 1
    return n


def restore_snapshot(oid, snap):
    """按快照恢复全部要素：先清空再按顺序回写，最后校准自增序列。返回恢复行数。"""
    for _, table in SNAPSHOT_TABLES:
        run(f"DELETE FROM {table} WHERE ontology_id=?", (oid,))
    restored = 0
    for key, table in SNAPSHOT_TABLES:
        if snap.get(key) is not None:
            restored += _insert_snapshot_rows(table, oid, snap.get(key))
    reset_sequences()
    return restored


def bump_version(oid):
    """本体写操作后递增版本号 v1->v2...（保留兼容；发布模型已不再使用编号）"""
    o = one("SELECT version FROM tb_ontology WHERE id=?", (oid,))
    cur = o["version"] if o and o["version"] else "v1"
    try:
        n = int(str(cur).lstrip("v")) + 1
    except Exception:
        n = 2
    new = f"v{n}"
    run("UPDATE tb_ontology SET version=? WHERE id=?", (new, oid))
    return new


def audit(target_type, target_id, target_name, op, detail="", module="ontology"):
    run("INSERT INTO tb_audit_log(module, target_type, target_id, target_name, op, detail, operator) VALUES(?,?,?,?,?,?,?)",
        (module, target_type, target_id or 0, target_name or "", op, detail or "", current_operator()))


def audit_list(target_id=None, limit=200):
    if target_id:
        return rows("SELECT * FROM tb_audit_log WHERE target_id=? ORDER BY id DESC LIMIT ?", (target_id, limit))
    return rows("SELECT * FROM tb_audit_log ORDER BY id DESC LIMIT ?", (limit,))


def save_version(oid, op, note=""):
    """写操作审计（不再生成版本快照/版本号）。

    版本模型：每个本体只保留一个「已发布」版本，发布时用当前要素覆盖；
    日常编辑不产生版本记录，避免版本号与快照膨胀。
    """
    tmap = {"ontology": "ontology", "class": "class", "rel": "rel", "mapping": "mapping"}
    target = next((v for k, v in tmap.items() if k in op), "ontology")
    o = one("SELECT name FROM tb_ontology WHERE id=?", (oid,))
    audit(target, oid, (o or {}).get("name", ""), op, note or op)
    return 0


def init_v2_schema():
    """启动 ensure：执行 sql/ 下的 V2 幂等建表脚本（兼容存量库）"""
    for name in ('v2_modules.sql', 'v2_edit.sql', 'v2_ai_analysis.sql', 'v3_partner_of.sql', 'v3_event_def_fields.sql', 'v4_process.sql', 'v5_event_mapping.sql', 'v6_rule_mapping.sql', 'v7_event_node_map.sql'):
        path = os.path.join(os.path.dirname(__file__), '..', '..', 'sql', name)
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                execute_script(DSN, f.read())


def migrate_single_version():
    """版本模型迁移：每个本体只保留一个「已发布」版本。

    - 有已发布版本：保留最新一条，去掉版本号与标签，其余删除；
    - 没有已发布版本：清空历史快照，本体回到「未发布」。
    """
    for o in rows("SELECT id FROM tb_ontology ORDER BY id"):
        oid = o["id"]
        pub = one("SELECT * FROM tb_onto_version WHERE ontology_id=? AND state='已发布' "
                  "ORDER BY id DESC LIMIT 1", (oid,))
        if pub:
            run("DELETE FROM tb_onto_version WHERE ontology_id=? AND id<>?", (oid, pub["id"]))
            run("UPDATE tb_onto_version SET version_no=1, label='', env='生产环境', state='已发布' WHERE id=?",
                (pub["id"],))
            run("UPDATE tb_ontology SET version='已发布' WHERE id=?", (oid,))
        else:
            run("DELETE FROM tb_onto_version WHERE ontology_id=?", (oid,))
            v = (one("SELECT version FROM tb_ontology WHERE id=?", (oid,)) or {}).get("version") or ""
            if v.startswith("v"):
                run("UPDATE tb_ontology SET version='' WHERE id=?", (oid,))


init_db()
init_v2_schema()
migrate_ensure_space()

migrate_ensure_v2()
migrate_single_version()
