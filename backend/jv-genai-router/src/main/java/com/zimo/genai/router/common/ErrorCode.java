package com.zimo.genai.router.common;

/**
 * 统一错误码枚举（GenAI Studio 全模块一致，详见 docs/统一错误码规范.md）
 *
 * 每条：错误码字符串 + HTTP 状态码 + 错误类别(type) + 默认消息。
 * code 为机器可读字符串（非 HTTP 状态码），对齐 OpenAI/Anthropic 风格。
 */
public enum ErrorCode {
    // 通用
    INVALID_REQUEST("invalid_request", 400, "invalid_request_error", "请求参数无效"),
    MISSING_PARAMETER("missing_parameter", 400, "invalid_request_error", "缺少必填参数"),
    VALIDATION_ERROR("validation_error", 422, "invalid_request_error", "请求体验证失败"),
    API_ERROR("api_error", 500, "api_error", "服务内部错误"),
    UPSTREAM_ERROR("upstream_error", 502, "api_error", "上游服务调用失败"),
    MODEL_UNAVAILABLE("model_unavailable", 503, "api_unavailable_error", "模型暂不可用（未加载或依赖缺失）"),
    // 鉴权与计费
    INVALID_API_KEY("invalid_api_key", 401, "authentication_error", "缺少或无效的 API Key"),
    API_KEY_EXPIRED("api_key_expired", 403, "permission_error", "API Key 已过期"),
    PERMISSION_DENIED("permission_denied", 403, "permission_error", "无权访问该资源"),
    INSUFFICIENT_BALANCE("insufficient_balance", 402, "billing_error", "账户余额不足"),
    RATE_LIMIT_EXCEEDED("rate_limit_exceeded", 429, "rate_limit_error", "请求频率超限"),
    CONCURRENCY_LIMIT_EXCEEDED("concurrency_limit_exceeded", 429, "rate_limit_error", "并发数已达上限"),
    TOKEN_LIMIT_EXCEEDED("token_limit_exceeded", 429, "rate_limit_error", "Token 用量超限"),
    // 资源与模型
    MODEL_NOT_FOUND("model_not_found", 404, "invalid_request_error", "模型不存在或已下架"),
    MODEL_NOT_REGISTERED("model_not_registered", 404, "invalid_request_error", "未注册的本地模型"),
    RESOURCE_NOT_FOUND("resource_not_found", 404, "invalid_request_error", "资源不存在");

    private final String code;
    private final int status;
    private final String type;
    private final String message;

    ErrorCode(String code, int status, String type, String message) {
        this.code = code;
        this.status = status;
        this.type = type;
        this.message = message;
    }

    public String code() { return code; }
    public int status() { return status; }
    public String type() { return type; }
    public String message() { return message; }

    /** 按 HTTP 状态码映射最接近的错误码（兼容只携带 status 的旧调用点） */
    public static ErrorCode fromStatus(int status) {
        switch (status) {
            case 400: return INVALID_REQUEST;
            case 401: return INVALID_API_KEY;
            case 402: return INSUFFICIENT_BALANCE;
            case 403: return PERMISSION_DENIED;
            case 404: return MODEL_NOT_FOUND;
            case 422: return VALIDATION_ERROR;
            case 429: return RATE_LIMIT_EXCEEDED;
            case 500: return API_ERROR;
            case 502: return UPSTREAM_ERROR;
            case 503: return MODEL_UNAVAILABLE;
            default: return API_ERROR;
        }
    }
}
