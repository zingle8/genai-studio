package com.zimo.genai.router.service;

import com.zimo.genai.router.common.ErrorCode;

/** 校验链异常：携带 HTTP 状态码与统一错误码（401 无效 Key / 402 余额 / 403 越权 / 429 限流） */
public class GuardException extends RuntimeException {
    private final int status;
    private final ErrorCode code;

    /** 兼容旧调用点：仅状态码，writeError 时按 status 映射错误码 */
    public GuardException(int status, String message) {
        this(status, message, null);
    }

    /** 携带精确错误码 */
    public GuardException(int status, String message, ErrorCode code) {
        super(message);
        this.status = status;
        this.code = code;
    }

    public int getStatus() { return status; }
    public ErrorCode getCode() { return code; }
}
