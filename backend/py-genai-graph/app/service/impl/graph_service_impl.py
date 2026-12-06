# -*- coding: utf-8 -*-
"""图谱业务实现（service/impl）：图谱/实体/节点/关系/版本的编排与双后端（PostgreSQL/Neo4j）路由"""
import json
import re

from fastapi import HTTPException

from app.dto.graph_dto import NodeIn, EdgeIn
from app.mapper import graph_mapper as storage
from app.common import llm_client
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
            "MATCH (n:Graph_%d) RETURN id(n) AS id, labels(n) AS labels, n.name AS name, "
            "n.props AS props, coalesce(toInteger(n.entity_id), 0) AS eid" % gid)
        # 兼容存量节点：未写 entity_id 属性时 coalesce 兜底为 0（未分类）
        return [{"id": row["row"][0], "entity_id": int(row["row"][4] or 0), "name": row["row"][2] or "",
                 "props": json.dumps(row["row"][3] or {}, ensure_ascii=False)}
                for row in j["results"][0]["data"]]

    @staticmethod
    def _page_args(page, size, default_size=400, max_size=2000):
        """统一分页参数，防止前端一次请求过大拖垮服务/页面。"""
        try:
            page = max(1, int(page or 1))
            size = max(1, min(max_size, int(size or default_size)))
        except (TypeError, ValueError):
            page, size = 1, default_size
        return page, size, (page - 1) * size

    @staticmethod
    def _parse_schema(value):
        """实体类型 props_schema -> [{name,type,...}]，兼容非法/空 JSON"""
        try:
            v = json.loads(value or "[]")
            if not isinstance(v, list):
                return []
            return [p for p in v if isinstance(p, dict)]
        except Exception:
            return []

    def _entity_counts(self, g, gid):
        """按实体类型统计节点数（PG 直接聚合；Neo4j 取回节点后本地聚合）"""
        if g["db_type"] == "neo4j":
            counts = {}
            for n in self._neo_nodes(g, gid):
                key = str(n.get("entity_id") or 0)
                counts[key] = counts.get(key, 0) + 1
            return counts
        rows = storage.rows("SELECT entity_id, COUNT(*) c FROM tb_graph_node WHERE graph_id=? GROUP BY entity_id", (gid,))
        return {str(r["entity_id"]): r["c"] for r in rows}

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
        g = self._get_graph(gid)
        rows = storage.rows("SELECT * FROM tb_graph_entity WHERE graph_id=? ORDER BY id", (gid,))
        counts = self._entity_counts(g, gid)
        for e in rows:
            e["parent_id"] = int(e.get("parent_id") or 0)
            e["nodeCount"] = counts.get(str(e["id"]), 0)
        return rows

    def entity_create(self, gid, b):
        self._require_editable(gid)
        if not b.name.strip():
            raise HTTPException(400, "实体类型名不能为空")
        parent_id = int(getattr(b, "parent_id", 0) or 0)
        if parent_id and not storage.one("SELECT id FROM tb_graph_entity WHERE id=? AND graph_id=?", (parent_id, gid)):
            raise HTTPException(400, "父类实体类型不存在")
        eid = storage.run("INSERT INTO tb_graph_entity(graph_id, name, props_schema, parent_id) VALUES(?,?,?,?)",
                          (gid, b.name.strip(), b.props_schema or "[]", parent_id))
        storage.save_version(gid, "create_entity", f"新增实体类型 {b.name}")
        return storage.one("SELECT * FROM tb_graph_entity WHERE id=?", (eid,))

    def entity_update(self, gid, eid, b):
        self._require_editable(gid)
        parent_id = int(getattr(b, "parent_id", 0) or 0)
        if parent_id == int(eid):
            raise HTTPException(400, "实体类型不能以自身为父类")
        if parent_id and not storage.one("SELECT id FROM tb_graph_entity WHERE id=? AND graph_id=?", (parent_id, gid)):
            raise HTTPException(400, "父类实体类型不存在")
        storage.run("UPDATE tb_graph_entity SET name=?, props_schema=?, parent_id=? WHERE id=? AND graph_id=?",
                    (b.name.strip(), b.props_schema or "[]", parent_id, eid, gid))
        storage.save_version(gid, "update_entity", f"更新实体类型 {b.name}")
        return storage.one("SELECT * FROM tb_graph_entity WHERE id=?", (eid,))

    def entity_delete(self, gid, eid):
        self._require_editable(gid)
        # 子节点提升为顶层，避免层次悬挂
        storage.run("UPDATE tb_graph_entity SET parent_id=0 WHERE graph_id=? AND parent_id=?", (gid, eid))
        storage.run("DELETE FROM tb_graph_entity WHERE id=? AND graph_id=?", (eid, gid))
        storage.save_version(gid, "delete_entity", "删除实体类型")

    # ===== 实体类展示模型：类层次 + 属性模型 + 节点计数 + 关系分布 =====
    def entity_model(self, gid):
        g = self._get_graph(gid)
        rows = storage.rows("SELECT * FROM tb_graph_entity WHERE graph_id=? ORDER BY id", (gid,))
        counts = self._entity_counts(g, gid)
        known = {str(e["id"]) for e in rows}
        entities = []
        for e in rows:
            eid = int(e["id"])
            d = dict(e)
            d["parent_id"] = int(e.get("parent_id") or 0)
            d["props"] = self._parse_schema(e.get("props_schema"))
            d["nodeCount"] = counts.get(str(eid), 0)
            d["childCount"] = sum(1 for x in rows if int(x.get("parent_id") or 0) == eid)
            entities.append(d)

        if g["db_type"] == "neo4j":
            nodes, edges = self._graph_data(g, gid)
            rtypes = {}
            for ed in edges:
                k = str(ed.get("rel_type") or "未知")
                rtypes[k] = rtypes.get(k, 0) + 1
            node_count, edge_count = len(nodes), len(edges)
            orphan = sum(1 for n in nodes if str(n.get("entity_id") or 0) not in known)
        else:
            # 聚合统计，不再把全量节点/边拉到内存后再 count
            node_count = storage.one("SELECT COUNT(*) c FROM tb_graph_node WHERE graph_id=?", (gid,))["c"]
            edge_count = storage.one("SELECT COUNT(*) c FROM tb_graph_edge WHERE graph_id=?", (gid,))["c"]
            rtypes = {str(r["rel_type"] or "未知"): r["c"] for r in storage.rows(
                "SELECT rel_type, COUNT(*) c FROM tb_graph_edge WHERE graph_id=? GROUP BY rel_type", (gid,))}
            orphan = storage.one(
                "SELECT COUNT(*) c FROM tb_graph_node n WHERE n.graph_id=? AND "
                "(n.entity_id=0 OR n.entity_id NOT IN "
                "(SELECT id FROM tb_graph_entity WHERE graph_id=?))", (gid, gid))["c"]

        return {
            "entities": entities,
            "edges_by_type": [{"rel_type": k, "count": v}
                              for k, v in sorted(rtypes.items(), key=lambda x: -x[1])],
            "orphan_nodes": orphan,
            "nodeCount": node_count, "edgeCount": edge_count,
            "backend": g["db_type"],
        }

    # ===== 数据节点关系浏览：过滤 / 搜索 / 分页 / 三元组 =====
    # 可过滤维度：实体类(type) / 关系类型(rel) / 状态(status) / 关键字(q)
    # 状态取自节点 props 的常见状态键（状态/status/state/阶段/phase/状态描述）
    STATUS_KEYS = ("状态", "status", "state", "阶段", "phase", "当前状态", "状态描述")

    def _node_status(self, node):
        """取节点的状态值（props 内常见状态键），无则空串"""
        props = node.get("props")
        if isinstance(props, str):
            try:
                props = json.loads(props or "{}")
            except Exception:
                props = {}
        if not isinstance(props, dict):
            return ""
        for k in self.STATUS_KEYS:
            v = props.get(k)
            if v not in (None, "", []):
                return str(v)
        return ""

    def data_browser(self, gid, type="", q="", rel="", status="", page=1, size=20):
        g = self._get_graph(gid)
        nodes, edges = self._graph_data(g, gid)
        ents = storage.rows("SELECT * FROM tb_graph_entity WHERE graph_id=? ORDER BY id", (gid,))
        ename = {str(e["id"]): e["name"] for e in ents}
        tv = str(type or "").strip()
        want = None
        if tv.isdigit():
            want = str(int(tv))
        elif tv:
            hit = next((e for e in ents if e["name"] == tv), None)
            want = str(hit["id"]) if hit else "__none__"
        kw = str(q or "").strip().lower()
        relv = str(rel or "").strip()
        stv = str(status or "").strip()
        deg = {}
        for ed in edges:
            s, t = str(ed["source_id"]), str(ed["target_id"])
            deg[s] = deg.get(s, 0) + 1
            deg[t] = deg.get(t, 0) + 1
        # 全量状态值（供前端下拉选项）
        all_status = []
        for n in nodes:
            sv = self._node_status(n)
            if sv and sv not in all_status:
                all_status.append(sv)
        matched = []
        for n in nodes:
            eid = str(n.get("entity_id") or 0)
            if want is not None and eid != want:
                continue
            if kw and kw not in (str(n.get("name") or "") + " " + str(n.get("props") or "")).lower():
                continue
            d = dict(n)
            d["entityName"] = ename.get(eid, "未分类")
            d["degree"] = deg.get(str(n["id"]), 0)
            d["status"] = self._node_status(n)
            # 状态过滤：命中过滤值的节点保留
            if stv and d["status"] != stv:
                continue
            matched.append(d)
        matched.sort(key=lambda n: int(n["id"]) if str(n["id"]).isdigit() else 0)
        ids = {str(n["id"]) for n in matched}
        linked = [ed for ed in edges
                  if str(ed["source_id"]) in ids and str(ed["target_id"]) in ids]
        # 关系类型过滤：在实体类/状态过滤结果之上再按关系类型收窄
        if relv:
            linked = [ed for ed in linked if str(ed.get("rel_type") or "关联") == relv]
            # 节点列表同步收敛为参与该关系类型的节点，保证节点/关系计数口径一致
            keep = set()
            for ed in linked:
                keep.add(str(ed["source_id"]))
                keep.add(str(ed["target_id"]))
            matched = [n for n in matched if str(n["id"]) in keep]
        nm = {str(n["id"]): n.get("name", "") for n in nodes}
        triples = [{
            "id": ed["id"],
            "source_id": str(ed["source_id"]),
            "source": nm.get(str(ed["source_id"]), str(ed["source_id"])),
            "rel": ed.get("rel_type") or "关联",
            "target_id": str(ed["target_id"]),
            "target": nm.get(str(ed["target_id"]), str(ed["target_id"])),
        } for ed in linked]
        try:
            page = max(1, int(page or 1))
            size = max(1, min(200, int(size or 20)))
        except (TypeError, ValueError):
            page, size = 1, 20
        start = (page - 1) * size
        # 关系类型分布（供前端下拉选项）
        rel_dist = {}
        for ed in edges:
            k = str(ed.get("rel_type") or "关联")
            rel_dist[k] = rel_dist.get(k, 0) + 1
        return {
            "nodes": matched[start:start + size],
            "edges": linked[start:start + size],
            # 三元组与当前页边保持同序同页，前端关系 Tab 分页才不会错位
            "triples": triples[:5000][start:start + size],
            "total": len(matched), "page": page, "size": size,
            "nodeTotal": len(matched), "edgeTotal": len(linked),
            "entityTypes": [{"id": e["id"], "name": e["name"]} for e in ents],
            "relTypes": [{"rel_type": k, "count": v}
                         for k, v in sorted(rel_dist.items(), key=lambda x: -x[1])],
            "statuses": all_status[:200],
            "backend": g["db_type"],
        }

    # ===== 节点 & 属性（窗口查询，避免首屏全量） =====
    def node_list(self, gid, page=1, size=400, q="", type=""):
        g = self._get_graph(gid)
        backend = g["db_type"]
        page, size, offset = self._page_args(page, size, 400, 2000)
        kw = str(q or "").strip().lower()
        tv = str(type or "").strip()
        entities = storage.rows("SELECT id, name FROM tb_graph_entity WHERE graph_id=?", (gid,))

        if backend == "neo4j":
            nodes = self._neo_nodes(g, gid)
            if tv:
                if tv.isdigit():
                    nodes = [n for n in nodes if str(n.get("entity_id") or 0) == tv]
                else:
                    eids = {str(e["id"]) for e in entities if e["name"] == tv}
                    nodes = [n for n in nodes if str(n.get("entity_id") or 0) in eids]
            if kw:
                nodes = [n for n in nodes
                         if kw in (str(n.get("name") or "") + " " + str(n.get("props") or "")).lower()]
            total = len(nodes)
            return {"nodes": nodes[offset:offset + size], "entities": entities,
                    "total": total, "page": page, "size": size,
                    "hasMore": offset + size < total, "backend": backend}

        where, args = ["graph_id=?"], [gid]
        if tv:
            if tv.isdigit():
                where.append("entity_id=?")
                args.append(int(tv))
            else:
                where.append("entity_id IN (SELECT id FROM tb_graph_entity WHERE graph_id=? AND name=?)")
                args += [gid, tv]
        if kw:
            where.append("(name ILIKE ? OR props ILIKE ?)")
            args += [f"%{kw}%", f"%{kw}%"]
        wsql = " AND ".join(where)
        total = storage.one(f"SELECT COUNT(*) c FROM tb_graph_node WHERE {wsql}", tuple(args))["c"]
        nodes = storage.rows(
            f"SELECT * FROM tb_graph_node WHERE {wsql} ORDER BY id LIMIT ? OFFSET ?",
            tuple(args + [size, offset]))
        return {"nodes": nodes, "entities": entities, "total": total,
                "page": page, "size": size, "hasMore": offset + size < total,
                "backend": backend}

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

    # ===== 关系边（窗口查询，支持关系类型/名称过滤） =====
    def edge_list(self, gid, page=1, size=800, rel="", q=""):
        g = self._get_graph(gid)
        backend = g["db_type"]
        page, size, offset = self._page_args(page, size, 800, 4000)
        rv = str(rel or "").strip()
        kw = str(q or "").strip().lower()

        if backend == "neo4j":
            es = self._neo_edges(g, gid)
            nm = {n["id"]: n["name"] for n in self._neo_nodes(g, gid)}
            if rv:
                es = [e for e in es if str(e.get("rel_type") or "") == rv]
            if kw:
                es = [e for e in es if kw in (
                    str(nm.get(e["source_id"], "")) + " " +
                    str(nm.get(e["target_id"], "")) + " " +
                    str(e.get("rel_type") or "")).lower()]
            total = len(es)
            page_rows = es[offset:offset + size]
            for e in page_rows:
                e["sourceName"] = nm.get(e["source_id"], "?")
                e["targetName"] = nm.get(e["target_id"], "?")
            return {"edges": page_rows, "total": total, "page": page, "size": size,
                    "hasMore": offset + size < total, "backend": backend}

        where, args = ["e.graph_id=?"], [gid]
        if rv:
            where.append("e.rel_type=?")
            args.append(rv)
        if kw:
            where.append("(s.name ILIKE ? OR t.name ILIKE ? OR e.rel_type ILIKE ?)")
            args += [f"%{kw}%", f"%{kw}%", f"%{kw}%"]
        wsql = " AND ".join(where)
        joins = ("FROM tb_graph_edge e "
                 "JOIN tb_graph_node s ON s.id=e.source_id "
                 "JOIN tb_graph_node t ON t.id=e.target_id ")
        total = storage.one(f"SELECT COUNT(*) c {joins} WHERE {wsql}", tuple(args))["c"]
        es = storage.rows(
            "SELECT e.*, s.name sourceName, t.name targetName " + joins +
            f"WHERE {wsql} ORDER BY e.id LIMIT ? OFFSET ?", tuple(args + [size, offset]))
        return {"edges": es, "total": total, "page": page, "size": size,
                "hasMore": offset + size < total, "backend": backend}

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
            storage.run("INSERT INTO tb_graph_entity(id, graph_id, name, props_schema, parent_id, created_at) "
                        "VALUES(?,?,?,?,?,?)",
                        (e["id"], gid, e["name"], e.get("props_schema", "[]"),
                         int(e.get("parent_id") or 0), e.get("created_at")))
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
        backend = g["db_type"]
        ents = storage.rows("SELECT id, name FROM tb_graph_entity WHERE graph_id=?", (gid,))
        ename = {str(e["id"]): e["name"] for e in ents}

        if backend == "neo4j":
            nodes, edges = self._graph_data(g, gid)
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
            node_count, edge_count = len(nodes), len(edges)
            avg_degree = round(sum(deg.values()) / len(nodes), 2) if nodes else 0
        else:
            node_count = storage.one("SELECT COUNT(*) c FROM tb_graph_node WHERE graph_id=?", (gid,))["c"]
            edge_count = storage.one("SELECT COUNT(*) c FROM tb_graph_edge WHERE graph_id=?", (gid,))["c"]
            etypes = {}
            for r in storage.rows(
                    "SELECT entity_id, COUNT(*) c FROM tb_graph_node WHERE graph_id=? GROUP BY entity_id", (gid,)):
                k = ename.get(str(r["entity_id"] or 0)) or "未分类"
                etypes[k] = etypes.get(k, 0) + r["c"]
            rtypes = {str(r["rel_type"] or "未知"): r["c"] for r in storage.rows(
                "SELECT rel_type, COUNT(*) c FROM tb_graph_edge WHERE graph_id=? GROUP BY rel_type", (gid,))}
            top = [{"id": str(r["id"]), "name": r["name"] or "", "degree": r["degree"]}
                   for r in storage.rows(
                "SELECT n.id, n.name, COALESCE(d.degree,0) degree FROM tb_graph_node n "
                "LEFT JOIN (SELECT id, SUM(c) degree FROM ("
                "SELECT source_id id, COUNT(*) c FROM tb_graph_edge WHERE graph_id=? GROUP BY source_id "
                "UNION ALL SELECT target_id id, COUNT(*) c FROM tb_graph_edge WHERE graph_id=? GROUP BY target_id"
                ") x GROUP BY id) d ON d.id=n.id "
                "WHERE n.graph_id=? ORDER BY degree DESC LIMIT 10", (gid, gid, gid))]
            avg_degree = round(2.0 * edge_count / node_count, 2) if node_count else 0

        return {
            "nodeCount": node_count, "edgeCount": edge_count,
            "entityTypes": [{"name": k, "count": v}
                            for k, v in sorted(etypes.items(), key=lambda x: -x[1])],
            "relationTypes": [{"name": k, "count": v}
                              for k, v in sorted(rtypes.items(), key=lambda x: -x[1])],
            "topDegree": top,
            "avgDegree": avg_degree,
            "backend": backend,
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

    # ==================================================================
    # V2 编辑器：AI 命令生成 / 安全执行（预览 + 确认）/ 执行审计
    # ==================================================================
    @staticmethod
    def _unquote(s):
        return (s or "").strip().strip("「」『』“”\"'‘’` ").strip()

    @staticmethod
    def _pick(text, patterns):
        """按给定正则列表抽取第一个非空捕获组（多组时优先靠后的组，便于跳过引号组）"""
        for p in patterns:
            m = re.search(p, text, re.I)
            if not m:
                continue
            for gi in range(m.re.groups, 0, -1):
                v = GraphServiceImpl._unquote(m.group(gi))
                if v:
                    return v
        return ""

    @staticmethod
    def _cy_str(v):
        return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"

    @staticmethod
    def _sql_str(v):
        return "'" + str(v).replace("'", "''") + "'"

    @staticmethod
    def _risk_of(ctype):
        return {"delete_node": "medium", "delete_edge": "medium",
                "execute_raw": "high", "unknown": "high"}.get(ctype, "low")

    def _entity_id_by_name(self, gid, name):
        if not name:
            return 0
        r = storage.one("SELECT id FROM tb_graph_entity WHERE graph_id=? AND name=? ORDER BY id LIMIT 1", (gid, name))
        return r["id"] if r else 0

    def _node_id_by_name(self, gid, name):
        if not name:
            return 0
        r = storage.one("SELECT id FROM tb_graph_node WHERE graph_id=? AND name=? ORDER BY id LIMIT 1", (gid, name))
        return r["id"] if r else 0

    @staticmethod
    def _rel_parts(t):
        """从中文关系描述中抽取（起点, 终点, 关系类型），先剥掉开头的“新增/删除关系”动词"""
        rt = re.sub(r"^(?:新增|创建|添加|建立|连接|删除|移除|删掉)\s*(?:一个|个)?\s*(?:的)?\s*(?:关系|边)\s*[:：为]?\s*", "", t)
        m = re.search(r"(.+?)\s*(?:到|至|指向|->|→)\s*(.+?)\s*(?:的)?\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:关系|边)?\s*$", rt, re.I)
        if m:
            return GraphServiceImpl._unquote(m.group(1)), GraphServiceImpl._unquote(m.group(2)), m.group(3)
        m = re.search(r"(?:新增|创建|添加|建立)\s*(?:关系|边)\s*[:：为]?\s*(\S+)\s+([A-Za-z_][A-Za-z0-9_]*)\s+(\S+)", t, re.I)
        if m:
            return GraphServiceImpl._unquote(m.group(1)), GraphServiceImpl._unquote(m.group(3)), m.group(2)
        return "", "", ""

    def _cmd_result(self, ctype, cypher, sql, preview, params, intent, is_neo, supported=True):
        stmt = cypher if is_neo else sql
        note = ("Neo4j：确认后将真实执行该 Cypher（受编辑权限守卫保护）" if is_neo else
                "PostgreSQL：确认后走结构化 CRUD 安全写入；SQL 仅作预览，不直接执行")
        return {"command_type": ctype, "cypher": cypher, "sql": sql, "statement": stmt,
                "preview": preview, "risk": self._risk_of(ctype), "params": params,
                "intent": intent, "mode": "graph", "supported": supported, "note": note}

    def ai_command(self, gid, b, api_key="", llm_model=""):
        """自然语言意图 → 生成操作命令（只生成不执行，前端预览+确认后再调 execute）

        带 API Key + 模型时先用大模型把口语归一化为受控句式，再交给规则引擎生成安全语句；
        模型不可用时静默回落到原规则实现，保证功能不中断。
        """
        intent = (b.intent or "").strip()
        if not intent:
            raise HTTPException(400, "请描述想要执行的操作")
        note = ""
        normalized = intent
        if llm_client.enabled(api_key, llm_model):
            try:
                normalized = self._llm_intent(intent, api_key, llm_model)
                if normalized != intent:
                    note = "已由大模型解析为：%s" % normalized
            except llm_client.LlmError as e:
                note = "大模型解析失败，已回落规则引擎（%s）" % e
        res = self._rule_command(gid, normalized)
        res["mode"] = b.mode or "graph"
        if note:
            res["note"] = note + (("；" + res["note"]) if res.get("note") else "")
        return res

    # 大模型只负责「把口语改写成受控句式」，真正的语句生成仍走下面的规则，避免模型拼接 SQL/Cypher
    _LLM_SENTENCES = (
        "新增节点 张三",
        "新增节点 张三 类型 员工",
        "删除节点 张三",
        "把 张三 的属性 部门 设为 研发部",
        "新增关系 张三 到 研发部 的 works_in",
        "删除关系 张三 到 研发部 的 works_in",
        "查询 员工",
    )

    def _llm_intent(self, intent, api_key, llm_model):
        system = (
            "你是知识图谱指令归一化器。把用户的中文指令改写为下面某一种句式，只输出改写后的那一行：\n- "
            + "\n- ".join(self._LLM_SENTENCES)
            + "\n要求：不要输出方括号、引号、编号或解释；类型/属性/关系名等占位内容必须换成用户指令里的真实值；"
            "无法归入上述句式时原样输出用户指令。"
        )
        text = llm_client.chat(
            [{"role": "system", "content": system}, {"role": "user", "content": intent}],
            api_key=api_key, model=llm_model, temperature=0, max_tokens=120,
        )
        line = llm_client.one_line(text, 120)
        line = re.sub(r"[\s\[\]【】]+", " ", line).strip()
        if not line:
            raise llm_client.LlmError("模型返回空指令")
        if not re.match(r"^(?:新增|创建|添加|删除|移除|把|查询|查找|列出)", line):
            return intent
        return line

    def _rule_command(self, gid, intent):
        g = self._get_graph(gid)
        t = intent
        label = "Graph_%d" % gid
        is_neo = g["db_type"] == "neo4j"

        name_pats = [
            # “叫/名为 XXX 的节点”：结构助词“的”必须参与匹配，否则非贪婪量词会提前截断
            r"(?:名为|叫做|叫|名称[为是]?)\s*([^，,。；;\s]+?)\s*的\s*(?:节点|实体)",
            r"(?:名为|叫做|叫|名称[为是]?)\s*([^，,。；;\s]+)",
            r"节点\s*[:：为是]?\s*([^，,。；;\s]+)",
            r"(?:新增|创建|添加|新建|删除|移除|删掉)\s*(?:一个|个)?\s*([^，,。；;\s]+?)\s*(?:的\s*)?(?:节点|实体)",
            r"(['\"])([^'\"]+)['\"]",
        ]
        # ---------- 新增节点 ----------
        # 含新增类动词 + 含“节点/实体” + 不含“关系/边”即按新增节点处理；
        # 不要求“节点”紧跟动词，可识别“新增一个叫测试节点的节点”这类带修饰语的意图
        has_create = bool(re.search(r"(?:新增|创建|添加|新建|加一个|加个)", t))
        has_node_word = bool(re.search(r"节点|实体", t))
        has_rel_word = bool(re.search(r"关系|边", t))
        if has_create and has_node_word and not has_rel_word:
            name = self._pick(t, name_pats)
            typ = self._pick(t, [
                r"(?:类型|类别|label)\s*[:：为是]?\s*([^，,。；;\s]+)",
                r"([^，,。；;\s]+?)\s*(?:类型|类别)",
            ])
            name = name or typ or "新节点"
            eid = self._entity_id_by_name(gid, typ)
            props = {"type": typ} if typ else {}
            pj = json.dumps(props, ensure_ascii=False)
            cy = "CREATE (n:%s {name:%s, props:%s, entity_id:%d}) RETURN id(n) AS id" % (
                label, self._cy_str(name), self._cy_str(pj), eid)
            sq = "INSERT INTO tb_graph_node(graph_id, entity_id, name, props) VALUES(%d, %d, %s, %s)" % (
                gid, eid, self._sql_str(name), self._sql_str(pj))
            return self._cmd_result("create_node", cy, sq,
                "将新增节点「%s」%s" % (name, ("，类型「%s」" % typ) if typ else ""),
                {"name": name, "type": typ, "entity_id": eid, "props": props}, intent, is_neo)

        # ---------- 删除节点 ----------
        if re.search(r"(?:删除|移除|删掉|去掉)\s*(?:一个|个)?\s*(?:的)?\s*(?:节点|实体)", t):
            name = self._pick(t, name_pats)
            nid_m = re.search(r"(?:id|ID)\s*[:：=]?\s*(\d+)", t)
            nid = int(nid_m.group(1)) if nid_m else self._node_id_by_name(gid, name)
            cy = "MATCH (n:%s) WHERE id(n)=%d DETACH DELETE n" % (label, nid)
            sq = "DELETE FROM tb_graph_node WHERE graph_id=%d AND id=%d" % (gid, nid)
            return self._cmd_result("delete_node", cy, sq,
                "将删除节点%s（id=%d）及其关联关系" % (("「%s」" % name) if name else "", nid),
                {"id": nid, "name": name}, intent, is_neo)

        # ---------- 修改属性 ----------
        if re.search(r"(?:改属性|修改属性|设置属性|更新属性|属性|改成|改为|设为|设置)", t):
            name = self._pick(t, [
                r"把\s*([^，,。；;\s]+?)\s*的",
                r"节点\s*[:：为是]?\s*([^，,。；;\s]+)",
            ] + name_pats)
            prop = self._pick(t, [
                r"(?:属性|字段)\s*([^，,。；;\s=：:]+)\s*[:：=]",
                r"把[^，,。；;]+?的\s*([^，,。；;\s]+?)\s*(?:改成|改为|设为)",
            ])
            val = self._pick(t, [
                r"(?:改成|改为|设为|设置[为]?)\s*([^，,。；;\s]+)",
                r"[:：=]\s*([^，,。；;\s]+)",
            ])
            if prop and val:
                nid = self._node_id_by_name(gid, name)
                props = {prop: val}
                pj = json.dumps(props, ensure_ascii=False)
                cy = "MATCH (n:%s) WHERE id(n)=%d SET n.props = %s" % (label, nid, self._cy_str(pj))
                sq = "UPDATE tb_graph_node SET props=%s WHERE graph_id=%d AND id=%d" % (
                    self._sql_str(pj), gid, nid)
                return self._cmd_result("update_node", cy, sq,
                    "将节点%s 的属性「%s」设为「%s」" % (("「%s」" % name) if name else "", prop, val),
                    {"id": nid, "name": name, "props": props}, intent, is_neo)

        # ---------- 新增关系 ----------
        # 复合判断：含新增类动词 + 含「关系/边」即按 create_edge 处理，允许"新增一个客户类的关系"这类带修饰语的意图
        if (re.search(r"新增|创建|添加|建立|连接", t) and re.search(r"关系|边", t)
                and not re.search(r"(?:新增|创建|添加|新建)\s*(?:一个|个)?\s*(?:叫|名为)?[^，,。；;\s]*\s*(?:节点|实体)\s*$", t)):
            sname, tname, rel = self._rel_parts(t)
            idm = re.findall(r"(?:id|ID)\s*[:：=]?\s*(\d+)", t)
            sid = int(idm[0]) if len(idm) > 0 else self._node_id_by_name(gid, sname)
            tid = int(idm[1]) if len(idm) > 1 else self._node_id_by_name(gid, tname)
            rel = rel or "related_to"
            cy = ("MATCH (a:%s) WHERE id(a)=%d MATCH (b:%s) WHERE id(b)=%d "
                  "CREATE (a)-[r:%s]->(b) RETURN id(r) AS id" % (label, sid, label, tid, rel))
            sq = ("INSERT INTO tb_graph_edge(graph_id, source_id, target_id, rel_type, props) "
                  "VALUES(%d, %d, %d, %s, '{}')" % (gid, sid, tid, self._sql_str(rel)))
            return self._cmd_result("create_edge", cy, sq,
                "将新增关系：%s -[%s]-> %s" % (sname or ("#%d" % sid), rel, tname or ("#%d" % tid)),
                {"source_id": sid, "target_id": tid, "rel_type": rel, "props": {}}, intent, is_neo)

        # ---------- 删除关系 ----------
        if (re.search(r"删除|移除|删掉", t) and re.search(r"关系|边", t)
                and not re.search(r"(?:删除|移除|删掉)\s*(?:一个|个)?\s*(?:叫|名为)?[^，,。；;\s]*\s*(?:节点|实体)\s*$", t)):
            sname, tname, rel = self._rel_parts(t)
            idm = re.findall(r"(?:id|ID)\s*[:：=]?\s*(\d+)", t)
            sid = int(idm[0]) if len(idm) > 0 else self._node_id_by_name(gid, sname)
            tid = int(idm[1]) if len(idm) > 1 else self._node_id_by_name(gid, tname)
            eid_m = re.search(r"(?:关系|边)\s*(?:id|ID)?\s*[:：=]?\s*(\d+)", t)
            eid = int(eid_m.group(1)) if eid_m else 0
            if not eid:
                e = storage.one("SELECT id FROM tb_graph_edge WHERE graph_id=? AND source_id=? AND target_id=? "
                                "AND (?='' OR rel_type=?) ORDER BY id LIMIT 1",
                                (gid, sid, tid, rel or "", rel or ""))
                eid = e["id"] if e else 0
            cy = "MATCH (a:%s)-[r:%s]->(b:%s) WHERE id(a)=%d AND id(b)=%d DELETE r" % (
                label, rel or "related_to", label, sid, tid)
            sq = "DELETE FROM tb_graph_edge WHERE graph_id=%d AND id=%d" % (gid, eid)
            return self._cmd_result("delete_edge", cy, sq,
                "将删除关系%s（id=%d）" % (("「%s」" % rel) if rel else "", eid),
                {"id": eid, "source_id": sid, "target_id": tid, "rel_type": rel}, intent, is_neo)

        # ---------- 查询 ----------
        if re.search(r"查询|查找|搜索|列出|显示|有哪些|看一下", t):
            kw = self._pick(t, [
                r"(?:查询|查找|搜索|列出|显示|看一下)\s*(?:所有|全部)?\s*([^，,。；;]+)",
            ])
            cy = ("MATCH (n:%s) WHERE n.name CONTAINS %s RETURN n LIMIT 10" % (label, self._cy_str(kw))
                  if kw else "MATCH (n:%s) RETURN n LIMIT 10" % label)
            sq = ("SELECT id, name, entity_id, props FROM tb_graph_node WHERE graph_id=%d "
                  "AND name LIKE %s LIMIT 10" % (gid, self._sql_str("%" + kw + "%")))
            return self._cmd_result("query", cy, sq,
                "将按关键词「%s」检索节点（只读，不产生写入）" % (kw or "全部"),
                {"keyword": kw}, intent, is_neo)

        # ---------- 未识别 ----------
        return self._cmd_result("unknown", "", "",
            "未识别该自然语言意图。示例：新增节点 张三 类型 员工 / 删除节点 张三 / "
            "新增关系 张三 到 研发部 的 works_in / 查询 员工",
            {}, intent, is_neo, supported=False)

    @staticmethod
    def _assert_safe(stmt):
        """执行前安全网关：拦截 DDL/全表删除/多语句，删除必须带 WHERE"""
        s = re.sub(r"/\*[\s\S]*?\*/", " ", stmt or "")
        s = re.sub(r"//[^\n]*", " ", s)
        up = s.upper()
        if re.search(r"\b(DROP|TRUNCATE|ALTER\s+TABLE|CREATE\s+TABLE|GRANT|REVOKE)\b|\bCALL\s+DB\.", up):
            raise HTTPException(400, "命令包含危险语句（DDL / 权限变更 / db 过程），已拒绝执行")
        if re.search(r"\b(DELETE|DETACH\s+DELETE)\b", up) and "WHERE" not in up:
            raise HTTPException(400, "删除语句必须带 WHERE 条件，已拒绝执行")
        if len([x for x in re.split(r";", s) if x.strip()]) > 1:
            raise HTTPException(400, "一次只允许执行一条语句，已拒绝执行")

    def _execute_structured(self, gid, g, ctype, params):
        """PG 模式：AI 命令走既有节点/边 CRUD（内部已 save_version 记审计）"""
        p = params or {}
        if ctype == "create_node":
            d = NodeIn(entity_id=int(p.get("entity_id") or 0), name=str(p.get("name") or "新节点"),
                       props=json.dumps(p.get("props") or {}, ensure_ascii=False))
            r = self.node_create(gid, d)
            return {"executed": True, "simulated": False, "backend": "postgresql",
                    "summary": "已新增节点「%s」" % d.name, "data": r}
        if ctype == "update_node":
            nid = int(p.get("id") or 0)
            old = storage.one("SELECT * FROM tb_graph_node WHERE graph_id=? AND id=?", (gid, nid))
            if not old:
                raise HTTPException(404, "节点不存在")
            name = str(p.get("name") or old["name"])
            eid = int(p.get("entity_id") or old.get("entity_id") or 0)
            props = p.get("props")
            if props is None:
                try:
                    props = json.loads(old.get("props") or "{}")
                except Exception:
                    props = {}
            r = self.node_update(gid, nid, NodeIn(
                entity_id=eid, name=name, props=json.dumps(props, ensure_ascii=False)))
            return {"executed": True, "simulated": False, "backend": "postgresql",
                    "summary": "已更新节点「%s」" % name, "data": r}
        if ctype == "delete_node":
            self.node_delete(gid, int(p.get("id") or 0))
            return {"executed": True, "simulated": False, "backend": "postgresql",
                    "summary": "已删除节点 #%d" % int(p.get("id") or 0)}
        if ctype == "create_edge":
            d = EdgeIn(source_id=int(p.get("source_id") or 0), target_id=int(p.get("target_id") or 0),
                       rel_type=str(p.get("rel_type") or "关联"),
                       props=json.dumps(p.get("props") or {}, ensure_ascii=False))
            r = self.edge_create(gid, d)
            return {"executed": True, "simulated": False, "backend": "postgresql",
                    "summary": "已新增关系「%s」" % d.rel_type, "data": r}
        if ctype == "delete_edge":
            self.edge_delete(gid, int(p.get("id") or 0))
            return {"executed": True, "simulated": False, "backend": "postgresql",
                    "summary": "已删除关系 #%d" % int(p.get("id") or 0)}
        if ctype == "query":
            return {"executed": False, "simulated": False, "backend": "postgresql",
                    "summary": "AI 解析为只读查询，未产生写入",
                    "data": self.graph_query(gid, str(p.get("keyword") or ""))}
        raise HTTPException(400, "不支持的命令类型：" + ctype)

    def execute(self, gid, b):
        """预览确认后执行：安全网关 + 写守卫 + 版本快照 + 命令审计"""
        g = self._require_editable(gid)
        if not b.confirmed:
            raise HTTPException(400, "请先确认执行（confirmed=true）")
        stmt = (b.command or "").strip()
        if not stmt:
            raise HTTPException(400, "待执行语句不能为空")
        self._assert_safe(stmt)
        source = (b.source or "manual").lower()
        ctype = (b.command_type or "").strip()
        params = b.params or {}
        is_neo = g["db_type"] == "neo4j"

        if source == "ai" and ctype and ctype != "unknown":
            if is_neo:
                j = storage.neo4j_exec(self._gcfg(g), stmt, params or None)
                data = j.get("results") or []
                rows = (data[0].get("data", []) if data else [])
                result = {"executed": True, "simulated": False, "backend": "neo4j",
                          "summary": "Neo4j 命令已执行，返回 %d 行" % len(rows), "rows": len(rows)}
                storage.save_version(gid, "execute_ai", "%s：%s" % (ctype, stmt[:80]))
            else:
                # 结构化 CRUD 内部已 save_version
                result = self._execute_structured(gid, g, ctype, params)
        else:
            if is_neo:
                j = storage.neo4j_exec(self._gcfg(g), stmt)
                data = j.get("results") or []
                rows = (data[0].get("data", []) if data else [])
                result = {"executed": True, "simulated": False, "backend": "neo4j",
                          "summary": "Cypher 已执行，返回 %d 行" % len(rows), "rows": len(rows)}
            else:
                result = {"executed": False, "simulated": True, "backend": "postgresql",
                          "summary": "PostgreSQL 模式仅模拟执行，未真实写入",
                          "note": "写入请使用编辑模式或 AI 命令（结构化 CRUD）"}
            storage.save_version(gid, "execute_manual", "手动语句（%s）" % ("Neo4j" if is_neo else "PG 模拟"))

        result["command_type"] = ctype or "execute_raw"
        result["source"] = source
        storage.command_audit(gid, source, ctype or "execute_raw", stmt, params, result)
        return result

    def command_audit_list(self, gid, limit=100):
        self._get_graph(gid)
        return storage.command_audit_list(gid, limit)
