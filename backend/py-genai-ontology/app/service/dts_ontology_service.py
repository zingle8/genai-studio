# -*- coding: utf-8 -*-
"""DTS 金融交易本体种子（OntoV2）。

按平台口径落 9 经典组成要素 + 时间/版本 2 个工程扩展 + 7 个建模阶段：
  - TBox: 类 / 关系（含 xsd 数据属性）/ 约束 / SWRL 规则 / 事件 / 个体 / 时间线 / 定义
  - 映射: tb_onto_mapping 把本体类与关系投影到 dts金融交易图谱的物理节点/边
  - ABox 真实实例在 genai_graph 的 tb_dts_* 事实表与图谱节点中
"""
import json
from datetime import datetime

from app.dto.onto_dto import OntoIn, SpaceIn
from app.mapper import onto_mapper as db
from app.service import foundry_service
from app.service import onto_service as svc

SPACE_NAME = "dts金融交易"
ONTO_NAME = "dts金融交易本体"
NAMESPACE = "urn:dts:finance:tx"
GRAPH_NAME = "dts金融交易图谱"
DATASOURCE_NAME = "dts金融交易图谱"

# Foundry 风格对象 API 名 / 主键 / 来源表
FOUNDRY_OBJECT_MAP = {
    "参与方": "dts:Party", "自然人客户": "dts:Customer", "企业客户": "dts:CorporateCustomer",
    "商户": "dts:Merchant", "账户": "dts:Account", "设备": "dts:Device",
    "IP地址": "dts:IPAddress", "支付渠道": "dts:PaymentChannel",
    "交易": "dts:Transaction", "转账": "dts:Transfer", "支付": "dts:Payment",
    "充值": "dts:TopUp", "提现": "dts:Withdrawal", "退款": "dts:Refund",
    "跨境汇款": "dts:CrossBorderRemittance", "交易事件": "dts:TransactionEvent",
    "风控规则": "dts:RiskRule", "规则命中": "dts:RuleHit", "告警": "dts:Alert",
    "可疑案例": "dts:Case", "可疑交易报告STR": "dts:STR",
    "处置动作": "dts:Disposition", "时间区间": "dts:TimeInterval",
}
FOUNDRY_PK_MAP = {
    "参与方": "party_id", "自然人客户": "party_id", "企业客户": "party_id", "商户": "party_id",
    "账户": "account_no", "设备": "device_id", "IP地址": "ip", "支付渠道": "channel_code",
    "交易": "tx_id", "转账": "tx_id", "支付": "tx_id", "充值": "tx_id", "提现": "tx_id",
    "退款": "tx_id", "跨境汇款": "tx_id", "交易事件": "event_code",
    "风控规则": "rule_code", "规则命中": "hit_id", "告警": "alert_id",
    "可疑案例": "case_id", "可疑交易报告STR": "str_id",
    "处置动作": "action_id", "时间区间": "interval_id",
}
FOUNDRY_SOURCE_TABLES = {
    "参与方": "tb_dts_party", "自然人客户": "tb_dts_party", "企业客户": "tb_dts_party",
    "商户": "tb_dts_party", "账户": "tb_dts_account", "设备": "tb_dts_device",
    "IP地址": "tb_dts_device", "支付渠道": "tb_dts_channel", "交易": "tb_dts_transaction",
    "转账": "tb_dts_transaction", "支付": "tb_dts_transaction", "充值": "tb_dts_transaction",
    "提现": "tb_dts_transaction", "退款": "tb_dts_transaction", "跨境汇款": "tb_dts_transaction",
    "交易事件": "tb_dts_tx_event", "风控规则": "tb_dts_rule", "规则命中": "tb_dts_rule_hit",
    "告警": "tb_dts_alert", "可疑案例": "tb_dts_case", "可疑交易报告STR": "tb_dts_str",
    "处置动作": "tb_dts_case", "时间区间": "tb_dts_timeline",
}
FOUNDRY_ACTIONS = [
    ("freeze_account", "冻结账户", "dts:Account", "active", "frozen", "UPDATE status", "", "冻结高风险账户"),
    ("mark_suspicious", "标记可疑", "dts:Transaction", "normal", "suspicious", "SET risk_level", "", "标记可疑交易"),
    ("review_hit", "复核命中", "dts:RuleHit", "pending", "reviewed", "SET review_state", "", "规则命中复核"),
    ("create_alert", "生成告警", "dts:Transaction", "", "", "INSERT tb_dts_alert", "R01", "规则命中生成告警"),
    ("create_case", "创建案例", "dts:Alert", "open", "investigating", "INSERT tb_dts_case", "R04", "告警进入案例"),
    ("file_str", "上报 STR", "dts:Case", "investigating", "reported", "INSERT tb_dts_str", "R06", "案例上报可疑交易报告"),
    ("close_case", "关闭案例", "dts:Case", "investigating", "closed", "UPDATE status", "R07", "调查完成关闭案例"),
    ("apply_rule", "应用规则", "dts:RiskRule", "", "", "SET enabled", "R08", "启用/停用风控规则"),
]
FOUNDRY_LINEAGE = [
    ("table", "tb_dts_transaction", "tx_id", "object", "dts:Transaction", "tx_id", "identity"),
    ("table", "tb_dts_transaction", "amount", "property", "amount", "amount", "identity"),
    ("table", "tb_dts_transaction", "from_account", "link", "debit_from", "source", "account lookup"),
    ("table", "tb_dts_transaction", "to_account", "link", "credit_to", "target", "account lookup"),
    ("table", "tb_dts_account", "account_no", "object", "dts:Account", "account_no", "identity"),
    ("table", "tb_dts_party", "party_id", "object", "dts:Party", "party_id", "identity"),
    ("table", "tb_dts_rule_hit", "hit_id", "object", "dts:RuleHit", "hit_id", "identity"),
    ("table", "tb_dts_alert", "alert_id", "object", "dts:Alert", "alert_id", "identity"),
    ("table", "tb_dts_case", "case_id", "object", "dts:Case", "case_id", "identity"),
    ("table", "tb_dts_str", "str_id", "object", "dts:STR", "str_id", "identity"),
]

CLASSES = [
    ("参与方", ""), ("自然人客户", "参与方"), ("企业客户", "参与方"), ("商户", "参与方"),
    ("账户", ""), ("设备", ""), ("IP地址", ""), ("支付渠道", ""),
    ("交易", ""), ("转账", "交易"), ("支付", "交易"), ("充值", "交易"),
    ("提现", "交易"), ("退款", "交易"), ("跨境汇款", "交易"),
    ("交易事件", ""), ("风控规则", ""), ("规则命中", ""), ("告警", ""),
    ("可疑案例", ""), ("可疑交易报告STR", ""), ("处置动作", ""), ("时间区间", ""),
]

# (name, subjClass, objClass, cardinality, nullable, comment)
RELS = [
    ("initiated_by", "交易", "账户", "one", False, "交易发起账户"),
    ("debit_from", "交易", "账户", "one", False, "扣款账户"),
    ("credit_to", "交易", "账户", "one", False, "入账账户"),
    ("belongs_to", "账户", "参与方", "one", False, "账户归属参与方"),
    ("holds_account", "参与方", "账户", "many", True, "参与方持有账户"),
    ("uses_channel", "交易", "支付渠道", "one", False, "交易使用渠道"),
    ("uses_device", "交易", "设备", "one", True, "交易使用设备"),
    ("originates_from_ip", "交易", "IP地址", "one", True, "交易来源 IP"),
    ("occurs_at", "交易事件", "时间区间", "one", True, "事件发生时点"),
    ("part_of", "交易事件", "交易", "one", False, "事件所属交易"),
    ("followed_by", "交易", "交易", "many", True, "资金链后继交易"),
    ("triggers_rule", "规则命中", "风控规则", "one", False, "命中关联规则"),
    ("has_hit", "交易", "规则命中", "many", True, "交易产生规则命中"),
    ("emits_alert", "规则命中", "告警", "one", True, "命中产生告警"),
    ("linked_to_case", "告警", "可疑案例", "one", True, "告警进入案例"),
    ("reported_in", "可疑案例", "可疑交易报告STR", "many", True, "案例上报 STR"),
    ("disposed_by", "可疑案例", "处置动作", "many", True, "案例处置动作"),
    ("has_version", "风控规则", "时间区间", "many", True, "规则生效区间"),
    ("occurs_in_window", "规则命中", "时间区间", "one", True, "命中所在规则窗口"),
    ("references", "可疑案例", "交易", "many", True, "案例引用交易证据"),
    ("amount", "交易", "xsd:decimal", "one", False, "交易金额"),
    ("currency", "交易", "xsd:string", "one", False, "币种"),
    ("occurred_at", "交易", "xsd:dateTime", "one", False, "交易发生时间"),
    ("status", "交易", "xsd:string", "one", False, "交易状态"),
    ("riskScore", "交易", "xsd:decimal", "one", True, "风险分"),
    ("riskLevel", "交易", "xsd:string", "one", True, "风险等级 normal/suspicious/high"),
    ("fee", "交易", "xsd:decimal", "one", True, "手续费"),
    ("direction", "交易", "xsd:string", "one", True, "资金方向"),
    ("crossBorder", "交易", "xsd:boolean", "one", True, "是否跨境"),
    ("deviceId", "交易", "xsd:string", "one", True, "设备编号"),
    ("ip", "交易", "xsd:string", "one", True, "来源 IP"),
    ("mcc", "交易", "xsd:string", "one", True, "商户类别码"),
    ("reviewState", "规则命中", "xsd:string", "one", True, "复核状态"),
    ("ruleVersion", "风控规则", "xsd:string", "one", False, "规则版本"),
    ("batchId", "交易", "xsd:string", "one", False, "数据批次号"),
    ("sourceTxnId", "交易", "xsd:string", "one", False, "原始流水号"),
    ("confidence", "规则命中", "xsd:decimal", "one", True, "命中置信度"),
    ("scenario", "交易", "xsd:string", "one", True, "交易场景"),
    ("layeringStage", "交易", "xsd:string", "one", True, "洗钱阶段"),
    ("caseType", "可疑案例", "xsd:string", "one", True, "案例类型"),
]

# (name, ctype, expr, severity, ok)
CONSTRAINTS = [
    ("交易必须有双向账户", "Cardinality", "交易 ⊑ ∃=1 debit_from.账户 ∧ ∃=1 credit_to.账户", "Violation", 1),
    ("交易金额必须为正", "Value Range", "交易 ⊑ ∀amount.xsd:decimal[>0]", "Violation", 1),
    ("风险等级值域", "Value Range", "交易 ⊑ ∀riskLevel.{normal, suspicious, high}", "Violation", 1),
    ("规则命中必须关联规则", "Dependency", "规则命中 ⊑ ∃=1 triggers_rule.风控规则", "Violation", 1),
    ("告警必须关联规则命中", "Dependency", "告警 ⊑ ∃=1 emits_alert⁻.规则命中", "Violation", 1),
    ("案例必须关联告警", "Dependency", "可疑案例 ⊑ ∃=1 linked_to_case⁻.告警", "Violation", 1),
    ("STR 必须关联案例", "Dependency", "可疑交易报告STR ⊑ ∃=1 reported_in⁻.可疑案例", "Violation", 1),
    ("交易事件与规则互斥", "Disjoint", "DisjointClasses(交易事件, 风控规则)", "Warning", 1),
]

# (rule_code, name, swrl, priority_int, severity, enabled, hits)
RULES = [
    ("R01", "高频小额拆分", "Transaction(?t) ∧ Account(?a) ∧ amount(?t,?v) ∧ greaterThan(?v,45000) ∧ lessThan(?v,49000) → SuspiciousTransaction(?t)", 1, "P1", 1, 0),
    ("R02", "快进快出", "Transaction(?t) ∧ Transaction(?u) ∧ followed_by(?u,?t) ∧ withinMinutes(?u,?t,30) → HighRiskTransaction(?t)", 0, "P0", 1, 0),
    ("R03", "新设备大额转账", "Transaction(?t) ∧ Device(?d) ∧ uses_device(?t,?d) ∧ isNew(?d) → Alert(?t)", 1, "P1", 1, 0),
    ("R04", "循环回流", "Transaction(?t1) ∧ Transaction(?t2) ∧ Transaction(?t3) ∧ followed_by(?t1,?t2) ∧ followed_by(?t2,?t3) → MoneyLaundering(?t1)", 0, "P0", 1, 0),
    ("R05", "夜间高频", "Transaction(?t) ∧ occurredAt(?t,?ts) ∧ between(?ts,\"00:00\",\"05:00\") → NightHighFrequencyTransaction(?t)", 2, "P2", 1, 0),
    ("R06", "黑名单/高风险地区", "Account(?a) ∧ blacklisted(?a) ∧ debit_from(?t,?a) → BlacklistTransaction(?t)", 0, "P0", 1, 0),
    ("R07", "多账户同设备归集", "Device(?d) ∧ Account(?a1) ∧ Account(?a2) ∧ uses_device(?t1,?d) ∧ uses_device(?t2,?d) → DeviceClusterTransaction(?t1)", 0, "P0", 1, 0),
    ("R08", "商户异常退款集中收款", "Merchant(?m) ∧ Transaction(?t) ∧ refund(?t) → MerchantRefundTransaction(?t)", 1, "P1", 1, 0),
]

EVENTS = [
    ("TransactionInitiated", "交易发起", "账户发起转账/支付指令", "R02", "info"),
    ("SettlementCompleted", "清算成功", "交易完成清算与入账", "", "ok"),
    ("RuleHit", "规则命中", "SWRL 规则命中并生成规则命中节点", "R01", "warn"),
    ("AlertRaised", "告警生成", "规则命中产生可疑告警", "R03", "warn"),
    ("CaseCreated", "案例创建", "告警进入可疑案例调查", "R04", "warn"),
    ("StrSubmitted", "STR 上报", "可疑交易报告报送反洗钱监测中心", "R06", "warn"),
    ("CaseClosed", "案例处置完成", "调查结束并记录处置动作", "R07", "ok"),
    ("RuleVersionActivated", "规则版本生效", "规则 v1 生效并参与本批交易判定", "R08", "ok"),
]

INDIVIDUALS = [
    ("dts:tx:TX-DTS-000001", "交易",
     "amount=1200 · currency=CNY · occurred_at=2026-11-01 09:00:00 · status=success · "
     "batchId=DTS-AML-20261203-001 · sourceTxnId=TX-DTS-000001 · riskLevel=normal",
     "用于 ABox 检测的正常交易示例"),
    ("dts:tx:TX-DTS-000900", "交易",
     "amount=48000 · currency=CNY · occurred_at=2026-11-05 21:30:00 · status=success · "
     "batchId=DTS-AML-20261203-001 · sourceTxnId=TX-DTS-000900 · riskLevel=suspicious",
     "用于 ABox 检测的可疑交易示例"),
    ("dts:hit:HIT-00001", "规则命中", "confidence=0.91 · reviewState=pending", "规则命中示例，真实实例在图谱层"),
    ("dts:case:CASE-0001", "可疑案例", "status=investigating · caseType=money_laundering", "AML 链路案例示例"),
]

TIMELINE = [
    ("交易发起", "Instant", "before →", "交易", 3, 0),
    ("清算完成", "Instant", "meets →", "交易", 16, 0),
    ("规则 v1 生效期", "Interval", "during ←", "风控规则", 30, 36),
    ("规则窗口 24h", "Interval", "overlaps →", "规则命中", 42, 28),
    ("AML 放置阶段", "Interval", "before →", "aml_chain", 62, 12),
    ("AML 离析/融合阶段", "Interval", "after ←", "aml_chain", 78, 18),
]

STAGES = [
    ("domain_analysis", "领域分析", "梳理转账、支付、清算、参与方、账户、设备与反洗钱监管边界。",
     "DTS 术语表 / 参与方与账户边界 / 正常与异常交易口径", "已完成"),
    ("concept_modeling", "概念建模", "建立交易类层次、资金链关系、环境关系与风控案例关系。",
     "23 类 TBox / 20 对象属性 / 19 数据属性 / 类层次草图", "已完成"),
    ("formal_impl", "形式化实现", "落 OWL 2 DL / Turtle 命名空间 urn:dts:finance:tx 并映射到物理图谱。",
     "TTL 定义 / tb_onto_mapping 投影 / 导入校验报告", "已完成"),
    ("rules_functions", "规则与函数", "把 8 条 AML 规则转写为 SWRL，定义 riskScore 等函数术语。",
     "R01–R08 规则集 / 函数术语清单 / 规则优先级", "已完成"),
    ("reasoning_verify", "推理验证", "运行一致性检查、约束校验、规则冲突检测与个体检测。",
     "一致性报告 / SHACL 校验结果 / 规则冲突检查", "已完成"),
    ("version_release", "版本发布", "冻结规则 v1 与数据批次 DTS-AML-20261203-001。",
     "版本 diff / 规则版本冻结记录 / 发布说明", "已完成"),
    ("system_integration", "系统集成", "事实表 + 图谱投影 + GraphV2/OntoV2 渐进加载验收。",
     "ingest 接口 / 映射配置 / 前端加载验收记录", "已完成"),
]

DEFS = [
    ("classes", "实体类 Classes", "DTS 交易域的 TBox 核心：参与方、账户、设备、渠道、交易、规则命中、告警、案例与 STR。",
     "交易子类覆盖转账/支付/充值/提现/退款/跨境汇款\n23 个类通过 parentName 建层级\n真实业务实体在图谱层，本体层只放检测个体"),
    ("props", "属性 Attributes", "数据属性以 rels 承载，objClass 使用 xsd 类型；金额、时间、风险分、状态均为结构化字段。",
     "amount/currency/occurred_at/status/riskScore/riskLevel\nreviewState/ruleVersion/batchId/sourceTxnId/confidence\n属性值同时写入 tb_dts_* 事实表，支持 SQL 过滤"),
    ("relations", "关系 Relations", "对象属性覆盖资金链、归属、环境、规则命中、告警与案例链。",
     "资金链 debit_from/credit_to/followed_by\n环境 uses_channel/uses_device/originates_from_ip\n风控 has_hit/emits_alert/linked_to_case/reported_in"),
    ("functions", "函数术语 Functions", "由启用规则派生，如 riskScore(tx)、isStructuring(tx)、withinMinutes(u,t,30)。",
     "由 R01–R08 派生\n复杂窗口计算在 DTS ingest 中实现\nSWRL 只做逻辑表达"),
    ("constraints", "依赖约束 Restrictions", "约束保证每笔交易有双向账户、金额为正、风险等级合法，且告警/案例/STR 链路完整。",
     "Cardinality / Dependency / Value Range / Disjoint 四类\nViolation 与 Warning 分级\n事实表入库前由生成器保证"),
    ("rules", "规则 Rules", "8 条 SWRL 规则覆盖拆分、快进快出、新设备、大额、循环回流、夜间高频、黑名单、同设备归集与异常退款。",
     "R01–R08 均带优先级与版本 v1\n命中生成规则命中 → 告警 → 案例 → STR 链\n规则命中带 confidence 与 reviewState"),
    ("axioms", "公理 Axioms", "由 parentName 与关系 domain/range 派生 SubClassOf、ObjectPropertyDomain/Range。",
     "交易子类公理\n对象属性定义域与值域公理\n过滤不改变公理总数"),
    ("events", "事件 Events", "事件连接静态 TBox 与动态交易过程：发起、清算、命中、告警、案例、上报与处置。",
     "事件带发生时间与触发规则\n事件流按时间排序\n可疑/高风险事件投影到图谱"),
    ("individuals", "个体 Individuals", "本体层仅放 4 个检测个体；ABox 真实实例在 tb_dts_transaction 与图谱节点中。",
     "正常交易/可疑交易/规则命中/案例各一例\n用于 ABox 一致性检测\n真实数据用 batchId 回溯"),
    ("time", "时间 Time", "工程扩展：交易时点、规则 24h 窗口、AML 放置/离析/融合区间与 Allen 关系。",
     "Instant / Interval 并用\n规则窗口用于 R01/R02/R05\n历史按当时有效的规则版本解释"),
    ("versions", "版本 Versions", "规则版本 v1 与数据批次 DTS-AML-20261203-001 一起冻结，重跑按 seed 确定性重建。",
     "规则 v1 冻结\n批次号写入每条事实与图谱节点 props\n版本/审计留痕可回滚"),
]


def _ensure_space():
    row = db.one("SELECT * FROM tb_onto_space WHERE name=?", (SPACE_NAME,))
    if row:
        return row
    return svc.space_create(SpaceIn(name=SPACE_NAME, comment="DTS 金融交易、转账支付与反洗钱监控本体"))


def _ensure_onto(space_id):
    row = db.one("SELECT * FROM tb_ontology WHERE name=?", (ONTO_NAME,))
    if row:
        db.run("UPDATE tb_ontology SET space_id=?, namespace=?, authority='high', comment=? WHERE id=?",
               (space_id, NAMESPACE, "DTS 交易/支付/转账/洗钱监控本体（9+2 要素 + 7 阶段）", row["id"]))
        return db.one("SELECT * FROM tb_ontology WHERE id=?", (row["id"],))
    return svc.onto_create(OntoIn(
        name=ONTO_NAME, space_id=space_id, scope="domain", namespace=NAMESPACE,
        authority="high", comment="DTS 交易/支付/转账/洗钱监控本体（9+2 要素 + 7 阶段）"))


def _reset_definitions(oid):
    for table in ("tb_onto_class", "tb_onto_rel", "tb_onto_mapping", "tb_onto_constraint",
                  "tb_onto_rule", "tb_onto_event", "tb_onto_individual", "tb_onto_temporal",
                  "tb_onto_stage", "tb_onto_def"):
        db.run(f"DELETE FROM {table} WHERE ontology_id=?", (oid,))


def _ensure_datasource(gid):
    config = json.dumps({"graphId": gid}, ensure_ascii=False)
    row = db.one("SELECT id FROM tb_data_source WHERE name=?", (DATASOURCE_NAME,))
    if row:
        db.run("UPDATE tb_data_source SET type='graph-ref', config=? WHERE id=?", (config, row["id"]))
    else:
        db.run("INSERT INTO tb_data_source(name,type,config) VALUES(?,?,?)",
               (DATASOURCE_NAME, "graph-ref", config))


def _graph_id():
    try:
        with svc.pg_connect(svc.GRAPH_DSN) as con:
            con.cursor_factory = None
            with con.cursor() as cur:
                cur.execute("SELECT id FROM tb_graph WHERE name=%s", (GRAPH_NAME,))
                row = cur.fetchone()
                return row[0] if row else 0
    except Exception:
        return 0


def seed():
    """幂等创建/重建 DTS 本体定义与 OntoV2 9+2 要素、7 阶段。"""
    space = _ensure_space()
    onto = _ensure_onto(space["id"])
    oid = onto["id"]
    _reset_definitions(oid)

    for name, parent in CLASSES:
        db.run("INSERT INTO tb_onto_class(ontology_id,name,parent_name,comment) VALUES(?,?,?,?)",
               (oid, name, parent, "DTS 金融交易本体类"))

    for name, subj, obj, card, nullable, comment in RELS:
        db.run("INSERT INTO tb_onto_rel(ontology_id,name,subj_class,obj_class,cardinality,nullable,inherits_from,comment) "
               "VALUES(?,?,?,?,?,?,?,?)",
               (oid, name, subj, obj, card, 1 if nullable else 0, "", comment))

    for name, _parent in CLASSES:
        db.run("INSERT INTO tb_onto_mapping(ontology_id,onto_type,physical_type,kind) VALUES(?,?,?,?)",
               (oid, name, name, "node"))
    for name, _subj, _obj, _card, _nullable, _comment in RELS:
        db.run("INSERT INTO tb_onto_mapping(ontology_id,onto_type,physical_type,kind) VALUES(?,?,?,?)",
               (oid, name, name, "edge"))

    for name, ctype, expr, severity, ok in CONSTRAINTS:
        db.run("INSERT INTO tb_onto_constraint(ontology_id,name,ctype,expr,severity,ok) VALUES(?,?,?,?,?,?)",
               (oid, name, ctype, expr, severity, ok))

    for code, name, swrl, priority, severity, enabled, hits in RULES:
        db.run("INSERT INTO tb_onto_rule(ontology_id,rule_code,name,swrl,priority,severity,enabled,hits) "
               "VALUES(?,?,?,?,?,?,?,?)", (oid, code, name, swrl, priority, severity, enabled, hits))

    for name, kind, desc, rule_ref, severity in EVENTS:
        db.run("INSERT INTO tb_onto_event(ontology_id,event_code,name,kind,description,rule_ref,severity,occurred_at) "
               "VALUES(?,?,?,?,?,?,?,?)",
               (oid, "dts_" + name.lower(), name, kind, desc, rule_ref, severity,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    for iri, type_name, props, note in INDIVIDUALS:
        db.run("INSERT INTO tb_onto_individual(ontology_id,iri,type_name,props,check_result,note) "
               "VALUES(?,?,?,?,?,?)", (oid, iri, type_name, props, "一致", note))

    for i, (name, ttype, rel, owner, pos, width) in enumerate(TIMELINE):
        db.run("INSERT INTO tb_onto_temporal(ontology_id,name,ttype,rel,owner,pos,width) VALUES(?,?,?,?,?,?,?)",
               (oid, name, ttype, rel, owner, pos, width))

    for i, (key, name, desc, deliverables, status) in enumerate(STAGES):
        db.run("INSERT INTO tb_onto_stage(ontology_id,stage_key,name,description,deliverables,status,sort_order) "
               "VALUES(?,?,?,?,?,?,?)", (oid, key, name, desc, deliverables, status, i))

    for key, title, content, points in DEFS:
        db.run("INSERT INTO tb_onto_def(ontology_id,def_key,title,content,points) VALUES(?,?,?,?,?)",
               (oid, key, title, content, points))

    gid = _graph_id()
    if gid:
        _ensure_datasource(gid)

    foundry_model = foundry_service.seed_from_ontology(
        oid, object_map=FOUNDRY_OBJECT_MAP, pk_map=FOUNDRY_PK_MAP,
        action_specs=FOUNDRY_ACTIONS, lineage_specs=FOUNDRY_LINEAGE,
        source_tables=FOUNDRY_SOURCE_TABLES, comment="DTS 金融交易 Foundry 风格本体")
    from app.common.owl_architecture_checker import check as owl_check
    owl_report = owl_check(oid, persist=True)

    db.save_version(oid, "dts_seed", f"DTS 金融交易本体：9+2 要素 + 7 阶段 + {len(CLASSES)} 类/{len(RELS)} 关系；Foundry+OWL 检查已生成")
    db.audit("ontology", oid, ONTO_NAME, "dts_seed", f"space={space['id']} graph={gid}", module="ontology")

    return {
        "spaceId": space["id"], "space": SPACE_NAME, "ontologyId": oid, "ontology": ONTO_NAME,
        "namespace": NAMESPACE, "graphId": gid, "graph": GRAPH_NAME,
        "classes": len(CLASSES), "rels": len(RELS), "mappings": len(CLASSES) + len(RELS),
        "constraints": len(CONSTRAINTS), "rules": len(RULES), "events": len(EVENTS),
        "individuals": len(INDIVIDUALS), "timeline": len(TIMELINE),
        "stages": len(STAGES), "defs": len(DEFS),
        "foundry": foundry_model["totals"],
        "owl": {"profile": owl_report["profile"], "consistent": owl_report["consistent"],
                "errors": owl_report["counts"]["errors"], "warnings": owl_report["counts"]["warnings"]},
    }


def stats():
    space = db.one("SELECT * FROM tb_onto_space WHERE name=?", (SPACE_NAME,))
    onto = db.one("SELECT * FROM tb_ontology WHERE name=?", (ONTO_NAME,))
    if not space or not onto:
        return {"seeded": False}
    oid = onto["id"]
    def count(table):
        return db.one(f"SELECT COUNT(*) c FROM {table} WHERE ontology_id=?", (oid,))["c"]
    return {
        "seeded": True, "spaceId": space["id"], "ontologyId": oid,
        "classes": count("tb_onto_class"), "rels": count("tb_onto_rel"),
        "mappings": count("tb_onto_mapping"), "constraints": count("tb_onto_constraint"),
        "rules": count("tb_onto_rule"), "events": count("tb_onto_event"),
        "individuals": count("tb_onto_individual"), "timeline": count("tb_onto_temporal"),
        "stages": count("tb_onto_stage"), "defs": count("tb_onto_def"),
    }
