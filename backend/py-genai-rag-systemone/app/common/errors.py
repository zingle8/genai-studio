"""统一错误契约（GenAI Studio 全模块一致）

错误信封：{"type":"error", "error": {"message","type","code","param"}}
- code 为字符串错误码枚举（非 HTTP 状态码），对齐 OpenAI/Anthropic 风格
- HTTP 状态码通过响应行返回
- 全局异常处理器把 ApiError / HTTPException / RequestValidationError / 未捕获异常
  统一转成该信封，业务层只需 raise ApiError(code) 即可
"""
from enum import Enum
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ErrorCode(str, Enum):
    # 通用
    INVALID_REQUEST = "invalid_request"
    MISSING_PARAMETER = "missing_parameter"
    VALIDATION_ERROR = "validation_error"
    API_ERROR = "api_error"
    UPSTREAM_ERROR = "upstream_error"
    MODEL_UNAVAILABLE = "model_unavailable"
    # 鉴权与计费
    INVALID_API_KEY = "invalid_api_key"
    API_KEY_EXPIRED = "api_key_expired"
    PERMISSION_DENIED = "permission_denied"
    INSUFFICIENT_BALANCE = "insufficient_balance"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    CONCURRENCY_LIMIT_EXCEEDED = "concurrency_limit_exceeded"
    TOKEN_LIMIT_EXCEEDED = "token_limit_exceeded"
    # 资源与模型
    MODEL_NOT_FOUND = "model_not_found"
    MODEL_NOT_REGISTERED = "model_not_registered"
    RESOURCE_NOT_FOUND = "resource_not_found"

    @property
    def spec(self):
        """返回 (http_status, type, default_message)"""
        return _SPEC[self]


_SPEC = {
    ErrorCode.INVALID_REQUEST: (400, "invalid_request_error", "请求参数无效"),
    ErrorCode.MISSING_PARAMETER: (400, "invalid_request_error", "缺少必填参数"),
    ErrorCode.VALIDATION_ERROR: (422, "invalid_request_error", "请求体验证失败"),
    ErrorCode.API_ERROR: (500, "api_error", "服务内部错误"),
    ErrorCode.UPSTREAM_ERROR: (502, "api_error", "上游服务调用失败"),
    ErrorCode.MODEL_UNAVAILABLE: (503, "api_unavailable_error", "模型暂不可用（未加载或依赖缺失）"),
    ErrorCode.INVALID_API_KEY: (401, "authentication_error", "缺少或无效的 API Key"),
    ErrorCode.API_KEY_EXPIRED: (403, "permission_error", "API Key 已过期"),
    ErrorCode.PERMISSION_DENIED: (403, "permission_error", "无权访问该资源"),
    ErrorCode.INSUFFICIENT_BALANCE: (402, "billing_error", "账户余额不足"),
    ErrorCode.RATE_LIMIT_EXCEEDED: (429, "rate_limit_error", "请求频率超限"),
    ErrorCode.CONCURRENCY_LIMIT_EXCEEDED: (429, "rate_limit_error", "并发数已达上限"),
    ErrorCode.TOKEN_LIMIT_EXCEEDED: (429, "rate_limit_error", "Token 用量超限"),
    ErrorCode.MODEL_NOT_FOUND: (404, "invalid_request_error", "模型不存在或已下架"),
    ErrorCode.MODEL_NOT_REGISTERED: (404, "invalid_request_error", "未注册的本地模型"),
    ErrorCode.RESOURCE_NOT_FOUND: (404, "invalid_request_error", "资源不存在"),
}


class ApiError(Exception):
    """业务异常：携带统一错误码、可选覆盖 message 与 param"""

    def __init__(self, code: ErrorCode, message: Optional[str] = None,
                 param: Optional[str] = None, status: Optional[int] = None):
        self.code = code
        self.status, self.type, default_msg = code.spec
        if status is not None:
            self.status = status
        self.message = message or default_msg
        self.param = param
        super().__init__(self.message)


def err_body(message: str, type_: str, code: str, param: Optional[str] = None) -> dict:
    """统一错误信封：外层 type=error 标识响应类型，内层 error 为错误详情。"""
    return {"type": "error",
            "error": {"message": message, "type": type_, "code": code, "param": param}}


def error_payload(code: ErrorCode, message: Optional[str] = None,
                  param: Optional[str] = None, type_: Optional[str] = None) -> dict:
    """构造统一错误信封（供 SSE 错误帧等非 HTTP 场景复用）"""
    status, default_type, default_msg = code.spec
    return err_body(message or default_msg, type_ or default_type, code.value, param)


def install(app: FastAPI):
    """注册全局异常处理器，把所有错误统一成 error 信封"""

    @app.exception_handler(ApiError)
    async def _api_error(_req: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status,
                            content=err_body(exc.message, exc.type, exc.code.value, exc.param))

    @app.exception_handler(HTTPException)
    async def _http_error(_req: Request, exc: HTTPException):
        # 兼容旧代码里的 HTTPException：按状态码映射到最接近的错误码
        code = _code_from_status(exc.status_code)
        status, type_, _ = code.spec
        return JSONResponse(status_code=exc.status_code,
                            content=err_body(str(exc.detail), type_, code.value, None))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_req: Request, exc: RequestValidationError):
        code = ErrorCode.VALIDATION_ERROR
        status, type_, msg = code.spec
        # 取第一条校验错误的字段作为参数名
        param = None
        errs = exc.errors()
        if errs:
            loc = errs[0].get("loc", [])
            param = str(loc[-1]) if loc else None
        return JSONResponse(status_code=status,
                            content=err_body(msg, type_, code.value, param))

    @app.exception_handler(Exception)
    async def _unhandled(_req: Request, exc: Exception):
        code = ErrorCode.API_ERROR
        status, type_, msg = code.spec
        return JSONResponse(status_code=status,
                            content=err_body(f"{msg}: {exc}", type_, code.value, None))


def _code_from_status(status: int) -> ErrorCode:
    return {
        400: ErrorCode.INVALID_REQUEST,
        401: ErrorCode.INVALID_API_KEY,
        402: ErrorCode.INSUFFICIENT_BALANCE,
        403: ErrorCode.PERMISSION_DENIED,
        404: ErrorCode.RESOURCE_NOT_FOUND,
        422: ErrorCode.VALIDATION_ERROR,
        429: ErrorCode.RATE_LIMIT_EXCEEDED,
        500: ErrorCode.API_ERROR,
        502: ErrorCode.UPSTREAM_ERROR,
        503: ErrorCode.MODEL_UNAVAILABLE,
    }.get(status, ErrorCode.API_ERROR)
