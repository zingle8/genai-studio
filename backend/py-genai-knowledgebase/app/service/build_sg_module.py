# -*- coding: utf-8 -*-
"""把新加坡法规（浏览器 DOM 抽取结果）转成法规模块。

输入：/tmp/legal_raw/sg_{ACT_ID}.json，格式为 CDP Runtime.evaluate 的返回：
    {"result": {"type": "string", "value": "[{no,head,chapter,text}, ...]"}}

输出：app/service/legal_sources_sg_data.py，定义 SG_LEGAL_DOCS。

来源：Singapore Statutes Online（新加坡法律官方汇编）
    https://sso.agc.gov.sg/Act/{ACT_ID}?WholeDoc=1
"""
import json
import os
import re
import sys

# 新加坡金融法规元信息（Act ID 经官方站逐部核对）
SG_META = {
    "BA1970": ("新加坡", "银行法", "Banking Act 1970"),
    "FSMA2022": ("新加坡", "金融服务与市场法", "Financial Services and Markets Act 2022"),
    "IA1966": ("新加坡", "保险法", "Insurance Act 1966"),
    "FCA1967": ("新加坡", "金融公司法", "Finance Companies Act 1967"),
    "FAA2001": ("新加坡", "金融顾问法", "Financial Advisers Act 2001"),
    "DIPOPSA2011": ("新加坡", "存款保险与保单持有人保障计划法",
                    "Deposit Insurance and Policy Owners' Protection Schemes Act 2011"),
}

# 条文正文里的噪声行（修订标记、附注）
_NOISE_LINE = re.compile(
    r"^\[(Amended|Added|Replaced|Substituted|Deleted|Inserted|Repealed|"
    r"Editorial Note|Miscellaneous|Paragraph|Section|Part)\b")


def load_sections(path):
    """从 CDP 导出的 JSON 里取出条文数组。"""
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    v = raw.get("result", {}).get("value")
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except json.JSONDecodeError:
            return None
    if isinstance(v, list):
        return v
    return None


def clean_text(text):
    """清理条文正文：去掉纯修订标记行、压缩空白。"""
    out = []
    for ln in (text or "").split("\n"):
        s = ln.strip()
        if not s:
            continue
        if _NOISE_LINE.match(s):
            continue
        out.append(s)
    return "\n".join(out)


def build_doc(act_id, sections):
    """把条文数组装配成 chapters/articles。"""
    juris, zh, en = SG_META[act_id]
    chapters = []
    cur = None
    cur_title = ""

    for s in sections:
        no = (s.get("no") or "").strip()
        text = clean_text(s.get("text"))
        chapter = (s.get("chapter") or "").strip()
        if not no and not text:
            continue
        if chapter != cur_title:
            cur = {"title": chapter or "正文", "articles": []}
            chapters.append(cur)
            cur_title = chapter
        label = f"第{no}条" if no else ""
        cur["articles"].append({"no": label, "text": text, "head": s.get("head", "")})

    chapters = [c for c in chapters if c["articles"]]
    total = sum(len(c["articles"]) for c in chapters)
    if total == 0:
        raise ValueError(f"{act_id}: 无有效条文")
    return {
        "jurisdiction": juris,
        "law": zh,
        "law_en": en,
        "act_id": act_id,
        "source_url": f"https://sso.agc.gov.sg/Act/{act_id}",
        "article_count": total,
        "chapters": chapters,
    }


def main():
    raw_dir = sys.argv[1]
    out_module = sys.argv[2]
    docs = []
    failed = []

    for fn in sorted(os.listdir(raw_dir)):
        if not fn.startswith("sg_") or not fn.endswith(".json"):
            continue
        act_id = fn[3:-5]
        if act_id not in SG_META:
            continue
        path = os.path.join(raw_dir, fn)
        try:
            sections = load_sections(path)
            if not sections:
                failed.append((act_id, "未解析出条文数组"))
                continue
            doc = build_doc(act_id, sections)
            docs.append(doc)
            print(f"  OK 新加坡 {doc['law']} {act_id} "
                  f"章{len(doc['chapters'])} 条{doc['article_count']}")
        except Exception as e:
            failed.append((act_id, f"{type(e).__name__}: {e}"))
            print(f"  FAIL {act_id}: {e}")

    lines = [
        "# -*- coding: utf-8 -*-",
        '"""新加坡金融法规正文（真实抓取 Singapore Statutes Online，无 mock）。',
        "",
        "来源：https://sso.agc.gov.sg/Act/{ACT_ID}?WholeDoc=1",
        "正文按官方 DOM 结构「PART N / Division N → 第X条」分层，条文为官方原文。",
        '"""',
        "",
        "SG_LEGAL_DOCS = [",
    ]
    for d in docs:
        lines.append("    {")
        lines.append(f'        "jurisdiction": {d["jurisdiction"]!r},')
        lines.append(f'        "law": {d["law"]!r},')
        lines.append(f'        "law_en": {d["law_en"]!r},')
        lines.append(f'        "act_id": {d["act_id"]!r},')
        lines.append(f'        "source_url": {d["source_url"]!r},')
        lines.append(f'        "article_count": {d["article_count"]!r},')
        lines.append('        "chapters": [')
        for c in d["chapters"]:
            lines.append("            {")
            lines.append(f'                "title": {c["title"]!r},')
            lines.append('                "articles": [')
            for a in c["articles"]:
                lines.append("                    {")
                lines.append(f'                        "no": {a["no"]!r},')
                lines.append(f'                        "text": {a["text"]!r},')
                lines.append("                    },")
            lines.append("                ],")
            lines.append("            },")
        lines.append("        ],")
        lines.append("    },")
    lines.append("]")
    lines.append("")
    lines.append(f"# 抓取失败：{failed!r}")
    lines.append("")

    with open(out_module, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"\n已生成 {out_module}：{len(docs)} 部法律，"
          f"{sum(d['article_count'] for d in docs)} 条文，失败 {len(failed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
