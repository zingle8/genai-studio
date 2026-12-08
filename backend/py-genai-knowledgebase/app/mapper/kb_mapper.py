# -*- coding: utf-8 -*-
"""知识库服务存储层 v3
- 知识空间 tb_kb_space → 知识库 tb_kb（存储类型 pg/es、库类型、切分方式、embedding/reranker 模型）
- 元数据存 MySQL（genai_kb）；分块按 db_type 写入对应存储：
  * pg：PostgreSQL 表 kb_{id}_chunks（psycopg2，pgvector 可选）
  * es：Elasticsearch 索引 kb_{id}（HTTP，支持认证）
- v2 增量能力：文档状态 / 分块明细 CRUD / 元数据 / 版本 / 命中分析，全部落在 MySQL，
  通过启动 ensure 迁移平滑升级存量库（见 migrate_ensure_v2）。
"""
import os, sys, json, requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../py-genai-pg')))
from mysql_adapter import mysql_dsn, connect, rows as my_rows, one as my_one, run as my_run, execute_script

DSN = mysql_dsn('genai_kb')


def conn():
    import pymysql
    cfg = dict(DSN); cfg['cursorclass'] = pymysql.cursors.DictCursor
    return pymysql.connect(**cfg)


def init_db():
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_kb_space(
          id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(512) NOT NULL,
          description TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_kb(
          id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(512) NOT NULL,
          description TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          space_id INT DEFAULT 0, db_type VARCHAR(32) DEFAULT 'pg',
          db_config TEXT, kb_type VARCHAR(64) DEFAULT 'doc',
          chunk_mode VARCHAR(64) DEFAULT 'paragraph', chunk_len INT DEFAULT 500,
          overlap INT DEFAULT 50, index_method VARCHAR(32) DEFAULT 'high',
          meta_filter TINYINT(1) DEFAULT 1,
          embedding_model VARCHAR(128) DEFAULT '', reranker_model VARCHAR(128) DEFAULT '');
        CREATE TABLE IF NOT EXISTS tb_kb_doc(
          id INT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL,
          name VARCHAR(512) NOT NULL, source VARCHAR(64) DEFAULT 'upload', size INT DEFAULT 0,
          chunk_size INT DEFAULT 500, chunks INT DEFAULT 0,
          status VARCHAR(32) DEFAULT 'ready', created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          metadata TEXT);
        CREATE TABLE IF NOT EXISTS tb_kb_chunk(
          id INT AUTO_INCREMENT PRIMARY KEY, doc_id INT NOT NULL, kb_id INT NOT NULL,
          idx INT DEFAULT 0, content TEXT,
          chunk_type VARCHAR(32) DEFAULT 'general', name VARCHAR(512) DEFAULT '',
          qa TEXT, tags TEXT, chunk_status VARCHAR(32) DEFAULT 'indexed',
          use_count INT DEFAULT 0, hit_count INT DEFAULT 0,
          updated_at DATETIME DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_kb_version(
          id INT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL,
          version VARCHAR(64) NOT NULL, remark TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          snapshot TEXT, doc_count INT DEFAULT 0, chunk_count INT DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tb_kb_answer(
          id INT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL, doc_id INT DEFAULT 0,
          question TEXT, reason TEXT, answer TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          KEY idx_kb_answer_kb (kb_id));
        CREATE TABLE IF NOT EXISTS tb_kb_hit_log(
          id BIGINT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL, doc_id INT DEFAULT 0,
          chunk_id INT DEFAULT 0, query VARCHAR(512) DEFAULT '',
          created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          KEY idx_hit_kb_time (kb_id, created_at));
        """)


def migrate_ensure_space():
    """知识库必须归属空间：保证至少一个空间存在，并把未归属(space_id=0/NULL)的存量库归入默认空间"""
    if not one("SELECT id FROM tb_kb_space LIMIT 1"):
        run("INSERT INTO tb_kb_space(name, description) VALUES('默认空间','系统自动创建')")
    d = one("SELECT id FROM tb_kb_space ORDER BY id LIMIT 1")
    run("UPDATE tb_kb SET space_id=? WHERE space_id IS NULL OR space_id=0", (d["id"],))


def migrate_ensure_v2():
    """v2 增量迁移：存量库缺列补列、缺表建表（平滑升级，不丢数据）"""
    for sql in (
        "ALTER TABLE tb_kb_space ADD COLUMN folders_json MEDIUMTEXT",
        "ALTER TABLE tb_kb ADD COLUMN overlap INT DEFAULT 50",
        "ALTER TABLE tb_kb ADD COLUMN index_method VARCHAR(32) DEFAULT 'high'",
        "ALTER TABLE tb_kb ADD COLUMN meta_filter TINYINT(1) DEFAULT 1",
        "ALTER TABLE tb_kb_doc ADD COLUMN metadata TEXT",
        "ALTER TABLE tb_kb_chunk ADD COLUMN chunk_type VARCHAR(32) DEFAULT 'general'",
        "ALTER TABLE tb_kb_chunk ADD COLUMN name VARCHAR(512) DEFAULT ''",
        "ALTER TABLE tb_kb_chunk ADD COLUMN qa TEXT",
        "ALTER TABLE tb_kb_chunk ADD COLUMN tags TEXT",
        "ALTER TABLE tb_kb_chunk ADD COLUMN chunk_status VARCHAR(32) DEFAULT 'indexed'",
        "ALTER TABLE tb_kb_chunk ADD COLUMN use_count INT DEFAULT 0",
        "ALTER TABLE tb_kb_chunk ADD COLUMN hit_count INT DEFAULT 0",
        "ALTER TABLE tb_kb_chunk ADD COLUMN updated_at DATETIME DEFAULT CURRENT_TIMESTAMP",
    ):
        try:
            run(sql)
        except Exception:
            pass  # 列已存在，忽略
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_kb_version(
          id INT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL,
          version VARCHAR(64) NOT NULL, remark TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          snapshot TEXT, doc_count INT DEFAULT 0, chunk_count INT DEFAULT 0);
        """)
    try:
        run("UPDATE tb_kb_chunk SET name=CONCAT('分块 #', idx+1) WHERE name IS NULL OR name=''")
        run("UPDATE tb_kb_chunk SET chunk_status='indexed' WHERE chunk_status IS NULL")
        run("UPDATE tb_kb_chunk SET tags='[]' WHERE tags IS NULL")
        run("UPDATE tb_kb_chunk SET qa='{}' WHERE qa IS NULL")
    except Exception:
        pass


def migrate_ensure_answer():
    """黄金答案库：存量库启动 ensure 建表（幂等，不丢数据）"""
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_kb_answer(
          id INT AUTO_INCREMENT PRIMARY KEY, kb_id INT NOT NULL, doc_id INT DEFAULT 0,
          question TEXT, reason TEXT, answer TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
          question_vector MEDIUMTEXT, reason_vector MEDIUMTEXT, answer_vector MEDIUMTEXT,
          vector_dim INT DEFAULT 1024, vector_model VARCHAR(128) DEFAULT '',
          KEY idx_kb_answer_kb (kb_id));
        """)
    # 存量表补列（平滑升级，不丢数据）
    for sql in (
        "ALTER TABLE tb_kb_answer ADD COLUMN question_vector MEDIUMTEXT",
        "ALTER TABLE tb_kb_answer ADD COLUMN reason_vector MEDIUMTEXT",
        "ALTER TABLE tb_kb_answer ADD COLUMN answer_vector MEDIUMTEXT",
        "ALTER TABLE tb_kb_answer ADD COLUMN vector_dim INT DEFAULT 1024",
        "ALTER TABLE tb_kb_answer ADD COLUMN vector_model VARCHAR(128) DEFAULT ''",
    ):
        try:
            run(sql)
        except Exception:
            pass  # 列已存在，忽略


def rows(sql, args=()):
    return my_rows(DSN, sql, args)


def run(sql, args=()):
    return my_run(DSN, sql, args)


def one(sql, args=()):
    return my_one(DSN, sql, args)


def jload(s, default=None):
    try:
        return json.loads(s or "") if s else (default or {})
    except Exception:
        return default or {}


def _loads(s, default):
    """与 jload 不同：空值返回 default 原对象（支持 list 默认值）"""
    try:
        return json.loads(s) if s else default
    except Exception:
        return default


def _fmt(v):
    return v.strftime("%Y-%m-%d %H:%M:%S") if hasattr(v, "strftime") else ("" if v is None else str(v))


# ===== 分块 =====
def split_text(text, mode="paragraph", size=500, overlap=0):
    """切分方式：paragraph 段落优先 / fixed 固定长度 / sentence 按句号切；overlap 为相邻块重叠字符数"""
    text = text.replace("\r\n", "\n")
    size = max(1, int(size or 500))
    overlap = max(0, min(int(overlap or 0), size - 1))
    if mode == "fixed":
        step = size - overlap if overlap else size
        chunks = [text[i:i + size] for i in range(0, len(text), step) if text[i:i + size].strip()]
    elif mode == "sentence":
        import re
        parts = [s.strip() for s in re.split(r"[。！？!?\n]", text) if s.strip()]
        chunks, buf = [], ""
        for p in parts:
            if len(buf) + len(p) + 1 <= size:
                buf = (buf + "。" + p) if buf else p
            else:
                if buf:
                    chunks.append(buf)
                buf = p
        if buf:
            chunks.append(buf)
    else:
        paras = [p.strip() for p in text.split("\n") if p.strip()]
        chunks, buf = [], ""
        for p in paras:
            while len(p) > size:
                if buf:
                    chunks.append(buf)
                    buf = ""
                chunks.append(p[:size])
                p = p[size:]
            if len(buf) + len(p) + 1 <= size:
                buf = (buf + "\n" + p) if buf else p
            else:
                if buf:
                    chunks.append(buf)
                buf = p
        if buf:
            chunks.append(buf)
    if not chunks:
        chunks = [text[:size]] if text else []
    if overlap and len(chunks) > 1:
        merged = []
        for i, c in enumerate(chunks):
            if i and overlap:
                c = chunks[i - 1][-overlap:] + c
            merged.append(c)
        chunks = merged
    return chunks


# ===== 文件解析（按扩展名自动解析为可切分文本，缺依赖优雅降级）=====
def _decode_bytes(raw):
    """字节转文本：utf-8-sig → utf-8 → gbk → latin-1，永不抛异常"""
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw
    for enc in ("utf-8-sig", "utf-8", "gbk", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


def _html_to_text(s):
    import html as _html
    import re
    s = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h[1-6]>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = _html.unescape(s)
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def _csv_to_text(s):
    import csv, io
    out = []
    try:
        for row in csv.reader(io.StringIO(s)):
            if any(str(c).strip() for c in row):
                out.append(" | ".join(str(c).strip() for c in row))
    except Exception:
        return s
    return "\n".join(out) or s


def _xlsx_rows(raw, max_rows=20000):
    """用标准库 zipfile + xml.etree 直接读 xlsx 首个 sheet，无需 openpyxl。
    返回二维字符串数组；支持 sharedStrings / inlineStr / 公式结果 / 稀疏列。"""
    import io, re, zipfile
    import xml.etree.ElementTree as ET

    ns_main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ns_rel_doc = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns_pkg_rel = "http://schemas.openxmlformats.org/package/2006/relationships"
    ns = {"m": ns_main, "r": ns_rel_doc, "pr": ns_pkg_rel}
    tag_t = "{%s}t" % ns_main

    z = zipfile.ZipFile(io.BytesIO(raw))
    try:
        names = z.namelist()
        # 共享字符串表
        shared = []
        if "xl/sharedStrings.xml" in names:
            sroot = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in sroot.findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(tag_t)))
        # 定位首个 worksheet：workbook.xml → rels → target
        target = "xl/worksheets/sheet1.xml"
        try:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            first = wb.find("m:sheets/m:sheet", ns)
            rid = first.get("{%s}id" % ns_rel_doc) if first is not None else None
            if rid and "xl/_rels/workbook.xml.rels" in names:
                rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
                for rel in rels.findall("pr:Relationship", ns):
                    if rel.get("Id") == rid:
                        t = (rel.get("Target") or "").replace("\\", "/")
                        target = t.lstrip("/") if t.startswith("/") else "xl/" + t.lstrip("./")
                        break
        except Exception:
            pass
        if target not in names:
            sheets = sorted(n for n in names if n.startswith("xl/worksheets/") and n.endswith(".xml"))
            if not sheets:
                raise ValueError("xlsx 中未找到 worksheet")
            target = sheets[0]
        root = ET.fromstring(z.read(target))
        rows = []
        for row in root.findall(".//m:sheetData/m:row", ns):
            cells = []
            for c in row.findall("m:c", ns):
                ref = c.get("r") or ""
                mcol = re.match(r"([A-Z]+)", ref)
                col = 0
                if mcol:
                    for ch in mcol.group(1):
                        col = col * 26 + (ord(ch) - 64)
                    col -= 1
                t = c.get("t")
                v = c.find("m:v", ns)
                if t == "inlineStr":
                    is_ = c.find("m:is", ns)
                    val = "".join(x.text or "" for x in is_.iter(tag_t)) if is_ is not None else ""
                elif t == "s":
                    idx = int(v.text) if v is not None and (v.text or "").strip() else 0
                    val = shared[idx] if idx < len(shared) else ""
                else:
                    val = v.text if v is not None and v.text is not None else ""
                while len(cells) <= col:
                    cells.append("")
                cells[col] = str(val).strip()
            while cells and not cells[-1]:
                cells.pop()
            if any(cells):
                rows.append(cells)
            if len(rows) >= max_rows:
                break
        return rows
    finally:
        z.close()


def _sheet_to_text(raw, max_rows=20000):
    """xlsx 转文本：标准库 zipfile+xml → openpyxl（可选）→ pandas（可选）；均失败返回告警"""
    try:
        rows = _xlsx_rows(raw, max_rows)
        return "\n".join(" | ".join(r) for r in rows), ""
    except Exception as e:
        warn = "xlsx 标准库解析失败（%s）" % str(e)[:80]
    try:
        import io
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        lines = []
        for ws in wb.worksheets:
            lines.append("【工作表】" + ws.title)
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                if i >= max_rows:
                    lines.append("…（超过 %d 行，已截断）" % max_rows)
                    break
                cells = ["" if c is None else str(c) for c in row]
                while cells and not cells[-1].strip():
                    cells.pop()
                if any(c.strip() for c in cells):
                    lines.append(" | ".join(cells))
        wb.close()
        return "\n".join(lines), ""
    except ImportError:
        pass
    except Exception as e:
        warn = "openpyxl 解析失败（%s）" % str(e)[:80]
    try:
        import io
        import pandas as pd
        df = pd.read_excel(io.BytesIO(raw), header=None)
        text = "\n".join(" | ".join(str(x) for x in row)
                         for row in df.fillna("").values.tolist()[:max_rows])
        return text, ""
    except Exception:
        pass
    return None, warn + "；缺少可用 Excel 引擎，已按纯文本兜底入库"


def _pdf_to_text(raw, max_pages=200):
    """pdfplumber 优先（本机可用），其次 pypdf / PyPDF2；失败返回 (None, warning)"""
    import io
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            parts = []
            for i, page in enumerate(pdf.pages):
                if i >= max_pages:
                    parts.append("…（超过 %d 页，已截断）" % max_pages)
                    break
                parts.append(page.extract_text() or "")
        text = "\n".join(p for p in parts if p.strip())
        if text.strip():
            return text, ""
    except Exception:
        pass
    reader_cls = None
    try:
        from pypdf import PdfReader as reader_cls
    except ImportError:
        try:
            from PyPDF2 import PdfReader as reader_cls
        except ImportError:
            pass
    if reader_cls is not None:
        try:
            reader = reader_cls(io.BytesIO(raw))
            parts = []
            for i, page in enumerate(reader.pages):
                if i >= max_pages:
                    parts.append("…（超过 %d 页，已截断）" % max_pages)
                    break
                parts.append(page.extract_text() or "")
            text = "\n".join(p for p in parts if p.strip())
            if text.strip():
                return text, ""
        except Exception:
            pass
    return None, "PDF 文本提取失败或缺少 pdfplumber / pypdf，已按纯文本兜底入库"


def parse_upload(name, raw, text=""):
    """按扩展名解析上传文件为可切分文本。
    返回 (text, parse_type, parse_note)；解析失败降级为纯文本并给出说明。"""
    fname = str(name or "")
    ext = "." + fname.rsplit(".", 1)[1].lower() if "." in fname else ""
    if raw is None:
        return (text or ""), "paste", ""
    note, parsed = "", None
    ptype = "text"
    if ext in (".txt", ".md", ".markdown", ".log", ".text"):
        ptype = "md" if ext in (".md", ".markdown") else "txt"
        parsed = _decode_bytes(raw)
    elif ext == ".json":
        ptype = "json"
        s = _decode_bytes(raw)
        try:
            parsed = json.dumps(json.loads(s), ensure_ascii=False, indent=2)
        except Exception:
            parsed, note = s, "JSON 格式无效，已按纯文本入库"
    elif ext in (".html", ".htm", ".xhtml"):
        ptype = "html"
        parsed = _html_to_text(_decode_bytes(raw))
    elif ext == ".csv":
        ptype = "csv"
        parsed = _csv_to_text(_decode_bytes(raw))
    elif ext in (".xlsx", ".xlsm"):
        ptype = "excel"
        parsed, note = _sheet_to_text(raw)
    elif ext == ".xls":
        ptype, parsed = "excel", None
        note = ".xls 需 xlrd 支持，已按纯文本兜底（建议转存为 .xlsx）"
    elif ext == ".pdf":
        ptype = "pdf"
        parsed, note = _pdf_to_text(raw)
    else:
        ptype = "fallback"
        note = "未知扩展名“%s”，已按纯文本兜底入库" % (ext or "无")
    if parsed is None:
        parsed, ptype = _decode_bytes(raw), "fallback"
    if not parsed.strip():
        note = (note + "；" if note else "") + "解析结果为空，已回退为原始文本"
        parsed = _decode_bytes(raw)
    return parsed, ptype, note


_ANSWER_HEADERS = {
    "question": ("问题", "question", "疑问", "q"),
    "reason": ("原因", "参考", "reason", "备注", "文档"),
    "answer": ("回复", "答案", "回答", "answer", "a"),
}


def _match_answer_header(name):
    s = str(name or "").strip().lower().replace(" ", "")
    for key, words in _ANSWER_HEADERS.items():
        for w in words:
            if w in s:
                return key
    return None


def _rows_to_answers(table, note=""):
    """二维表 → 问答列表；首行识别表头并按列名映射，否则按 问题/原因/回复 顺序"""
    if not table:
        return [], "文件无有效数据行"
    header = [_match_answer_header(c) for c in table[0]]
    has_header = any(header)
    rows_ = table[1:] if has_header else table
    if has_header:
        def col(key, default):
            return header.index(key) if key in header else default
        iq, ir, ia = col("question", 0), col("reason", 1), col("answer", 2)
    else:
        iq, ir, ia = 0, 1, 2

    def cv(r, i):
        return str(r[i]).strip() if i < len(r) and r[i] is not None else ""

    return [{"question": cv(r, iq), "reason": cv(r, ir), "answer": cv(r, ia)} for r in rows_], note


def parse_answer_rows(name, raw):
    """批量问答解析：xlsx / csv / json / txt。返回 (rows, parse_type, note)"""
    fname = str(name or "")
    ext = "." + fname.rsplit(".", 1)[1].lower() if "." in fname else ""
    if not raw:
        return [], "empty", "文件内容为空"
    s = _decode_bytes(raw)
    if ext in (".xlsx", ".xlsm"):
        try:
            table = _xlsx_rows(raw)
            rows_, note = _rows_to_answers(table)
            return rows_, "excel", note
        except Exception as e:
            warn = "xlsx 标准库解析失败：%s" % str(e)[:80]
        try:
            import io
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            ws = wb.worksheets[0]
            table = [list(r) for r in ws.iter_rows(values_only=True)]
            wb.close()
            rows_, note = _rows_to_answers(table)
            return rows_, "excel", note
        except Exception:
            pass
        try:
            import io
            import pandas as pd
            df = pd.read_excel(io.BytesIO(raw), header=None)
            rows_, note = _rows_to_answers(df.fillna("").values.tolist())
            return rows_, "excel", note
        except Exception:
            pass
        return [], "fallback", warn + "；缺少可用 Excel 引擎，请改用 CSV 上传"
    if ext == ".csv":
        try:
            import csv, io
            table = [list(r) for r in csv.reader(io.StringIO(s))]
            rows_, note = _rows_to_answers(table)
            return rows_, "csv", note
        except Exception as e:
            return [], "fallback", "CSV 解析失败：%s" % str(e)[:120]
    if ext == ".json":
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                obj = obj.get("list") or obj.get("data") or [obj]
            if not isinstance(obj, list):
                raise ValueError("JSON 根节点需为数组")
            rows_ = []
            for item in obj:
                if isinstance(item, dict):
                    rows_.append({
                        "question": str(item.get("question") or item.get("q") or item.get("问题") or "").strip(),
                        "reason": str(item.get("reason") or item.get("原因") or item.get("参考文档") or "").strip(),
                        "answer": str(item.get("answer") or item.get("a") or item.get("回复") or "").strip(),
                    })
            if not rows_:
                return [], "json", "JSON 中未找到问答条目"
            return rows_, "json", ""
        except Exception as e:
            return [], "fallback", "JSON 解析失败：%s" % str(e)[:120]
    table = []
    for line in s.splitlines():
        if not line.strip():
            continue
        cells = line.split("\t") if "\t" in line else line.split(",")
        if len(cells) < 3:
            cells = line.split("，")
        table.append([c.strip().strip('"') for c in cells])
    rows_, note = _rows_to_answers(table)
    return rows_, "text", note


# ===== ES 适配（HTTP，支持认证） =====
def es_cfg(kb):
    return jload(kb.get("db_config"), {})


def es_req(kb, method, path, body=None, params=None):
    cfg = es_cfg(kb)
    url = cfg.get("url", "http://localhost:9200").rstrip("/") + path
    auth = None
    if cfg.get("user"):
        auth = (cfg["user"], cfg.get("password", ""))
    kw = {"params": params, "auth": auth, "timeout": 10}
    if isinstance(body, str):
        kw["data"] = body.encode("utf-8")
        kw["headers"] = {"Content-Type": "application/x-ndjson"}
    else:
        kw["json"] = body
    r = requests.request(method, url, **kw)
    j = r.json()
    if r.status_code >= 400 and "error" in j:
        raise RuntimeError("ES: " + str(j["error"].get("reason", j["error"]))[:200])
    return j


def es_ensure_index(kb, kid):
    idx = "kb_%d" % kid
    try:
        es_req(kb, "PUT", f"/{idx}", {"mappings": {"properties": {
            "doc_id": {"type": "integer"}, "idx": {"type": "integer"},
            "doc": {"type": "keyword"}, "content": {"type": "text"}}}})
    except RuntimeError as e:
        if "already exists" not in str(e):
            raise
    return idx


def es_insert_chunks(kb, kid, doc_id, doc_name, chunks):
    idx = es_ensure_index(kb, kid)
    body = []
    for i, c in enumerate(chunks):
        body.append({"index": {"_index": idx}})
        body.append({"doc_id": doc_id, "idx": i, "doc": doc_name, "content": c})
    es_req(kb, "POST", "/_bulk?refresh=true", body="\n".join(json.dumps(x, ensure_ascii=False) for x in body) + "\n")


# ===== 简繁体双向归一化（成对二元组映射，零错位风险，覆盖法规/金融/婚姻/政务高频异体字）=====
_ST_PAIRS = (
    "万萬 与與 专專 业業 东東 丝絲 两兩 严嚴 丧喪 个個 临臨 为為 丽麗 举舉 么麼 义義 乐樂 习習 乡鄉 书書 买買 乱亂 争爭 "
    "于於 亏虧 云雲 亚亞 产產 亲親 亿億 仅僅 从從 仑侖 仓倉 仪儀 们們 价價 众眾 优優 伙夥 会會 伟偉 传傳 伤傷 伦倫 伪偽 "
    "体體 余餘 佣傭 侠俠 侣侶 侥僥 侦偵 侧側 侨僑 侪儕 侬儂 俦儔 俨儼 俩倆 俪儷 俭儉 债債 倾傾 偿償 储儲 儿兒 兑兌 党黨 "
    "兰蘭 关關 兴興 兹茲 养養 兽獸 内內 冈岡 册冊 写寫 军軍 农農 冲衝 决決 况況 冻凍 净淨 凄淒 凉涼 凌淩 减減 凑湊 几幾 "
    "凤鳳 凭憑 凯凱 击擊 划劃 刘劉 则則 刚剛 创創 删刪 别別 剂劑 剑劍 剥剝 剧劇 劝勸 办辦 务務 动動 励勵 劲勁 劳勞 势勢 "
    "勋勳 匀勻 匮匱 区區 医醫 华華 协協 单單 卖賣 卢盧 卫衛 却卻 厂廠 厅廳 历曆 厉厲 压壓 厌厭 厕廁 厢廂 厦廈 厨廚 县縣 "
    "参參 双雙 发發 变變 叙敘 叠疊 只隻 台臺 叶葉 号號 叹歎 后後 吓嚇 吗嗎 吨噸 听聽 启啟 吴吳 员員 呛嗆 呜嗚 咏詠 响響 "
    "哑啞 哗嘩 唤喚 啮嚙 啸嘯 喷噴 嘱囑 团團 园園 困困 围圍 国國 图圖 圆圓 圣聖 场場 坏壞 块塊 坚堅 坛壇 坝壩 坞塢 坟墳 "
    "坠墜 垄壟 垒壘 垦墾 垫墊 堑塹 堕墮 墙牆 壮壯 声聲 壳殼 壶壺 处處 备備 复複 够夠 头頭 夸誇 夹夾 夺奪 奋奮 奖獎 奥奧 "
    "妆妝 妇婦 妈媽 妩嫵 姗姍 姜薑 娅婭 娆嬈 娇嬌 娱娛 娴嫻 婴嬰 婵嬋 婶嬸 嬷嬤 孙孫 学學 孪孿 宁寧 宝寶 实實 宠寵 审審 "
    "宪憲 宫宮 宽寬 宾賓 寝寢 对對 寻尋 导導 寿壽 将將 尔爾 尘塵 尸屍 尽盡 层層 屉屜 届屆 属屬 屡屢 屿嶼 岁歲 岂豈 岗崗 "
    "岚嵐 岛島 岭嶺 岳嶽 峡峽 峦巒 崭嶄 巅巔 巩鞏 币幣 帅帥 师師 帐帳 帘簾 帜幟 带帶 帧幀 帮幫 干幹 并並 广廣 庄莊 庆慶 "
    "庐廬 库庫 应應 庙廟 庞龐 废廢 廪廩 开開 异異 弃棄 弊弊 弹彈 总總 恋戀 恳懇 恶惡 恼惱 悦悅 悬懸 悯憫 惊驚 惧懼 惨慘 "
    "惩懲 惫憊 惬愜 惭慚 惮憚 惯慣 戏戲 战戰 户戶 扎紮 扑撲 执執 扩擴 扫掃 扬揚 扰擾 抚撫 抛拋 抠摳 抡掄 "
    "抢搶 护護 报報 担擔 拟擬 拢攏 拣揀 拥擁 拦攔 拧擰 拨撥 择擇 挂掛 挚摯 挛攣 挝撾 挞撻 挟挾 挠撓 挡擋 挣掙 挤擠 挥揮 "
    "捞撈 损損 捡撿 换換 捣搗 据據 掳擄 掷擲 掸撣 掺摻 揽攬 搁擱 搂摟 搅攪 携攜 摄攝 摆擺 摇搖 摈擯 摊攤 撑撐 撵攆 撷擷 "
    "攒攢 敌敵 敛斂 数數 斋齋 斗鬥 斩斬 断斷 无無 旧舊 时時 旷曠 昙曇 昼晝 显顯 晋晉 晒曬 晓曉 晔曄 晕暈 晖暉 暂暫 暧曖 "
    "术術 朴樸 机機 杀殺 杂雜 权權 条條 来來 杨楊 杰傑 极極 构構 枢樞 枣棗 枪槍 枫楓 柜櫃 柠檸 栅柵 标標 栈棧 栋棟 栏欄 "
    "树樹 栖棲 样樣 核核 档檔 桥橋 桦樺 桨槳 桩樁 梦夢 检檢 椭橢 楼樓 榄欖 槛檻 槟檳 横橫 樱櫻 橱櫥 橹櫓 檐簷 欢歡 欧歐 "
    "歼殲 殁歿 殇殤 残殘 殒殞 殓殮 殡殯 殴毆 毁毀 毕畢 毙斃 毡氈 气氣 氢氫 汇匯 汉漢 污汙 汤湯 汹洶 沟溝 没沒 沥瀝 沦淪 "
    "沧滄 沪滬 泞濘 泪淚 泻瀉 泼潑 泽澤 泾涇 洁潔 洒灑 洼窪 浃浹 浅淺 浆漿 浇澆 浊濁 测測 济濟 浏瀏 浑渾 浒滸 浓濃 涂塗 "
    "涌湧 涛濤 涝澇 涞淶 涟漣 涡渦 涣渙 涤滌 润潤 涧澗 涨漲 涩澀 淀澱 "
    "渊淵 渍漬 渎瀆 渐漸 渔漁 渗滲 温溫 游遊 湾灣 湿濕 溃潰 溅濺 滚滾 滞滯 满滿 滢瀅 滤濾 滥濫 滦灤 滨濱 滩灘 潇瀟 "
    "潋瀲 潍濰 潜潛 潴瀦 澜瀾 濑瀨 濒瀕 灏灝 灭滅 灯燈 灵靈 灶竈 灿燦 炉爐 炖燉 点點 炼煉 炽熾 烁爍 烂爛 烃烴 烛燭 烟煙 "
    "烦煩 烧燒 烩燴 烫燙 烬燼 热熱 焕煥 焖燜 爱愛 爷爺 牵牽 牺犧 犊犢 状狀 犹猶 狈狽 狞獰 独獨 狭狹 狮獅 狰猙 狱獄 猎獵 "
    "猪豬 猫貓 献獻 獭獺 玛瑪 玮瑋 环環 现現 玺璽 珐琺 珑瓏 琐瑣 琼瓊 瑶瑤 瑷璦 璇璿 璎瓔 瓒瓚 电電 画畫 畅暢 畴疇 疗療 "
    "疟瘧 疡瘍 疮瘡 疯瘋 痉痙 痒癢 痨癆 痪瘓 痫癇 痴癡 痹痺 瘫癱 瘾癮 癞癩 癣癬 癫癲 皑皚 皱皺 盏盞 盐鹽 监監 盖蓋 盗盜 "
    "盘盤 着著 睁睜 睐睞 睑瞼 瞒瞞 瞩矚 矫矯 矶磯 矾礬 矿礦 码碼 砖磚 砚硯 砺礪 砾礫 础礎 硅矽 硕碩 确確 硷鹼 碍礙 碱鹼 "
    "礼禮 祯禎 祷禱 祸禍 禀稟 禄祿 禅禪 离離 秃禿 秆稈 种種 积積 称稱 秽穢 税稅 稣穌 稳穩 穑穡 穷窮 窃竊 窍竅 窑窯 窜竄 "
    "窝窩 窥窺 窦竇 竖豎 竞競 笃篤 笋筍 笔筆 笺箋 笼籠 筑築 筛篩 筝箏 筹籌 签簽 简簡 箓籙 箩籮 箫簫 篓簍 篮籃 篱籬 籁籟 "
    "类類 粤粵 粪糞 粮糧 紧緊 纠糾 纡紆 红紅 纣紂 纤纖 约約 级級 纨紈 纪紀 纫紉 纬緯 纯純 纱紗 纲綱 纳納 纵縱 纶綸 纷紛 "
    "纸紙 纹紋 纺紡 纽紐 纾紓 线線 绀紺 练練 组組 绅紳 细細 织織 终終 绉縐 绊絆 绍紹 绎繹 经經 绑綁 绒絨 结結 绕繞 绘繪 "
    "给給 绚絢 绛絳 络絡 绝絕 绞絞 统統 绢絹 绣繡 绥綏 继繼 绩績 绪緒 绫綾 续續 绮綺 绯緋 绰綽 绳繩 维維 绵綿 绶綬 绷繃 "
    "绸綢 绺綹 绻綣 综綜 绽綻 绾綰 绿綠 缀綴 缄緘 缅緬 缆纜 缉緝 缎緞 缓緩 缔締 缕縷 编編 缘緣 缚縛 缜縝 缝縫 缠纏 缢縊 "
    "缤繽 缥縹 缦縵 缨纓 缩縮 缪繆 缫缲 缭繚 缮繕 缯繒 缰韁 缱繾 缴繳 网網 罗羅 罚罰 罢罷 羁羈 羡羨 翘翹 耸聳 耻恥 聂聶 "
    "聋聾 职職 联聯 聪聰 肃肅 肠腸 肤膚 肮骯 胁脅 胀脹 胆膽 胜勝 胧朧 胪臚 胫脛 胶膠 脉脈 脏臟 脐臍 "
    "脑腦 脓膿 脚腳 脱脫 脸臉 腊臘 腌醃 腻膩 腾騰 舆輿 舍捨 铺鋪 舰艦 舱艙 艰艱 艳豔 艺藝 节節 芜蕪 芦蘆 "
    "苇葦 苋莧 苍蒼 苏蘇 苹蘋 茎莖 茧繭 荆荊 荐薦 荚莢 荞蕎 荟薈 荠薺 荡蕩 荣榮 荤葷 荧熒 荨蕁 荫蔭 药藥 莅蒞 莱萊 莲蓮 "
    "莳蒔 莴萵 获獲 莹瑩 莺鶯 萝蘿 萤螢 营營 萦縈 萧蕭 萨薩 葱蔥 蒋蔣 蓝藍 蓟薊 蔷薔 蔺藺 蔼藹 蕴蘊 藓蘚 虏虜 虑慮 虚虛 "
    "虫蟲 虽雖 虾蝦 蚀蝕 蚁蟻 蚂螞 蚕蠶 蚝蠔 蛊蠱 蛎蠣 蛮蠻 蛰蟄 蜕蛻 蜗蝸 蜡蠟 蝇蠅 蝉蟬 蝎蠍 衔銜 补補 衬襯 袄襖 "
    "袜襪 袭襲 装裝 裆襠 裤褲 褛褸 见見 观觀 规規 觅覓 视視 览覽 觉覺 觊覬 觐覲 觑覷 触觸 誉譽 誊謄 计計 订訂 讣訃 认認 "
    "讥譏 讨討 让讓 讪訕 讫訖 训訓 议議 讯訊 记記 讲講 讳諱 讶訝 讷訥 许許 讹訛 论論 讼訟 讽諷 设設 访訪 诀訣 证證 评評 "
    "诅詛 识識 诈詐 诉訴 诊診 诋詆 词詞 诏詔 译譯 试試 诗詩 诘詰 诙詼 诚誠 诛誅 话話 诞誕 诟詬 诠詮 诡詭 询詢 诣詣 诤諍 "
    "该該 详詳 诧詫 诫誡 诬誣 语語 误誤 诰誥 诱誘 诲誨 说說 诵誦 请請 诸諸 诺諾 读讀 诽誹 课課 诿諉 谀諛 谁誰 调調 谄諂 "
    "谅諒 谆諄 谈談 谊誼 谋謀 谌諶 谍諜 谎謊 谏諫 谐諧 谑謔 谒謁 谓謂 谔諤 谕諭 谗讒 谘諮 谙諳 谚諺 谛諦 谜謎 谟謨 谢謝 "
    "谣謠 谤謗 谥諡 谦謙 谧謐 谨謹 谩謾 谪謫 谬謬 谭譚 谱譜 谴譴 谷穀 贝貝 贞貞 负負 贡貢 财財 责責 贤賢 败敗 账賬 货貨 "
    "质質 贩販 贪貪 贫貧 贬貶 购購 贮貯 贯貫 贰貳 贱賤 贴貼 贵貴 贷貸 贸貿 费費 贺賀 贻貽 贼賊 贽贄 贾賈 贿賄 赁賃 赂賂 "
    "赃贓 资資 赅賅 赈賑 赉賚 赊賒 赋賦 赌賭 赎贖 赏賞 赐賜 赔賠 赖賴 赘贅 赚賺 赛賽 赝贗 赞贊 赠贈 赡贍 赢贏 赣贛 赵趙 "
    "赶趕 趋趨 跃躍 践踐 跷蹺 踊踴 踌躊 踪蹤 躯軀 车車 轧軋 轨軌 轩軒 转轉 轭軛 轮輪 软軟 轰轟 轴軸 轶軼 轸軫 轻輕 轼軾 "
    "载載 轿轎 较較 辄輒 辅輔 辆輛 辇輦 辈輩 辉輝 辊輥 辍輟 辐輻 辑輯 输輸 辕轅 辖轄 辗輾 辘轆 辙轍 辞辭 辩辯 辫辮 边邊 "
    "辽遼 达達 迁遷 过過 迈邁 运運 还還 这這 进進 远遠 违違 连連 迟遲 迩邇 迹跡 适適 选選 逊遜 递遞 逻邏 遗遺 遥遙 邓鄧 "
    "邮郵 邹鄒 邺鄴 邻鄰 郁鬱 郑鄭 酝醞 酱醬 酿釀 释釋 里裏 鉴鑒 针針 钉釘 钊釗 钒釩 钓釣 钗釵 钙鈣 钛鈦 钝鈍 钞鈔 钟鐘 "
    "钠鈉 钡鋇 钢鋼 钤鈐 钥鑰 钦欽 钧鈞 钨鎢 钩鉤 钮鈕 钯鈀 钰鈺 钱錢 钲鉦 钳鉗 钴鈷 钵缽 钺鉞 钻鑽 钼鉬 钾鉀 铀鈾 铁鐵 "
    "铂鉑 铃鈴 铄鑠 铅鉛 铆鉚 铈鈰 铉鉉 铊鉈 铋鉍 铌鈮 铍鈹 铎鐸 铐銬 铑銠 铒鉺 铕銪 铖鋮 铗鋏 铙鐃 铛鐺 铜銅 铝鋁 铟銦 "
    "铠鎧 铡鍘 铢銖 铣銑 铤鋌 铧鏵 铨銓 铩鎩 铪鉿 铬鉻 铭銘 铮錚 铯銫 铰鉸 铱銥 铲鏟 铳銃 铵銨 银銀 铷銣 铸鑄 铺鋪 铼錸 "
    "铽鋱 链鏈 铿鏗 销銷 锁鎖 锂鋰 锄鋤 锅鍋 锆鋯 锇鋨 锈鏽 锉銼 锋鋒 锌鋅 锐銳 锑銻 锒鋃 锕錒 锗鍺 错錯 锚錨 锛錛 锝鍀 "
    "锟錕 锡錫 锢錮 锣鑼 锤錘 锥錐 锦錦 锭錠 键鍵 锯鋸 锰錳 锱錙 锲鍥 锴鍇 锵鏘 锶鍶 锷鍔 锹鍬 锻鍛 镀鍍 镁鎂 镂鏤 镇鎮 "
    "镉鎘 镊鑷 镌鐫 镍鎳 镏鎦 镐鎬 镑鎊 镒鎰 镓鎵 镕鎔 镖鏢 镗鏜 镛鏞 镜鏡 镝鏑 镞鏃 镣鐐 镦鐓 镧鑭 镨鐠 镫鐙 镬鑊 镭鐳 "
    "镯鐲 镰鐮 镱鐿 镳鑣 镶鑲 长長 门門 闩閂 闪閃 闫閆 闭閉 问問 闯闖 闰閏 闱闈 闲閑 闳閎 间間 闵閔 闷悶 闸閘 闹鬧 闺閨 "
    "闻聞 闼闥 闽閩 闾閭 阀閥 阁閣 阂閡 阅閱 阆閬 阈閾 阉閹 阊閶 阋鬩 阍閽 阎閻 阏閼 阐闡 阑闌 阔闊 阕闋 阖闔 阗闐 阙闕 "
    "队隊 阳陽 阴陰 阵陣 阶階 际際 陆陸 陇隴 陈陳 陉陘 陕陝 陨隕 险險 随隨 隐隱 隶隸 隽雋 难難 雏雛 雳靂 雾霧 霁霽 霉黴 "
    "霭靄 靓靚 静靜 韧韌 韩韓 韪韙 韬韜 韵韻 页頁 顶頂 顷頃 项項 顺順 须須 顼頊 顽頑 顾顧 顿頓 颀頎 颁頒 颂頌 预預 颅顱 "
    "领領 颇頗 颈頸 颉頡 颊頰 颌頜 颍潁 颐頤 频頻 颓頹 颔頷 颖穎 颗顆 题題 颙顒 颚顎 颛顓 颜顏 额額 颞顳 颠顛 颡顙 颢顥 "
    "颤顫 颦顰 颧顴 风風 飏颺 飑颮 飒颯 飓颶 飕颼 飘飄 飙飆 飞飛 飨饗 餍饜 饥饑 饨飩 饪飪 饬飭 饭飯 饮飲 饯餞 饰飾 饱飽 "
    "饲飼 饴飴 饵餌 饶饒 饷餉 饺餃 饼餅 饽餑 饿餓 馁餒 馄餛 馅餡 馆館 馈饋 馊餿 馋饞 馍饃 馏餾 馐饈 馑饉 馒饅 馔饌 馕饢 "
    "马馬 驭馭 驮馱 驯馴 驰馳 驱驅 驳駁 驴驢 驶駛 驷駟 驸駙 驹駒 驺騶 驻駐 驼駝 驽駑 驾駕 驿驛 骀駘 骁驍 骂罵 骄驕 骅驊 "
    "骆駱 骇駭 骈駢 骊驪 骋騁 验驗 骏駿 骐騏 骑騎 骓騅 骖驂 骗騙 骚騷 骛騖 骜驁 骝騮 骞騫 骟騸 骠驃 骡騾 骢驄 骤驟 骥驥 "
    "骧驤 髋髖 髌髕 鬓鬢 鱼魚 鱿魷 鲁魯 鲂魴 鲅鮁 鲆鮃 鲇鮎 鲈鱸 鲋鮒 鲍鮑 鲎鱟 鲑鮭 鲔鮪 鲛鮫 鲜鮮 鲟鱘 鲠鯁 鲡鱺 鲢鰱 "
    "鲣鰹 鲤鯉 鲥鰣 鲨鯊 鲫鯽 鲭鯖 鲮鯪 鲱鯡 鲲鯤 鲳鯧 鲵鯢 鲶鯰 鲷鯛 鲸鯨 鲻鯔 鲽鰈 鳃鰓 鳄鱷 鳅鰍 鳌鰲 鳍鰭 鳎鰨 鳏鰥 "
    "鳐鰩 鳓鰳 鳔鰾 鳕鱈 鳖鱉 鳗鰻 鳜鱖 鳝鱔 鳞鱗 鳟鱒 鳢鱧 鸟鳥 鸠鳩 鸡雞 鸢鳶 鸣鳴 鸥鷗 鸦鴉 鸨鴇 鸩鴆 鸪鴣 鸫鶇 鸬鸕 "
    "鸭鴨 鸮鴞 鸯鴦 鸰鴒 鸱鴟 鸲鴝 鸳鴛 鸵鴕 鸶鷥 鸷鷙 鸸鴯 鸽鴿 鸾鸞 鸿鴻 鹂鸝 鹃鵑 鹄鵠 鹅鵝 鹇鷳 鹈鵜 鹉鵡 鹊鵲 鹌鵪 "
    "鹏鵬 鹑鶉 鹕鶘 鹗鶚 鹘鶻 鹚鶿 鹛鶥 鹜鶩 鹞鷂 鹣鶼 鹤鶴 鹦鸚 鹧鷓 鹩鷯 鹪鷦 鹫鷲 鹬鷸 鹭鷺 鹰鷹 鹳鸛 麦麥 麸麩 黄黃 "
    "黉黌 黩黷 黪黲 黾鼂 鼋鼉 齐齊 齿齒 龃齟 龄齡 龅齙 龆齠 龇齜 龈齦 龉齬 龊齪 龋齲 龌齷 龙龍 龚龔 龛龕 龟龜"
)
_S2T_MAP, _T2S_MAP = {}, {}
for _pair in _ST_PAIRS.split():
    if len(_pair) == 2 and _pair[0] != _pair[1]:
        _S2T_MAP[_pair[0]] = _pair[1]
        _T2S_MAP[_pair[1]] = _pair[0]
_S2T = str.maketrans(_S2T_MAP)
_T2S = str.maketrans(_T2S_MAP)

_STOP_BIGRAMS = {
    "请问", "什么", "怎么", "如何", "哪些", "多少", "是否", "可以", "能否", "的是",
    "在哪", "哪里", "多久", "一下", "为什么", "為什", "什麼", "怎麼", "請問", "哪些"
}


def _ts_variants(s):
    """返回文本的 [原串, 简体变体, 繁体变体] 去重列表。"""
    if not s:
        return []
    out = []
    for v in (s, s.translate(_T2S), s.translate(_S2T)):
        if v and v not in out:
            out.append(v)
    return out


def es_search(kb, kid, q, top_k):
    idx = "kb_%d" % kid
    should = [
        {"match_phrase": {"content": {"query": q, "boost": 3.5}}},
        {"match": {"content": {"query": q, "boost": 1.2}}},
        {"wildcard": {"doc": {"value": f"*{q[:20]}*", "boost": 1.5}}},
    ]
    for v in _ts_variants(q)[1:]:
        should.append({"match_phrase": {"content": {"query": v, "boost": 3.0}}})
        should.append({"match": {"content": {"query": v, "boost": 1.0}}})
    j = es_req(kb, "POST", f"/{idx}/_search",
               {"query": {"bool": {"should": should, "minimum_should_match": 1}}, "size": top_k})
    hits = []
    for h in j["hits"]["hits"]:
        s = h["_source"]
        hits.append({"chunkId": h.get("_id"), "docId": s.get("doc_id"), "doc": s.get("doc"),
                     "idx": s.get("idx", 0), "score": round(h["_score"], 4), "content": s.get("content", "")})
    return hits


def es_delete_doc(kb, kid, doc_id):
    idx = "kb_%d" % kid
    es_req(kb, "POST", f"/{idx}/_delete_by_query?refresh=true",
           {"query": {"term": {"doc_id": doc_id}}})


def es_ping(cfg):
    try:
        auth = (cfg.get("user"), cfg.get("password", "")) if cfg.get("user") else None
        r = requests.get(cfg.get("url", "http://localhost:9200") + "/_cluster/health", auth=auth, timeout=5)
        return r.status_code == 200
    except Exception:
        return False


# ===== PG 适配（psycopg2，可选依赖） =====
def pg_conn(kb):
    import psycopg2
    cfg = jload(kb.get("db_config"), {})
    return psycopg2.connect(host=cfg.get("host", "localhost"), port=cfg.get("port", 5432),
                            user=cfg.get("user", "postgres"), password=cfg.get("password", ""),
                            dbname=cfg.get("dbname", "postgres"))


def pg_ensure_table(kb, kid):
    with pg_conn(kb) as c:
        cur = c.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS kb_%d_chunks(
            id SERIAL PRIMARY KEY, doc_id INTEGER, idx INTEGER, doc TEXT, content TEXT)""" % kid)
        c.commit()


def pg_insert_chunks(kb, kid, doc_id, doc_name, chunks):
    pg_ensure_table(kb, kid)
    with pg_conn(kb) as c:
        cur = c.cursor()
        cur.executemany("INSERT INTO kb_%d_chunks(doc_id, idx, doc, content) VALUES(%%s,%%s,%%s,%%s)" % kid,
                        [(doc_id, i, doc_name, t) for i, t in enumerate(chunks)])
        c.commit()


def _split_terms(q, max_terms=24):
    """分词：去疑问虚词 + 标点切分 + 中文 2~4 字滑窗子词 + 简繁双向变体，解决中文无空格与港澳台繁体法规匹配问题"""
    import re
    cleaned = re.sub(r"(请问|一下|是什么|是多少|多久|多长时间|怎么样|怎么|如何|为什么|哪些|多少|吗|呢|？|\?)", " ", q or "")
    base = [x.strip() for x in re.split(r"[\s，。,、;；？?！!()（）「」【】]+", cleaned) if x.strip()]
    if not base and (q or "").strip():
        base = [(q or "").strip()]
    raw_terms = []
    for w in base:
        if w not in _STOP_BIGRAMS:
            raw_terms.append(w)
        for seg in re.findall(r"[\u4e00-\u9fff]{2,}", w):
            for n in (4, 3, 2):
                if len(seg) < n:
                    continue
                for i in range(len(seg) - n + 1):
                    sub = seg[i:i + n]
                    if sub not in _STOP_BIGRAMS:
                        raw_terms.append(sub)
        for en in re.findall(r"[A-Za-z][A-Za-z0-9_-]*|\d+", w):
            raw_terms.append(en)
    # 去重并扩展简繁变体，长词优先保留在前面
    seen, ordered = set(), []
    for t in sorted(raw_terms, key=lambda s: -len(s)):
        for v in _ts_variants(t):
            vl = v.lower()
            if vl and vl not in seen:
                seen.add(vl)
                ordered.append(v)
                if len(ordered) >= max_terms:
                    return ordered
    return ordered or [(q or "").strip()]


def pg_search(kb, kid, q, top_k):
    pg_ensure_table(kb, kid)
    terms = _split_terms(q)
    if not terms:
        return []
    # 在 SQL 层计算加权命中得分并排序后再 LIMIT，杜绝无 ORDER BY 先截断丢掉高相关条款的问题
    weights = [4 if len(t) >= 4 else (2 if len(t) == 3 else 1) for t in terms]
    score_cases = " + ".join(
        [f"(CASE WHEN content ILIKE %s OR doc ILIKE %s THEN {w} ELSE 0 END)" for w in weights]
    )
    where = " OR ".join(["content ILIKE %s OR doc ILIKE %s"] * len(terms))
    like_pairs = []
    for t in terms:
        pat = f"%{t}%"
        like_pairs.extend([pat, pat])
    with pg_conn(kb) as c:
        cur = c.cursor()
        cur.execute(
            f"SELECT id, doc_id, idx, doc, content, ({score_cases}) AS hit_score "
            f"FROM kb_{kid}_chunks WHERE {where} ORDER BY hit_score DESC, idx ASC LIMIT %s",
            (*like_pairs, *like_pairs, top_k),
        )
        rows_ = cur.fetchall()
    return [{"chunkId": r[0], "docId": r[1], "doc": r[3], "idx": r[2],
             "score": float(r[5] or 1), "content": r[4]}
            for r in rows_]


def pg_delete_doc(kb, kid, doc_id):
    with pg_conn(kb) as c:
        cur = c.cursor()
        cur.execute("DELETE FROM kb_%d_chunks WHERE doc_id=%%s" % kid, (doc_id,))
        try:
            cur.execute("DELETE FROM kb_%d_vectors WHERE doc_id=%%s" % kid, (doc_id,))
        except Exception:
            c.rollback()
            cur = c.cursor()
            cur.execute("DELETE FROM kb_%d_chunks WHERE doc_id=%%s" % kid, (doc_id,))
        c.commit()


def pg_ping(cfg):
    try:
        with pg_conn({"db_config": json.dumps(cfg)}):
            return True
    except Exception:
        return False


# ===== 已废弃：早期演示用分块模板（会把无关业务的问答/标签挂到真实分块上），仅保留备查
_DEPRECATED_CHUNK_TEMPLATES = [
    {"name": "四档分层判定口径", "type": "qa", "q": "问卷结果如何分层？",
     "a": "按四档：不适合服务 / 适合付费课程 / 适合付费咨询 / 适合专属服务。分层结论仅用于服务适配性判断，不构成任何医学诊断。",
     "tags": ["四档分层", "评估"]},
    {"name": "药浴水温与时长", "type": "qa", "q": "泡脚建议水温和时长是多少？",
     "a": "水温 38–42℃，单次 15–25 分钟，以微微出汗为宜；饭后 1 小时内、空腹及饮酒后不建议使用。",
     "tags": ["水温", "操作规范"]},
    {"name": "禁忌人群与暂停服务", "type": "qa", "q": "哪些情况需要暂缓药浴服务？",
     "a": "孕期、经期量多、发热或皮肤破损者建议暂缓使用；任何对外表述不得涉及诊断、治疗或疗效承诺。",
     "tags": ["禁忌", "合规"]},
    {"name": "核心筛选模块构成", "type": "general", "q": "",
     "a": "核心筛选模块含 6 项，覆盖睡眠作息、日间功能与女性生理状态专项（Q6 / Q6B / Q18B），用于识别需要先暂停服务的情形。",
     "tags": ["问卷", "专项"]},
    {"name": "包装规格与保存条件", "type": "table", "q": "包装规格和保质期是什么？",
     "a": "每袋 30g，阴凉干燥处保存，保质期 18 个月；开封后建议 7 日内用完，并观察皮肤与睡眠主观感受变化。",
     "tags": ["规格", "贮存"]},
    {"name": "对外措辞规范", "type": "qa", "q": "建议输出该用哪些措辞？",
     "a": "统一采用「生活方式调整 / 服务适配」措辞，避免使用「改善失眠」「治疗」等医疗化表述。",
     "tags": ["合规", "话术"]},
]


def insert_chunk_meta_rows(kid, did, chunks):
    """把分块明细写入 MySQL（名称取首行真实文本；问答/标签留空，使用与命中计数从 0 开始）

    这里不再套用演示模板：模板会把无关业务的问答与标签挂到真实分块上，
    污染检索命中与分块明细展示。
    """
    data = []
    for i, text in enumerate(chunks):
        body = (text or "").strip()
        name = "分块 #%d" % (i + 1)
        if body:
            first = body.splitlines()[0].strip()
            if 2 <= len(first) <= 60:
                name = first
        data.append((did, kid, i, text, "general", name,
                     json.dumps({"q": "", "a": ""}, ensure_ascii=False), "[]",
                     "indexed", 0, 0))
    with connect(DSN) as c:
        with c.cursor() as cur:
            cur.executemany(
                "INSERT INTO tb_kb_chunk(doc_id,kb_id,idx,content,chunk_type,name,qa,tags,chunk_status,use_count,hit_count) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", data)
        c.commit()


def _chunk_out(r):
    if not r:
        return None
    qa = _loads(r.get("qa"), {})
    if not isinstance(qa, dict):
        qa = {"q": "", "a": str(qa)}
    return {
        "id": r["id"], "docId": r.get("doc_id"), "kbId": r.get("kb_id"), "idx": r.get("idx", 0),
        "key": "%s_c%03d" % (r.get("doc_id", 0), (r.get("idx") or 0) + 1),
        "type": r.get("chunk_type") or "general", "name": r.get("name") or "",
        "qa": qa, "tags": _loads(r.get("tags"), []) or [],
        "status": r.get("chunk_status") or "indexed",
        "useCount": r.get("use_count") or 0, "hitCount": r.get("hit_count") or 0,
        "content": r.get("content") or "", "updatedAt": _fmt(r.get("updated_at")),
    }


def chunk_list_ext(kid, did, q="", filter_="all"):
    rs = rows("SELECT id,doc_id,kb_id,idx,content,chunk_type,name,qa,tags,chunk_status,use_count,hit_count,updated_at "
              "FROM tb_kb_chunk WHERE kb_id=? AND doc_id=? ORDER BY idx", (kid, did))
    out = [_chunk_out(r) for r in rs]
    q = (q or "").strip().lower()
    if filter_ in ("qa", "text", "indexed", "hit") or q:
        def keep(c):
            if filter_ == "qa" and c["type"] not in ("qa", "parent", "child"):
                return False
            if filter_ == "text" and c["type"] not in ("general", "table"):
                return False
            if filter_ == "indexed" and c["status"] != "indexed":
                return False
            if filter_ == "hit" and not c["hitCount"]:
                return False
            if q:
                qa = c["qa"]
                hay = " ".join([str(c["key"]), c["name"], qa.get("q", ""), qa.get("a", ""),
                                " ".join(c["tags"]), c["content"]]).lower()
                if q not in hay:
                    return False
            return True
        out = [c for c in out if keep(c)]
    return out


def chunk_by_id(cid):
    return _chunk_out(one("SELECT id,doc_id,kb_id,idx,content,chunk_type,name,qa,tags,chunk_status,use_count,hit_count,updated_at "
                          "FROM tb_kb_chunk WHERE id=?", (cid,)))


def chunk_update(cid, name=None, qa=None, tags=None, content=None, kb=None):
    old = one("SELECT id, doc_id, kb_id, idx, content FROM tb_kb_chunk WHERE id=?", (cid,))
    sets, args = [], []
    if name is not None:
        sets.append("name=?"); args.append(name)
    if content is not None:
        sets.append("content=?"); args.append(content)
    if qa is not None:
        sets.append("qa=?"); args.append(json.dumps(qa, ensure_ascii=False))
    if tags is not None:
        sets.append("tags=?"); args.append(json.dumps(tags, ensure_ascii=False))
    if sets:
        sets.append("updated_at=NOW()")
        args.append(cid)
        run("UPDATE tb_kb_chunk SET %s WHERE id=?" % ",".join(sets), tuple(args))
    # 若修改了分块正文 content，同步更新外部存储（PG / ES）以及文档总字符数
    if content is not None and old:
        kid, did, idx = old["kb_id"], old["doc_id"], old["idx"]
        kb = kb or one("SELECT * FROM tb_kb WHERE id=?", (kid,))
        if kb:
            t = kb.get("db_type", "pg")
            try:
                if t == "pg":
                    pg_ensure_table(kb, kid)
                    with pg_conn(kb) as c:
                        c.cursor().execute(
                            f"UPDATE kb_{kid}_chunks SET content=%s WHERE doc_id=%s AND idx=%s",
                            (content, did, idx))
                        c.commit()
                elif t == "es":
                    es_req(kb, "POST", f"/kb_{kid}/_update_by_query?refresh=true", {
                        "script": {"source": "ctx._source.content = params.c", "lang": "painless", "params": {"c": content}},
                        "query": {"bool": {"must": [{"term": {"doc_id": did}}, {"term": {"idx": idx}}]}}
                    })
            except Exception:
                pass
        total_len = one("SELECT COALESCE(SUM(CHAR_LENGTH(content)),0) s FROM tb_kb_chunk WHERE doc_id=?", (did,))
        if total_len:
            run("UPDATE tb_kb_doc SET size=? WHERE id=?", (int(total_len.get("s") or 0), did))
    return chunk_by_id(cid)


def chunk_status(cid, status):
    run("UPDATE tb_kb_chunk SET chunk_status=? WHERE id=?", (status, cid))
    return chunk_by_id(cid)


def chunk_revectorize(cid):
    run("UPDATE tb_kb_chunk SET chunk_status='indexed', updated_at=NOW() WHERE id=?", (cid,))
    return chunk_by_id(cid)


def chunk_delete(kb, kid, did, idx, cid):
    """删除单个分块：先删存储后端（PG/ES）的真实分块，再删元数据行并同步文档计数。

    只删 tb_kb_chunk 会让分块继续留在向量库/全文索引里，检索照样命中，
    所以存储后端删除失败时直接抛错，避免出现"界面上没了、检索还有"的脏状态。
    """
    t = (kb or {}).get("db_type", "pg")
    if t == "es":
        r = es_req(kb, "POST", f"/kb_{kid}/_delete_by_query?refresh=true",
                   {"query": {"bool": {"must": [{"term": {"doc_id": did}},
                                                {"term": {"idx": idx}}]}}})
        if not r:
            raise RuntimeError("ES 分块删除无返回")
    elif t == "pg":
        pg_ensure_table(kb, kid)
        with pg_conn(kb) as c:
            c.cursor().execute("DELETE FROM kb_%d_chunks WHERE doc_id=%%s AND idx=%%s" % kid, (did, idx))
            c.commit()
    run("DELETE FROM tb_kb_chunk WHERE id=?", (cid,))
    run("UPDATE tb_kb_doc SET chunks=GREATEST(COALESCE(chunks,0)-1,0) WHERE id=?", (did,))


# ===== 黄金答案库：问答记录与问答分块 =====
def answer_out(r):
    if not r:
        return None
    return {
        "id": r["id"], "kbId": r.get("kb_id"), "docId": r.get("doc_id"),
        "question": r.get("question") or "", "reason": r.get("reason") or "",
        "answer": r.get("answer") or "", "createdAt": _fmt(r.get("created_at")),
        "vectorDim": r.get("vector_dim") or 0,
        "vectorModel": r.get("vector_model") or "",
        "hasQuestionVector": bool(r.get("question_vector")),
        "hasReasonVector": bool(r.get("reason_vector")),
        "hasAnswerVector": bool(r.get("answer_vector")),
    }


def _embed_pack(texts):
    """把问题/原因/回复三个文本转成 1024 维向量（JSON 数组）。

    向量服务不可用时返回 (None, None, None)，不影响主流程写入。
    """
    try:
        from ..service import kb_vector
        vecs = []
        for t in texts:
            v = kb_vector.embed_one(t) if (t or "").strip() else None
            vecs.append(json.dumps(v, ensure_ascii=False) if v else None)
        return tuple(vecs)
    except Exception:
        return (None, None, None)


def answer_create(kid, doc_id, question, reason, answer):
    qv, rv, av = _embed_pack([question, reason, answer])
    from ..config.settings import settings
    aid = run(
        "INSERT INTO tb_kb_answer(kb_id,doc_id,question,reason,answer,"
        "question_vector,reason_vector,answer_vector,vector_dim,vector_model) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        (kid, doc_id, question, reason, answer, qv, rv, av,
         1024 if qv else 0, settings.embedding_model if qv else ""))
    return answer_out(one("SELECT * FROM tb_kb_answer WHERE id=?", (aid,)))


def answer_get(kid, aid):
    return answer_out(one("SELECT * FROM tb_kb_answer WHERE id=? AND kb_id=?", (aid, kid)))


def answer_list(kid, page=1, size=10):
    total = one("SELECT COUNT(*) n FROM tb_kb_answer WHERE kb_id=?", (kid,))["n"]
    rs = rows("SELECT * FROM tb_kb_answer WHERE kb_id=? ORDER BY id DESC LIMIT ? OFFSET ?",
              (kid, size, (page - 1) * size))
    return {"list": [answer_out(r) for r in rs], "total": total, "page": page, "size": size}


def answer_update(kid, aid, question, reason, answer):
    qv, rv, av = _embed_pack([question, reason, answer])
    from ..config.settings import settings
    run("UPDATE tb_kb_answer SET question=?,reason=?,answer=?,"
        "question_vector=?,reason_vector=?,answer_vector=?,vector_dim=?,vector_model=? "
        "WHERE id=? AND kb_id=?",
        (question, reason, answer, qv, rv, av,
         1024 if qv else 0, settings.embedding_model if qv else "", aid, kid))
    return answer_get(kid, aid)


def answer_delete(kid, aid):
    run("DELETE FROM tb_kb_answer WHERE id=? AND kb_id=?", (aid, kid))


def answer_backfill_vectors(kid=0, limit=0):
    """为历史问答补齐 question/reason/answer 三字段 1024 维向量（幂等）。"""
    sql = ("SELECT * FROM tb_kb_answer WHERE "
           "question_vector IS NULL OR question_vector='' OR "
           "reason_vector IS NULL OR reason_vector='' OR "
           "answer_vector IS NULL OR answer_vector=''")
    args = []
    if kid:
        sql += " AND kb_id=?"
        args.append(kid)
    sql += " ORDER BY id"
    if limit:
        sql += " LIMIT ?"
        args.append(limit)
    pending = rows(sql, tuple(args))
    from ..config.settings import settings
    filled, failed = 0, []
    for r in pending:
        qv, rv, av = _embed_pack([r.get("question"), r.get("reason"), r.get("answer")])
        if not (qv and rv and av):
            failed.append({"id": r["id"], "question": (r.get("question") or "")[:80]})
            continue
        run("UPDATE tb_kb_answer SET question_vector=?,reason_vector=?,answer_vector=?,"
            "vector_dim=?,vector_model=? WHERE id=?",
            (qv, rv, av, 1024, settings.embedding_model, r["id"]))
        filled += 1
    return {"total": len(pending), "filled": filled, "failed": failed,
            "dim": 1024, "model": settings.embedding_model}


def answers_for_vector_search(kid, field="question"):
    """取带指定字段向量的问答记录（字段来自白名单，避免拼接注入）。"""
    col = {"question": "question_vector", "reason": "reason_vector",
           "answer": "answer_vector"}.get(field)
    if not col:
        raise ValueError("field 仅支持 question / reason / answer")
    return rows(
        f"SELECT * FROM tb_kb_answer WHERE kb_id=? AND {col} IS NOT NULL AND {col}<>''",
        (kid,))


def answer_vector_stats(kid=0):
    sql = ("SELECT COUNT(*) total, "
           "SUM(question_vector IS NOT NULL AND question_vector<>'') q,"
           "SUM(reason_vector IS NOT NULL AND reason_vector<>'') r,"
           "SUM(answer_vector IS NOT NULL AND answer_vector<>'') a,"
           "SUM(vector_dim=1024) dim1024 FROM tb_kb_answer")
    args = ()
    if kid:
        sql += " WHERE kb_id=?"
        args = (kid,)
    r = one(sql, args) or {}
    return {k: int(v or 0) for k, v in r.items()}


def insert_answer_chunks(kb, kid, doc_id, doc_name, chunks, question, answer):
    """问答分块：元数据落 MySQL（真实问答），同时按库类型尽力写入 ES / PG"""
    t = kb.get("db_type", "pg")
    backends = []
    if t == "es":
        try:
            es_insert_chunks(kb, kid, doc_id, doc_name, chunks)
            backends.append("es")
        except Exception:
            pass
    elif t == "pg":
        try:
            pg_insert_chunks(kb, kid, doc_id, doc_name, chunks)
            backends.append("pg")
        except Exception:
            pass
    data = []
    for i, text in enumerate(chunks):
        qa = {"q": question, "a": answer}
        data.append((doc_id, kid, i, text, "qa", (question[:100] or "问答 #%d" % (i + 1)),
                     json.dumps(qa, ensure_ascii=False), "[]", "indexed", 0, 0))
    with connect(DSN) as c:
        with c.cursor() as cur:
            cur.executemany(
                "INSERT INTO tb_kb_chunk(doc_id,kb_id,idx,content,chunk_type,name,qa,tags,chunk_status,use_count,hit_count) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", data)
        c.commit()
    return "+".join(backends) if backends else "mysql"


def refresh_answer_chunks(kb, kid, doc_id, doc_name, chunks, question, answer):
    """编辑问答后重建分块，保证检索召回内容与新问答一致"""
    try:
        delete_doc_chunks(kb, kid, doc_id)
    except Exception:
        pass  # 后端不可用时仍重建内置分块，不阻断问答编辑
    return insert_answer_chunks(kb, kid, doc_id, doc_name, chunks, question, answer)


def space_update(sid, name, description, folders=None):
    if folders is not None:
        run("UPDATE tb_kb_space SET name=?, description=?, folders_json=? WHERE id=?",
            (name, description, json.dumps(folders, ensure_ascii=False), sid))
    else:
        run("UPDATE tb_kb_space SET name=?, description=? WHERE id=?", (name, description, sid))
    return one("SELECT * FROM tb_kb_space WHERE id=?", (sid,))


def space_folders_set(sid, folders):
    run("UPDATE tb_kb_space SET folders_json=? WHERE id=?",
        (json.dumps(folders or [], ensure_ascii=False), sid))
    return _loads((one("SELECT folders_json FROM tb_kb_space WHERE id=?", (sid,)) or {}).get("folders_json"), [])


def space_assets_list(sid: int, folder: str = "", status: str = "", q: str = "", kb_id: int = 0) -> dict:
    """空间级跨库资产聚合列表（支撑 KbNext 资产管理页的真实路径与文档展示）"""
    sp = one("SELECT * FROM tb_kb_space WHERE id=?", (sid,))
    if not sp:
        return {"space": None, "folders": [], "list": [], "total": 0}
    kbs = rows("SELECT id, name, kb_type, db_type FROM tb_kb WHERE space_id=? ORDER BY id DESC", (sid,))
    kb_map = {k["id"]: k for k in kbs}
    if not kb_map:
        folders = _loads(sp.get("folders_json"), [])
        if not folders:
            folders = [{"id": f"s{sid}-root", "parentId": None, "name": "全部文档",
                        "owner": "系统", "updated": _fmt(sp.get("created_at"))[:10], "links": []}]
        return {"space": {"id": sp["id"], "name": sp["name"], "description": sp.get("description") or ""},
                "folders": folders, "kbs": [], "list": [], "total": 0}
    ph = ",".join("?" * len(kb_map))
    where, args = [f"kb_id IN ({ph})"], list(kb_map.keys())
    if kb_id and kb_id in kb_map:
        where, args = ["kb_id=?"], [kb_id]
    if status:
        where.append("status=?")
        args.append(status)
    if q:
        where.append("(name LIKE ? OR metadata LIKE ?)")
        args.extend([f"%{q}%", f"%{q}%"])
    clause = " AND ".join(where)
    doc_rows = rows(
        "SELECT id, kb_id, name, source, size, chunk_size, chunks, status, created_at, metadata "
        f"FROM tb_kb_doc WHERE {clause} ORDER BY id DESC LIMIT 500",
        tuple(args),
    )
    items = []
    discovered_folders = {}
    for r in doc_rows:
        meta = jload(r.get("metadata"), {})
        doc_folder = str(meta.get("folder") or "").strip()
        if folder and folder != "__all__" and doc_folder != folder:
            # 允许前缀匹配子目录（如 '法规/大陆' 归属 '法规'）
            if not (doc_folder.startswith(folder + "/")):
                continue
        kb_info = kb_map.get(r["kb_id"], {})
        if doc_folder:
            discovered_folders[doc_folder] = discovered_folders.get(doc_folder, 0) + 1
        items.append({
            "id": r["id"],
            "kbId": r["kb_id"],
            "kbName": kb_info.get("name") or "",
            "kbType": kb_info.get("kb_type") or "doc",
            "spaceId": sid,
            "spaceName": sp["name"],
            "name": r["name"],
            "source": r.get("source") or "upload",
            "size": int(r.get("size") or 0),
            "chunks": int(r.get("chunks") or 0),
            "status": r.get("status") or "ready",
            "folder": doc_folder,
            "sens": meta.get("sens") or "内部",
            "owner": meta.get("owner") or "系统",
            "tags": meta.get("tags") if isinstance(meta.get("tags"), list) else [],
            "createdAt": _fmt(r.get("created_at")),
            "metadata": meta,
        })
    saved_folders = _loads(sp.get("folders_json"), [])
    if not saved_folders:
        # 自动从空间下的知识库与文档 folder 元数据归纳初始目录树
        saved_folders = [{
            "id": f"s{sid}-all", "parentId": None, "path": "", "name": "全部资产",
            "owner": "系统", "updated": _fmt(sp.get("created_at"))[:10] or "今日",
            "links": [k["name"] for k in kbs[:4]],
        }]
        for idx_f, fname in enumerate(sorted(discovered_folders.keys())):
            parts = [x for x in fname.split("/") if x]
            saved_folders.append({
                "id": f"s{sid}-f{idx_f + 1}",
                "parentId": f"s{sid}-all",
                "path": fname,
                "name": parts[-1] if parts else fname,
                "owner": "系统",
                "updated": "近期",
                "links": [],
            })
    return {
        "space": {"id": sp["id"], "name": sp["name"], "description": sp.get("description") or ""},
        "folders": saved_folders,
        "kbs": kbs,
        "list": items,
        "total": len(items),
    }


def overview_trends(days: int = 30) -> list:
    """概览页近 N 天每日真实检索量、命中条数/命中率、新增文档数与新增分块数

    命中口径：tb_kb_hit_log 中 doc_id>0 的行代表一次命中返回的分块；
    doc_id=0 的行代表该次检索无命中（由 record_hits 留痕），用于计算命中率。
    """
    from datetime import date, timedelta
    days = max(7, min(int(days or 30), 60))
    q_map, hq_map, hc_map, d_map, c_map = {}, {}, {}, {}, {}
    try:
        for r in rows(
            "SELECT DATE(created_at) d, "
            "COUNT(DISTINCT CONCAT(kb_id, ':', query, ':', MINUTE(created_at))) qn, "
            "COUNT(DISTINCT CASE WHEN doc_id>0 THEN CONCAT(kb_id, ':', query, ':', MINUTE(created_at)) END) hq, "
            "SUM(CASE WHEN doc_id>0 THEN 1 ELSE 0 END) hc "
            "FROM tb_kb_hit_log WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL ? DAY) GROUP BY DATE(created_at)",
            (days - 1,),
        ):
            q_map[r["d"]] = int(r.get("qn") or 0)
            hq_map[r["d"]] = int(r.get("hq") or 0)
            hc_map[r["d"]] = int(r.get("hc") or 0)
    except Exception:
        pass
    try:
        for r in rows(
            "SELECT DATE(created_at) d, COUNT(*) dn, COALESCE(SUM(chunks),0) cn "
            "FROM tb_kb_doc WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL ? DAY) GROUP BY DATE(created_at)",
            (days - 1,),
        ):
            d_map[r["d"]] = int(r.get("dn") or 0)
            c_map[r["d"]] = int(r.get("cn") or 0)
    except Exception:
        pass
    today = date.today()
    out = []
    for i in range(days):
        dt = today - timedelta(days=days - 1 - i)
        qn = q_map.get(dt, 0)
        hq = hq_map.get(dt, 0)
        out.append({
            "date": dt.strftime("%Y-%m-%d"),
            "label": f"{dt.month}/{dt.day}",
            "queries": qn,
            "hitQueries": hq,
            "hitCount": hc_map.get(dt, 0),
            "hitRate": round(hq / qn * 100, 1) if qn else None,
            "docs": d_map.get(dt, 0),
            "chunks": c_map.get(dt, 0),
        })
    return out


def kb_detail(kid):
    k = one("SELECT * FROM tb_kb WHERE id=?", (kid,))
    if not k:
        return None
    sp = one("SELECT name FROM tb_kb_space WHERE id=?", (k.get("space_id") or 0,))
    k["spaceName"] = sp["name"] if sp else ""
    k["docCount"] = one("SELECT COUNT(*) n FROM tb_kb_doc WHERE kb_id=?", (kid,))["n"]
    k["chunkCount"] = int((one("SELECT COALESCE(SUM(chunks),0) n FROM tb_kb_doc WHERE kb_id=?", (kid,)) or {}).get("n") or 0)
    return k


def doc_status_set(kid, did, status):
    run("UPDATE tb_kb_doc SET status=? WHERE id=? AND kb_id=?", (status, did, kid))
    return one("SELECT id,name,status FROM tb_kb_doc WHERE id=? AND kb_id=?", (did, kid))


def doc_metadata_set(kid, did, metadata):
    run("UPDATE tb_kb_doc SET metadata=? WHERE id=? AND kb_id=?",
        (json.dumps(metadata or {}, ensure_ascii=False), did, kid))
    return one("SELECT id,name,metadata FROM tb_kb_doc WHERE id=? AND kb_id=?", (did, kid))


def version_list(kid):
    rs = rows("SELECT id,kb_id,version,remark,created_at,snapshot,doc_count,chunk_count "
              "FROM tb_kb_version WHERE kb_id=? ORDER BY id DESC", (kid,))
    for r in rs:
        r["createdAt"] = _fmt(r.pop("created_at", None))
    return rs


def version_get(kid, vid):
    return one("SELECT * FROM tb_kb_version WHERE id=? AND kb_id=?", (vid, kid))


def version_create(kid, version, remark, snapshot):
    dc = one("SELECT COUNT(*) n FROM tb_kb_doc WHERE kb_id=?", (kid,))["n"]
    cc = one("SELECT COUNT(*) n FROM tb_kb_chunk WHERE kb_id=?", (kid,))["n"]
    vid = run("INSERT INTO tb_kb_version(kb_id,version,remark,snapshot,doc_count,chunk_count) VALUES(?,?,?,?,?,?)",
              (kid, version or ("v" + str(dc + 1)), remark or "",
               json.dumps(snapshot or {}, ensure_ascii=False), dc, cc))
    return one("SELECT * FROM tb_kb_version WHERE id=?", (vid,))


def version_rollback(kid, vid):
    v = version_get(kid, vid)
    if not v:
        return None
    nv = version_create(kid, "回滚至 " + (v.get("version") or ""), "从版本 #%s 回滚" % vid, v.get("snapshot"))
    return {"target": v, "version": nv}


def hits(kid):
    docs = rows("SELECT id,name,status,metadata FROM tb_kb_doc WHERE kb_id=? ORDER BY id", (kid,))
    chunk_hits = {}
    for c in rows("SELECT doc_id,hit_count FROM tb_kb_chunk WHERE kb_id=?", (kid,)):
        chunk_hits[c["doc_id"]] = chunk_hits.get(c["doc_id"], 0) + (c["hit_count"] or 0)
    ranking = [{"docId": d["id"], "name": d["name"], "status": d["status"],
                "hits": chunk_hits.get(d["id"], 0)} for d in docs]
    ranking.sort(key=lambda x: -x["hits"])
    total = sum(x["hits"] for x in ranking)
    trend = _hit_trend(kid)
    zero = [x for x in ranking if x["hits"] == 0]
    return {"ranking": ranking, "trend": trend, "zero": zero, "total": total, "docCount": len(docs)}


def _hit_trend(kid, days=7):
    """近 N 天每日命中次数（无日志则为全 0，不再用比例伪造）"""
    from datetime import date, timedelta
    out = [0] * days
    try:
        rs = rows(
            "SELECT DATE(created_at) d, COUNT(*) n FROM tb_kb_hit_log "
            "WHERE kb_id=? AND doc_id>0 AND created_at >= DATE_SUB(CURDATE(), INTERVAL ? DAY) "
            "GROUP BY DATE(created_at)", (kid, days - 1))
        idx = {r["d"]: r["n"] for r in rs}
        today = date.today()
        for i in range(days):
            out[i] = int(idx.get(today - timedelta(days=days - 1 - i), 0) or 0)
    except Exception:
        pass
    return out


def record_hits(kid, q, hits):
    """检索命中回写：累加分块 use_count/hit_count，并记一条命中日志（供趋势分析）

    定位用 (doc_id, idx) 而不是分块自增 id：PG/ES 存储的分块 id 与 MySQL 元数据
    表的 id 不是同一套，只有 doc_id + idx 在两个存储间一一对应。
    """
    pairs, logs = [], []
    seen = set()
    for h in hits or []:
        did = h.get("docId") if h.get("docId") is not None else h.get("doc_id")
        idx = h.get("idx")
        if did is None or idx is None:
            continue
        try:
            key = (int(did), int(idx))
        except Exception:
            continue
        if key in seen:
            continue
        seen.add(key)
        pairs.append(key)
        # 黄金问答命中的 chunkId 形如 ans_3，非自增分块 id，回写日志时降级为 0 而不是让整次检索失败
        try:
            cid = int(h.get("chunkId") or 0)
        except (TypeError, ValueError):
            cid = 0
        logs.append((kid, key[0], cid, (q or "")[:500]))
    if not pairs:
        # 未命中也留痕（doc_id=0），否则概览的「检索命中率」恒为 100%
        if (q or "").strip():
            try:
                run("INSERT INTO tb_kb_hit_log(kb_id,doc_id,chunk_id,query) VALUES(?,?,?,?)",
                    (kid, 0, 0, (q or "")[:500]))
            except Exception:
                pass
        return
    try:
        conds = " OR ".join(["(doc_id=? AND idx=?)"] * len(pairs))
        args = [x for p in pairs for x in p]
        run(f"UPDATE tb_kb_chunk SET hit_count=hit_count+1, use_count=use_count+1 "
            f"WHERE kb_id=? AND ({conds})", (kid, *args))
        vals = ",".join(["(?,?,?,?)"] * len(logs))
        args2 = [x for r in logs for x in r]
        run(f"INSERT INTO tb_kb_hit_log(kb_id,doc_id,chunk_id,query) VALUES {vals}", tuple(args2))
    except Exception:
        pass


def insert_chunks(kb, kid, doc_id, doc_name, chunks):
    t = kb.get("db_type", "pg")
    if t == "es":
        es_insert_chunks(kb, kid, doc_id, doc_name, chunks)
        backend = "es"
    elif t == "pg":
        pg_insert_chunks(kb, kid, doc_id, doc_name, chunks)
        backend = "pg"
    else:
        backend = "mysql"
    # 三个后端都补一份 MySQL 明细：分块明细页、命中回写、按分块删除都依赖这张表
    insert_chunk_meta_rows(kid, doc_id, chunks)
    return backend


def search_chunks(kb, kid, q, top_k):
    t = kb.get("db_type", "pg")
    if t == "es":
        return es_search(kb, kid, q, top_k), "es"
    if t == "pg":
        return pg_search(kb, kid, q, top_k), "pg"
    terms = _split_terms(q)
    if not terms:
        return [], "mysql"
    weights = [4 if len(term) >= 4 else (2 if len(term) == 3 else 1) for term in terms]
    score_cases = " + ".join([f"(CASE WHEN content LIKE %s THEN {w} ELSE 0 END)" for w in weights])
    where = " OR ".join(["content LIKE %s"] * len(terms))
    pats = [f"%{term}%" for term in terms]
    hits = rows(
        f"SELECT id, doc_id, idx, content, ({score_cases}) AS hit_score "
        f"FROM tb_kb_chunk WHERE kb_id=%s AND ({where}) ORDER BY hit_score DESC, idx ASC LIMIT %s",
        (*pats, kid, *pats, top_k),
    )
    doc_names = {}
    if hits:
        dids = tuple({h["doc_id"] for h in hits if h.get("doc_id")})
        if dids:
            ph = ",".join(["%s"] * len(dids))
            for dr in rows(f"SELECT id, name FROM tb_kb_doc WHERE id IN ({ph})", dids):
                doc_names[dr["id"]] = dr["name"]
    return [{"chunkId": h["id"], "docId": h["doc_id"], "doc": doc_names.get(h["doc_id"], ""), "idx": h["idx"],
             "score": float(h.get("hit_score") or 1), "content": h["content"]}
            for h in hits], "mysql"


def all_chunks(kb, kid, limit=3000):
    """语义检索用：拉取知识库全部分块（三存储统一格式）"""
    t = kb.get("db_type", "pg")
    if t == "es":
        idx = "kb_%d" % kid
        j = es_req(kb, "POST", f"/{idx}/_search",
                   {"query": {"match_all": {}}, "size": limit,
                    "sort": [{"doc_id": "asc"}, {"idx": "asc"}]})
        return [{"chunkId": h.get("_id"), "docId": h["_source"].get("doc_id"),
                 "doc": h["_source"].get("doc", ""), "idx": h["_source"].get("idx", 0),
                 "content": h["_source"].get("content", "")}
                for h in j["hits"]["hits"]]
    if t == "pg":
        pg_ensure_table(kb, kid)
        with pg_conn(kb) as c:
            cur = c.cursor()
            cur.execute(f"SELECT id, doc_id, idx, doc, content FROM kb_{kid}_chunks LIMIT %s", (limit,))
            return [{"chunkId": r[0], "docId": r[1], "doc": r[3], "idx": r[2], "content": r[4]}
                    for r in cur.fetchall()]
    return [{"chunkId": h["id"], "docId": h["doc_id"], "doc": "", "idx": h["idx"], "content": h["content"]}
            for h in rows("SELECT id, doc_id, idx, content FROM tb_kb_chunk WHERE kb_id=%s LIMIT %s", (kid, limit))]


def doc_chunk_texts(kb, kid, did):
    """取文档现有分块文本，供按新切分参数重建（原始上传文件未留存）"""
    rs = rows("SELECT content FROM tb_kb_chunk WHERE kb_id=? AND doc_id=? ORDER BY idx", (kid, did))
    if rs:
        return [r["content"] or "" for r in rs]
    t = (kb or {}).get("db_type", "pg")
    try:
        if t == "es":
            j = es_req(kb, "POST", f"/kb_{kid}/_search",
                       {"query": {"term": {"doc_id": did}}, "size": 2000, "sort": [{"idx": "asc"}]})
            return [h["_source"].get("content", "") for h in j["hits"]["hits"]]
        if t == "pg":
            with pg_conn(kb) as c:
                cur = c.cursor()
                cur.execute("SELECT content FROM kb_%d_chunks WHERE doc_id=%%s ORDER BY idx" % kid, (did,))
                return [r[0] or "" for r in cur.fetchall()]
    except Exception:
        pass
    return []


def delete_doc_chunks(kb, kid, doc_id):
    t = kb.get("db_type", "pg")
    if t == "es":
        es_delete_doc(kb, kid, doc_id)
    elif t == "pg":
        pg_delete_doc(kb, kid, doc_id)
    run("DELETE FROM tb_kb_chunk WHERE kb_id=%s AND doc_id=%s", (kid, doc_id))


def delete_kb_storage(kb, kid):
    """删除知识库时清理外部存储：ES 索引、PG 分块表与向量表（否则会留下孤儿表/向量）。"""
    t = (kb or {}).get("db_type", "pg")
    if t == "es":
        try:
            es_req(kb, "DELETE", "/kb_%d" % kid)
        except Exception as e:
            print(f"[kb_delete] ES 索引删除失败（{type(e).__name__}: {e}）")
        return
    if t != "pg":
        return
    try:
        with pg_conn(kb) as c:
            cur = c.cursor()
            for tbl in ("kb_%d_chunks" % kid, "kb_%d_vectors" % kid):
                cur.execute("DROP TABLE IF EXISTS %s" % tbl)
            c.commit()
    except Exception as e:
        print(f"[kb_delete] PG 表清理失败（{type(e).__name__}: {e}）")


init_db()
migrate_ensure_space()
migrate_ensure_v2()
migrate_ensure_answer()
