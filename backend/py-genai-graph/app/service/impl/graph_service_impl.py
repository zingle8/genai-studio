# -*- coding: utf-8 -*-
"""图谱业务实现（service/impl）：图谱/实体/节点/关系/版本的编排与双后端（PostgreSQL/Neo4j）路由"""
import json
import re

from fastapi import HTTPException

from app.mapper import graph_mapper as storage
from app.service.graph_service import GraphService


class GraphServiceImpl(GraphService):

    # ===== 通用辅助 =====
    @staticmethod
    def _gcfg(g):
        try:
            return json.loads(g["db_config"] or "{}")
        except Exception:
            return {}

    def _get_graph(self, gid):
        g = storage.one("SELECT * FROM tb_graph WHERE id=?", (gid,))
        if not g:
            raise HTTPException(404, "图谱不存在")
        return g

    def _require_editable(self, gid):
        """写操作统一守卫：非知识图谱模块（本模块）创建的图谱只允许查看，不允许编辑。
        来源以 source_module 标识：graph=本模块创建；ontology=本体图谱模块创建。"""
        g = self._get_graph(gid)
        if (g.get("source_module") or "graph") != "graph":
            raise HTTPException(403, "无编辑权限")
        return g

    def _neo_nodes(self, g, gid):
        cfg = self._gcfg(g)
        j = storage.neo4j_exec(cfg,
            "MATCH (n:Graph_%d) RETURN id(n) AS id, labels(n) AS labels, n.name AS name, n.props AS props" % gid)
        return [{"id": row["row"][0], "entity_id": 0, "name": row["row"][2] or "",
                 "props": json.dumps(row["row"][3] or {}, ensure_ascii=False)}
                for row in j["results"][0]["data"]]

    def _neo_edges(self, g, gid):
        cfg = self._gcfg(g)
        j = storage.neo4j_exec(cfg,
            "MATCH (a:Graph_%d)-[r]->(b:Graph_%d) RETURN id(a) AS s, id(b) AS t, type(r) AS rt" % (gid, gid))
        return [{"id": i, "source_id": row["row"][0], "target_id": row["row"][1], "rel_type": row["row"][2]}
                for i, row in enumerate(j["results"][0]["data"])]

    def _node_by_key(self, g, gid, nid):
        """PostgreSQL 后端按自增 id；Neo4j 后端按 Neo4j 内部 id"""
        if g["db_type"] == "neo4j":
            cfg = self._gcfg(g)
            storage.neo4j_exec(cfg, "MATCH (n:Graph_%d) WHERE id(n)=$id DETACH DELETE n" % gid, {"id": int(nid)})
        else:
            storage.run("DELETE FROM tb_graph_edge WHERE graph_id=? AND (source_id=? OR target_id=?)", (gid, nid, nid))
            storage.run("DELETE FROM tb_graph_node WHERE graph_id=? AND id=?", (gid, nid))

    # ===== 图谱空间（对齐知识库空间模型） =====
    def space_list(self):
        ss = storage.rows("SELECT * FROM tb_graph_space ORDER BY id")
        for s in ss:
            s["graphCount"] = storage.one("SELECT COUNT(*) c FROM tb_graph WHERE space_id=?", (s["id"],))["c"]
        return ss

    def space_create(self, b):
        if not b.name.strip():
            raise HTTPException(400, "空间名不能为空")
        sid = storage.run("INSERT INTO tb_graph_space(name, description) VALUES(?,?)",
                          (b.name.strip(), b.description))
        storage.audit("space", sid, b.name.strip(), "create_space", b.description)
        return storage.one("SELECT * FROM tb_graph_space WHERE id=?", (sid,))

    def space_delete(self, sid):
        if storage.one("SELECT id FROM tb_graph WHERE space_id=?", (sid,)):
            raise HTTPException(400, "空间下还有图谱，请先删除")
        sp = storage.one("SELECT name FROM tb_graph_space WHERE id=?", (sid,))
        storage.run("DELETE FROM tb_graph_space WHERE id=?", (sid,))
        storage.audit("space", sid, (sp or {}).get("name", ""), "delete_space")

    # ===== 图谱（数据库概念） =====
    def graph_list(self):
        gs = storage.rows("SELECT * FROM tb_graph ORDER BY id")
        for g in gs:
            g["nodeCount"] = storage.one("SELECT COUNT(*) c FROM tb_graph_node WHERE graph_id=?", (g["id"],))["c"]
            g["versionCount"] = storage.one("SELECT COUNT(*) c FROM tb_graph_version WHERE graph_id=?", (g["id"],))["c"]
            g["spaceName"] = (storage.one("SELECT name FROM tb_graph_space WHERE id=?", (g.get("space_id", 0),)) or {}).get("name", "")
            g["sourceModule"] = g.get("source_module") or "graph"
            g["editable"] = g["sourceModule"] == "graph"
            if g["db_type"] == "neo4j":
                g["dbOk"] = storage.neo4j_ping(self._gcfg(g))
        return gs

    @staticmethod
    def _require_space(space_id):
        if not (space_id and storage.one("SELECT id FROM tb_graph_space WHERE id=?", (space_id,))):
            raise HTTPException(400, "图谱必须归属图谱空间，请选择有效空间")

    def graph_create(self, b):
        if not b.name.strip():
            raise HTTPException(400, "名称不能为空")
        self._require_space(b.space_id)
        if b.db_type == "neo4j":
            if not storage.neo4j_ping(self._gcfg(b.model_dump())):
                raise HTTPException(400, "Neo4j 连接失败，请检查地址/用户/密码（默认 http://localhost:7474）")
        gid = storage.run("INSERT INTO tb_graph(name, space_id, db_type, db_config, description) VALUES(?,?,?,?,?)",
                          (b.name.strip(), b.space_id, b.db_type, b.db_config, b.description))
        storage.save_version(gid, "create_graph", "创建图谱")
        return storage.one("SELECT * FROM tb_graph WHERE id=?", (gid,))

    def graph_update(self, gid, b):
        self._require_editable(gid)
        self._require_space(b.space_id)
        storage.run("UPDATE tb_graph SET name=?, space_id=?, db_type=?, db_config=?, description=? WHERE id=?",
                    (b.name.strip(), b.space_id, b.db_type, b.db_config, b.description, gid))
        storage.bump_version(gid)
        storage.audit("graph", gid, b.name.strip(), "update_graph", b.description)
        return storage.one("SELECT * FROM tb_graph WHERE id=?", (gid,))

    def graph_delete(self, gid):
        g = self._require_editable(gid)
        if g["db_type"] == "neo4j":
            try:
                storage.neo4j_exec(self._gcfg(g), "MATCH (n:Graph_%d) DETACH DELETE n" % gid)
            except Exception as e:
                raise HTTPException(400, f"Neo4j 清理失败：{e}")
        storage.audit("graph", gid, g["name"], "delete_graph", f"db_type={g['db_type']}")
        for t in ("tb_graph_version", "tb_graph_edge", "tb_graph_node", "tb_graph_entity", "tb_graph"):
            storage.run(f"DELETE FROM {t} WHERE graph_id=?" if t != "tb_graph" else "DELETE FROM tb_graph WHERE id=?",
                        (gid,) if t != "tb_graph" else (gid,))

    # ===== 实体类型 =====
    def entity_list(self, gid):
        self._get_graph(gid)
        return storage.rows("SELECT * FROM tb_graph_entity WHERE graph_id=? ORDER BY id", (gid,))

    def entity_create(self, gid, b):
        self._require_editable(gid)
        if not b.name.strip():
            raise HTTPException(400, "实体类型名不能为空")
        eid = storage.run("INSERT INTO tb_graph_entity(graph_id, name, props_schema) VALUES(?,?,?)",
                          (gid, b.name.strip(), b.props_schema or "[]"))
        storage.save_version(gid, "create_entity", f"新增实体类型 {b.name}")
        return storage.one("SELECT * FROM tb_graph_entity WHERE id=?", (eid,))

    def entity_update(self, gid, eid, b):
        self._require_editable(gid)
        storage.run("UPDATE tb_graph_entity SET name=?, props_schema=? WHERE id=? AND graph_id=?",
                    (b.name.strip(), b.props_schema or "[]", eid, gid))
        storage.save_version(gid, "update_entity", f"更新实体类型 {b.name}")
        return storage.one("SELECT * FROM tb_graph_entity WHERE id=?", (eid,))

    def entity_delete(self, gid, eid):
        self._require_editable(gid)
        storage.run("DELETE FROM tb_graph_entity WHERE id=? AND graph_id=?", (eid, gid))
        storage.save_version(gid, "delete_entity", "删除实体类型")

    # ===== 节点 & 属性 =====
    def node_list(self, gid):
        g = self._get_graph(gid)
        backend = g["db_type"]
        nodes = self._neo_nodes(g, gid) if backend == "neo4j" else \
            storage.rows("SELECT * FROM tb_graph_node WHERE graph_id=? ORDER BY id", (gid,))
        entities = storage.rows("SELECT * FROM tb_graph_entity WHERE graph_id=?", (gid,))
        return {"nodes": nodes, "entities": entities, "backend": backend}

    def node_create(self, gid, b):
        g = self._require_editable(gid)
        if not b.name.strip():
            raise HTTPException(400, "节点名称不能为空")
        try:
            json.loads(b.props or "{}")
        except Exception:
            raise HTTPException(400, "属性需为合法 JSON")
        if g["db_type"] == "neo4j":
            cfg = self._gcfg(g)
            props = json.loads(b.props or "{}")
            params = {"name": b.name.strip(), "props": json.dumps(props, ensure_ascii=False), "eid": b.entity_id}
            j = storage.neo4j_exec(cfg,
                "CREATE (n:Graph_%d {name:$name, props:$props, entity_id:$eid}) RETURN id(n) AS id" % gid, params)
            nid = j["results"][0]["data"][0]["row"][0]
        else:
            nid = storage.run("INSERT INTO tb_graph_node(graph_id, entity_id, name, props) VALUES(?,?,?,?)",
                              (gid, b.entity_id, b.name.strip(), b.props or "{}"))
        storage.save_version(gid, "create_node", f"新增节点 {b.name}")
        return {"id": nid, "name": b.name}

    def node_update(self, gid, nid, b):
        g = self._require_editable(gid)
        if g["db_type"] == "neo4j":
            cfg = self._gcfg(g)
            storage.neo4j_exec(cfg,
                "MATCH (n:Graph_%d) WHERE id(n)=$id SET n.name=$name, n.props=$props, n.entity_id=$eid" % gid,
                {"id": int(nid), "name": b.name.strip(),
                 "props": json.dumps(json.loads(b.props or "{}"), ensure_ascii=False), "eid": b.entity_id})
        else:
            storage.run("UPDATE tb_graph_node SET entity_id=?, name=?, props=? WHERE id=? AND graph_id=?",
                        (b.entity_id, b.name.strip(), b.props or "{}", nid, gid))
        storage.save_version(gid, "update_node", f"更新节点 {b.name}")
        return {"id": nid}

    def node_delete(self, gid, nid):
        g = self._require_editable(gid)
        self._node_by_key(g, gid, nid)
        storage.save_version(gid, "delete_node", "删除节点")

    # ===== 关系边 =====
    def edge_list(self, gid):
        g = self._get_graph(gid)
        if g["db_type"] == "neo4j":
            es = self._neo_edges(g, gid)
            nm = {n["id"]: n["name"] for n in self._neo_nodes(g, gid)}
        else:
            es = storage.rows("SELECT * FROM tb_graph_edge WHERE graph_id=? ORDER BY id", (gid,))
            nm = {n["id"]: n["name"] for n in storage.rows("SELECT id, name FROM tb_graph_node WHERE graph_id=?", (gid,))}
        for e in es:
            e["sourceName"] = nm.get(e["source_id"], "?")
            e["targetName"] = nm.get(e["target_id"], "?")
        return es

    def edge_create(self, gid, b):
        g = self._require_editable(gid)
        if not b.rel_type.strip():
            raise HTTPException(400, "关系类型不能为空")
        if g["db_type"] == "neo4j":
            cfg = self._gcfg(g)
            storage.neo4j_exec(cfg,
                "MATCH (a:Graph_%d) WHERE id(a)=$s MATCH (b:Graph_%d) WHERE id(b)=$t "
                "CREATE (a)-[r:%s]->(b) RETURN id(a) AS s, id(b) AS t" % (gid, gid, b.rel_type.strip().replace(" ", "_")),
                {"s": int(b.source_id), "t": int(b.target_id)})
            storage.save_version(gid, "create_edge", f"新增关系 {b.rel_type}")
            return {"rel_type": b.rel_type}
        if not storage.one("SELECT id FROM tb_graph_node WHERE id=? AND graph_id=?", (b.source_id, gid)):
            raise HTTPException(400, "起点节点不存在")
        if not storage.one("SELECT id FROM tb_graph_node WHERE id=? AND graph_id=?", (b.target_id, gid)):
            raise HTTPException(400, "终点节点不存在")
        eid = storage.run("INSERT INTO tb_graph_edge(graph_id, source_id, target_id, rel_type, props) VALUES(?,?,?,?,?)",
                          (gid, b.source_id, b.target_id, b.rel_type.strip(), b.props or "{}"))
        storage.save_version(gid, "create_edge", f"新增关系 {b.rel_type}")
        e = storage.one("SELECT * FROM tb_graph_edge WHERE id=?", (eid,))
        e["sourceName"] = (storage.one("SELECT name FROM tb_graph_node WHERE id=?", (b.source_id,)) or {}).get("name", "?")
        e["targetName"] = (storage.one("SELECT name FROM tb_graph_node WHERE id=?", (b.target_id,)) or {}).get("name", "?")
        return e

    def edge_update(self, gid, eid, b):
        g = self._require_editable(gid)
        if g["db_type"] == "neo4j":
            raise HTTPException(400, "Neo4j 后端关系类型修改请删除后重建")
        storage.run("UPDATE tb_graph_edge SET source_id=?, target_id=?, rel_type=? WHERE id=? AND graph_id=?",
                    (b.source_id, b.target_id, b.rel_type.strip(), eid, gid))
        storage.save_version(gid, "update_edge", f"更新关系 {b.rel_type}")
        return storage.one("SELECT * FROM tb_graph_edge WHERE id=?", (eid,))

    def edge_delete(self, gid, eid):
        g = self._require_editable(gid)
        if g["db_type"] == "neo4j":
            raise HTTPException(400, "Neo4j 后端关系删除请按节点重建或使用版本恢复")
        storage.run("DELETE FROM tb_graph_edge WHERE id=? AND graph_id=?", (eid, gid))
        storage.save_version(gid, "delete_edge", "删除关系")

    # ===== 邻域（多起点 + 1~7 级，postgresql/neo4j 统一本地 BFS） =====
    def neighborhood(self, gid, nids, depth=1):
        g = self._get_graph(gid)
        depth = max(1, min(7, depth))
        if g["db_type"] == "neo4j":
            nodes_all, edges_all = self._neo_nodes(g, gid), self._neo_edges(g, gid)
        else:
            nodes_all = storage.rows("SELECT * FROM tb_graph_node WHERE graph_id=?", (gid,))
            edges_all = storage.rows("SELECT * FROM tb_graph_edge WHERE graph_id=?", (gid,))
        # 统一按字符串比较，规避 pg(int) 与 neo4j(str) 主键类型差异
        front, seen = {str(x) for x in nids}, {str(x) for x in nids}
        for _ in range(depth):
            nxt = set()
            for e in edges_all:
                s, t = str(e["source_id"]), str(e["target_id"])
                if s in front:
                    nxt.add(t)
                if t in front:
                    nxt.add(s)
            seen |= nxt
            front = nxt - front
        nodes = [n for n in nodes_all if str(n["id"]) in seen]
        es = [e for e in edges_all if str(e["source_id"]) in seen and str(e["target_id"]) in seen]
        return {"nodes": nodes, "edges": es, "backend": g["db_type"]}

    # ===== 版本 =====
    def version_list(self, gid):
        self._get_graph(gid)
        return storage.rows("SELECT id, graph_id, version_no, op, note, created_at FROM tb_graph_version "
                            "WHERE graph_id=? ORDER BY version_no DESC", (gid,))

    def version_detail(self, gid, no):
        self._get_graph(gid)
        v = storage.one("SELECT * FROM tb_graph_version WHERE graph_id=? AND version_no=?", (gid, no))
        if not v:
            raise HTTPException(404, "版本不存在")
        return {k: (json.loads(v[k]) if k == "snapshot" else v[k]) for k in
                ("id", "graph_id", "version_no", "op", "note", "created_at", "snapshot")}

    def version_restore(self, gid, no):
        """恢复：将指定版本快照写回当前数据（当前态先自动存一版再覆盖）"""
        self._require_editable(gid)
        v = storage.one("SELECT * FROM tb_graph_version WHERE graph_id=? AND version_no=?", (gid, no))
        if not v:
            raise HTTPException(404, "版本不存在")
        snap = json.loads(v["snapshot"])
        storage.run("DELETE FROM tb_graph_edge WHERE graph_id=?", (gid,))
        storage.run("DELETE FROM tb_graph_node WHERE graph_id=?", (gid,))
        storage.run("DELETE FROM tb_graph_entity WHERE graph_id=?", (gid,))
        for e in snap.get("entities", []):
            storage.run("INSERT INTO tb_graph_entity(id, graph_id, name, props_schema, created_at) VALUES(?,?,?,?,?)",
                        (e["id"], gid, e["name"], e.get("props_schema", "[]"), e.get("created_at")))
        for n in snap.get("nodes", []):
            storage.run("INSERT INTO tb_graph_node(id, graph_id, entity_id, name, props, created_at) VALUES(?,?,?,?,?,?)",
                        (n["id"], gid, n.get("entity_id", 0), n["name"], n.get("props", "{}"), n.get("created_at")))
        for e in snap.get("edges", []):
            storage.run("INSERT INTO tb_graph_edge(id, graph_id, source_id, target_id, rel_type, props, created_at) VALUES(?,?,?,?,?,?,?)",
                        (e["id"], gid, e["source_id"], e["target_id"], e["rel_type"], e.get("props", "{}"), e.get("created_at")))
        storage.save_version(gid, "restore", f"恢复到 v{no}")

    # ===== 审计日志 =====
    def audit_list(self, gid: int = None, limit: int = 200):
        if gid:
            self._get_graph(gid)
        return storage.audit_list(gid, limit)

    # ==================================================================
    # V2 工作台：场景 / 图分析 / 查询 / 统计 / 导出
    # ==================================================================
    def _graph_data(self, g, gid):
        """统一取节点与边（PostgreSQL / Neo4j 后端一致结构）"""
        if g["db_type"] == "neo4j":
            return self._neo_nodes(g, gid), self._neo_edges(g, gid)
        return (storage.rows("SELECT * FROM tb_graph_node WHERE graph_id=?", (gid,)),
                storage.rows("SELECT * FROM tb_graph_edge WHERE graph_id=?", (gid,)))

    @staticmethod
    def _csv(value):
        return '"' + str(value if value is not None else "").replace('"', '""') + '"'

    # ===== 场景 =====
    def scene_list(self, gid):
        self._get_graph(gid)
        rows = storage.rows("SELECT * FROM tb_gw_kg_scene WHERE graph_id=? ORDER BY id DESC", (gid,))
        out = []
        for s in rows:
            ids = storage.json_load(s.get("node_ids"), [])
            ids = [str(x) for x in ids] if isinstance(ids, list) else []
            out.append({
                "id": s["id"], "graph_id": s["graph_id"], "name": s["name"],
                "node_ids": ids, "nodeCount": len(ids),
                "config": storage.json_load(s.get("config"), {}),
                "created_at": s.get("created_at", ""),
            })
        return out

    def scene_create(self, gid, b):
        self._get_graph(gid)
        name = (b.name or "").strip()
        if not name:
            raise HTTPException(400, "场景名称不能为空")
        ids = [str(x) for x in (b.node_ids or [])]
        cfg = b.config or {}
        sid = storage.run(
            "INSERT INTO tb_gw_kg_scene(graph_id, name, node_ids, config) VALUES(?,?,?,?)",
            (gid, name, storage.json_dump(ids), storage.json_dump(cfg)))
        storage.audit("scene", sid, name, "create_scene", f"graph_id={gid}, nodes={len(ids)}")
        return {"id": sid, "graph_id": gid, "name": name, "node_ids": ids, "config": cfg}

    def scene_delete(self, gid, sid):
        self._get_graph(gid)
        storage.run("DELETE FROM tb_gw_kg_scene WHERE graph_id=? AND id=?", (gid, sid))
        storage.audit("scene", sid, "", "delete_scene", f"graph_id={gid}")

    # ===== 最短路径（无向 BFS，PG / Neo4j 统一） =====
    def shortest_path(self, gid, source, target):
        g = self._get_graph(gid)
        nodes, edges = self._graph_data(g, gid)
        s, t = str(source), str(target)
        nm = {str(n["id"]): n for n in nodes}
        if s not in nm or t not in nm:
            raise HTTPException(404, "起点或终点节点不存在")
        if s == t:
            return {"found": True, "from": source, "to": target, "path": [s],
                    "nodes": [nm[s]], "edges": [], "hops": 0, "backend": g["db_type"]}
        adj = {}
        for e in edges:
            a, b = str(e["source_id"]), str(e["target_id"])
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        queue, seen, found = [[s]], {s}, None
        while queue:
            path = queue.pop(0)
            last = path[-1]
            if last == t:
                found = path
                break
            for nx in adj.get(last, []):
                if nx not in seen:
                    seen.add(nx)
                    queue.append(path + [nx])
        if not found:
            return {"found": False, "from": source, "to": target, "path": [],
                    "nodes": [], "edges": [], "hops": 0, "backend": g["db_type"]}
        path_edges = []
        for i in range(len(found) - 1):
            a, b = found[i], found[i + 1]
            hit = next((e for e in edges
                        if {str(e["source_id"]), str(e["target_id"])} == {a, b}), None)
            if hit:
                path_edges.append(hit)
        return {"found": True, "from": source, "to": target, "path": found,
                "nodes": [nm[x] for x in found if x in nm], "edges": path_edges,
                "hops": len(found) - 1, "backend": g["db_type"]}

    # ===== 邻居展开（复用邻域 BFS，返回中心与层级） =====
    def neighbors(self, gid, nid, depth=1):
        data = self.neighborhood(gid, [nid], depth)
        data["center"] = str(nid)
        data["depth"] = max(1, min(7, depth))
        return data

    # ===== 图谱统计增强 =====
    def graph_stats(self, gid):
        g = self._get_graph(gid)
        nodes, edges = self._graph_data(g, gid)
        ents = storage.rows("SELECT id, name FROM tb_graph_entity WHERE graph_id=?", (gid,))
        ename = {str(e["id"]): e["name"] for e in ents}
        deg = {}
        for e in edges:
            s, t = str(e["source_id"]), str(e["target_id"])
            deg[s] = deg.get(s, 0) + 1
            deg[t] = deg.get(t, 0) + 1
        etypes, rtypes = {}, {}
        for n in nodes:
            k = ename.get(str(n.get("entity_id", 0))) or "未分类"
            etypes[k] = etypes.get(k, 0) + 1
        for e in edges:
            k = str(e.get("rel_type") or "未知")
            rtypes[k] = rtypes.get(k, 0) + 1
        top = sorted(
            [{"id": str(n["id"]), "name": n.get("name", ""),
              "degree": deg.get(str(n["id"]), 0)} for n in nodes],
            key=lambda x: x["degree"], reverse=True)[:10]
        return {
            "nodeCount": len(nodes), "edgeCount": len(edges),
            "entityTypes": [{"name": k, "count": v}
                            for k, v in sorted(etypes.items(), key=lambda x: -x[1])],
            "relationTypes": [{"name": k, "count": v}
                              for k, v in sorted(rtypes.items(), key=lambda x: -x[1])],
            "topDegree": top,
            "avgDegree": round(sum(deg.values()) / len(nodes), 2) if nodes else 0,
            "backend": g["db_type"],
        }

    # ===== Cypher 查询（Neo4j 直连 / PG 轻量 MATCH 解析） =====
    def graph_query(self, gid, cypher):
        g = self._get_graph(gid)
        q = (cypher or "").strip()
        if not q:
            raise HTTPException(400, "查询语句不能为空")
        if g["db_type"] == "neo4j":
            try:
                j = storage.neo4j_exec(self._gcfg(g), q)
            except Exception as e:
                raise HTTPException(400, f"Neo4j 执行失败：{e}")
            result = j.get("results") or []
            columns = result[0].get("columns", []) if result else []
            rows = [d.get("row", []) for d in (result[0].get("data", []) if result else [])]
            return {"backend": "neo4j", "cypher": q, "columns": columns,
                    "rows": rows, "count": len(rows), "note": "Neo4j Cypher 已执行"}
        nodes, edges = self._graph_data(g, gid)
        ents = storage.rows("SELECT id, name FROM tb_graph_entity WHERE graph_id=?", (gid,))
        ename = {str(e["id"]): e["name"] for e in ents}
        lim = re.search(r"\bLIMIT\s+(\d+)", q, re.I)
        limit = min(int(lim.group(1)), 200) if lim else 10
        mrel = re.search(r"-\s*\[[^\]]*:\s*`?([^`\]\s]+)`?[^\]]*\]\s*->", q)
        if mrel:
            rt = mrel.group(1)
            nm = {str(n["id"]): n.get("name", "?") for n in nodes}
            es = [e for e in edges if str(e.get("rel_type", "")) == rt][:limit]
            rows = [[nm.get(str(e["source_id"]), "?"), rt,
                     nm.get(str(e["target_id"]), "?")] for e in es]
            return {"backend": "postgresql", "cypher": q, "columns": ["a", "r", "b"],
                    "rows": rows, "count": len(rows), "note": "已按关系类型匹配"}
        mlabel = re.search(r"MATCH\s*\(\s*\w+\s*:\s*`?([^`\)\s]+)`?", q, re.I)
        if mlabel:
            label = mlabel.group(1)
            cand = [n for n in nodes if ename.get(str(n.get("entity_id", 0))) == label]
            if not cand:
                cand = [n for n in nodes if label in str(n.get("name", ""))]
            ns = cand[:limit]
        elif re.match(r"\s*MATCH\b", q, re.I):
            ns = nodes[:limit]
        else:
            kw = q.strip().strip('"\'')
            ns = [n for n in nodes if kw in str(n.get("name", ""))][:limit]
        rows = [[str(n["id"]), n.get("name", ""),
                 ename.get(str(n.get("entity_id", 0)), "未分类")] for n in ns]
        return {"backend": "postgresql", "cypher": q, "columns": ["id", "name", "label"],
                "rows": rows, "count": len(rows),
                "note": "PostgreSQL 模式仅支持轻量 MATCH/名称检索，完整 Cypher 请使用 Neo4j 图谱"}

    # ===== 场景导出（JSON + CSV 结构） =====
    def graph_export(self, gid, node_ids):
        g = self._get_graph(gid)
        nodes, edges = self._graph_data(g, gid)
        wanted = {str(x).strip() for x in str(node_ids or "").split(",") if str(x).strip()}
        if not wanted:
            wanted = {str(n["id"]) for n in nodes}
        ns = [n for n in nodes if str(n["id"]) in wanted]
        es = [e for e in edges
              if str(e["source_id"]) in wanted and str(e["target_id"]) in wanted]
        ents = storage.rows("SELECT id, name FROM tb_graph_entity WHERE graph_id=?", (gid,))
        ename = {str(e["id"]): e["name"] for e in ents}
        nm = {str(n["id"]): n.get("name", "") for n in ns}
        node_csv = "id,name,entity,props\n" + "".join(
            f"{self._csv(n['id'])},{self._csv(n.get('name', ''))},"
            f"{self._csv(ename.get(str(n.get('entity_id', 0)), '未分类'))},"
            f"{self._csv(n.get('props') or '{}')}\n" for n in ns)
        edge_csv = "id,source,target,rel_type\n" + "".join(
            f"{self._csv(e['id'])},{self._csv(nm.get(str(e['source_id']), str(e['source_id'])))},"
            f"{self._csv(nm.get(str(e['target_id']), str(e['target_id'])))},"
            f"{self._csv(e.get('rel_type', ''))}\n" for e in es)
        return {
            "graph": {"id": gid, "name": g["name"], "db_type": g["db_type"]},
            "nodes": ns, "edges": es, "nodeCount": len(ns), "edgeCount": len(es),
            "nodeCsv": node_csv, "edgeCsv": edge_csv, "format": "json+csv",
        }
