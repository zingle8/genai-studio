"""响应组装（模型转发已统一收敛到 jv-genai-router，本模块仅保留 OpenAI 兼容响应组装）"""
import time
import uuid
from typing import Any, Dict


def wrap_response(model: str, content: str, usage: Dict, reasoning_content: str = "") -> Dict[str, Any]:
    """组装 OpenAI 兼容响应（字段与 SSE 流式 delta 完全对齐）。

    message 固定含 role/content/reasoning_content 三字段，思考为空时给空串，
    使客户端解析非流式与流式可用同一套逻辑（对齐 OpenAI o 系列）。
    """
    message = {"role": "assistant", "content": content,
               "reasoning_content": reasoning_content or ""}
    return {"id": "chatcmpl-" + uuid.uuid4().hex[:24], "object": "chat.completion",
            "created": int(time.time()), "model": model,
            "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
            "usage": usage}
