# -*- coding: utf-8 -*-
"""把各法域婚姻法抓取结果（JSON）统一转成法规模块（Python 模块）。

输入：/tmp/legal_raw_marriage/*.json，来源见各抓取器说明（全部为官方站点真实正文）
输出：app/service/legal_sources_marriage_data.py，定义 MARRIAGE_LEGAL_DOCS

统一后的单部法律结构（与 legal_ingest 的入库契约一致）：
    {
      "jurisdiction": "中国" / "香港" / ...,
      "law": "中华人民共和国婚姻法",
      "law_en": "...",
      "source_url": "...",
      "article_count": N,
      "chapters": [{"title": "...", "articles": [{"no": "第1条", "text": "..."}]}],
    }

用法：
    python3 build_marriage_module.py <raw_dir> <out_module.py>
"""
import json
import os
import re
import sys

# 法域归一：把各抓取器的 jurisdiction 统一为「地域_法律名」所用的地域键
JURIS_MAP = {
    "中国": "中国",
    "中國": "中国",
    "香港": "香港",
    "澳門": "澳门",
    "澳门": "澳门",
    "台灣": "台湾",
    "台湾": "台湾",
    "新加坡": "新加坡",
    "法国": "法国",
    "法國": "法国",
    "德國": "德国",
    "德国": "德国",
    "美國": "美国",
    "美国": "美国",
}

# 澳门民法典只取「第四卷 親屬法」（婚姻家庭相关），其余卷与婚姻法无关
MO_KEEP_PREFIX = "第四卷 親屬法"
MO_KEEP_PREFIX2 = "第四卷 亲属法"
# 澳门民事登记法典只取「婚姻」相关章节（登记机关、婚姻登记、离婚登记等）
MO_REG_KEEP = ("婚姻", "離婚", "收养", "收養")


def _norm_juris(j):
    j = (j or "").strip()
    return JURIS_MAP.get(j, j)


def _iter_raw_docs(raw_dir):
    """遍历 raw_dir 下所有 json，产出 (law_name, doc_dict)。"""
    files = sorted(os.listdir(raw_dir))
    for fn in files:
        if not fn.endswith(".json"):
            continue
        path = os.path.join(raw_dir, fn)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:  # noqa: BLE001
            print(f"  SKIP {fn}: {e}")
            continue
        # 多部法律（laws 数组）；顶层 chapters 对应 laws[0]
        if isinstance(data, dict) and isinstance(data.get("laws"), list):
            yield fn, list(data["laws"])
            continue
        # 单部法律
        if isinstance(data, dict) and "chapters" in data:
            yield fn, [data]
            continue
        print(f"  SKIP {fn}: 未识别的结构")
        continue


def _filter_mo(doc):
    """澳门民法典只保留第四卷亲属法（婚姻家庭相关章节）。"""
    chapters = doc.get("chapters") or []
    kept = [c for c in chapters
            if str(c.get("title", "")).startswith((MO_KEEP_PREFIX, MO_KEEP_PREFIX2))]
    if not kept:
        return None
    out = dict(doc)
    out["chapters"] = kept
    out["article_count"] = sum(len(c.get("articles") or []) for c in kept)
    return out


def _filter_mo_reg(doc):
    """澳门民事登记法典只保留婚姻/离婚/收养登记相关章节。"""
    chapters = doc.get("chapters") or []
    kept = [c for c in chapters
            if any(k in str(c.get("title", "")) for k in MO_REG_KEEP)]
    if not kept:
        return None
    out = dict(doc)
    out["chapters"] = kept
    out["article_count"] = sum(len(c.get("articles") or []) for c in kept)
    return out


def _clean_chapter_title(title):
    """清理过长的章节标题。

    德国 BGB 的官方标题里带一长串条文号列举（如 „… Verlöbnis (§ 1297, § 1298, …)“），
    这些条号在每个分块的条号字段里已有，重复保留会撑爆 name 字段（varchar(512)）。
    这里剥离尾部括号内的 § 列举，其余层级信息保持原样。
    """
    t = (title or "").strip()
    if len(t) <= 160:
        return t
    # 剥离 "(§ 1297, § 1298, ...)" / "(§§ 1321 bis 1352)" 这类括注
    t = re.sub(r"\s*\(§[^()]*\)\s*$", "", t).strip()
    return t or (title or "").strip()[:160]


def build_docs(raw_dir):
    """汇总所有法域的法律。返回 (docs, failed)。"""
    docs, failed = [], []
    seen = set()
    for fn, raw_docs in _iter_raw_docs(raw_dir):
        for d in raw_docs:
            juris = _norm_juris(d.get("jurisdiction"))
            law = (d.get("law") or "").strip()
            if not law:
                continue
            if juris == "澳门" and "民法典" in law:
                d = _filter_mo(d)
                if not d:
                    continue
                law = "澳門民法典（親屬法）"
            elif juris == "澳门" and "民事登記法典" in law:
                d = _filter_mo_reg(d)
                if not d:
                    continue
                law = "澳門民事登記法典（婚姻登記）"
            key = (juris, law)
            if key in seen:
                continue
            seen.add(key)
            chapters = []
            for c in d.get("chapters") or []:
                arts = []
                for a in c.get("articles") or []:
                    txt = (a.get("text") or "").strip()
                    no = (a.get("no") or "").strip()
                    if not txt and not no:
                        continue
                    arts.append({"no": no, "text": txt})
                if arts:
                    chapters.append({"title": _clean_chapter_title(c.get("title")),
                                     "articles": arts})
            if not chapters:
                failed.append((juris, law, "无有效条文"))
                continue
            total = sum(len(c["articles"]) for c in chapters)
            docs.append({
                "jurisdiction": juris,
                "law": law,
                "law_en": d.get("law_en") or "",
                "source_url": d.get("source_url") or "",
                "article_count": total,
                "chapters": chapters,
            })
            print(f"  OK {juris} {law} 章{len(chapters)} 条{total}")
    return docs, failed


def write_module(docs, failed, out_module):
    """写出 Python 数据模块。"""
    lines = [
        "# -*- coding: utf-8 -*-",
        '"""婚姻法大全 —— 各法域婚姻家庭法律正文（真实抓取官方站点，无 mock）。',
        "",
        "来源：",
        "  中国    中国人大网《中华人民共和国婚姻法》(2001 修正) / 最高人民检察院官网《民法典》婚姻家庭编",
        "  香港    香港电子版香港法例 cap181《婚姻條例》",
        "  澳门    澳门印务局《澳门特别行政区公报》澳门民法典（第四卷 亲属法）",
        "  台湾    台湾法务部全国法规资料库 民法 B0000001（第四编 亲属）",
        "  新加坡  Singapore Statutes Online（Women's Charter / Administration of Muslim Law /",
        "          Children and Young Persons / Adoption of Children / Maintenance of Parents）",
        "  法国    DILA 官方开放数据 LEGI（Code civil 第五编 婚姻）",
        "  德国    联邦司法部 gesetze-im-internet.de（BGB 亲属编）",
        "  美国    OLRC 美国法典 USLM 官方 XML（26 USC / 42 USC 婚姻家庭相关条文）",
        "",
        "正文保留官方原文语言，未翻译、未改写。",
        '"""',
        "",
        "MARRIAGE_LEGAL_DOCS = [",
    ]
    for d in docs:
        lines.append("    {")
        lines.append(f'        "jurisdiction": {d["jurisdiction"]!r},')
        lines.append(f'        "law": {d["law"]!r},')
        lines.append(f'        "law_en": {d["law_en"]!r},')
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


def main():
    raw_dir = sys.argv[1] if len(sys.argv) > 1 else "/tmp/legal_raw_marriage"
    out_module = sys.argv[2] if len(sys.argv) > 2 else (
        os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "legal_sources_marriage_data.py"))
    docs, failed = build_docs(raw_dir)
    write_module(docs, failed, out_module)
    print(f"\n已生成 {out_module}")
    print(f"法律 {len(docs)} 部，条文 {sum(d['article_count'] for d in docs)}，失败 {len(failed)}")
    for f in failed:
        print("  FAIL", f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
