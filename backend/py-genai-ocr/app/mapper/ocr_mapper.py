# -*- coding: utf-8 -*-
"""OCR 数据访问层（mapper）：MySQL tb_ocr_task 读写（迁移自 storage.py）"""
import os, sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../py-genai-pg')))
from mysql_adapter import mysql_dsn, connect, rows as my_rows, one as my_one, run as my_run, execute_script

DSN = mysql_dsn('genai_ocr')


def conn():
    """兼容旧接口：返回 pymysql 连接"""
    import pymysql
    cfg = dict(DSN)
    cfg['cursorclass'] = pymysql.cursors.DictCursor
    return pymysql.connect(**cfg)


def init_db():
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_ocr_task(
          id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(512) NOT NULL,
          engine VARCHAR(64) DEFAULT 'auto', size INT DEFAULT 0,
          status VARCHAR(32) DEFAULT 'pending',
          text TEXT, error TEXT, cost_ms INT DEFAULT 0,
          prompt TEXT, image_path VARCHAR(1024), blocks TEXT,
          created_at DATETIME DEFAULT CURRENT_TIMESTAMP);
        """)
    ensure_columns()


def ensure_columns():
    """启动时兼容存量库：缺列则 ALTER 补齐（information_schema 判断，MySQL/MariaDB 通用）。

    新增列请在此登记；存量库升级无需人工执行 SQL。
    """
    wanted = [("blocks", "ALTER TABLE tb_ocr_task ADD COLUMN blocks TEXT")]
    for col, ddl in wanted:
        try:
            r = my_one(DSN,
                "SELECT COUNT(*) AS n FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='tb_ocr_task' AND COLUMN_NAME=?",
                (col,))
            if not r or not r.get("n"):
                my_run(DSN, ddl)
        except Exception:
            # 权限受限 / 并发启动时忽略，避免服务无法启动
            pass


def rows(sql, args=()):
    return my_rows(DSN, sql, args)


def run(sql, args=()):
    return my_run(DSN, sql, args)


def one(sql, args=()):
    return my_one(DSN, sql, args)


def exists(tid: int) -> bool:
    return bool(one("SELECT id FROM tb_ocr_task WHERE id=?", (tid,)))


def filtered_rows(limit: int, q: str = "", status: str = "") -> list:
    """任务列表：支持 q（名称/文本模糊）与 status（精确）筛选。"""
    sql = ("SELECT id, name, engine, size, status, cost_ms, "
           "substr(text,1,120) AS preview, error, created_at FROM tb_ocr_task WHERE 1=1")
    args = []
    if status:
        sql += " AND status=?"
        args.append(status)
    if q:
        sql += " AND (name LIKE ? OR text LIKE ?)"
        args.extend([f"%{q}%", f"%{q}%"])
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    return rows(sql, tuple(args))


def delete(tid: int):
    run("DELETE FROM tb_ocr_task WHERE id=?", (tid,))
