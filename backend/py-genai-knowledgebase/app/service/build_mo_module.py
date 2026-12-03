# -*- coding: utf-8 -*-
"""把澳门金融法规（官方公报正文页抓取结果）转成法规模块。

输入：/tmp/legal_raw/mo_docs.json，由 legal_fetcher_mo.collect_mo() 导出的
      [{jurisdiction, law, law_no, chapters:[{title, articles:[{no,text,head}]}]}, ...]

输出：app/service/legal_sources_mo_data.py，定义 MO_LEGAL_DOCS。

来源：澳门特别行政区政府印务局《搜法易》全文检索 + 《澳门特别行政区公报》法例正文页
    https://search.bo.dsaj.gov.mo/_/documents/{identifier}/page

用法：
    python3 build_mo_module.py <raw_json> <out_module.py>
"""
import json
import os
import re
import sys


def clean_text(text):
    """清理条文正文：压缩空白、去掉空行。"""
    out = []
    for ln in (text or "").split("\n"):
        s = ln.strip()
        if not s:
            continue
        out.append(s)
    return "\n".join(out)


def build_doc(raw):
    """把抓取结果装配成法规模块。"""
    chapters = []
    for ch in raw.get("chapters") or []:
        title = (ch.get("title") or "").strip() or "正文"
        articles = []
        for art in ch.get("articles") or []:
            no = (art.get("no") or "").strip()
            text = clean_text(art.get("text"))
            if not no and not text:
                continue
            articles.append({"no": no, "text": text, "head": art.get("head", "")})
        if articles:
            chapters.append({"title": title, "articles": articles})

    total = sum(len(c["articles"]) for c in chapters)
    if total == 0:
        raise ValueError(f"{raw.get('law')}: 无有效条文")
    return {
        "jurisdiction": raw.get("jurisdiction") or "澳門",
        "law": raw.get("law") or "",
        "law_no": raw.get("law_no") or "",
        "category": raw.get("category") or "",
        "identifier": raw.get("identifier") or "",
        "source_url": raw.get("source_url") or "",
        "article_count": total,
        "chapters": chapters,
    }


def main():
    raw_json = sys.argv[1]
    out_module = sys.argv[2]
    with open(raw_json, encoding="utf-8") as f:
        raws = json.load(f)

    docs, failed = [], []
    for raw in raws:
        try:
            doc = build_doc(raw)
            docs.append(doc)
            print(f"  OK 澳門 {doc['law']} {doc['law_no']} "
                  f"章{len(doc['chapters'])} 条{doc['article_count']}")
        except Exception as e:
            failed.append((raw.get("law"), f"{type(e).__name__}: {e}"))
            print(f"  FAIL {raw.get('law')}: {e}")

    # 澳门旧法例的官方正题常为「本法規的詞句已被…適應化處理。」这类标注，
    # 多个法例会重名；重名时附加法例编号，保证知识库名称（地域_法律名）唯一。
    from collections import Counter
    dup = {k for k, v in Counter(d["law"] for d in docs).items() if v > 1}
    for d in docs:
        if d["law"] in dup:
            d["law"] = f"{d['law']}（{d['law_no']}）"

    lines = [
        "# -*- coding: utf-8 -*-",
        '"""澳门金融法规正文（真实抓取澳门印务局官方公报，无 mock）。',
        "",
        "来源：https://search.bo.dsaj.gov.mo/_/documents/{identifier}/page",
        "正文按官方 DOM 结构「編 → 章 → 節 → 條」分层，条文为官方原文。",
        '"""',
        "",
        "MO_LEGAL_DOCS = [",
    ]
    for d in docs:
        lines.append("    {")
        lines.append(f'        "jurisdiction": {d["jurisdiction"]!r},')
        lines.append(f'        "law": {d["law"]!r},')
        lines.append(f'        "law_no": {d["law_no"]!r},')
        lines.append(f'        "category": {d["category"]!r},')
        lines.append(f'        "identifier": {d["identifier"]!r},')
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
