# -*- coding: utf-8 -*-
"""轻量内存任务表

给"抓取法规 / 批量入库"这类几分钟级的长任务用：接口立即返回 taskId，
实际工作放到守护线程里跑，前端轮询进度，避免请求线程被同步网络 IO 占住。
任务只存在内存里，进程重启即丢；保留 1 小时供前端取结果。
"""
import threading
import time
import uuid

_LOCK = threading.Lock()
_TASKS = {}
_KEEP_SECONDS = 3600


def _prune_locked():
    now = time.time()
    for tid in [k for k, v in _TASKS.items() if now - v["updatedAt"] > _KEEP_SECONDS]:
        _TASKS.pop(tid, None)


def create(kind: str, total: int = 0, stage: str = "准备中") -> str:
    tid = uuid.uuid4().hex[:12]
    now = time.time()
    with _LOCK:
        _prune_locked()
        _TASKS[tid] = {
            "id": tid, "kind": kind, "status": "running", "stage": stage,
            "total": total, "done": 0, "label": "", "result": None,
            "error": "", "startedAt": now, "updatedAt": now,
        }
    return tid


def update(tid: str, **kw):
    with _LOCK:
        t = _TASKS.get(tid)
        if not t:
            return
        t.update(kw)
        t["updatedAt"] = time.time()


def finish(tid: str, result=None, error: str = ""):
    with _LOCK:
        t = _TASKS.get(tid)
        if not t:
            return
        t["status"] = "failed" if error else "done"
        t["result"] = result
        t["error"] = error
        if not error:
            t["done"] = t.get("total") or t.get("done")
            t["stage"] = "完成"
        else:
            t["stage"] = "失败"
        t["updatedAt"] = time.time()


def get(tid: str):
    with _LOCK:
        t = _TASKS.get(tid)
        if not t:
            return None
        out = dict(t)
    if out.get("status") == "running":
        out["elapsed"] = round(time.time() - out["startedAt"], 1)
    return out


def run_async(kind: str, fn, total: int = 0, stage: str = "运行中") -> str:
    """fn(tid) 在后台线程执行；异常会记录到任务表而不是抛给调用方"""
    tid = create(kind, total, stage)

    def _run():
        try:
            finish(tid, result=fn(tid))
        except Exception as e:  # noqa: BLE001 任务边界需要兜住所有异常
            finish(tid, error="%s: %s" % (type(e).__name__, e))

    threading.Thread(target=_run, name="kb-task-" + tid, daemon=True).start()
    return tid
