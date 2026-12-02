# -*- coding: utf-8 -*-
"""图谱接口层（controller）：路由定义，业务委托 service（create_routers 工厂，风格同 infer）"""
from fastapi import APIRouter, HTTPException, Query

from app.dto.graph_dto import (
    AiCommandIn, EdgeIn, EntityIn, ExecuteIn, GraphIn, NodeIn, QueryIn, SceneIn, SpaceIn, VersionIn,
)



def _mount_v2_alias(router, base):
    """把 router 内 base 前缀的全部路由挂一份 /v2 别名（v2 优先注册，避免 {id} 吞掉 v2 段）"""
    v2 = APIRouter()
    for r in router.routes:
        p = getattr(r, "path", "")
        if p.startswith(base + "/"):
            vp = base + "/v2" + p[len(base):]
        elif p == base:
            vp = base + "/v2"
        else:
            continue
        v2.add_api_route(vp, r.endpoint, methods=r.methods, name=(r.name or "route") + "_v2", include_in_schema=False)
    out = APIRouter()
    out.include_router(v2)
    out.include_router(router)
    return out

def create_routers(service):
    router = APIRouter()

    # ===== 图谱空间（必须在 /api/graphs/{gid} 模板之前注册） =====
    @router.get("/api/graphs/spaces")
    async def space_list():
        return {"code": 0, "data": service.space_list()}

    @router.post("/api/graphs/spaces")
    async def space_create(b: SpaceIn):
        return {"code": 0, "data": service.space_create(b)}

    @router.delete("/api/graphs/spaces/{sid}")
    async def space_delete(sid: int):
        service.space_delete(sid)
        return {"code": 0, "data": "deleted"}

    # ===== 图谱（数据库概念） =====
    @router.get("/api/graphs")
    async def graph_list():
        return {"code": 0, "data": service.graph_list()}

    @router.get("/api/graphs/audit")
    async def audit_list(gid: int = 0, limit: int = 200):
        return {"code": 0, "data": service.audit_list(gid or None, limit)}

    @router.post("/api/graphs")
    async def graph_create(b: GraphIn):
        return {"code": 0, "data": service.graph_create(b)}

    @router.put("/api/graphs/{gid}")
    async def graph_update(gid: int, b: GraphIn):
        return {"code": 0, "data": service.graph_update(gid, b)}

    @router.delete("/api/graphs/{gid}")
    async def graph_delete(gid: int):
        service.graph_delete(gid)
        return {"code": 0, "data": "deleted"}

    # ===== 实体类型 =====
    @router.get("/api/graphs/{gid}/entities")
    async def entity_list(gid: int):
        return {"code": 0, "data": service.entity_list(gid)}

    @router.post("/api/graphs/{gid}/entities")
    async def entity_create(gid: int, b: EntityIn):
        return {"code": 0, "data": service.entity_create(gid, b)}

    @router.put("/api/graphs/{gid}/entities/{eid}")
    async def entity_update(gid: int, eid: int, b: EntityIn):
        return {"code": 0, "data": service.entity_update(gid, eid, b)}

    @router.delete("/api/graphs/{gid}/entities/{eid}")
    async def entity_delete(gid: int, eid: int):
        service.entity_delete(gid, eid)
        return {"code": 0, "data": "deleted"}

    # ===== 实体类展示模型 / 数据节点关系浏览器（v2 别名自动暴露） =====
    @router.get("/api/graphs/{gid}/entity-model")
    async def entity_model(gid: int):
        return {"code": 0, "data": service.entity_model(gid)}

    @router.get("/api/graphs/{gid}/data-browser")
    async def data_browser(gid: int, type: str = "", q: str = "", rel: str = "", status: str = "",
                          page: int = 1, size: int = 20):
        return {"code": 0, "data": service.data_browser(gid, type, q, rel, status, page, size)}

    # ===== 节点 & 属性 =====
    @router.get("/api/graphs/{gid}/nodes")
    async def node_list(gid: int):
        return {"code": 0, "data": service.node_list(gid)}

    @router.post("/api/graphs/{gid}/nodes")
    async def node_create(gid: int, b: NodeIn):
        return {"code": 0, "data": service.node_create(gid, b)}

    @router.put("/api/graphs/{gid}/nodes/{nid}")
    async def node_update(gid: int, nid: int, b: NodeIn):
        return {"code": 0, "data": service.node_update(gid, nid, b)}

    @router.delete("/api/graphs/{gid}/nodes/{nid}")
    async def node_delete(gid: int, nid: int):
        service.node_delete(gid, nid)
        return {"code": 0, "data": "deleted"}

    # ===== 关系边 =====
    @router.get("/api/graphs/{gid}/edges")
    async def edge_list(gid: int):
        return {"code": 0, "data": service.edge_list(gid)}

    @router.post("/api/graphs/{gid}/edges")
    async def edge_create(gid: int, b: EdgeIn):
        return {"code": 0, "data": service.edge_create(gid, b)}

    @router.put("/api/graphs/{gid}/edges/{eid}")
    async def edge_update(gid: int, eid: int, b: EdgeIn):
        return {"code": 0, "data": service.edge_update(gid, eid, b)}

    @router.delete("/api/graphs/{gid}/edges/{eid}")
    async def edge_delete(gid: int, eid: int):
        service.edge_delete(gid, eid)
        return {"code": 0, "data": "deleted"}

    # ===== 邻域（支持多起点节点 + 1~7 级） =====
    @router.get("/api/graphs/{gid}/neighborhood")
    async def neighborhood(gid: int, nid: int = 0, nids: str = "", depth: int = 1):
        ids = [int(x) for x in nids.split(",") if x.strip().isdigit()]
        if nid:
            ids.append(nid)
        if not ids:
            raise HTTPException(400, "请至少选择一个查询节点")
        if depth < 1 or depth > 7:
            raise HTTPException(400, "层数仅支持 1~7 级")
        return {"code": 0, "data": service.neighborhood(gid, ids, depth)}

    # ===== 版本 =====
    @router.get("/api/graphs/{gid}/versions")
    async def version_list(gid: int):
        return {"code": 0, "data": service.version_list(gid)}

    @router.get("/api/graphs/{gid}/versions/{no}")
    async def version_detail(gid: int, no: int):
        return {"code": 0, "data": service.version_detail(gid, no)}

    @router.post("/api/graphs/{gid}/versions/{no}/restore")
    async def version_restore(gid: int, no: int):
        service.version_restore(gid, no)
        return {"code": 0, "data": "restored"}

    # ===== V2 工作台：场景（保存 / 加载 / 删除） =====
    @router.get("/api/graphs/{gid}/scenes")
    async def scene_list(gid: int):
        return {"code": 0, "data": service.scene_list(gid)}

    @router.post("/api/graphs/{gid}/scenes")
    async def scene_create(gid: int, b: SceneIn):
        return {"code": 0, "data": service.scene_create(gid, b)}

    @router.delete("/api/graphs/{gid}/scenes/{sid}")
    async def scene_delete(gid: int, sid: int):
        service.scene_delete(gid, sid)
        return {"code": 0, "data": "deleted"}

    # ===== V2 工作台：图分析（最短路径 / 邻居展开 / 统计） =====
    @router.get("/api/graphs/{gid}/shortest-path")
    async def shortest_path(gid: int,
                            source: int = Query(0, alias="from"),
                            target: int = Query(0, alias="to")):
        if not source or not target:
            raise HTTPException(400, "请提供 from 与 to 节点 ID")
        return {"code": 0, "data": service.shortest_path(gid, source, target)}

    @router.get("/api/graphs/{gid}/nodes/{nid}/neighbors")
    async def node_neighbors(gid: int, nid: int, depth: int = 1):
        return {"code": 0, "data": service.neighbors(gid, nid, depth)}

    @router.get("/api/graphs/{gid}/stats")
    async def graph_stats(gid: int):
        return {"code": 0, "data": service.graph_stats(gid)}

    # ===== V2 工作台：查询 / 导出 =====
    @router.post("/api/graphs/{gid}/query")
    async def graph_query(gid: int, b: QueryIn):
        return {"code": 0, "data": service.graph_query(gid, b.cypher)}

    @router.get("/api/graphs/{gid}/export")
    async def graph_export(gid: int, node_ids: str = ""):
        return {"code": 0, "data": service.graph_export(gid, node_ids)}

    # ===== V2 工作台：AI 命令生成 / 预览确认执行 / 审计 =====
    @router.post("/api/graphs/{gid}/ai-command")
    async def graph_ai_command(gid: int, b: AiCommandIn):
        return {"code": 0, "data": service.ai_command(gid, b)}

    @router.post("/api/graphs/{gid}/execute")
    async def graph_execute(gid: int, b: ExecuteIn):
        return {"code": 0, "data": service.execute(gid, b)}

    @router.get("/api/graphs/{gid}/command-audit")
    async def graph_command_audit(gid: int, limit: int = 100):
        return {"code": 0, "data": service.command_audit_list(gid, limit)}

    return _mount_v2_alias(router, "/api/graphs")
