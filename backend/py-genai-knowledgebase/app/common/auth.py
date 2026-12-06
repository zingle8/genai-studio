# -*- coding: utf-8 -*-
"""知识库服务轻量鉴权中间件

模式由环境变量 `KB_AUTH_MODE` 控制：
- `token`（默认）：必须携带 Authorization 头；JWT 额外校验 exp（不验签，防匿名探测）
- `remote`：在 token 模式基础上，再向 jv-genai-auth `/api/auth/info` 做真实校验（结果缓存 60s）
- `off`：完全关闭（仅限本机临时调试）

白名单：/health、/ 、/docs、/openapi.json、/redoc，以及全部 OPTIONS 预检。
未通过时返回 401 JSON；因为本中间件位于 CORSMiddleware 外层，401 里手动补 CORS 头，
避免浏览器把 401 显示成跨域错误。
"""
import base64
import json
import os
import time
import urllib.request

AUTH_MODE = (os.environ.get("KB_AUTH_MODE") or "token").strip().lower()
AUTH_BASE = (os.environ.get("AUTH_BASE") or "http://localhost:38081").rstrip("/")
WHITELIST = {"/health", "/", "/docs", "/openapi.json", "/redoc", "/favicon.ico"}

_remote_cache = {}          # token -> (expire_ts, ok)
_REMOTE_TTL = 60


def _token_of(headers) -> str:
    auth = headers.get(b"authorization", b"").decode("utf-8", "ignore").strip()
    if not auth:
        return ""
    parts = auth.split()
    return parts[-1] if len(parts) > 1 else parts[0]


def _payload(token: str):
    """尽力解析 JWT payload；非 JWT 返回 None"""
    try:
        seg = token.split(".")[1]
        seg += "=" * (-len(seg) % 4)
        v = json.loads(base64.urlsafe_b64decode(seg))
        return v if isinstance(v, dict) else None
    except Exception:
        return None


def _remote_ok(token: str) -> bool:
    now = time.time()
    hit = _remote_cache.get(token)
    if hit and hit[0] > now:
        return hit[1]
    ok = False
    try:
        req = urllib.request.Request(
            AUTH_BASE + "/api/auth/info",
            headers={"Authorization": token, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            body = json.loads(resp.read().decode("utf-8", "ignore") or "{}")
        ok = resp.status < 400 and body.get("code", 0) == 0
    except Exception:
        ok = False
    _remote_cache[token] = (now + _REMOTE_TTL, ok)
    if len(_remote_cache) > 500:
        for k in [k for k, v in _remote_cache.items() if v[0] <= now]:
            _remote_cache.pop(k, None)
    return ok


def check_request(scope) -> bool:
    """返回 True 表示放行"""
    if AUTH_MODE == "off":
        return True
    if scope.get("method", "").upper() == "OPTIONS":
        return True
    if scope.get("path", "/") in WHITELIST:
        return True
    headers = dict(scope.get("headers", []))
    token = _token_of(headers)
    if not token:
        return False
    payload = _payload(token)
    if payload is not None:
        exp = payload.get("exp")
        if isinstance(exp, (int, float)) and exp < time.time():
            return False
    if AUTH_MODE == "remote":
        return _remote_ok(token)
    return True


class AuthMiddleware:
    """纯 ASGI 中间件，避免 BaseHTTPMiddleware 的额外开销"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or check_request(scope):
            await self.app(scope, receive, send)
            return
        body = json.dumps({"code": 401, "message": "未登录或登录已过期，请重新登录"},
                          ensure_ascii=False).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(body)).encode()),
                (b"access-control-allow-origin", b"*"),
                (b"access-control-allow-headers", b"*"),
                (b"access-control-allow-methods", b"*"),
            ],
        })
        await send({"type": "http.response.body", "body": body})
