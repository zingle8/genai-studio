# -*- coding: utf-8 -*-
"""中国婚姻法 / 民法典（婚姻家庭编）真实正文抓取。

来源（均为国家官方机关站点，逐条为官方原文，无 mock）：
  1) 《中华人民共和国婚姻法》（2001 年修正）
     中国人大网：
     http://www.npc.gov.cn/zgrdw/npc/lfzt/rlyw/2016-07/01/content_1992746.htm
  2) 《中华人民共和国民法典》第五编 婚姻家庭
     最高人民检察院官网：
     https://www.spp.gov.cn/spp/ssmfdyflvdtpgz/202008/t20200831_478417.shtml

页面结构（实测）：
  人大网：<div id="Zoom"> 内连续 <p>，条号与正文同一行（用全角空格 U+3000 分隔）
  最高检：<div id="fontzoom"> 内连续 <p>，同样条号与正文同行

解析规则：
  - 「第一章 / 第X章 / 第一节 / 第X节」→ 章节标题
  - 「第X条」→ 条号，其余行 → 追加到当前条正文
  - 章节层级：编 > 章 > 节 > 条

用法：
    python3 legal_fetcher_cn_marriage.py
"""
import html
import re
import time
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 " \
     "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"

# 婚姻法（2001 修正）
CN_MARRIAGE_LAW_URL = ("http://www.npc.gov.cn/zgrdw/npc/lfzt/rlyw/2016-07/01/"
                        "content_1992746.htm")
# 民法典 第五编 婚姻家庭
CN_CIVIL_CODE_URL = ("https://www.spp.gov.cn/spp/ssmfdyflvdtpgz/202008/"
                     "t20200831_478417.shtml")

# 章节/条号识别（中文数字含「千」：如 第一千零四十条）
_CN_NUM = "一二三四五六七八九十百千零〇两"
_RE_COMP = re.compile(rf"^第([{_CN_NUM}]+)编[\s　]*(.*)$")
_RE_CHAP = re.compile(rf"^第([{_CN_NUM}\d]+)章[\s　]*(.*)$")
_RE_SEC = re.compile(rf"^第([{_CN_NUM}\d]+)节[\s　]*(.*)$")
_RE_ART = re.compile(rf"^第([{_CN_NUM}]+)条[\s　]*(.*)$")
_RE_ART_DIGIT = re.compile(r"^第(\d+)条[\s　]*(.*)$")


def _http_text(url, timeout=60, retries=3):
    """抓取官方页面 HTML（GB2312/UTF-8 自适应）。"""
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml",
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
            m = re.search(rb'charset=["\']?([\w-]+)', raw[:2000], re.I)
            enc = m.group(1).decode("ascii", "ignore") if m else "utf-8"
            for e in (enc, "utf-8", "gb18030", "gbk"):
                try:
                    return raw.decode(e)
                except (UnicodeDecodeError, LookupError):
                    continue
            return raw.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5)
    raise RuntimeError(f"抓取失败 {url}: {last}")


def _extract_paragraphs(src, container_id):
    """取出指定容器内的 <p> 文本行（保留顺序、去空行）。"""
    m = re.search(rf'<div[^>]*id="{container_id}"[^>]*>', src, re.I)
    if not m:
        return []
    body = src[m.end():]
    # 容器可能在下一个同级 <div> 前结束；取到该处即可（正文段落均为 <p>）
    end = re.search(r"<div\b", body, re.I)
    if end:
        body = body[:end.start()]
    lines = []
    for pm in re.finditer(r"<p\b[^>]*>(.*?)</p>", body, re.S | re.I):
        t = re.sub(r"<br\s*/?>", "\n", pm.group(1), flags=re.I)
        t = re.sub(r"<[^>]+>", "", t)
        t = html.unescape(t)
        t = t.replace("\r", "").replace("\u3000", " ")
        t = re.sub(r"[ \t\xa0]+", " ", t)
        t = re.sub(r" *\n *", "\n", t)
        t = t.strip()
        if t:
            lines.append(t)
    return lines


def parse_cn_law(lines):
    """把 <p> 行序列解析成 chapters/articles。

    返回 (chapters, total, law_title)
    """
    chapters = []
    cur = None
    comp = chap = sec = ""
    law_title = ""
    cur_art = None
    seen_art = set()

    def ensure_chapter():
        nonlocal cur
        if cur is None:
            title = " > ".join(x for x in (comp, chap, sec) if x) or "正文"
            cur = {"title": title, "articles": []}
            chapters.append(cur)
        return cur

    for line in lines:
        # 页面顶部可能有重复的编/章标题行，跳过完全重复
        m = _RE_COMP.match(line)
        if m:
            comp = f"第{m.group(1)}编" + (f" {m.group(2)}" if m.group(2) else "")
            chap = sec = ""
            cur = None
            continue
        m = _RE_CHAP.match(line)
        if m:
            chap = f"第{m.group(1)}章" + (f" {m.group(2)}" if m.group(2) else "")
            sec = ""
            cur = None
            continue
        m = _RE_SEC.match(line)
        if m:
            sec = f"第{m.group(1)}节" + (f" {m.group(2)}" if m.group(2) else "")
            cur = None
            continue

        m = _RE_ART.match(line) or _RE_ART_DIGIT.match(line)
        if m:
            art_no = f"第{m.group(1)}条"
            body = m.group(2).strip()
            c = ensure_chapter()
            key = (c["title"], art_no)
            if key in seen_art:
                continue
            seen_art.add(key)
            cur_art = {"no": art_no, "text": body}
            c["articles"].append(cur_art)
            continue

        # 普通正文行 → 追加到当前条
        if cur_art is not None:
            if cur_art["text"]:
                cur_art["text"] += "\n" + line
            else:
                cur_art["text"] = line
        elif not law_title and not line.startswith("（"):
            law_title = line

    chapters = [c for c in chapters if c["articles"]]
    total = sum(len(c["articles"]) for c in chapters)
    return chapters, total, law_title


def _doc_from_page(url, container_id, jurisdiction, law, law_en=None, expect=None):
    """抓取并解析一部中国法律的正文。"""
    src = _http_text(url)
    lines = _extract_paragraphs(src, container_id)
    if not lines:
        raise RuntimeError(f"{law}: 未提取到正文段落")
    chapters, total, page_title = parse_cn_law(lines)
    if not total:
        raise RuntimeError(f"{law}: 未解析出条文")
    if expect and total < expect:
        raise RuntimeError(f"{law}: 条文数 {total} < 期望 {expect}")
    return {
        "jurisdiction": jurisdiction,
        "law": law,
        "law_en": law_en or "",
        "source_url": url,
        "article_count": total,
        "chapters": chapters,
        "page_title": page_title,
    }


def collect_cn_marriage():
    """抓取中国婚姻法 + 民法典婚姻家庭编。返回 (docs, failed)。"""
    docs, failed = [], []
    specs = [
        (CN_MARRIAGE_LAW_URL, "Zoom", "中国", "中华人民共和国婚姻法",
         "Marriage Law of the PRC (2001 Amendment)", 51),
        (CN_CIVIL_CODE_URL, "fontzoom", "中国", "中华人民共和国民法典（婚姻家庭编）",
         "Civil Code of the PRC - Marriage and Family", 71),
    ]
    for url, cid, juris, law, law_en, expect in specs:
        try:
            doc = _doc_from_page(url, cid, juris, law, law_en, expect)
            docs.append(doc)
            print(f"  OK 中国 {law} 章{len(doc['chapters'])} 条{doc['article_count']}")
        except Exception as e:  # noqa: BLE001
            failed.append((law, f"{type(e).__name__}: {e}"))
            print(f"  FAIL 中国 {law}: {e}")
    return docs, failed


if __name__ == "__main__":
    d, f = collect_cn_marriage()
    for x in d:
        print(f"\n=== {x['law']} 共 {x['article_count']} 条 ===")
        for c in x["chapters"]:
            print(f"  [{c['title']}] {len(c['articles'])} 条")
            for a in c["articles"][:2]:
                print(f"    {a['no']}: {a['text'][:60]}")
    print(f"\n共 {len(d)} 部，条文 {sum(x['article_count'] for x in d)}，失败 {len(f)}")
