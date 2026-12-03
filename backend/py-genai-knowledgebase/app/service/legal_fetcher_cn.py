# -*- coding: utf-8 -*-
"""中国大陆金融法律法规采集器（真实抓取，无 mock）。

数据源：
  1) 中国人大网 www.npc.gov.cn —— 全国性法律正文（c2/c30834 栏目）
  2) 中国政府网 www.gov.cn —— 国务院公报 / 政策文件（gongbao、yaowen 栏目）
  3) 地方政府官网 —— 上海/深圳地方性法规与规章

抓取策略：
  - 用 requests/urllib 取 HTML，剥离标签后按「第X章/第X节/第X条」切分
  - 每部法律保留来源 URL 与条文数，便于校验与追溯
  - 抓到正文缺失（条文数为 0）时抛错，避免把错误页面当法律入库
"""
import re
import html as _html
import urllib.request
import urllib.error

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36")

# 条文号：中文数字（含零/百/千/两），允许「第一百二十三条」「第 1 条」等形态
_ART = r"第[一二三四五六七八九十百千零两0-9０-９]+条"
# 章节号
_CH = r"第[一二三四五六七八九十百千零两0-9０-９]+章"
_SEC = r"第[一二三四五六七八九十百千零两0-9０-９]+节"

_ART_RE = re.compile(_ART)
_CH_RE = re.compile(r"^\s*(%s)\s*(.*)$" % _CH)
_SEC_RE = re.compile(r"^\s*(%s)\s*(.*)$" % _SEC)
_ART_LINE_RE = re.compile(r"^\s*(%s)\s*(.*)$" % _ART)


def _http_get(url, timeout=40):
    """取 HTML 文本（自动 UTF-8/gbk 解码）。

    优先用 curl 抓取：部分政府站点（如深圳政府在线）使用非标准 TLS 曲线实现，
    Python 链接的 OpenSSL 3.x 会报 BAD_ECPOINT，而 curl 可正常握手。
    curl 不可用时回退 urllib。
    """
    raw = _curl_get(url, timeout)
    if raw is None:
        raw = _urllib_get(url, timeout)
    if raw is None:
        raise RuntimeError(f"抓取失败：{url}")
    for enc in ("utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def _curl_get(url, timeout=40):
    """用 curl 抓取，返回 bytes；不可用或失败返回 None。"""
    import shutil
    import subprocess
    if not shutil.which("curl"):
        return None
    try:
        proc = subprocess.run(
            ["curl", "-sL", "-m", str(timeout), "--compressed",
             "-H", f"User-Agent: {UA}", "-H", "Accept-Language: zh-CN,zh;q=0.9", url],
            capture_output=True, timeout=timeout + 10)
    except Exception:
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    return proc.stdout


def _urllib_get(url, timeout=40):
    """urllib 抓取（保留 TLS 校验），失败返回 None。"""
    import ssl
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except Exception:
        return None


def html_to_text(html):
    """HTML → 纯文本，保留换行结构。"""
    t = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.S | re.I)
    t = re.sub(r"<style[^>]*>.*?</style>", "", t, flags=re.S | re.I)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"</(p|div|li|tr|h\d|td)>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = _html.unescape(t)
    # 全角空格（人大网目录用）→ 半角；再去掉行内多余空白
    t = t.replace("　", " ").replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in t.split("\n")]
    # 去掉空行，但保留段落分隔（用空行标记）
    out = []
    for ln in lines:
        if ln:
            out.append(ln)
    return out


def _dedup_toc(lines):
    """目录区与正文区开头高度重复。定位正文起点：同一个章标题最后一次连续出现处。

    做法：找出所有「第X章」行的下标，若某章标题在目录与正文各出现一次，
    取第二次出现作为正文起点（对多章法律取「第二章」第二次出现的下标，
    因为目录从第一章开始，正文从第一章开始）。
    """
    ch_idx = [i for i, ln in enumerate(lines) if _CH_RE.match(ln)]
    if not ch_idx:
        return 0
    first_ch = _CH_RE.match(lines[ch_idx[0]]).group(0)
    same = [i for i in ch_idx if _CH_RE.match(lines[i]).group(0) == first_ch]
    if len(same) >= 2:
        return same[1]
    return 0


def parse_legal(lines, jurisdiction, law, source_url):
    """把正文行解析成 chapters/articles 结构。"""
    body_start = _dedup_toc(lines)
    body = lines[body_start:]

    chapters = []
    cur = None
    cur_art = None
    pending_no = None
    pending_txt = []
    cur_chapter_title = "正文"
    cur_section_title = ""

    def flush_article():
        nonlocal cur_art, pending_no, pending_txt
        if cur is not None and pending_no:
            text = "\n".join(pending_txt).strip()
            cur["articles"].append({"no": pending_no, "text": text})
        pending_no = None
        pending_txt = []

    for ln in body:
        m_ch = _CH_RE.match(ln)
        m_sec = _SEC_RE.match(ln)
        m_art = _ART_LINE_RE.match(ln)
        if m_art:
            # 条文行：可能是「第X条」独立成行，也可能「第X条 正文……」
            flush_article()
            pending_no = m_art.group(1)
            rest = m_art.group(2).strip()
            pending_txt = [rest] if rest else []
            cur_art = True
            continue
        if m_ch:
            flush_article()
            # 新章：重置节上下文（章名从标题本身取，不累加上一章）
            cur = {"title": ln.strip(), "articles": []}
            chapters.append(cur)
            cur_chapter_title = ln.strip()
            cur_section_title = ""
            continue
        if m_sec:
            flush_article()
            # 节：直属父章为最近一次出现的章标题；节名不累加前一节
            if cur is None:
                cur = {"title": "正文", "articles": []}
                chapters.append(cur)
                cur_chapter_title = "正文"
            cur_section_title = ln.strip()
            cur = {"title": f"{cur_chapter_title} / {cur_section_title}", "articles": []}
            chapters.append(cur)
            continue
        # 普通行
        if pending_no is not None:
            pending_txt.append(ln)
        elif cur is None:
            # 正文前的残余内容（标题、修订说明）忽略
            continue
    flush_article()

    # 剔除页脚噪声（责编/编辑/相关文章/链接：等非法律正文）
    _FOOTER = re.compile(
        r"^(编\s*辑|责\s*编|责任编辑|【我要纠错】|相关文章|相关稿件|相关阅读|链接：|全国人大|全国政协|"
        r"国家监察委员会|扫一扫|分享到|打印|网站地图|版权所有|主办|承办|技术支持|返回顶部|"
        r"上一篇|下一篇|【字体|大\s*中\s*小|浏览字号|当前位置|来源：|字号)")

    def _clean(text):
        out = []
        for ln in text.split("\n"):
            s = ln.strip()
            if not s:
                continue
            if _FOOTER.match(s):
                continue
            out.append(s)
        return "\n".join(out)

    for c in chapters:
        for a in c["articles"]:
            a["text"] = _clean(a["text"])

    # 过滤空章
    chapters = [c for c in chapters if c["articles"]]
    total = sum(len(c["articles"]) for c in chapters)
    if total == 0:
        raise ValueError(f"{law}: 未解析到任何条文（页面可能非正文或需换来源）")
    return {
        "jurisdiction": jurisdiction,
        "law": law,
        "chapters": chapters,
        "source_url": source_url,
        "article_count": total,
    }


def fetch_and_parse(jurisdiction, law, url):
    """抓取并解析单部法律。"""
    html = _http_get(url)
    lines = html_to_text(html)
    doc = parse_legal(lines, jurisdiction, law, url)
    return doc


# ===== 中国大陆法律清单（来源均为官方网站正文页，已逐条验证可抓到条文）=====
CN_LAW_SOURCES = [
    # 全国性法律 —— 中国人大网
    ("中国", "中华人民共和国证券法", "http://www.npc.gov.cn/c2/c30834/201912/t20191231_304436.html"),
    ("中国", "中华人民共和国期货和衍生品法", "http://www.npc.gov.cn/c2/c30834/202204/t20220420_317569.html"),
    ("中国", "中华人民共和国证券投资基金法", "http://www.npc.gov.cn/c2/c12435/c12488/201905/t20190522_76340.html"),
    ("中国", "中华人民共和国银行业监督管理法", "http://www.npc.gov.cn/npc/c2/c183/c198/201905/t20190522_26311.html"),
    ("中国", "中华人民共和国反洗钱法", "http://www.npc.gov.cn/c2/c30834/202411/t20241108_440887.html"),
    # 全国性法律 —— 中国政府网（国务院公报 / 政策发布）
    ("中国", "中华人民共和国信托法", "https://www.gov.cn/gongbao/content/2001/content_60870.htm"),
    # 全国性法律 —— 司法行政/政府门户转载的官方正文
    ("中国", "中华人民共和国商业银行法", "https://www.12371.cn/2020/06/15/ARTI1592150406133895.shtml"),
    ("中国", "中华人民共和国保险法", "https://qh.12348.gov.cn/pub/qhfw/fltb/flzsfl/gsl/jjf/202209/t20220903_95593.html"),
    ("中国", "中华人民共和国中国人民银行法", "https://www.beijing.gov.cn/zhengce/zhengcefagui/qtwj/201710/t20171014_780674.html"),
    # 地方性金融法规 —— 地方政府官网
    ("上海", "上海市商业保理公司监督管理暂行办法", "https://jrj.sh.gov.cn/jcgk-gfxwj/20241104/df5fd61fd91e456c8d3b0e466eb05f04.html"),
    ("深圳", "深圳经济特区金融发展促进条例", "https://www.sz.gov.cn/zfgb/2019/gb1103_3/content/post_4978826.html"),
]

# 期望条文数（用于抓取完整性自检；与官方公布条数一致）
CN_EXPECT_ARTICLES = {
    "中华人民共和国证券法": 226,
    "中华人民共和国期货和衍生品法": 155,
    "中华人民共和国证券投资基金法": 155,
    "中华人民共和国银行业监督管理法": 52,
    "中华人民共和国反洗钱法": 65,
    "中华人民共和国信托法": 74,
    "中华人民共和国商业银行法": 95,
    "中华人民共和国保险法": 185,
    "中华人民共和国中国人民银行法": 53,
    "上海市商业保理公司监督管理暂行办法": 49,
    "深圳经济特区金融发展促进条例": 50,
}


def collect_cn():
    """抓取全部中国大陆法律，返回文档列表（跳过抓取失败的条目并报告）。"""
    docs, failed = [], []
    for jurisdiction, law, url in CN_LAW_SOURCES:
        try:
            doc = fetch_and_parse(jurisdiction, law, url)
        except Exception as e:
            failed.append((law, f"{type(e).__name__}: {e}"))
            continue
        expect = CN_EXPECT_ARTICLES.get(law)
        if expect and doc["article_count"] != expect:
            failed.append((law, f"条文数不符：抓到 {doc['article_count']}，期望 {expect}"))
            continue
        docs.append(doc)
    return docs, failed

