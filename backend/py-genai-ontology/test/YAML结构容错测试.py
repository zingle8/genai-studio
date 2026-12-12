# -*- coding: utf-8 -*-
"""本体知识服务（py-genai-ontology） — YAML 结构容错单测（不依赖数据库与服务）

覆盖：
1. OWL 风格 YAML 的属性/个体/枚举段被写成列表时，解析器给出可读 ValueError，
   而不是 AttributeError（后者会让 /api/onto/ai-doc-analyze 直接 500）；
2. 规则映射段写成列表时不崩溃，规则本身仍可解析；
3. 内置提示词里的最小样例始终可被 parse_yaml_any 解析（防止提示词改动引入坏样例）。

用法：python3 test/YAML结构容错测试.py
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.common.onto_parser import parse_yaml_any, strip_yaml_fence  # noqa: E402

PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("✓" if ok else "✗"), name, ("" if ok else "→ " + str(detail)))


def expect_value_error(name, text, needle):
    try:
        parse_yaml_any(text)
        check(name, False, "未抛错，期望 ValueError")
    except ValueError as e:
        msg = str(e)
        check(name, needle in msg, msg[:120])
    except Exception as e:  # noqa: BLE001
        check(name, False, "%s: %s" % (type(e).__name__, e))


BASE = """classes:
  Thing:
    label: 事物
  Agent:
    label: 参与者
    subClassOf: Thing
"""

# ---------- 1. 基线 ----------
parsed, style = parse_yaml_any(BASE)
check("基线 OWL YAML 可解析", style == "owl" and len(parsed["classes"]) == 2,
      "style=%s classes=%s" % (style, len(parsed["classes"])))

# ---------- 2. 各段写成列表：应给可读错误 ----------
expect_value_error("individuals 写成列表 → 可读错误", BASE + """individuals:
  - type: Agent
    props: {}
""", "individuals")

expect_value_error("datatypeProperties 写成列表 → 可读错误", BASE + """datatypeProperties:
  - id: age
    domain: Agent
""", "datatypeProperties")

expect_value_error("objectProperties 写成列表 → 可读错误", BASE + """objectProperties:
  - id: knows
    domain: Agent
    range: Agent
""", "objectProperties")

expect_value_error("accountTypeEnums 写成列表 → 可读错误", BASE + """accountTypeEnums:
  - id: TypeA
    type: Agent
""", "accountTypeEnums")

# ---------- 3. 规则/映射段写成非空列表：明确报错，避免规则被静默丢弃 ----------
expect_value_error("dataRules 写成列表 → 可读错误", BASE + """dataRules:
  - id: R01
    body: a
    head: b
""", "dataRules")

expect_value_error("dataRuleMappings 写成列表 → 可读错误", BASE + """dataRules:
  R01:
    id: R01
    body: a
    head: b
dataRuleMappings:
  - rule: R01
""", "dataRuleMappings")

parsed, style = parse_yaml_any(BASE + """dataRules:
  R01:
    id: R01
    name: 测试规则
    body: age < 18
    head: needGuardian = true
dataRuleMappings:
  R01:
    rule: R01
    semantics: 未成年需监护人
""")
check("规则与映射正常映射可解析", style == "owl" and len(parsed["rules"]) == 1,
      "rules=%s" % len(parsed["rules"]))

parsed, style = parse_yaml_any(BASE + "dataRules: []\nflowRules: []\n")
check("空列表规则段按缺省处理", style == "owl" and len(parsed["rules"]) == 0,
      "rules=%s" % len(parsed["rules"]))

# ---------- 4. 围栏剥离：成对 / 只有开头 / 只有结尾 ----------
YAML_BODY = "classes:\n  Thing:\n    label: 事物"
check("成对围栏被剥离", strip_yaml_fence("```yaml\n" + YAML_BODY + "\n```") == YAML_BODY,
      strip_yaml_fence("```yaml\n" + YAML_BODY + "\n```")[:40])
check("只有结尾围栏被剥离", strip_yaml_fence(YAML_BODY + "\n```") == YAML_BODY,
      strip_yaml_fence(YAML_BODY + "\n```")[-20:])
check("只有开头围栏被剥离", strip_yaml_fence("```yaml\n" + YAML_BODY) == YAML_BODY,
      strip_yaml_fence("```yaml\n" + YAML_BODY)[:40])
check("无围栏内容保持不变", strip_yaml_fence("\n" + YAML_BODY + "\n") == YAML_BODY,
      strip_yaml_fence("\n" + YAML_BODY + "\n")[:40])
parsed, style = parse_yaml_any(strip_yaml_fence(YAML_BODY + "\n```"))
check("结尾围栏清洗后可解析", style == "owl" and len(parsed["classes"]) == 1, style)

# ---------- 5. 内置提示词样例恒可解析 ----------
src = (ROOT / "app/service/onto_service.py").read_text(encoding="utf-8")
m = re.search(r'_DOC_ONTO_PROMPT = """(.*?)"""', src, re.S)
prompt = m.group(1) if m else ""
sample = re.search(r"## 最小合法样例.*?\n(.*?)\n## 质量要求", prompt, re.S)
if not sample:
    check("内置提示词含最小样例", False, "未找到样例段")
else:
    p, s = parse_yaml_any(sample.group(1).strip())
    names = [c["name"] for c in p["classes"]]
    steps = [st for pr in (p.get("processes") or []) for st in pr["steps"]]
    check("内置提示词样例可解析", s == "owl", "style=%s" % s)
    check("样例包含流程步骤子类", "ApplicationStep" in names and "ProcessStep" in names, names)
    check("样例步骤类型命中类表", bool(steps) and steps[0]["class_name"] in names,
          [st["class_name"] for st in steps])
    check("样例步骤带 participant 映射",
          bool(steps) and any(e["kind"] == "participant" for e in steps[0]["entity_mapping"]),
          [e["kind"] for e in steps[0]["entity_mapping"]] if steps else [])

print("\n汇总：通过 %d，失败 %d" % (len(PASS), len(FAIL)))
if FAIL:
    print("失败项：", json.dumps(FAIL, ensure_ascii=False))
raise SystemExit(1 if FAIL else 0)
