# -*- coding: utf-8 -*-
"""OCR 接口层（controller）：路由定义，业务委托 service（create_routers 工厂，风格同 infer）"""
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config.settings import settings


class TextPayload(BaseModel):
    text: str


class BlockPayload(BaseModel):
    text: str | None = None
    conf: float | None = Field(default=None, ge=0, le=1)


class StatusPayload(BaseModel):
    status: str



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

    @router.get("/api/ocr/engines")
    async def engines():
        return {"code": 0, "data": service.detect_engines()}

    @router.post("/api/ocr/recognize")
    async def recognize(file: UploadFile = File(...), engine: str = Form("auto"),
                        prompt: str = Form(settings.default_prompt)):
        raw = await file.read()
        if not raw:
            raise HTTPException(400, "文件为空")
        try:
            data = service.recognize(file.filename or "image", raw, engine, prompt)
        except Exception as e:
            raise HTTPException(500, f"识别失败：{str(e)[:200]}")
        return {"code": 0, "data": data}

    @router.get("/api/ocr/tasks")
    async def tasks(limit: int = 50, q: str = "", status: str = ""):
        return {"code": 0, "data": service.list_tasks(limit, q, status)}

    @router.get("/api/ocr/tasks/{tid}/image")
    async def task_image(tid: int):
        path = service.get_task_image_path(tid)
        if not path:
            raise HTTPException(404, "图片不存在")
        return FileResponse(path)

    @router.get("/api/ocr/tasks/{tid}")
    async def task_detail(tid: int):
        t = service.get_task(tid)
        if not t:
            raise HTTPException(404, "任务不存在")
        return {"code": 0, "data": t}

    @router.put("/api/ocr/tasks/{tid}/text")
    async def task_text(tid: int, body: TextPayload):
        if not service.update_text(tid, body.text):
            raise HTTPException(404, "任务不存在")
        return {"code": 0, "data": {"tid": tid, "text": body.text}}

    @router.put("/api/ocr/tasks/{tid}/blocks/{bid}")
    async def task_block(tid: int, bid: int, body: BlockPayload):
        block = service.update_block(tid, bid, body.text, body.conf)
        if not block:
            raise HTTPException(404, "任务或文本块不存在")
        return {"code": 0, "data": block}

    @router.put("/api/ocr/tasks/{tid}/status")
    async def task_status(tid: int, body: StatusPayload):
        status = (body.status or "").strip().lower()
        if not status:
            raise HTTPException(400, "status 不能为空")
        if not service.update_status(tid, status):
            raise HTTPException(404, "任务不存在")
        return {"code": 0, "data": {"tid": tid, "status": status}}

    @router.delete("/api/ocr/tasks/{tid}")
    async def task_delete(tid: int):
        service.delete_task(tid)
        return {"code": 0, "data": "deleted"}

    return _mount_v2_alias(router, "/api/ocr")
