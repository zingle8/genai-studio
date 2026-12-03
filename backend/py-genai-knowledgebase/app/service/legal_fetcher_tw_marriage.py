# -*- coding: utf-8 -*-
"""台湾婚姻法（民法亲属编）真实正文抓取。

来源（台湾法务部全国法规资料库官方站点）：
    https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=B0000001
    （法規代碼 B0000001 = 民法）

收录范围：民法第四编「亲属」第二章至第七章
    第二章 婚姻（婚约 / 结婚 / 婚姻之普通效力 / 夫妻财产制 / 离婚）  第1049~1058条
    第三章 父母子女                                                  第1059~1090条
    第四章 监护                                                      第1091~1113条
    第五章 扶养                                                      第1114~1121条
    第六章 家                                                        第1122~1128条
    第七章 亲属会议                                                  第1129~1137条

复用 legal_sources_tw 的官方抓取与解析（fetch_tw_law / parse_tw_law）。

用法：
    python3 legal_fetcher_tw_marriage.py
"""
import re
import sys
import os

# 允许以脚本方式直接运行（把服务根目录加入 sys.path）
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from app.service.legal_sources_tw import fetch_tw_law, parse_tw_law  # noqa: E402

TW_CIVIL_CODE_PCODE = "B0000001"
TW_CIVIL_CODE_URL = ("https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode="
                     + TW_CIVIL_CODE_PCODE)

# 亲属编起始条号：第四编「亲属」第二章「婚姻」第一节 婚约 第972条 起
# （第三编物权编最后一条为第971条，故以 972 为界可准确切出亲属编）
RELATIVE_START = 972


def _art_num(a):
    m = re.match(r"第\s*([\d]+)", a.get("no", "") or "")
    return int(m.group(1)) if m else 0


def collect_tw_marriage():
    """抓取台湾民法亲属编。返回 (docs, failed)。"""
    failed = []
    try:
        html = fetch_tw_law(TW_CIVIL_CODE_PCODE)
        parsed = parse_tw_law(html)
    except Exception as e:  # noqa: BLE001
        return [], [("台湾", "民法", f"{type(e).__name__}: {e}")]

    chapters = []
    for c in parsed.get("chapters") or []:
        arts = c.get("articles") or []
        if not arts:
            continue
        if min(_art_num(a) for a in arts) < RELATIVE_START:
            continue
        chapters.append({"title": c["title"], "articles": [
            {"no": a.get("no", ""), "text": a.get("text", "")} for a in arts
        ]})
    total = sum(len(c["articles"]) for c in chapters)
    if not total:
        failed.append(("台湾", "民法", "未解析出亲属编条文"))
        return [], failed

    doc = {
        "jurisdiction": "台灣",
        "law": "民法（親屬編）",
        "law_en": "Civil Code of Taiwan - Family Relations",
        "pcode": TW_CIVIL_CODE_PCODE,
        "source_url": TW_CIVIL_CODE_URL,
        "article_count": total,
        "chapters": chapters,
    }
    return [doc], failed


if __name__ == "__main__":
    d, f = collect_tw_marriage()
    for x in d:
        print(f"OK 台灣 {x['law']} 章{len(x['chapters'])} 条{x['article_count']}")
        for c in x["chapters"]:
            print(f"  [{c['title']}] {len(c['articles'])} 条")
            for a in c["articles"][:2]:
                print(f"    {a['no']}: {a['text'][:50]}")
    for x in f:
        print("FAIL", x)
