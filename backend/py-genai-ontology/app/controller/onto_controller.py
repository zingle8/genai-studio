# -*- coding: utf-8 -*-
"""本体知识服务接口层（迁移自 app/main.py 路由）

全部路由返回 {"code": 0, "data": ...}；业务逻辑委托 service 层。
"""
from fastapi import APIRouter, HTTPException, Request

from app.dto.onto_dto import (AiAnalyzeIn, AiAssembleIn, AiBlueprintIn, AiCommandIn, AiDocAnalyzeIn,
                              ClassIn,
                              ConstraintIn, DefsIn, EventDefIn, EventIn, ExecuteIn, ImportIn,
                              IndividualIn, MapIn, OntoIn, OntoQueryIn, PropIn, ReasonIn, RelIn,
                              RuleIn, SpaceIn, StagesIn, StateTransitionIn, TimelineIn,
                              VersionCommitIn)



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

def create_routers(service) -> APIRouter:
    router = APIRouter()

    # ========== 审计日志（先于 /api/onto/{oid} 模板注册） ==========
    @router.get("/api/onto/audit")
    async def audit_list(oid: int = 0, limit: int = 200):
        return {"code": 0, "data": service.audit_list(oid or None, limit)}

    # ========== 维度表（领域分类 / 枚举，先于 /api/onto/{oid} 模板注册） ==========
    @router.get("/api/onto/dims")
    async def list_dims(enabled_only: int = 1):
        return {"code": 0, "data": service.dim_list(bool(enabled_only))}

    @router.get("/api/onto/dims/{domain}")
    async def list_dim_items(domain: str, enabled_only: int = 1):
        return {"code": 0, "data": service.dim_items(domain, bool(enabled_only))}

    # ========== 本体空间（先于 /api/onto/{oid} 模板注册） ==========
    @router.get("/api/onto/spaces")
    async def list_space():
        return {"code": 0, "data": service.space_list()}

    @router.post("/api/onto/spaces")
    async def create_space(body: SpaceIn):
        return {"code": 0, "data": service.space_create(body)}

    @router.delete("/api/onto/spaces/{sid}")
    async def delete_space(sid: int):
        service.space_delete(sid)
        return {"code": 0}

    # ========== 本体 CRUD ==========
    @router.get("/api/onto/ontologies")
    async def list_onto():
        return {"code": 0, "data": service.onto_list()}

    @router.post("/api/onto/ontologies")
    async def create_onto(body: OntoIn):
        return {"code": 0, "data": service.onto_create(body)}

    @router.put("/api/onto/ontologies/{oid}")
    async def update_onto(oid: int, body: OntoIn):
        service.onto_update(oid, body)
        return {"code": 0}

    @router.delete("/api/onto/ontologies/{oid}")
    async def delete_onto(oid: int):
        service.onto_delete(oid)
        return {"code": 0}

    @router.post("/api/onto/ontologies/{oid}/reset")
    async def reset_onto(oid: int):
        """清空该本体的全部要素（保留本体与版本快照），用于重新开始配置。"""
        return {"code": 0, "data": service.onto_reset(oid)}

    # ========== DTS 金融交易本体（9+2 要素 + 7 阶段） ==========
    @router.get("/api/onto/dts/stats")
    async def dts_stats():
        from app.service import dts_ontology_service as dts
        return {"code": 0, "data": dts.stats()}

    @router.post("/api/onto/dts/seed")
    async def dts_seed():
        """幂等创建/重建 dts金融交易 本体空间、本体与 OntoV2 9+2 要素。"""
        from app.service import dts_ontology_service as dts
        return {"code": 0, "data": dts.seed()}

    # ========== OWL 架构检查 + Foundry 风格元模型 ==========
    @router.get("/api/onto/owl/{oid}/check")
    async def owl_check(oid: int):
        from app.common.owl_architecture_checker import check as owl_checker
        return {"code": 0, "data": owl_checker(oid, persist=True)}

    @router.get("/api/onto/owl/{oid}/report")
    async def owl_report(oid: int):
        from app.common.owl_architecture_checker import latest
        return {"code": 0, "data": latest(oid)}

    @router.get("/api/onto/foundry/{oid}/model")
    async def foundry_model(oid: int):
        from app.service import foundry_service
        m = foundry_service.model(oid)
        m.pop("_objectNames", None); m.pop("_propByObj", None)
        return {"code": 0, "data": m}

    @router.post("/api/onto/foundry/{oid}/seed")
    async def foundry_seed(oid: int, body: dict = {}):
        from app.service import foundry_service
        return {"code": 0, "data": foundry_service.seed_from_ontology(
            oid, object_map=body.get("objectMap"), pk_map=body.get("pkMap"),
            action_specs=body.get("actions"), lineage_specs=body.get("lineage"),
            source_tables=body.get("sourceTables"), comment=body.get("comment", ""))}

    @router.get("/api/onto/foundry/{oid}/check")
    async def foundry_check(oid: int):
        from app.service import foundry_service
        return {"code": 0, "data": foundry_service.check(oid)}

    @router.get("/api/onto/{oid}/full")
    async def onto_full(oid: int, limit: int = 0, q: str = ""):
        """本体详情：limit>0 时按窗口返回（V2 工作台默认渐进加载）。"""
        return {"code": 0, "data": service.onto_full(oid, limit, q)}

    # ========== 类 / 关系规则 / 映射 CRUD ==========
    @router.post("/api/onto/classes")
    async def add_class(body: ClassIn):
        service.class_add(body)
        return {"code": 0}

    @router.put("/api/onto/classes/{cid}")
    async def update_class(cid: int, body: ClassIn):
        service.class_update(cid, body)
        return {"code": 0}

    @router.delete("/api/onto/classes/{cid}")
    async def del_class(cid: int):
        service.class_delete(cid)
        return {"code": 0}

    @router.post("/api/onto/rels")
    async def add_rel(body: RelIn):
        service.rel_add(body)
        return {"code": 0}

    @router.put("/api/onto/rels/{rid}")
    async def update_rel(rid: int, body: RelIn):
        service.rel_update(rid, body)
        return {"code": 0}

    @router.delete("/api/onto/rels/{rid}")
    async def del_rel(rid: int):
        service.rel_delete(rid)
        return {"code": 0}

    @router.post("/api/onto/mappings")
    async def add_map(body: MapIn):
        service.map_add(body)
        return {"code": 0}

    @router.delete("/api/onto/mappings/{mid}")
    async def del_map(mid: int):
        service.map_delete(mid)
        return {"code": 0}

    # ========== 导入 / 导出 / 一致性检查（Turtle 与 YAML 双格式） ==========
    @router.post("/api/onto/import")
    async def import_onto(body: ImportIn):
        return {"code": 0, "data": service.import_onto(body)}

    @router.get("/api/onto/{oid}/export")
    async def export_onto(oid: int, format: str = "ttl"):
        return {"code": 0, "data": service.export_onto(oid, format)}

    @router.get("/api/onto/{oid}/check")
    async def check(oid: int):
        return {"code": 0, "data": service.check(oid)}

    # ========== 版本快照 ==========
    @router.get("/api/onto/{oid}/versions")
    async def version_list(oid: int):
        return {"code": 0, "data": service.version_list(oid)}

    @router.get("/api/onto/{oid}/versions/{no}")
    async def version_detail(oid: int, no: int):
        return {"code": 0, "data": service.version_detail(oid, no)}

    @router.post("/api/onto/{oid}/versions/{no}/restore")
    async def version_restore(oid: int, no: int):
        return {"code": 0, "data": service.version_restore(oid, no)}

    # ========== 跨模块图谱（本体创建，来源 ontology；知识图谱侧只读展示） ==========
    @router.get("/api/onto/graph-spaces")
    async def graph_spaces():
        return {"code": 0, "data": service.graph_spaces()}

    @router.post("/api/onto/graphs")
    async def graph_create(body: dict):
        return {"code": 0, "data": service.graph_create(body)}

    # ========== 数据源与图数据 ==========
    @router.get("/api/onto/datasources")
    async def datasources():
        return {"code": 0, "data": service.datasources()}

    @router.post("/api/onto/datasources")
    async def add_datasource(body: dict):
        service.datasource_add(body)
        return {"code": 0}

    @router.get("/api/onto/graph-data")
    async def graph_data(ds: int = 1, limit: int = 0, q: str = "", type: str = ""):
        """图数据窗口查询：limit>0 时只返回窗口并带 totals。"""
        return {"code": 0, "data": service.graph_data(ds, limit, q, type)}

    @router.get("/api/onto/{oid}/view-graph")
    async def view_graph(oid: int, ds: int = 1, limit: int = 0, q: str = "", type: str = ""):
        """本体投影图数据窗口查询。"""
        return {"code": 0, "data": service.view_graph(oid, ds, limit, q, type)}

    @router.put("/api/onto/graph-nodes/{nid}")
    async def graph_node_update(nid: int, body: dict):
        """修改数据节点属性（本体图谱创建的图）：合并 props，写图版本与审计。"""
        return {"code": 0, "data": service.update_graph_node(
            body.get("ds"), nid, body.get("props") or {}, body.get("name") or "")}

    # ========== 数据关系视图：统计 / 邻域（v2 别名自动挂载） ==========
    @router.get("/api/onto/{oid}/data-stats")
    async def data_stats(oid: int, ds: int = 1, view: int = 0):
        return {"code": 0, "data": service.data_stats(oid, ds, bool(view))}

    @router.get("/api/onto/{oid}/neighbors")
    async def data_neighbors(oid: int, ds: int = 1, node_id: str = "", depth: int = 1, view: int = 0):
        return {"code": 0, "data": service.neighbors(oid, ds, node_id, depth, bool(view))}

    # ========== V2 本体工作台：推理控制台 ==========
    @router.post("/api/onto/reason")
    async def reason(body: ReasonIn):
        return {"code": 0, "data": service.onto_reason(body)}

    # ========== 全模态检索与分析中心（8 类要素 / 5 种方式 / 双数据源 / 报告） ==========
    @router.post("/api/onto/query")
    async def onto_query(body: OntoQueryIn, request: Request):
        from app.service import onto_search_service
        return {"code": 0, "data": await onto_search_service.search(
            body,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    # ========== AI 命令生成 / 预览执行 ==========
    @router.post("/api/onto/ai-command")
    def ai_command(body: AiCommandIn, request: Request):
        return {"code": 0, "data": service.ai_command(
            body,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    # ========== 文本分析（建模流水线步骤 0）：文档 → 本体 YAML ==========
    @router.get("/api/onto/doc-prompt")
    def get_doc_prompt():
        return {"code": 0, "data": service.get_doc_prompt()}

    @router.post("/api/onto/ai-doc-analyze")
    def ai_doc_analyze(body: AiDocAnalyzeIn, request: Request):
        return {"code": 0, "data": service.ai_doc_analyze(
            body,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    # ========== 阶段 AI 分析生成（只生成预览，不落库阶段内容） ==========
    @router.post("/api/onto/ai-analyze")
    def ai_analyze(body: AiAnalyzeIn, request: Request):
        return {"code": 0, "data": service.ai_analyze(
            body,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    # ========== 阶段 1 AI 架构师：蓝图 / 装配 / 逆向分析 ==========
    @router.post("/api/onto/{oid}/ai-blueprint")
    def ai_blueprint(oid: int, body: AiBlueprintIn, request: Request):
        return {"code": 0, "data": service.ai_blueprint(
            oid, body,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    @router.post("/api/onto/{oid}/ai-reverse-analyze")
    def ai_reverse_analyze(oid: int, request: Request):
        return {"code": 0, "data": service.ai_reverse_analyze(
            oid,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    @router.post("/api/onto/{oid}/ai-class-suggest")
    def ai_class_suggest(oid: int, body: dict, request: Request):
        return {"code": 0, "data": service.ai_class_suggest(
            oid, body,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    @router.post("/api/onto/{oid}/ai-class-fields")
    def ai_class_fields(oid: int, body: dict, request: Request):
        return {"code": 0, "data": service.ai_class_fields(
            oid, body,
            api_key=request.headers.get("x-genai-api-key", ""),
            llm_model=request.headers.get("x-genai-llm-model", ""),
        )}

    @router.post("/api/onto/{oid}/ai-assemble")
    async def ai_assemble(oid: int, body: AiAssembleIn):
        return {"code": 0, "data": service.ai_assemble(oid, body)}

    @router.post("/api/onto/{oid}/execute")
    async def execute_command(oid: int, body: ExecuteIn):
        return {"code": 0, "data": service.execute(oid, body)}

    # ========== 阶段定义 / 组成要素定义 ==========
    @router.get("/api/onto/{oid}/stages")
    async def stages_list(oid: int):
        return {"code": 0, "data": service.stage_list(oid)}

    @router.post("/api/onto/{oid}/stages")
    async def stages_save(oid: int, body: StagesIn):
        return {"code": 0, "data": service.stage_save(oid, body)}

    @router.get("/api/onto/{oid}/stages/overview")
    async def stages_overview(oid: int):
        return {"code": 0, "data": service.stage_overview(oid)}

    @router.post("/api/onto/{oid}/stages/{key}/gate")
    async def stage_gate(oid: int, key: str):
        return {"code": 0, "data": service.stage_gate(oid, key)}

    @router.post("/api/onto/{oid}/stages/{key}/apply")
    async def stage_apply(oid: int, key: str):
        return {"code": 0, "data": service.stage_apply(oid, key)}

    # ========== 阶段 2：独立数据属性 / 状态迁移 / 事件定义 ==========
    @router.get("/api/onto/{oid}/props")
    async def props_list(oid: int, class_name: str = ""):
        return {"code": 0, "data": service.prop_list(oid, class_name)}

    @router.post("/api/onto/{oid}/props")
    async def props_add(oid: int, body: PropIn):
        return {"code": 0, "data": service.prop_add(oid, body)}

    @router.put("/api/onto/{oid}/props/{pid}")
    async def props_update(oid: int, pid: int, body: PropIn):
        return {"code": 0, "data": service.prop_update(oid, pid, body)}

    @router.delete("/api/onto/{oid}/props/{pid}")
    async def props_delete(oid: int, pid: int):
        return {"code": 0, "data": service.prop_delete(oid, pid)}

    @router.get("/api/onto/{oid}/state-transitions")
    async def state_list(oid: int, class_name: str = ""):
        return {"code": 0, "data": service.state_list(oid, class_name)}

    @router.post("/api/onto/{oid}/state-transitions")
    async def state_add(oid: int, body: StateTransitionIn):
        return {"code": 0, "data": service.state_add(oid, body)}

    @router.delete("/api/onto/{oid}/state-transitions/{sid}")
    async def state_delete(oid: int, sid: int):
        return {"code": 0, "data": service.state_delete(oid, sid)}

    @router.get("/api/onto/{oid}/event-defs")
    async def event_defs_list(oid: int):
        return {"code": 0, "data": service.event_def_list(oid)}

    @router.post("/api/onto/{oid}/event-defs")
    async def event_defs_add(oid: int, body: EventDefIn):
        return {"code": 0, "data": service.event_def_add(oid, body)}

    @router.put("/api/onto/{oid}/event-defs/{eid}")
    async def event_defs_update(oid: int, eid: int, body: EventDefIn):
        return {"code": 0, "data": service.event_def_update(oid, eid, body)}

    @router.delete("/api/onto/{oid}/event-defs/{eid}")
    async def event_defs_delete(oid: int, eid: int):
        return {"code": 0, "data": service.event_def_delete(oid, eid)}

    @router.get("/api/onto/{oid}/defs")
    async def defs_list(oid: int):
        return {"code": 0, "data": service.def_list(oid)}

    @router.put("/api/onto/{oid}/defs")
    async def defs_save(oid: int, body: DefsIn):
        return {"code": 0, "data": service.def_save(oid, body)}

    # ========== SHACL 依赖约束 ==========
    @router.get("/api/onto/{oid}/constraints")
    async def constraints_list(oid: int, limit: int = 500):
        return {"code": 0, "data": service.constraint_list(oid, limit)}

    @router.post("/api/onto/{oid}/constraints")
    async def constraints_add(oid: int, body: ConstraintIn):
        return {"code": 0, "data": service.constraint_add(oid, body)}

    @router.post("/api/onto/{oid}/constraints/validate")
    async def constraints_validate(oid: int):
        return {"code": 0, "data": service.constraint_validate(oid)}

    @router.put("/api/onto/constraints/{cid}")
    async def constraints_update(cid: int, body: ConstraintIn):
        oid = body.ontologyId
        if not oid:
            raise HTTPException(400, "更新约束需提供 ontologyId")
        return {"code": 0, "data": service.constraint_update(oid, cid, body)}

    @router.delete("/api/onto/constraints/{cid}")
    async def constraints_delete(cid: int, oid: int = 0):
        if not oid:
            raise HTTPException(400, "删除约束需提供 oid 查询参数")
        return {"code": 0, "data": service.constraint_delete(oid, cid)}

    # ========== SWRL 规则 ==========
    @router.get("/api/onto/{oid}/rules")
    async def rules_list(oid: int, limit: int = 500):
        return {"code": 0, "data": service.rule_list(oid, limit)}

    @router.post("/api/onto/{oid}/rules")
    async def rules_add(oid: int, body: RuleIn):
        return {"code": 0, "data": service.rule_add(oid, body)}

    @router.put("/api/onto/{oid}/rules/{rid}")
    async def rules_update(oid: int, rid: int, body: RuleIn):
        return {"code": 0, "data": service.rule_update(oid, rid, body)}

    @router.delete("/api/onto/{oid}/rules/{rid}")
    async def rules_delete(oid: int, rid: int):
        return {"code": 0, "data": service.rule_delete(oid, rid)}

    @router.post("/api/onto/{oid}/rules/{rid}/test")
    async def rules_test(oid: int, rid: int):
        return {"code": 0, "data": service.rule_test(oid, rid)}

    @router.post("/api/onto/{oid}/rules/check")
    async def rules_check(oid: int):
        return {"code": 0, "data": service.rule_check(oid)}

    # ========== 事件流 / 个体 / 时间 ==========
    @router.get("/api/onto/{oid}/events")
    async def events_list(oid: int, limit: int = 200):
        return {"code": 0, "data": service.event_list(oid, limit)}

    @router.post("/api/onto/{oid}/events")
    async def events_add(oid: int, body: EventIn):
        return {"code": 0, "data": service.event_add(oid, body)}

    @router.put("/api/onto/{oid}/events/{eid}")
    async def events_update(oid: int, eid: int, body: EventIn):
        return {"code": 0, "data": service.event_update(oid, eid, body)}

    @router.delete("/api/onto/{oid}/events/{eid}")
    async def events_delete(oid: int, eid: int):
        return {"code": 0, "data": service.event_delete(oid, eid)}

    @router.get("/api/onto/{oid}/individuals")
    async def individuals_list(oid: int, limit: int = 500):
        return {"code": 0, "data": service.individual_list(oid, limit)}

    @router.post("/api/onto/{oid}/individuals")
    async def individuals_add(oid: int, body: IndividualIn):
        return {"code": 0, "data": service.individual_add(oid, body)}

    @router.put("/api/onto/{oid}/individuals/{iid}")
    async def individuals_update(oid: int, iid: int, body: IndividualIn):
        return {"code": 0, "data": service.individual_update(oid, iid, body)}

    @router.delete("/api/onto/{oid}/individuals/{iid}")
    async def individuals_delete(oid: int, iid: int):
        return {"code": 0, "data": service.individual_delete(oid, iid)}

    @router.post("/api/onto/{oid}/individuals/check")
    async def individuals_check(oid: int):
        return {"code": 0, "data": service.individual_check(oid)}

    @router.get("/api/onto/{oid}/processes")
    async def processes_list(oid: int):
        """业务流程及其步骤（YAML 导入的 Process / ProcessStep）。"""
        return {"code": 0, "data": service.onto_processes(oid)}

    @router.get("/api/onto/{oid}/participation")
    async def participation(oid: int):
        """流程参与关系：参与者实体类 → 步骤（由步骤角色绑定派生，非类继承）。"""
        from app.service import onto_participation_service
        return {"code": 0, "data": onto_participation_service.build(oid)}

    @router.get("/api/onto/{oid}/timeline")
    async def timeline(oid: int, limit: int = 500):
        return {"code": 0, "data": service.timeline(oid, limit)}

    @router.post("/api/onto/{oid}/timeline")
    async def timeline_add(oid: int, body: TimelineIn):
        return {"code": 0, "data": service.timeline_add(oid, body)}

    @router.put("/api/onto/{oid}/timeline/{tid}")
    async def timeline_update(oid: int, tid: int, body: TimelineIn):
        return {"code": 0, "data": service.timeline_update(oid, tid, body)}

    @router.delete("/api/onto/{oid}/timeline/{tid}")
    async def timeline_delete(oid: int, tid: int):
        return {"code": 0, "data": service.timeline_delete(oid, tid)}

    # ========== 版本发布管道 ==========
    @router.post("/api/onto/{oid}/versions/commit")
    async def versions_commit(oid: int, body: VersionCommitIn):
        return {"code": 0, "data": service.version_commit(oid, body)}

    @router.post("/api/onto/{oid}/versions/{vid}/release")
    async def versions_release(oid: int, vid: str):
        return {"code": 0, "data": service.version_release(oid, vid)}

    @router.post("/api/onto/{oid}/versions/{vid}/rollback")
    async def versions_rollback(oid: int, vid: str):
        return {"code": 0, "data": service.version_rollback(oid, vid)}

    @router.get("/api/onto/{oid}/versions/{vid}/diff")
    async def versions_diff(oid: int, vid: str):
        return {"code": 0, "data": service.version_diff(oid, vid)}

    return _mount_v2_alias(router, "/api/onto")
