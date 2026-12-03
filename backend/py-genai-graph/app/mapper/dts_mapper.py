# -*- coding: utf-8 -*-
"""DTS 金融交易语义事实表层。

设计沿用法规图谱的分层思路：
  1) 金额、时间、风险等级、规则命中这类可查询字段落结构化事实表；
  2) tb_graph_node.props 只放展示摘要与 factId/sourceTxnId/batchId；
  3) 事实表与图谱节点通过 sourceTxnId / batchId 双向定位。
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../py-genai-pg')))
from adapter import pg_dsn, rows as pg_rows, one as pg_one, run as pg_run, execute_script

DSN = pg_dsn('genai_graph')

DDL = """
CREATE TABLE IF NOT EXISTS tb_dts_batch(
  id SERIAL PRIMARY KEY, batch_no TEXT UNIQUE NOT NULL, seed INTEGER DEFAULT 0,
  tx_count INTEGER DEFAULT 0, description TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_party(
  id SERIAL PRIMARY KEY, party_id TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  party_type TEXT NOT NULL, id_no_mask TEXT DEFAULT '', country TEXT DEFAULT '',
  kyc_level TEXT DEFAULT '', risk_level TEXT DEFAULT 'low',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_account(
  id SERIAL PRIMARY KEY, account_no TEXT UNIQUE NOT NULL, party_id TEXT NOT NULL,
  account_type TEXT DEFAULT '', bank TEXT DEFAULT '', currency TEXT DEFAULT 'CNY',
  opened_at TEXT DEFAULT '', status TEXT DEFAULT 'active',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_device(
  id SERIAL PRIMARY KEY, device_id TEXT UNIQUE NOT NULL, ip TEXT DEFAULT '',
  location TEXT DEFAULT '', device_type TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_channel(
  id SERIAL PRIMARY KEY, channel_code TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  channel_type TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_transaction(
  id SERIAL PRIMARY KEY, tx_id TEXT UNIQUE NOT NULL, batch_no TEXT NOT NULL,
  tx_type TEXT NOT NULL, from_account TEXT NOT NULL, to_account TEXT NOT NULL,
  amount NUMERIC(18,2) NOT NULL, currency TEXT DEFAULT 'CNY', fee NUMERIC(18,2) DEFAULT 0,
  status TEXT DEFAULT 'success', occurred_at TEXT NOT NULL,
  channel_code TEXT DEFAULT '', device_id TEXT DEFAULT '', ip TEXT DEFAULT '',
  location TEXT DEFAULT '', merchant_id TEXT DEFAULT '', mcc TEXT DEFAULT '',
  remark TEXT DEFAULT '', risk_level TEXT DEFAULT 'normal', risk_score NUMERIC(5,2) DEFAULT 0,
  scenario TEXT DEFAULT 'normal', layering_stage TEXT DEFAULT '', cross_border INTEGER DEFAULT 0,
  source_txn_id TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_tx_event(
  id SERIAL PRIMARY KEY, tx_id TEXT NOT NULL, event_code TEXT NOT NULL,
  event_name TEXT NOT NULL, event_status TEXT DEFAULT '', occurred_at TEXT NOT NULL,
  detail TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_rule(
  id SERIAL PRIMARY KEY, rule_code TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  swrl TEXT DEFAULT '', priority TEXT DEFAULT 'P1', severity TEXT DEFAULT 'warning',
  enabled INTEGER DEFAULT 1, rule_version TEXT DEFAULT 'v1',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_rule_hit(
  id SERIAL PRIMARY KEY, hit_id TEXT UNIQUE NOT NULL, tx_id TEXT NOT NULL,
  rule_code TEXT NOT NULL, rule_version TEXT DEFAULT 'v1', hit_detail TEXT DEFAULT '',
  confidence NUMERIC(5,2) DEFAULT 0.8, review_state TEXT DEFAULT 'pending',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_alert(
  id SERIAL PRIMARY KEY, alert_id TEXT UNIQUE NOT NULL, tx_id TEXT NOT NULL,
  hit_id TEXT NOT NULL, alert_level TEXT DEFAULT 'medium', alert_type TEXT DEFAULT '',
  status TEXT DEFAULT 'open', created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_case(
  id SERIAL PRIMARY KEY, case_id TEXT UNIQUE NOT NULL, alert_id TEXT NOT NULL,
  case_type TEXT DEFAULT 'suspicious', status TEXT DEFAULT 'open',
  investigator TEXT DEFAULT '', conclusion TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_str(
  id SERIAL PRIMARY KEY, str_id TEXT UNIQUE NOT NULL, case_id TEXT NOT NULL,
  report_type TEXT DEFAULT 'STR', authority TEXT DEFAULT '', report_no TEXT DEFAULT '',
  status TEXT DEFAULT 'submitted', reported_at TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS tb_dts_timeline(
  id SERIAL PRIMARY KEY, owner_id TEXT NOT NULL, owner_type TEXT NOT NULL,
  name TEXT NOT NULL, ttype TEXT DEFAULT 'Instant', rel TEXT DEFAULT '',
  pos INTEGER DEFAULT 0, width INTEGER DEFAULT 0, happened_at TEXT DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE INDEX IF NOT EXISTS idx_dts_tx_batch ON tb_dts_transaction(batch_no);
CREATE INDEX IF NOT EXISTS idx_dts_tx_time ON tb_dts_transaction(occurred_at);
CREATE INDEX IF NOT EXISTS idx_dts_tx_risk ON tb_dts_transaction(risk_level);
CREATE INDEX IF NOT EXISTS idx_dts_tx_from ON tb_dts_transaction(from_account);
CREATE INDEX IF NOT EXISTS idx_dts_tx_to ON tb_dts_transaction(to_account);
CREATE INDEX IF NOT EXISTS idx_dts_hit_tx ON tb_dts_rule_hit(tx_id);
CREATE INDEX IF NOT EXISTS idx_dts_alert_tx ON tb_dts_alert(tx_id);
"""

# 清理顺序：报告 → 案例 → 告警 → 命中 → 事件 → 流水 → 规则/环境 → 批次
RESET_TABLES = [
    "tb_dts_str", "tb_dts_case", "tb_dts_alert", "tb_dts_rule_hit",
    "tb_dts_tx_event", "tb_dts_transaction", "tb_dts_timeline",
    "tb_dts_rule", "tb_dts_channel", "tb_dts_device", "tb_dts_account",
    "tb_dts_party", "tb_dts_batch",
]


def init_db():
    execute_script(DSN, DDL)


def rows(sql, args=()):
    return pg_rows(DSN, sql, args)


def one(sql, args=()):
    return pg_one(DSN, sql, args)


def run(sql, args=()):
    return pg_run(DSN, sql, args)


def reset_all():
    for table in RESET_TABLES:
        run(f"DELETE FROM {table}")


def stats():
    tables = RESET_TABLES
    out = {}
    for t in tables:
        out[t.replace("tb_dts_", "")] = one(f"SELECT COUNT(*) c FROM {t}")["c"]
    out["risk"] = {
        r["risk_level"]: r["c"]
        for r in rows("SELECT risk_level, COUNT(*) c FROM tb_dts_transaction GROUP BY risk_level")
    }
    out["scenario"] = {
        r["scenario"]: r["c"]
        for r in rows("SELECT scenario, COUNT(*) c FROM tb_dts_transaction GROUP BY scenario")
    }
    return out


def transactions(risk="", limit=50):
    sql = "SELECT * FROM tb_dts_transaction"
    args = []
    if risk:
        sql += " WHERE risk_level=?"
        args.append(risk)
    sql += " ORDER BY occurred_at DESC LIMIT ?"
    args.append(max(1, min(500, int(limit or 50))))
    return rows(sql, tuple(args))


init_db()
