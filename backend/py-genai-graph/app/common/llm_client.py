# -*- coding: utf-8 -*-
"""统一大模型调用客户端（知识图谱 / 本体 / 知识库三个服务各一份，内容保持一致）。

约定：
- 前端在请求头里带 `X-Genai-Api-Key`（平台 API Key）与 `X-Genai-Llm-Model`（模型名）；
- 本模块把它们转换为 `jv-genai-router` 需要的 `Authorization: Bearer <key>` 与 body.model；
- 未带 Key 或调用失败时抛 LlmError，调用方回落到原有规则引擎，保证功能不中断。
"""
import json
import os
import re

import httpx

DEFAULT_BASE = os.environ.get("GENAI_LLM_BASE", "http://127.0.0.1:38100").rstrip("/")
DEFAULT_MODEL = os.environ.get("GENAI_LLM_MODEL", "")
CONNECT_TIMEOUT = float(os.environ.get("GENAI_LLM_CONNECT_TIMEOUT", "5"))
READ_TIMEOUT = float(os.environ.get("GENAI_LLM_TIMEOUT", "60"))


class LlmError(RuntimeError):
    """模型调用失败（缺 Key / 网络 / 上游错误 / 解析失败）"""


def enabled(api_key: str, model: str = "") -> bool:
    return bool((api_key or "").strip() and (model or DEFAULT_MODEL).strip())


def chat(messages, api_key: str, model: str = "", temperature: float = 0.2,
         max_tokens: int = 2048, timeout: float = READ_TIMEOUT) -> str:
    """调用 OpenAI 兼容的 /v1/chat/completions，返回首条回复文本。"""
    key = (api_key or "").strip()
    if not key:
        raise LlmError("缺少 X-Genai-Api-Key 请求头")
    name = (model or DEFAULT_MODEL).strip()
    if not name:
        raise LlmError("未指定模型（X-Genai-Llm-Model）")
    payload = {
        "model": name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=CONNECT_TIMEOUT)) as client:
            resp = client.post(
                DEFAULT_BASE + "/v1/chat/completions",
                json=payload,
                headers={"Authorization": "Bearer " + key},
            )
    except httpx.HTTPError as e:
        raise LlmError("模型网关不可达：%s: %s" % (type(e).__name__, e))
    if resp.status_code != 200:
        raise LlmError("模型网关返回 %d：%s" % (resp.status_code, (resp.text or "")[:200]))
    try:
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
    except Exception:
        raise LlmError("模型响应解析失败")
    if isinstance(content, list):  # 部分实现返回分段内容
        content = "".join(str(p.get("text", "")) for p in content if isinstance(p, dict))
    return (content or "").strip()


_FENCE = re.compile(r"```(?:json|JSON)?\s*([\s\S]*?)```")


def chat_json(messages, api_key: str, model: str = "", **kwargs):
    """要求模型输出 JSON，容错去除 ```json 围栏与前后解释文字。"""
    text = chat(messages, api_key, model, **kwargs)
    if not text:
        raise LlmError("模型返回空内容")
    m = _FENCE.search(text)
    if m:
        text = m.group(1).strip()
    else:
        i, j = text.find("{"), text.rfind("}")
        if i >= 0 and j > i:
            text = text[i:j + 1]
    try:
        return json.loads(text)
    except Exception:
        raise LlmError("模型未返回合法 JSON：%s" % text[:160])


def one_line(text: str, limit: int = 120) -> str:
    """取模型输出的第一行有效内容（用于命令归一化等单行场景）。"""
    for line in (text or "").splitlines():
        line = line.strip().strip("`").strip()
        if line:
            return line[:limit]
    return ""
