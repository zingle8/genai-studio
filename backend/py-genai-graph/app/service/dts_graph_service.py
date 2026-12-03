# -*- coding: utf-8 -*-
"""DTS 金融交易 / 转账支付 / 反洗钱监控图谱生成与投影。

- 事实数据：tb_dts_* 结构化语义表（可查询金额、时间、风险等级、规则命中）
- 图谱投影：tb_graph_entity/node/edge（props 只放摘要与 factId/sourceTxnId/batchId）
- 幂等：重复 ingest 会清空 DTS 事实表与 DTS 图谱后按同一 seed 重建
"""
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta

import psycopg2

from app.mapper import dts_mapper as dstore
from app.mapper import graph_mapper as gstore

SPACE_NAME = "dts金融交易"
GRAPH_NAME = "dts金融交易图谱"
SOURCE_MODULE = "dts"
BATCH_NO = "DTS-AML-20261203-001"
DEFAULT_COUNT = 1200
DEFAULT_SEED = 20261203

# 本体类 -> 图谱实体类型（名称与 OntoV2 的 classes / mappings 保持一致）
ENTITY_TYPES = [
    ("参与方", ""),
    ("自然人客户", "参与方"),
    ("企业客户", "参与方"),
    ("商户", "参与方"),
    ("账户", ""),
    ("设备", ""),
    ("IP地址", ""),
    ("支付渠道", ""),
    ("交易", ""),
    ("转账", "交易"),
    ("支付", "交易"),
    ("充值", "交易"),
    ("提现", "交易"),
    ("退款", "交易"),
    ("跨境汇款", "交易"),
    ("交易事件", ""),
    ("风控规则", ""),
    ("规则命中", ""),
    ("告警", ""),
    ("可疑案例", ""),
    ("可疑交易报告STR", ""),
    ("处置动作", ""),
    ("时间区间", ""),
]

CHANNELS = [
    ("bank_transfer", "银行转账", "bank"),
    ("mobile_pay", "移动支付", "mobile"),
    ("online_pay", "在线支付", "online"),
    ("cross_border", "跨境汇款", "cross_border"),
    ("wallet", "电子钱包", "wallet"),
    ("qr_pay", "扫码支付", "qr"),
]

LOCATIONS = ["北京", "上海", "深圳", "杭州", "广州", "成都", "香港", "新加坡", "澳门"]
BANKS = ["招商银行", "工商银行", "建设银行", "中国银行", "交通银行", "浦发银行"]

RULES = [
    ("R01", "高频小额拆分", "Transaction(?t) ∧ Account(?a) ∧ amount(?t,?v) ∧ greaterThan(?v,45000) ∧ lessThan(?v,49000) → SuspiciousTransaction(?t)", "P1", "warning"),
    ("R02", "快进快出", "Transaction(?t) ∧ Transaction(?u) ∧ followed_by(?u,?t) ∧ withinMinutes(?u,?t,30) → HighRiskTransaction(?t)", "P0", "high"),
    ("R03", "新设备大额转账", "Transaction(?t) ∧ Device(?d) ∧ uses_device(?t,?d) ∧ isNew(?d) ∧ greaterThanAmount(?t,50000) → Alert(?t)", "P1", "warning"),
    ("R04", "循环回流", "Transaction(?t1) ∧ Transaction(?t2) ∧ Transaction(?t3) ∧ followed_by(?t1,?t2) ∧ followed_by(?t2,?t3) ∧ returnsTo(?t3,?t1) → MoneyLaundering(?t1)", "P0", "high"),
    ("R05", "夜间高频", "Transaction(?t) ∧ occurredAt(?t,?ts) ∧ between(?ts,\"00:00\",\"05:00\") → NightHighFrequencyTransaction(?t)", "P2", "warning"),
    ("R06", "黑名单/高风险地区", "Account(?a) ∧ blacklisted(?a) ∧ debit_from(?t,?a) → BlacklistTransaction(?t)", "P0", "high"),
    ("R07", "多账户同设备归集", "Device(?d) ∧ Account(?a1) ∧ Account(?a2) ∧ uses_device(?t1,?d) ∧ uses_device(?t2,?d) → DeviceClusterTransaction(?t1)", "P0", "high"),
    ("R08", "商户异常退款集中收款", "Merchant(?m) ∧ Transaction(?t) ∧ refund(?t) ∧ concentrated(?m) → MerchantRefundTransaction(?t)", "P1", "warning"),
]
SUSPICIOUS_RULES = ["R01", "R03", "R05", "R08"]
AML_RULES = ["R02", "R04", "R06", "R07", "R01", "R03"]

_BASE_TIME = datetime(2026, 11, 1, 8, 0, 0)


def _ts(minutes):
    return (_BASE_TIME + timedelta(minutes=int(minutes))).strftime("%Y-%m-%d %H:%M:%S")


def _amount(v):
    return f"{float(v):.2f}"


def _ensure_space_graph():
    sid_row = gstore.one("SELECT id FROM tb_graph_space WHERE name=?", (SPACE_NAME,))
    sid = sid_row["id"] if sid_row else gstore.run(
        "INSERT INTO tb_graph_space(name,description) VALUES(?,?)",
        (SPACE_NAME, "DTS 金融交易、转账支付与反洗钱监控本体图谱"))
    row = gstore.one("SELECT id FROM tb_graph WHERE name=?", (GRAPH_NAME,))
    if row:
        gid = row["id"]
        gstore.run("UPDATE tb_graph SET space_id=?, description=?, source_module=? WHERE id=?",
                   (sid, "DTS 金融交易/转账支付/洗钱监控图谱（事实表 + 图谱投影）", SOURCE_MODULE, gid))
    else:
        gid = gstore.run(
            "INSERT INTO tb_graph(name,space_id,db_type,description,source_module) VALUES(?,?,?,?,?)",
            (GRAPH_NAME, sid, "postgresql", "DTS 金融交易/转账支付/洗钱监控图谱（事实表 + 图谱投影）", SOURCE_MODULE))
    return sid, gid


def _clear_graph(gid):
    gstore.run("DELETE FROM tb_graph_edge WHERE graph_id=?", (gid,))
    gstore.run("DELETE FROM tb_graph_node WHERE graph_id=?", (gid,))
    gstore.run("DELETE FROM tb_graph_entity WHERE graph_id=?", (gid,))


def _build_dataset(count, seed):
    """生成结构化事实数据（全部确定性，可按 seed 重建）。"""
    rnd = random.Random(seed)
    count = max(100, min(5000, int(count or DEFAULT_COUNT)))
    normal_n = int(count * 0.70)
    suspicious_n = int(count * 0.20)
    aml_n = count - normal_n - suspicious_n

    parties = []
    for i in range(1, 121):
        ptype = "自然人客户" if i <= 100 else "企业客户"
        parties.append({
            "party_id": f"C{i:04d}", "name": f"{'客户' if i <= 100 else '企业'}{i:03d}",
            "party_type": ptype, "id_no_mask": f"110101********{i % 10000:04d}",
            "country": "CN" if i <= 108 else rnd.choice(["HK", "SG", "MO"]),
            "kyc_level": rnd.choice(["L1", "L2", "L3"]),
            "risk_level": "high" if i > 112 else ("medium" if i > 100 else "low"),
        })
    for i in range(1, 41):
        parties.append({
            "party_id": f"M{i:04d}", "name": f"商户{i:03d}", "party_type": "商户",
            "id_no_mask": f"MCH{i:06d}", "country": "CN", "kyc_level": "L2",
            "risk_level": "high" if i > 36 else "low",
        })

    accounts = []
    for i, p in enumerate(parties[:120], start=1):
        accounts.append({
            "account_no": f"6222{i:012d}", "party_id": p["party_id"],
            "account_type": "个人借记卡" if p["party_type"] == "自然人客户" else "对公账户",
            "bank": rnd.choice(BANKS), "currency": "CNY",
            "opened_at": _ts(rnd.randint(0, 20000)), "status": "active",
        })
    for i in range(1, 21):
        p = parties[i - 1]
        accounts.append({
            "account_no": f"6223{i:012d}", "party_id": p["party_id"], "account_type": "电子钱包",
            "bank": "DTS Wallet", "currency": "CNY", "opened_at": _ts(rnd.randint(0, 20000)),
            "status": "active",
        })
    for i, p in enumerate(parties[120:], start=1):
        accounts.append({
            "account_no": f"9001{i:012d}", "party_id": p["party_id"], "account_type": "商户收款账户",
            "bank": rnd.choice(BANKS), "currency": "CNY", "opened_at": _ts(rnd.randint(0, 20000)),
            "status": "active",
        })

    personal_accounts = accounts[:140]
    merchant_accounts = accounts[140:]

    ips = [f"10.{rnd.randint(1, 254)}.{rnd.randint(1, 254)}.{rnd.randint(1, 254)}" for _ in range(30)]
    devices = []
    for i in range(1, 61):
        devices.append({
            "device_id": f"DEV{i:04d}", "ip": rnd.choice(ips),
            "location": rnd.choice(LOCATIONS), "device_type": rnd.choice(["iOS", "Android", "Web", "POS"]),
        })

    txs = []
    chain_groups = []

    def add_tx(**kw):
        tx = {
            "tx_id": f"TX-DTS-{len(txs) + 1:06d}", "batch_no": BATCH_NO,
            "tx_type": "转账", "from_account": "", "to_account": "",
            "amount": 0.0, "currency": "CNY", "fee": 0.0, "status": "success",
            "occurred_at": _ts(0), "channel_code": "bank_transfer", "device_id": "DEV0001",
            "ip": ips[0], "location": "北京", "merchant_id": "", "mcc": "", "remark": "",
            "risk_level": "normal", "risk_score": 0.0, "scenario": "normal",
            "layering_stage": "", "cross_border": 0, "source_txn_id": "",
        }
        tx.update(kw)
        txs.append(tx)
        return tx

    def rand_accounts():
        frm = rnd.choice(personal_accounts)["account_no"]
        to = rnd.choice(personal_accounts + merchant_accounts)["account_no"]
        while to == frm:
            to = rnd.choice(personal_accounts + merchant_accounts)["account_no"]
        return frm, to

    # 正常交易 70%
    for _ in range(normal_n):
        frm, to = rand_accounts()
        ch = rnd.choice(CHANNELS)
        dev = rnd.choice(devices)
        add_tx(
            tx_type=rnd.choice(["转账", "支付", "充值", "提现", "退款"]),
            from_account=frm, to_account=to,
            amount=round(rnd.uniform(50, 48000), 2), fee=round(rnd.uniform(0, 8), 2),
            status=rnd.choices(["success", "failed"], [0.97, 0.03])[0],
            occurred_at=_ts(rnd.randint(0, 60 * 24 * 30)),
            channel_code=ch[0], device_id=dev["device_id"], ip=dev["ip"], location=dev["location"],
            merchant_id=rnd.choice(parties[120:])["party_id"] if rnd.random() < 0.35 else "",
            mcc=rnd.choice(["5411", "5812", "6012", "6536", "7999"]) if rnd.random() < 0.35 else "",
            remark="正常交易", risk_score=round(rnd.uniform(0, 24), 2),
        )

    # 可疑交易 20%
    for _ in range(suspicious_n):
        frm, to = rand_accounts()
        code = rnd.choice(SUSPICIOUS_RULES)
        dev = rnd.choice(devices)
        if code == "R05":
            minute = rnd.randint(0, 60 * 24 * 30)
            hour = rnd.randint(0, 4)
            occurred = _ts(minute - (minute % (60 * 24)) + hour * 60 + rnd.randint(0, 59))
        else:
            occurred = _ts(rnd.randint(0, 60 * 24 * 30))
        amount = round(rnd.uniform(45000, 49900), 2) if code == "R01" else round(rnd.uniform(50000, 120000), 2)
        add_tx(
            tx_type=rnd.choice(["转账", "支付", "跨境汇款"]),
            from_account=frm, to_account=to, amount=amount, fee=round(rnd.uniform(2, 30), 2),
            occurred_at=occurred, channel_code="cross_border" if code == "R06" else rnd.choice(CHANNELS)[0],
            device_id=dev["device_id"], ip=dev["ip"], location=dev["location"],
            merchant_id=rnd.choice(parties[120:])["party_id"] if code == "R08" else "",
            mcc="6536" if code == "R08" else "",
            remark=f"命中规则 {code}", risk_level="suspicious",
            risk_score=round(rnd.uniform(45, 75), 2),
            scenario={"R01": "structuring", "R03": "new_device", "R05": "night_high_freq",
                      "R08": "merchant_refund"}.get(code, "suspicious"),
            cross_border=1 if code == "R06" else 0,
        )

    # 高风险 AML 10%：优先构造 放置→离析→融合 的闭环链路
    chain_count = min(25, aml_n // 4)
    for c in range(chain_count):
        accts = [personal_accounts[(c * 4 + j) % len(personal_accounts)]["account_no"] for j in range(4)]
        group = []
        base_minute = rnd.randint(0, 60 * 24 * 25)
        for j in range(4):
            dev = rnd.choice(devices)
            tx = add_tx(
                tx_type="跨境汇款" if j == 2 else "转账",
                from_account=accts[j], to_account=accts[(j + 1) % 4],
                amount=round(rnd.uniform(42000, 49500), 2), fee=round(rnd.uniform(10, 80), 2),
                occurred_at=_ts(base_minute + j * rnd.randint(5, 45)),
                channel_code="cross_border" if j == 2 else "bank_transfer",
                device_id=dev["device_id"], ip=dev["ip"], location=rnd.choice(["香港", "新加坡", "深圳"]),
                remark=f"AML链路 {c + 1:03d} 第{j + 1}跳", risk_level="high",
                risk_score=round(82 + j * 4 + rnd.uniform(0, 5), 2),
                scenario="aml_chain", layering_stage=["placement", "layering", "layering", "integration"][j],
                cross_border=1 if j == 2 else 0,
            )
            group.append(tx["tx_id"])
        chain_groups.append({"chain_id": f"AML-C{c + 1:03d}", "tx_ids": group})

    # 剩余高风险独立交易
    standalone_aml = []
    for _ in range(aml_n - chain_count * 4):
        frm, to = rand_accounts()
        dev = rnd.choice(devices)
        scenario = rnd.choice(["structuring", "blacklist", "same_device", "fast_in_out"])
        tx = add_tx(
            tx_type=rnd.choice(["转账", "跨境汇款", "提现"]),
            from_account=frm, to_account=to, amount=round(rnd.uniform(50000, 220000), 2),
            fee=round(rnd.uniform(20, 120), 2), occurred_at=_ts(rnd.randint(0, 60 * 24 * 30)),
            channel_code="cross_border" if scenario == "blacklist" else "bank_transfer",
            device_id=dev["device_id"], ip=dev["ip"], location=rnd.choice(LOCATIONS),
            remark=f"高风险独立交易 {scenario}", risk_level="high",
            risk_score=round(rnd.uniform(80, 99), 2), scenario=scenario,
            layering_stage="placement" if scenario == "structuring" else "layering",
            cross_border=1 if scenario == "blacklist" else 0,
        )
        standalone_aml.append(tx["tx_id"])

    # 规则命中：正常交易无命中；可疑 1 条；高风险 1-3 条
    hits = []
    hits_by_tx = defaultdict(list)
    hit_no = 0
    for tx in txs:
        if tx["risk_level"] == "normal":
            continue
        codes = ([rnd.choice(SUSPICIOUS_RULES)] if tx["risk_level"] == "suspicious"
                 else rnd.sample(AML_RULES, k=rnd.randint(1, 3)))
        for code in codes:
            hit_no += 1
            hit = {
                "hit_id": f"HIT-{hit_no:05d}", "tx_id": tx["tx_id"], "rule_code": code,
                "rule_version": "v1", "hit_detail": f"规则 {code} 命中：{tx['remark']}",
                "confidence": round(rnd.uniform(0.72, 0.99), 2), "review_state": "pending",
            }
            hits.append(hit)
            hits_by_tx[tx["tx_id"]].append(hit)

    # 告警：每条非正常交易一条告警，关联首个命中
    alerts = []
    alerts_by_tx = {}
    for tx in txs:
        if tx["risk_level"] == "normal":
            continue
        hit = hits_by_tx[tx["tx_id"]][0]
        alert = {
            "alert_id": f"AL-{len(alerts) + 1:05d}", "tx_id": tx["tx_id"], "hit_id": hit["hit_id"],
            "alert_level": "high" if tx["risk_level"] == "high" else "medium",
            "alert_type": tx["scenario"], "status": "open",
        }
        alerts.append(alert)
        alerts_by_tx[tx["tx_id"]] = alert["alert_id"]

    # 可疑案例：每个 AML 链路一个案例 + 5 个独立高风险案例
    cases = []
    for chain in chain_groups:
        cases.append({
            "case_id": f"CASE-{len(cases) + 1:04d}",
            "alert_id": alerts_by_tx[chain["tx_ids"][-1]],
            "case_type": "money_laundering", "status": "investigating",
            "investigator": rnd.choice(["反洗钱组A", "反洗钱组B", "反洗钱组C"]),
            "conclusion": "链路疑似放置-离析-融合，待人工复核",
        })
    for txid in standalone_aml[:5]:
        cases.append({
            "case_id": f"CASE-{len(cases) + 1:04d}", "alert_id": alerts_by_tx[txid],
            "case_type": "suspicious_transaction", "status": "open",
            "investigator": "反洗钱组A", "conclusion": "待人工复核",
        })

    strs = []
    for case in cases[:10]:
        strs.append({
            "str_id": f"STR-{len(strs) + 1:04d}", "case_id": case["case_id"],
            "report_type": "STR", "authority": "反洗钱监测中心",
            "report_no": f"RPT-2026-{len(strs) + 1:05d}",
            "status": "submitted", "reported_at": _ts(rnd.randint(0, 60 * 24 * 30)),
        })

    # 交易事件：全部落事实表；图谱只投影可疑/高风险事件，避免节点过量
    events = []
    for tx in txs:
        events.append({
            "tx_id": tx["tx_id"], "event_code": f"EVT-{len(events) + 1:06d}-INIT",
            "event_name": "交易发起", "event_status": "initiated",
            "occurred_at": tx["occurred_at"], "detail": f"发起账户 {tx['from_account']}",
            "project": False,
        })
        if tx["risk_level"] == "normal":
            events.append({
                "tx_id": tx["tx_id"], "event_code": f"EVT-{len(events) + 1:06d}-SETTLE",
                "event_name": "清算成功", "event_status": tx["status"],
                "occurred_at": tx["occurred_at"], "detail": "清算完成", "project": False,
            })
        else:
            events.append({
                "tx_id": tx["tx_id"], "event_code": f"EVT-{len(events) + 1:06d}-HIT",
                "event_name": "规则命中", "event_status": "alerted",
                "occurred_at": tx["occurred_at"], "detail": hits_by_tx[tx["tx_id"]][0]["hit_detail"],
                "project": True,
            })
            if tx["risk_level"] == "high":
                events.append({
                    "tx_id": tx["tx_id"], "event_code": f"EVT-{len(events) + 1:06d}-CASE",
                    "event_name": "可疑案例创建", "event_status": "investigating",
                    "occurred_at": tx["occurred_at"], "detail": f"关联告警 {alerts_by_tx[tx['tx_id']]}",
                    "project": True,
                })

    timeline = []
    for chain in chain_groups:
        for stage in ("placement", "layering", "integration"):
            timeline.append({
                "owner_id": chain["chain_id"], "owner_type": "aml_chain",
                "name": f"{chain['chain_id']} {stage}", "ttype": "Interval",
                "rel": "during", "pos": len(timeline) * 4 % 100, "width": 12,
                "happened_at": _ts(rnd.randint(0, 60 * 24 * 30)),
            })

    return {
        "parties": parties, "accounts": accounts, "devices": devices, "ips": ips,
        "channels": CHANNELS, "rules": RULES, "txs": txs, "hits": hits,
        "alerts": alerts, "cases": cases, "strs": strs, "events": events,
        "timeline": timeline, "chain_groups": chain_groups,
        "counts": {"normal": normal_n, "suspicious": suspicious_n, "aml": aml_n},
    }


def _insert(cur, sql, args):
    cur.execute(sql, tuple(args))


def _insert_facts(data, seed):
    con = psycopg2.connect(dstore.DSN)
    con.cursor_factory = None
    try:
        with con.cursor() as cur:
            _insert(cur, "INSERT INTO tb_dts_batch(batch_no,seed,tx_count,description) VALUES(%s,%s,%s,%s)",
                    (BATCH_NO, seed, len(data["txs"]), "DTS 正常/可疑/AML 混合交易数据"))
            for p in data["parties"]:
                _insert(cur, "INSERT INTO tb_dts_party(party_id,name,party_type,id_no_mask,country,kyc_level,risk_level) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                        (p["party_id"], p["name"], p["party_type"], p["id_no_mask"], p["country"], p["kyc_level"], p["risk_level"]))
            for a in data["accounts"]:
                _insert(cur, "INSERT INTO tb_dts_account(account_no,party_id,account_type,bank,currency,opened_at,status) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                        (a["account_no"], a["party_id"], a["account_type"], a["bank"], a["currency"], a["opened_at"], a["status"]))
            for d in data["devices"]:
                _insert(cur, "INSERT INTO tb_dts_device(device_id,ip,location,device_type) VALUES(%s,%s,%s,%s)",
                        (d["device_id"], d["ip"], d["location"], d["device_type"]))
            for c in data["channels"]:
                _insert(cur, "INSERT INTO tb_dts_channel(channel_code,name,channel_type) VALUES(%s,%s,%s)", c)
            for r in data["rules"]:
                _insert(cur, "INSERT INTO tb_dts_rule(rule_code,name,swrl,priority,severity,enabled,rule_version) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                        (r[0], r[1], r[2], r[3], r[4], 1, "v1"))
            for t in data["txs"]:
                _insert(cur,
                        "INSERT INTO tb_dts_transaction(tx_id,batch_no,tx_type,from_account,to_account,amount,currency,"
                        "fee,status,occurred_at,channel_code,device_id,ip,location,merchant_id,mcc,remark,risk_level,"
                        "risk_score,scenario,layering_stage,cross_border,source_txn_id) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        (t["tx_id"], t["batch_no"], t["tx_type"], t["from_account"], t["to_account"],
                         _amount(t["amount"]), t["currency"], _amount(t["fee"]), t["status"], t["occurred_at"],
                         t["channel_code"], t["device_id"], t["ip"], t["location"], t["merchant_id"], t["mcc"],
                         t["remark"], t["risk_level"], _amount(t["risk_score"]), t["scenario"],
                         t["layering_stage"], t["cross_border"], t["source_txn_id"]))
            for e in data["events"]:
                _insert(cur, "INSERT INTO tb_dts_tx_event(tx_id,event_code,event_name,event_status,occurred_at,detail) "
                        "VALUES(%s,%s,%s,%s,%s,%s)",
                        (e["tx_id"], e["event_code"], e["event_name"], e["event_status"], e["occurred_at"], e["detail"]))
            for h in data["hits"]:
                _insert(cur, "INSERT INTO tb_dts_rule_hit(hit_id,tx_id,rule_code,rule_version,hit_detail,confidence,review_state) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                        (h["hit_id"], h["tx_id"], h["rule_code"], h["rule_version"], h["hit_detail"],
                         _amount(h["confidence"]), h["review_state"]))
            for a in data["alerts"]:
                _insert(cur, "INSERT INTO tb_dts_alert(alert_id,tx_id,hit_id,alert_level,alert_type,status) "
                        "VALUES(%s,%s,%s,%s,%s,%s)",
                        (a["alert_id"], a["tx_id"], a["hit_id"], a["alert_level"], a["alert_type"], a["status"]))
            for c in data["cases"]:
                _insert(cur, "INSERT INTO tb_dts_case(case_id,alert_id,case_type,status,investigator,conclusion) "
                        "VALUES(%s,%s,%s,%s,%s,%s)",
                        (c["case_id"], c["alert_id"], c["case_type"], c["status"], c["investigator"], c["conclusion"]))
            for s in data["strs"]:
                _insert(cur, "INSERT INTO tb_dts_str(str_id,case_id,report_type,authority,report_no,status,reported_at) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                        (s["str_id"], s["case_id"], s["report_type"], s["authority"], s["report_no"],
                         s["status"], s["reported_at"]))
            for t in data["timeline"]:
                _insert(cur, "INSERT INTO tb_dts_timeline(owner_id,owner_type,name,ttype,rel,pos,width,happened_at) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                        (t["owner_id"], t["owner_type"], t["name"], t["ttype"], t["rel"], t["pos"], t["width"], t["happened_at"]))
        con.commit()
    finally:
        con.close()


def _ensure_entities(gid, cur):
    out = {}
    for name, parent in ENTITY_TYPES:
        cur.execute("INSERT INTO tb_graph_entity(graph_id,name,props_schema,parent_id) VALUES(%s,%s,%s,%s) RETURNING id",
                    (gid, name, "[]", 0))
        out[name] = cur.fetchone()[0]
    return out


def _node(cur, gid, eid, name, props):
    cur.execute("INSERT INTO tb_graph_node(graph_id,entity_id,name,props) VALUES(%s,%s,%s,%s) RETURNING id",
                (gid, eid, name, json.dumps(props, ensure_ascii=False)))
    return cur.fetchone()[0]


def _edge(cur, gid, s, t, rel, props=None):
    cur.execute("INSERT INTO tb_graph_edge(graph_id,source_id,target_id,rel_type,props) VALUES(%s,%s,%s,%s,%s)",
                (gid, s, t, rel, json.dumps(props or {}, ensure_ascii=False)))


def _project_graph(gid, data):
    con = gstore.conn()
    con.cursor_factory = None
    stat = {"nodes": 0, "edges": 0}
    try:
        with con.cursor() as cur:
            ents = _ensure_entities(gid, cur)
            batch = {"batchId": BATCH_NO}

            party_nodes = {}
            for p in data["parties"]:
                nid = _node(cur, gid, ents[p["party_type"]], p["name"],
                            {**batch, "factId": p["party_id"], "参与方类型": p["party_type"],
                             "国家地区": p["country"], "KYC等级": p["kyc_level"], "风险等级": p["risk_level"]})
                party_nodes[p["party_id"]] = nid
            stat["nodes"] += len(party_nodes)

            account_nodes = {}
            for a in data["accounts"]:
                nid = _node(cur, gid, ents["账户"], f"账户 {a['account_no'][-6:]}",
                            {**batch, "factId": a["account_no"], "账户类型": a["account_type"],
                             "开户行": a["bank"], "币种": a["currency"], "状态": a["status"]})
                account_nodes[a["account_no"]] = nid
                _edge(cur, gid, nid, party_nodes[a["party_id"]], "belongs_to", batch)
                _edge(cur, gid, party_nodes[a["party_id"]], nid, "holds_account", batch)
                stat["nodes"] += 1
                stat["edges"] += 2

            device_nodes = {}
            for d in data["devices"]:
                nid = _node(cur, gid, ents["设备"], f"设备 {d['device_id']}",
                            {**batch, "factId": d["device_id"], "IP": d["ip"], "位置": d["location"]})
                device_nodes[d["device_id"]] = nid
                stat["nodes"] += 1

            ip_nodes = {}
            for ip in data["ips"]:
                ip_nodes[ip] = _node(cur, gid, ents["IP地址"], f"IP {ip}", {**batch, "factId": ip})
            stat["nodes"] += len(ip_nodes)

            channel_nodes = {}
            for code, name, ctype in data["channels"]:
                channel_nodes[code] = _node(cur, gid, ents["支付渠道"], f"渠道 {name}",
                                            {**batch, "factId": code, "渠道类型": ctype})
            stat["nodes"] += len(channel_nodes)

            rule_nodes = {}
            for code, name, swrl, priority, severity in data["rules"]:
                rule_nodes[code] = _node(cur, gid, ents["风控规则"], f"规则 {code} {name}",
                                         {**batch, "factId": code, "优先级": priority, "严重度": severity,
                                          "规则版本": "v1", "SWRL": swrl[:300]})
            stat["nodes"] += len(rule_nodes)

            tx_nodes = {}
            for t in data["txs"]:
                props = {
                    **batch, "factId": t["tx_id"], "sourceTxnId": t["tx_id"],
                    "交易类型": t["tx_type"], "金额": _amount(t["amount"]), "币种": t["currency"],
                    "状态": t["status"], "发生时间": t["occurred_at"], "风险等级": t["risk_level"],
                    "风险分": _amount(t["risk_score"]), "场景": t["scenario"], "阶段": t["layering_stage"],
                }
                nid = _node(cur, gid, ents.get(t["tx_type"], ents["交易"]), f"交易 {t['tx_id']}", props)
                tx_nodes[t["tx_id"]] = nid
                stat["nodes"] += 1
                for rel, acct in (("debit_from", t["from_account"]), ("credit_to", t["to_account"])):
                    if acct in account_nodes:
                        _edge(cur, gid, nid, account_nodes[acct], rel, batch)
                        stat["edges"] += 1
                if t["channel_code"] in channel_nodes:
                    _edge(cur, gid, nid, channel_nodes[t["channel_code"]], "uses_channel", batch)
                    stat["edges"] += 1
                if t["device_id"] in device_nodes:
                    _edge(cur, gid, nid, device_nodes[t["device_id"]], "uses_device", batch)
                    stat["edges"] += 1
                if t["ip"] in ip_nodes:
                    _edge(cur, gid, nid, ip_nodes[t["ip"]], "originates_from_ip", batch)
                    stat["edges"] += 1

            for chain in data["chain_groups"]:
                ids = chain["tx_ids"]
                for a, b in zip(ids, ids[1:]):
                    _edge(cur, gid, tx_nodes[a], tx_nodes[b], "followed_by",
                          {**batch, "chainId": chain["chain_id"]})
                    stat["edges"] += 1

            hit_nodes = {}
            for h in data["hits"]:
                nid = _node(cur, gid, ents["规则命中"], f"命中 {h['hit_id']}",
                            {**batch, "factId": h["hit_id"], "sourceTxnId": h["tx_id"],
                             "规则": h["rule_code"], "置信度": _amount(h["confidence"]),
                             "复核状态": h["review_state"]})
                hit_nodes[h["hit_id"]] = nid
                _edge(cur, gid, tx_nodes[h["tx_id"]], nid, "has_hit", batch)
                _edge(cur, gid, nid, rule_nodes[h["rule_code"]], "triggers_rule",
                      {**batch, "ruleVersion": h["rule_version"]})
                stat["nodes"] += 1
                stat["edges"] += 2

            alert_nodes = {}
            for a in data["alerts"]:
                nid = _node(cur, gid, ents["告警"], f"告警 {a['alert_id']}",
                            {**batch, "factId": a["alert_id"], "sourceTxnId": a["tx_id"],
                             "告警级别": a["alert_level"], "告警类型": a["alert_type"], "状态": a["status"]})
                alert_nodes[a["alert_id"]] = nid
                _edge(cur, gid, hit_nodes[a["hit_id"]], nid, "emits_alert", batch)
                _edge(cur, gid, tx_nodes[a["tx_id"]], nid, "triggers_alert", batch)
                stat["nodes"] += 1
                stat["edges"] += 2

            case_nodes = {}
            for c in data["cases"]:
                nid = _node(cur, gid, ents["可疑案例"], f"案例 {c['case_id']}",
                            {**batch, "factId": c["case_id"], "案例类型": c["case_type"],
                             "状态": c["status"], "调查人": c["investigator"]})
                case_nodes[c["case_id"]] = nid
                if c["alert_id"] in alert_nodes:
                    _edge(cur, gid, alert_nodes[c["alert_id"]], nid, "linked_to_case", batch)
                    stat["edges"] += 1
                stat["nodes"] += 1

            for s in data["strs"]:
                nid = _node(cur, gid, ents["可疑交易报告STR"], f"STR {s['str_id']}",
                            {**batch, "factId": s["str_id"], "报告机构": s["authority"],
                             "报告编号": s["report_no"], "状态": s["status"], "上报时间": s["reported_at"]})
                _edge(cur, gid, case_nodes[s["case_id"]], nid, "reported_in", batch)
                stat["nodes"] += 1
                stat["edges"] += 1

            for e in data["events"]:
                if not e.get("project"):
                    continue
                nid = _node(cur, gid, ents["交易事件"], f"事件 {e['event_code']}",
                            {**batch, "factId": e["event_code"], "sourceTxnId": e["tx_id"],
                             "事件": e["event_name"], "状态": e["event_status"], "发生时间": e["occurred_at"]})
                _edge(cur, gid, nid, tx_nodes[e["tx_id"]], "part_of", batch)
                stat["nodes"] += 1
                stat["edges"] += 1

            for t in data["timeline"]:
                _node(cur, gid, ents["时间区间"], t["name"],
                      {**batch, "factId": t["owner_id"], "类型": t["ttype"],
                       "Allen关系": t["rel"], "发生时间": t["happened_at"]})
                stat["nodes"] += 1
        con.commit()
    finally:
        con.close()
    return stat


def ingest(count=DEFAULT_COUNT, seed=DEFAULT_SEED, reset=True):
    """重建 DTS 交易/AML 图谱。返回统计信息。"""
    sid, gid = _ensure_space_graph()
    if reset:
        dstore.reset_all()
        _clear_graph(gid)
    data = _build_dataset(count, seed)
    _insert_facts(data, seed)
    graph_stat = _project_graph(gid, data)

    stat = {
        "spaceId": sid, "graphId": gid, "space": SPACE_NAME, "graph": GRAPH_NAME,
        "batchNo": BATCH_NO, "seed": seed, "count": len(data["txs"]),
        "scenario": data["counts"], "fact": dstore.stats(), **graph_stat,
    }
    note = (f"DTS: {stat['count']} 笔交易（正常 {data['counts']['normal']} / "
            f"可疑 {data['counts']['suspicious']} / AML {data['counts']['aml']}），"
            f"{graph_stat['nodes']} 节点 / {graph_stat['edges']} 边")
    gstore.save_version(gid, "dts_ingest", note)
    gstore.audit("dts_graph", gid, GRAPH_NAME, "ingest", json.dumps(stat, ensure_ascii=False)[:800], module="dts")
    return stat


def stats():
    g = gstore.one("SELECT id,name,space_id,version FROM tb_graph WHERE name=?", (GRAPH_NAME,))
    out = {"fact": dstore.stats(), "graph": None}
    if g:
        out["graph"] = {
            **g,
            "nodes": gstore.one("SELECT COUNT(*) c FROM tb_graph_node WHERE graph_id=?", (g["id"],))["c"],
            "edges": gstore.one("SELECT COUNT(*) c FROM tb_graph_edge WHERE graph_id=?", (g["id"],))["c"],
        }
    return out
