# -*- coding: utf-8 -*-
"""澳门金融法规抓取（澳门印务局官方《搜法易》全文检索 + 公报正文页）。

来源（均为澳门特别行政区政府官方站点）：
  1) 官方全文检索 API（枚举法例清单）：
     https://search.bo.dsaj.gov.mo/_/search?category=<分类ID>&scope=full_text&lang=zh-mo
  2) 法例正文页（《澳门特别行政区公报》HTML，Big5 编码）：
     https://search.bo.dsaj.gov.mo/_/documents/{identifier}/page

正文页结构（实测）：
   <h2>澳 門 特 別 行 政 區</h2>      ← 正文起点（此前为站点导航）
   <h2>第13/2023號法律</h2>
   <h3>金融體系法律制度</h3>          ← 法规正题
   <p>立法會根據…</p>                ← 制定说明
   <h3>第一編</h3><h3>總則</h3>      ← 編 + 編標題
   <h3>第一章</h3><h3>一般規定</h3>  ← 章 + 章標題
   <h3>第一條</h3><h3>標的及範圍</h3> ← 條 + 條標題
   <p>一、本法律…</p>                ← 條文正文

用法：
    python3 legal_fetcher_mo.py            # 抓取并输出统计
"""
import html
import json
import re
import time
import urllib.parse
import urllib.request

SEARCH_API = "https://search.bo.dsaj.gov.mo/_/search"
DOC_PAGE = "https://search.bo.dsaj.gov.mo/_/documents/{identifier}/page"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 " \
     "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"

# 官方《澳门特别行政区公报》法例分类（与 /cn/legis/rec/<id> 一致）
MO_CATEGORIES = [
    ("122000", "金融體系"),
    ("123000", "銀行"),
    ("124000", "保險業"),
    ("125100", "財務公司"),
    ("125130", "兌換店"),
    ("125160", "投資基金"),
    ("125190", "現金速遞公司"),
]

# 保留的正式法规类型（剔除批示、命令、公告等非规范性文件）
LEGAL_TYPE_CODES = {"LEI", "DL", "REGA", "REG", "LE", "DR"}

# 收录条件：现行有效 + 属金融范畴
KEEP_STATES = ("active",)


def _http_json(url, timeout=45):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _http_text(url, timeout=60):
    """取回 Big5 编码的正文页并转 UTF-8。"""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    for enc in ("big5", "big5hkscs", "cp950", "utf-8"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def search(category=None, keyword="", page=1, doc_type="all", scope="full_text"):
    """调用官方全文检索 API，返回一页结果。"""
    p = {"keyword": keyword, "scope": scope, "page": page,
         "lang": "zh-mo", "type": doc_type}
    if category:
        p["category"] = category
    return _http_json(f"{SEARCH_API}?{urllib.parse.urlencode(p)}")


# 澳门法例条文用中文数字（第X條 / 第X編 / 第X章 / 第X節）
_CN_NUM = "一二三四五六七八九十百千零〇兩"
_RE_DIV = re.compile(rf"^第([0-9{_CN_NUM}]+)\s*[編部]$")
_RE_CHAP = re.compile(rf"^第([0-9{_CN_NUM}]+)\s*章$")
_RE_SEC = re.compile(rf"^第([0-9{_CN_NUM}]+)\s*節$")
_RE_ART = re.compile(rf"^第([0-9{_CN_NUM}]+)\s*條$")
_RE_H2_START = re.compile(r"<h2\b[^>]*>\s*澳\s*門\s*特\s*別\s*行\s*政\s*區\s*</h2>", re.I)
# 公布日期行（如 "六月三十日"、"一九九七年六月三十日"）
_RE_DATE = re.compile(
    rf"^([0-9{_CN_NUM}]{{4}}年)?([0-9{_CN_NUM}]{{1,3}}月)?([0-9{_CN_NUM}]{{1,3}}日)?$")
_STRUCT_RE = (_RE_ART, _RE_CHAP, _RE_DIV, _RE_SEC)
# 旧法例的正文页没有正式标题，首个 h3 常是「本法規的詞句已被第X號法律適應化處理」这类
# 公告行；它不能当法規名，否则会有一批库同名且不可读。
_RE_NOTICE = re.compile(
    r"^(本法規的(詞句|內容)已被|經第[^。]{0,40}號法律處理前文本|本法規已被)")


def _is_notice(text):
    return bool(_RE_NOTICE.match((text or "").strip()))


def _cn_text(v):
    """把官方检索返回的 {cn: ...} / 纯字符串统一取中文。"""
    if isinstance(v, dict):
        return (v.get("cn") or "").strip()
    if isinstance(v, str):
        return v.strip()
    return ""


def _clean_summary(text):
    """把官方摘要压成可用的法规名：去掉「－－廢止…」等尾巴与句末标点，限长 60 字。"""
    s = (text or "").strip()
    s = re.split(r"[－—–-]{2,}", s)[0]        # 「規範…行為－－廢止…」→ 前半句
    s = re.sub(r"\s+", " ", s).strip(" \t　。；;，,")   # 不动《》，否则会削掉标题右书名号
    if len(s) > 60:
        s = s[:60].rstrip("的及與或、，《（(")
    return s.strip()


def _strip_book_title(name):
    """去掉整体包裹的书名号（只处理首尾成对的情况，保留嵌套的书名号）。"""
    s = (name or "").strip(" \t　")
    if s.startswith("《") and s.endswith("》") and s.count("《") == s.count("》"):
        s = s[1:-1].strip()
    return s


def parse_mo_page(html_src):
    """把法例正文页解析成 chapters/articles。

    返回 (chapters, total, law_title, preamble)
    """
    body = html_src
    m0 = _RE_H2_START.search(body)
    if m0:
        body = body[m0.start():]

    blocks = []
    for m in re.finditer(r"<(h3|p)\b[^>]*>(.*?)</\1>", body, re.S | re.I):
        t = re.sub(r"<[^>]+>", "", m.group(2))
        t = html.unescape(t).replace("\r", "")
        t = re.sub(r"[ \t\u00a0]+", " ", t).strip()
        if t:
            blocks.append((m.group(1).lower(), t))

    chapters = []
    cur = None
    div = chap = sec = ""
    law_title = ""
    law_no = ""
    preamble = []
    in_preamble = True
    i, n = 0, len(blocks)

    def is_struct(t):
        return any(rx.match(t) for rx in _STRUCT_RE)

    # 正文首个 h2 为法例编号（如 "第27/97/M號法令"）
    m_no = re.search(r"<h2\b[^>]*>\s*第[^<]*號[^<]*</h2>", body, re.I)
    if m_no:
        law_no = re.sub(r"<[^>]+>", "", m_no.group(0)).strip()
        body = body[m_no.end():]

    while i < n:
        tag, t = blocks[i]
        if tag == "p":
            if in_preamble:
                preamble.append(t)
            elif cur is not None and cur["articles"]:
                cur["articles"][-1]["text"] += "\n" + t
            i += 1
            continue

        m = _RE_ART.match(t)
        if m:
            in_preamble = False
            art_no = f"第{m.group(1)}條"
            head = ""
            j = i + 1
            if j < n and blocks[j][0] == "h3" and not is_struct(blocks[j][1]):
                head = blocks[j][1]
                j += 1
            if cur is None:
                cur = {"title": div or "正文", "articles": []}
                chapters.append(cur)
            cur["articles"].append({"no": art_no, "text": "", "head": head})
            i = j
            continue

        m = _RE_CHAP.match(t)
        if m:
            in_preamble = False
            chap = f"第{m.group(1)}章"
            sec = ""
            title = ""
            j = i + 1
            if j < n and blocks[j][0] == "h3" and not is_struct(blocks[j][1]):
                title = blocks[j][1]
                j += 1
            cur = {"title": " > ".join(x for x in (div, chap, title) if x), "articles": []}
            chapters.append(cur)
            i = j
            continue

        m = _RE_SEC.match(t)
        if m:
            in_preamble = False
            sec = f"第{m.group(1)}節"
            title = ""
            j = i + 1
            if j < n and blocks[j][0] == "h3" and not is_struct(blocks[j][1]):
                title = blocks[j][1]
                j += 1
            cur = {"title": " > ".join(x for x in (div, chap, sec, title) if x), "articles": []}
            chapters.append(cur)
            i = j
            continue

        m = _RE_DIV.match(t)
        if m:
            in_preamble = False
            div = f"第{m.group(1)}編"
            chap = sec = ""
            i += 1
            continue

        # 其它 h3：正文首行 h3 多为公布日期，其后为法规正题
        if in_preamble:
            if not law_title and not _RE_DATE.match(t) and not _is_notice(t):
                law_title = t
        i += 1

    chapters = [c for c in chapters if c["articles"]]
    total = sum(len(c["articles"]) for c in chapters)
    return chapters, total, law_title, law_no, "\n".join(preamble)


def _law_name(law_title, fallback):
    """法规名：优先页面正式标题；旧法例没有标题（只有適應化公告）时退回官方摘要。

    页面标题被排版截断时会以「的 / 及 / 《」等结尾或书名号不配对，同样退回摘要。
    """
    name = _strip_book_title(law_title)
    broken = (name.count("《") != name.count("》")
              or name.endswith(("的", "及", "與", "或", "、", "，", "《", "（", "(")))
    if name and not _is_notice(name) and not broken:
        return name
    alt = _clean_summary(fallback)
    return alt or name


def enumerate_mo(max_pages=30, passes=3):
    """枚举现行有效的澳门金融法例标识。

    官方全文检索（Elasticsearch）的深翻页结果不稳定：同一 page 两次请求返回的集合都不同，
    单轮翻页会静默漏掉法例。这里做多轮扫描按 identifier 取并集，直到某一轮不再新增为止。
    返回 {identifier: (category_name, name_cn, desc_cn, type_code)}。
    """
    found = {}
    for _ in range(max(1, passes)):
        added = 0
        for cat_id, cat_name in MO_CATEGORIES:
            try:
                for page in range(1, max_pages + 1):
                    j = search(category=cat_id, page=page)
                    items = j.get("data") or []
                    if not items:
                        break
                    for it in items:
                        ident = it.get("identifier")
                        if not ident or ident in found:
                            continue
                        di = it.get("document_info") or {}
                        tcode = ((di.get("type") or {}).get("code") or "")
                        if tcode not in LEGAL_TYPE_CODES:
                            continue
                        states = it.get("states") or []
                        if not any(s in KEEP_STATES for s in states):
                            continue
                        found[ident] = (cat_name, _cn_text(it.get("name")),
                                        _cn_text(it.get("description")), tcode)
                        added += 1
                    last = (j.get("meta") or {}).get("last_page", 1)
                    if page >= last:
                        break
                    time.sleep(0.3)
            except Exception:
                # 单轮单分类失败不致命，后续轮次会补；最终仍缺失的由调用方兜底
                continue
        if added == 0:
            break
    return found


def collect_mo(max_pages=30, passes=3):
    """按官方金融分类枚举并抓取澳门金融法例正文。"""
    catalog = enumerate_mo(max_pages=max_pages, passes=passes)
    docs, failed = [], []
    for ident, (cat_name, name_cn, desc, tcode) in catalog.items():
        try:
            page_html = _http_text(DOC_PAGE.format(identifier=ident))
        except Exception as e:
            failed.append((name_cn, f"正文抓取失败 {type(e).__name__}: {e}"))
            continue
        chapters, total, law_title, law_no, preamble = parse_mo_page(page_html)
        if not total:
            failed.append((name_cn, "未解析出条文"))
            continue
        docs.append({
            "jurisdiction": "澳門",
            "law": _law_name(law_title, desc or name_cn),
            "law_no": law_no or name_cn,
            "law_desc": desc,
            "category": cat_name,
            "identifier": ident,
            "type_code": tcode,
            "source_url": DOC_PAGE.format(identifier=ident),
            "article_count": total,
            "chapters": chapters,
        })
        time.sleep(0.2)
    return docs, failed


if __name__ == "__main__":
    d, f = collect_mo()
    for x in sorted(d, key=lambda z: -z["article_count"]):
        print(f"  {x['law'][:30]:<32} {x['law_no']:<18} [{x['category']}] "
              f"章{len(x['chapters']):<4} 条{x['article_count']:<5} {x['identifier']}")
    print(f"\n共 {len(d)} 部，条文 {sum(x['article_count'] for x in d)}，失败 {len(f)}")
    for x in f[:25]:
        print("  FAIL", x)
