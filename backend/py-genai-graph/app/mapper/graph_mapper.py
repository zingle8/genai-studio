# -*- coding: utf-8 -*-
"""知识图谱服务存储层
- 元数据/版本快照：PostgreSQL（共享 adapter）
- 图数据（节点/关系）：按图谱配置存 Neo4j（HTTP API）或 PostgreSQL
- 版本：每次写操作自动快照（自动递增），可查看/恢复指定版本
"""
import base64
import os, json, sys, requests
from contextvars import ContextVar

from app.config.settings import settings

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../py-genai-pg')))
from adapter import pg_dsn, to_pg, rows as pg_rows, one as pg_one, run as pg_run, execute_script

DSN = pg_dsn('genai_graph')

# ===== 审计上下文：从请求头 Authorization(JWT) 解析操作人，供写操作埋点记录 =====
_operator_ctx = ContextVar("graph_operator", default="system")


def current_operator():
    return _operator_ctx.get()


def _jwt_sub(auth: str) -> str:
    try:
        token = auth.split()[-1]
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        sub = json.loads(base64.urlsafe_b64decode(payload)).get("sub")
        return sub or "system"
    except Exception:
        return "system"


class AuditContextMiddleware:
    """纯 ASGI 中间件：在同一 task 内设置/清理操作人上下文，避免 BaseHTTPMiddleware 的 contextvar 丢失"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            auth = headers.get(b"authorization", b"").decode("utf-8", "ignore")
            token = _operator_ctx.set(_jwt_sub(auth))
            try:
                await self.app(scope, receive, send)
            finally:
                _operator_ctx.reset(token)
        else:
            await self.app(scope, receive, send)


def conn():
    """兼容旧接口：返回一个 PG 连接（调用方需自行 cursor/close）"""
    import psycopg2
    from psycopg2.extras import RealDictCursor
    c = psycopg2.connect(DSN)
    c.cursor_factory = RealDictCursor
    return c


def init_db():
    execute_script(DSN, """
        CREATE TABLE IF NOT EXISTS tb_graph_space(
          id SERIAL PRIMARY KEY, name TEXT NOT NULL,
          description TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_graph(
          id SERIAL PRIMARY KEY, name TEXT NOT NULL UNIQUE,
          db_type TEXT DEFAULT 'postgresql',
          db_config TEXT DEFAULT '',
          description TEXT DEFAULT '',
          space_id INTEGER DEFAULT 0,
          source_module TEXT DEFAULT 'graph',
          version TEXT DEFAULT 'v1',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_graph_entity(
          id SERIAL PRIMARY KEY, graph_id INTEGER NOT NULL,
          name TEXT NOT NULL,
          props_schema TEXT DEFAULT '[]',
          parent_id INTEGER DEFAULT 0,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_graph_node(
          id SERIAL PRIMARY KEY, graph_id INTEGER NOT NULL,
          entity_id INTEGER DEFAULT 0,
          name TEXT NOT NULL, props TEXT DEFAULT '{}',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_graph_edge(
          id SERIAL PRIMARY KEY, graph_id INTEGER NOT NULL,
          source_id INTEGER NOT NULL, target_id INTEGER NOT NULL, rel_type TEXT NOT NULL,
          props TEXT DEFAULT '{}',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_graph_version(
          id SERIAL PRIMARY KEY, graph_id INTEGER NOT NULL,
          version_no INTEGER NOT NULL, op TEXT DEFAULT '', note TEXT DEFAULT '',
          snapshot TEXT DEFAULT '{}',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tb_audit_log(
          id SERIAL PRIMARY KEY,
          module TEXT NOT NULL DEFAULT 'graph',
          target_type TEXT NOT NULL,
          target_id INTEGER DEFAULT 0,
          target_name TEXT DEFAULT '',
          op TEXT NOT NULL,
          detail TEXT DEFAULT '',
          operator TEXT DEFAULT 'system',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_audit_target ON tb_audit_log(module, target_id, id DESC);
        CREATE INDEX IF NOT EXISTS idx_node_graph ON tb_graph_node(graph_id);
        CREATE INDEX IF NOT EXISTS idx_edge_graph ON tb_graph_edge(graph_id);
        CREATE INDEX IF NOT EXISTS idx_version_graph ON tb_graph_version(graph_id, version_no);
        """)


def migrate_source_module():
    """把本体族谱图谱标记为 ontology 来源（一次性数据修正，幂等）"""
    run("UPDATE tb_graph SET source_module='ontology' WHERE name=? AND (source_module IS NULL OR source_module='graph')",
        ("万家家族族谱",))


def migrate_ensure_space():
    """图谱必须归属图谱空间：保证至少一个空间存在，并把未归属的存量图谱归入默认空间"""
    if not one("SELECT id FROM tb_graph_space LIMIT 1"):
        run("INSERT INTO tb_graph_space(name, description) VALUES('默认空间','系统自动创建')")
    d = one("SELECT id FROM tb_graph_space ORDER BY id LIMIT 1")
    run("UPDATE tb_graph SET space_id=? WHERE space_id IS NULL OR space_id=0", (d["id"],))


def rows(sql, args=()):
    return pg_rows(DSN, sql, args)


def run(sql, args=()):
    return pg_run(DSN, sql, args)


def one(sql, args=()):
    return pg_one(DSN, sql, args)


# ===== V2 场景表：启动 ensure 建表，兼容存量库 =====
_SCENE_SQL = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'sql', 'scene.sql'))


def ensure_scene_table():
    """幂等执行 sql/scene.sql；文件缺失时以内嵌 DDL 兜底"""
    try:
        with open(_SCENE_SQL, encoding='utf-8') as f:
            script = f.read()
    except OSError:
        script = """
        CREATE TABLE IF NOT EXISTS tb_gw_kg_scene(
          id SERIAL PRIMARY KEY, graph_id INTEGER NOT NULL, name TEXT NOT NULL,
          node_ids JSONB DEFAULT '[]'::jsonb, config JSONB DEFAULT '{}'::jsonb,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_kg_scene_graph ON tb_gw_kg_scene(graph_id, id DESC);
        """
    execute_script(DSN, script)


def json_load(value, default):
    """兼容 JSONB 自动反序列化与 TEXT 列手工 JSON"""
    if value is None or value == '':
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return default


def json_dump(value):
    return json.dumps(value, ensure_ascii=False)


# ===== V2 编辑器：命令生成/执行审计表 =====
_COMMAND_AUDIT_SQL = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'sql', 'command_audit.sql'))


def ensure_command_audit_table():
    """幂等执行 sql/command_audit.sql；文件缺失时以内嵌 DDL 兜底"""
    try:
        with open(_COMMAND_AUDIT_SQL, encoding='utf-8') as f:
            script = f.read()
    except OSError:
        script = """
        CREATE TABLE IF NOT EXISTS tb_graph_command_audit(
          id SERIAL PRIMARY KEY, graph_id INTEGER NOT NULL,
          source TEXT DEFAULT 'manual', command_type TEXT DEFAULT '',
          statement TEXT DEFAULT '', params JSONB DEFAULT '{}'::jsonb,
          result JSONB DEFAULT '{}'::jsonb, operator TEXT DEFAULT 'system',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_graph_cmd_audit ON tb_graph_command_audit(graph_id, id DESC);
        """
    execute_script(DSN, script)


# ===== 实体类型层次：parent_id 扩展（启动 ensure，兼容存量库） =====
_ENTITY_MODEL_SQL = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'sql', 'entity_model.sql'))


def ensure_entity_hierarchy():
    """幂等执行 sql/entity_model.sql：存量 tb_graph_entity 补 parent_id；文件缺失时内嵌兜底"""
    try:
        with open(_ENTITY_MODEL_SQL, encoding='utf-8') as f:
            script = f.read()
    except OSError:
        script = """
        ALTER TABLE tb_graph_entity ADD COLUMN IF NOT EXISTS parent_id INTEGER DEFAULT 0;
        CREATE INDEX IF NOT EXISTS idx_graph_entity_parent ON tb_graph_entity(graph_id, parent_id);
        """
    execute_script(DSN, script)


def command_audit(gid, source, command_type, statement, params, result):
    """记录一次命令生成/执行（AI 预览与确认执行均可埋点）"""
    run("INSERT INTO tb_graph_command_audit(graph_id, source, command_type, statement, params, result, operator) "
        "VALUES(?,?,?,?,?,?,?)",
        (gid, source or "manual", command_type or "", (statement or "")[:2000],
         json_dump(params or {}), json_dump(result or {}), current_operator()))


def command_audit_list(gid, limit=100):
    return rows("SELECT id, graph_id, source, command_type, statement, result, operator, created_at "
                "FROM tb_graph_command_audit WHERE graph_id=? ORDER BY id DESC LIMIT ?", (gid, limit))


# ===== Neo4j（HTTP API，免驱动） =====
def neo4j_exec(cfg, cypher, params=None):
    """执行 Cypher（经 7474 HTTP 事务端点）"""
    uri = (cfg.get("uri") or "http://localhost:7474").replace("bolt://", "http://").replace("7687", "7474")
    auth = (cfg.get("user") or "neo4j", cfg.get("password") or "")
    payload = {"statements": [{"statement": cypher, "parameters": params or {}}]}
    r = requests.post(f"{uri}/db/neo4j/tx/commit", json=payload, auth=auth, timeout=10)
    j = r.json()
    if j.get("errors"):
        raise RuntimeError(j["errors"][0].get("message", "Neo4j 错误"))
    return j


def neo4j_ping(cfg):
    try:
        neo4j_exec(cfg, "RETURN 1 AS ok")
        return True
    except Exception:
        return False


# ===== 版本快照 =====
def snapshot(gid):
    """全量快照（PostgreSQL 数据）"""
    return {
        "entities": rows("SELECT * FROM tb_graph_entity WHERE graph_id=?", (gid,)),
        "nodes": rows("SELECT * FROM tb_graph_node WHERE graph_id=?", (gid,)),
        "edges": rows("SELECT * FROM tb_graph_edge WHERE graph_id=?", (gid,)),
    }


def save_version(gid, op, note=""):
    """写操作后自动快照（version_no 自增），并同步递增图谱版本号、记录审计日志"""
    last = one("SELECT MAX(version_no) m FROM tb_graph_version WHERE graph_id=?", (gid,))
    no = (last["m"] or 0) + 1
    run("INSERT INTO tb_graph_version(graph_id, version_no, op, note, snapshot) VALUES(?,?,?,?,?)",
        (gid, no, op, note, json.dumps(snapshot(gid), ensure_ascii=False)))
    bump_version(gid)
    tmap = {"graph": "graph", "entity": "entity", "node": "node", "edge": "edge"}
    target = next((v for k, v in tmap.items() if k in op), "graph")
    g = one("SELECT name FROM tb_graph WHERE id=?", (gid,))
    audit(target, gid, (g or {}).get("name", ""), op, f"v{no} {note}" if note else f"v{no}")
    return no


def bump_version(gid):
    """写操作后递增图谱版本号 v1->v2...，返回新版本号"""
    g = one("SELECT version FROM tb_graph WHERE id=?", (gid,))
    cur = g["version"] if g and g["version"] else "v1"
    try:
        n = int(str(cur).lstrip("v")) + 1
    except Exception:
        n = 2
    new = f"v{n}"
    run("UPDATE tb_graph SET version=? WHERE id=?", (new, gid))
    return new


# ===== 审计日志 =====
def audit(target_type, target_id, target_name, op, detail="", module="graph"):
    run("INSERT INTO tb_audit_log(module, target_type, target_id, target_name, op, detail, operator) VALUES(?,?,?,?,?,?,?)",
        (module, target_type, target_id or 0, target_name or "", op, detail or "", current_operator()))


def audit_list(target_id=None, limit=200):
    if target_id:
        return rows("SELECT * FROM tb_audit_log WHERE target_id=? ORDER BY id DESC LIMIT ?", (target_id, limit))
    return rows("SELECT * FROM tb_audit_log ORDER BY id DESC LIMIT ?", (limit,))


def seed_demo():
    if one("SELECT id FROM tb_graph LIMIT 1"):
        return
    gid = run("INSERT INTO tb_graph(name, db_type, description) VALUES(?,?,?)",
              ("公司组织图谱", "postgresql", "示例：部门/员工/项目"))
    ents = {}
    for en in ["公司", "部门", "员工", "项目"]:
        ents[en] = run("INSERT INTO tb_graph_entity(graph_id, name) VALUES(?,?)", (gid, en))
    nodes = [("公司", "GenAI 科技"), ("部门", "研发部"), ("部门", "市场部"),
             ("员工", "张三"), ("员工", "李四"), ("项目", "Studio 平台")]
    ids = {}
    for en, name in nodes:
        ids[name] = run("INSERT INTO tb_graph_node(graph_id, entity_id, name) VALUES(?,?,?)",
                        (gid, ents[en], name))
    for s, t, rel in [("张三", "研发部", "works_in"), ("李四", "市场部", "works_in"),
                      ("研发部", "GenAI 科技", "belongs_to"), ("张三", "Studio 平台", "join_project")]:
        run("INSERT INTO tb_graph_edge(graph_id, source_id, target_id, rel_type) VALUES(?,?,?,?)",
            (gid, ids[s], ids[t], rel))
    save_version(gid, "seed", "内置示例数据")


init_db()
migrate_source_module()
migrate_ensure_space()
ensure_scene_table()
ensure_command_audit_table()
ensure_entity_hierarchy()
seed_demo()
