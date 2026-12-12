
# -*- coding: utf-8 -*-
"""本体知识服务（py-genai-ontology） — 参与关系归一化单测（不依赖数据库与服务）

覆盖：actor 片段拆分、营业网点/开户营业网点/银行/客户 归一化、资源类角色排除、
显式 kind 优先、同步骤同类去重与置信度提升。

用法：python3 test/参与归一化测试.py
"""
import json
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 服务模块导入时会连库做迁移；单测只测纯函数，这里用桩替换 mapper
_fake = types.ModuleType("app.mapper.onto_mapper")
_fake.rows = lambda *a, **k: []
_fake.one = lambda *a, **k: None
_fake.run = lambda *a, **k: None
_pkg = types.ModuleType("app.mapper")
_pkg.onto_mapper = _fake
sys.modules["app.mapper"] = _pkg
sys.modules["app.mapper.onto_mapper"] = _fake

from app.service import onto_participation_service as ps  # noqa: E402

PASS, FAIL = [], []


def check(name, got, expect):
    ok = got == expect
    (PASS if ok else FAIL).append(name)
    print(("✓" if ok else "✗"), name, "→", json.dumps(got, ensure_ascii=False),
          "" if ok else ("（期望 %s）" % json.dumps(expect, ensure_ascii=False)))


# ---------- 测试数据：与「个人开户」本体结构同形 ----------
CLASSES = [
    {"name": "Thing", "alias": "事物", "parent_name": ""},
    {"name": "Agent", "alias": "参与者", "parent_name": "Thing"},
    {"name": "Customer", "alias": "客户（个人存款人）", "parent_name": "Agent"},
    {"name": "BankOrganization", "alias": "银行机构/渠道", "parent_name": "Agent"},
    {"name": "BranchOutlet", "alias": "营业网点", "parent_name": "BankOrganization"},
    {"name": "ChineseCitizen", "alias": "中国公民", "parent_name": "Agent"},
    {"name": "MinorChineseCitizen", "alias": "16周岁以下中国公民", "parent_name": "ChineseCitizen"},
    {"name": "Account", "alias": "银行账户", "parent_name": "Thing"},
    {"name": "IdentityDocument", "alias": "身份证件", "parent_name": "Thing"},
    {"name": "Process", "alias": "流程", "parent_name": "Thing"},
    {"name": "ProcessStep", "alias": "流程步骤", "parent_name": "Process"},
    {"name": "ApplicationStep", "alias": "申请步骤", "parent_name": "ProcessStep"},
    {"name": "AcceptanceStep", "alias": "受理步骤", "parent_name": "ProcessStep"},
    {"name": "SigningStep", "alias": "签约步骤", "parent_name": "ProcessStep"},
]
PROCESSES = [{"id": 1, "code": "PROC_OPEN", "name": "个人账户开户流程"}]
STEPS = [
    {"id": 11, "process_id": 1, "step_no": 1, "code": "S1", "name": "申请", "actor": "客户",
     "class_name": "ApplicationStep", "entity_map": json.dumps([
         {"entity": "Customer", "role": "申请人/账户所有人", "kind": "participant", "source": "actor"},
         {"entity": "IdentityDocument", "role": "身份证件", "kind": "resource", "source": "entity"},
     ], ensure_ascii=False)},
    {"id": 12, "process_id": 1, "step_no": 2, "code": "S2", "name": "受理", "actor": "开户营业网点",
     "class_name": "AcceptanceStep", "entity_map": json.dumps([
         {"entity": "Account", "role": "被开立的账户"},
     ], ensure_ascii=False)},
    {"id": 13, "process_id": 1, "step_no": 3, "code": "S3", "name": "签约", "actor": "银行/客户",
     "class_name": "SigningStep", "entity_map": json.dumps([
         {"entity": "BankOrganization", "role": "签约银行", "kind": "participant", "source": "actor"},
     ], ensure_ascii=False)},
]


class FakeDb:
    def rows(self, sql, params=None):
        if "tb_onto_process_step" in sql:
            return [dict(s) for s in STEPS]
        if "tb_onto_process" in sql:
            return [dict(p) for p in PROCESSES]
        if "tb_onto_class" in sql:
            return [dict(c) for c in CLASSES]
        return []

    def one(self, *a, **k):
        return None

    def run(self, *a, **k):
        return None


# ---------- 1) 角色分类：参与者 vs 资源 ----------
check("classify 申请人 → participant", ps.classify_role("申请人"), "participant")
check("classify 受理机构 → participant", ps.classify_role("受理机构"), "participant")
check("classify 营业网点 → participant", ps.classify_role("营业网点"), "participant")
check("classify 申请材料 → resource", ps.classify_role("申请材料"), "resource")
check("classify 被开立的账户 → resource", ps.classify_role("被开立的账户"), "resource")
check("classify 身份证件 → resource", ps.classify_role("身份证件"), "resource")
check("classify 空值 → ''", ps.classify_role(""), "")

# ---------- 2) actor 片段拆分 ----------
check("拆分 银行/客户", ps._actor_fragments("银行/客户"), ["银行", "客户"])
check("拆分 银行、客户；网点", ps._actor_fragments("银行、客户；网点"), ["银行", "客户", "网点"])

# ---------- 3) actor 文本归一化到 Agent 子树 ----------
agents = ps._agent_classes(CLASSES)


def match(frag):
    c, conf = ps.match_actor(frag, agents)
    return [c["name"] if c else None, conf]


check("营业网点 → BranchOutlet(high)", match("营业网点"), ["BranchOutlet", "high"])
check("开户营业网点 → BranchOutlet(medium)", match("开户营业网点"), ["BranchOutlet", "medium"])
check("银行 → BankOrganization(medium)", match("银行"), ["BankOrganization", "medium"])
check("客户 → Customer(medium)", match("客户"), ["Customer", "medium"])
check("16周岁以下 → MinorChineseCitizen(medium)", match("16周岁以下"), ["MinorChineseCitizen", "medium"])
check("16周岁以下中国公民 → MinorChineseCitizen(high)", match("16周岁以下中国公民"), ["MinorChineseCitizen", "high"])
check("账户 → 不匹配非 Agent 类", match("账户"), [None, None])

# ---------- 4) build 聚合：边、去重、资源排除 ----------
ps.db = FakeDb()
data = ps.build(26)
edges = sorted([(p["className"], p["target"]["className"], p["confidence"])
                for p in data["participations"]])
check("参与边集合", edges, sorted([
    ("Customer", "ApplicationStep", "high"),
    ("BranchOutlet", "AcceptanceStep", "medium"),
    ("BankOrganization", "SigningStep", "high"),
    ("Customer", "SigningStep", "medium"),
]))
check("参与者类数", data["totals"]["participants"], 3)
check("资源角色不产边", [p["className"] for p in data["participations"]
                     if p["className"] in ("IdentityDocument", "Account")], [])
check("unbound 为空", data["unbound"], [])
merged = next(p for p in data["participations"] if p["className"] == "Customer"
              and p["target"]["className"] == "ApplicationStep")
check("同类同步骤合并来源", merged["sources"], ["actor"])
check("合并后角色保留", merged["role"], "申请人/账户所有人")

print("\n===== 汇总 =====")
print("通过 %d 项，失败 %d 项" % (len(PASS), len(FAIL)))
raise SystemExit(1 if FAIL else 0)
