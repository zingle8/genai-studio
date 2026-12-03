# -*- coding: utf-8 -*-
"""把香港法例（浏览器 DOM 抽取结果）转成法规模块。

输入：/tmp/legal_raw/hk{N}.json，格式为 CDP Runtime.evaluate 的返回：
    {"result": {"type": "string", "value": "[{no,head,chapter,text}, ...]"}}
    或 {"result": {"value": "<页面 innerText>"}}

输出：app/service/legal_sources_hk_data.py，定义 HK_LEGAL_DOCS。

用法：
    python3 build_hk_module.py <raw_dir> <out_module.py>
"""
import json
import os
import re
import sys

# 香港法规元信息（cap 号经官方页 ENG_TITLE 逐一核对；中文名用官方正题）
HK_META = {
    155: ("香港", "銀行業條例", "Banking Ordinance"),
    571: ("香港", "證券及期貨條例", "Securities and Futures Ordinance"),
    41: ("香港", "保險業條例", "Insurance Ordinance"),
    29: ("香港", "信託條例", "Trustee Ordinance"),
    163: ("香港", "放債人條例", "Money Lenders Ordinance"),
    622: ("香港", "公司條例", "Companies Ordinance"),
}

# 香港条文标题里的噪声（修订说明、括注）
_NOISE_LINE = re.compile(
    r"^(\(Amended|\(Added|\(Replaced|\(Substituted|\(Deleted|\(Renamed|"
    r"\(Inserted|\(Repealed|\(Omitted|\(Format changes|\(Miscellaneous|"
    r"\(Editorial Note|\(Paragraph|\(Section|\(Part|\*|—)$")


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
    """清理条文正文：去掉行首噪声、压缩空白。"""
    out = []
    for ln in (text or "").split("\n"):
        s = ln.strip()
        if not s:
            continue
        if _NOISE_LINE.match(s):
            continue
        out.append(s)
    return "\n".join(out)


def build_doc(cap, sections):
    """把条文数组装配成 chapters/articles。"""
    juris, zh, en = HK_META[cap]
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
        # 香港条号形如 1 / 12A / 4-1，统一写成「第N條」
        label = f"第{no}條" if no else ""
        cur["articles"].append({"no": label, "text": text, "head": s.get("head", "")})

    chapters = [c for c in chapters if c["articles"]]
    total = sum(len(c["articles"]) for c in chapters)
    if total == 0:
        raise ValueError(f"cap{cap}: 无有效条文")
    return {
        "jurisdiction": juris,
        "law": zh,
        "law_en": en,
        "cap": cap,
        "source_url": f"https://www.elegislation.gov.hk/hk/cap{cap}",
        "article_count": total,
        "chapters": chapters,
    }


def main():
    raw_dir = sys.argv[1]
    out_module = sys.argv[2]
    docs = []
    failed = []

    for fn in sorted(os.listdir(raw_dir)):
        if not fn.endswith(".json"):
            continue
        stem = fn[:-5]
        m = re.search(r"(\d+)$", stem)
        if not m:
            continue
        cap = int(m.group(1))
        if cap not in HK_META:
            continue
        path = os.path.join(raw_dir, fn)
        try:
            sections = load_sections(path)
            if not sections:
                failed.append((cap, "未解析出条文数组"))
                continue
            doc = build_doc(cap, sections)
            docs.append(doc)
            print(f"  OK 香港 {doc['law']} cap{cap} "
                  f"章{len(doc['chapters'])} 条{doc['article_count']}")
        except Exception as e:
            failed.append((cap, f"{type(e).__name__}: {e}"))
            print(f"  FAIL cap{cap}: {e}")

    lines = [
        "# -*- coding: utf-8 -*-",
        '"""香港金融法规正文（真实抓取香港电子版香港法例，无 mock）。',
        "",
        "来源：https://www.elegislation.gov.hk/hk/cap{N}",
        "正文按官方 DOM 结构「第X部/章/節 → 第X條」分层，条文为官方原文。",
        '"""',
        "",
        "HK_LEGAL_DOCS = [",
    ]
    for d in docs:
        lines.append("    {")
        lines.append(f'        "jurisdiction": {d["jurisdiction"]!r},')
        lines.append(f'        "law": {d["law"]!r},')
        lines.append(f'        "law_en": {d["law_en"]!r},')
        lines.append(f'        "cap": {d["cap"]!r},')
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
