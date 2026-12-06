package com.zimo.genai.router.controller;

import com.zimo.genai.router.common.ErrorCode;
import com.zimo.genai.router.entity.ModelEntity;
import com.zimo.genai.router.mapper.RelayGuardMapper;
import com.zimo.genai.router.mapper.RouterModelMapper;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * OpenAI 兼容模型列表接口 —— 路由面固化接口（免登录）。
 *
 * GET /v1/models    全部上架模型（裸 OpenAI list 格式，供外接 SDK / OpenAI 客户端探测）
 * GET /v1/me        当前 API Key 自检（名称/模型白名单/限流配额），供体验中心等调用方联动
 *
 * 数据来源：直接只读 genai_models.tb_model_info 表（与转发同源，管理面改库后立即生效，
 * 数据面不依赖 jv-genai-models 管理面进程的可用性）。
 *
 * 其余所有接口路径均为动态转发：按请求体 model 查库定位 → base_url + path 转发，
 * 详见 RelayController；模型不存在/下架/路径未开放由转发面返回 OpenAI error 格式。
 */
@RestController
public class ModelListController {

    private final RouterModelMapper mapper;
    private final RelayGuardMapper guardMapper;

    public ModelListController(RouterModelMapper mapper, RelayGuardMapper guardMapper) {
        this.mapper = mapper;
        this.guardMapper = guardMapper;
    }

    /** 当前 API Key 自检：返回名称/模型白名单/限流配额；无效/过期按统一错误信封返回 */
    @GetMapping("/v1/me")
    public ResponseEntity<Map<String, Object>> me(
            @RequestHeader(value = "Authorization", required = false) String authorization) {
        if (authorization == null || !authorization.startsWith("Bearer ")
                || authorization.substring(7).isBlank()) {
            return error(ErrorCode.INVALID_API_KEY, "缺少 API Key");
        }
        Map<String, Object> row = guardMapper.selectApiKey(authorization.substring(7).trim());
        if (row == null) {
            return error(ErrorCode.INVALID_API_KEY, "无效的 API Key");
        }
        // 与 RelayGuardService.authenticate 对齐：过期 Key 不再显示绿色可用
        Object expiry = row.get("expiryDate");
        if (expiry != null && !String.valueOf(expiry).isBlank()) {
            try {
                if (LocalDate.parse(String.valueOf(expiry)).isBefore(LocalDate.now())) {
                    return error(ErrorCode.API_KEY_EXPIRED, "API Key 已过期");
                }
            } catch (Exception ignore) { /* 非法日期视为永久有效，与转发面一致 */ }
        }
        Map<String, Object> body = new HashMap<>();
        body.put("object", "me");
        body.put("name", row.get("name"));
        body.put("key_id", row.get("keyId"));
        body.put("owner", row.get("owner"));
        body.put("expiryDate", expiry);
        Object models = row.get("models");
        body.put("models", models == null || String.valueOf(models).isBlank()
                ? List.of() : java.util.Arrays.asList(String.valueOf(models).split("\\s*,\\s*")));
        body.put("rpm", row.get("rpm"));
        body.put("tpm", row.get("tpm"));
        body.put("cc", row.get("cc"));
        return ResponseEntity.ok(body);
    }

    /** OpenAI 风格统一错误信封：{"type":"error","error":{message,type,code,param}} */
    private ResponseEntity<Map<String, Object>> error(ErrorCode code, String message) {
        Map<String, Object> error = new HashMap<>();
        error.put("message", message == null || message.isBlank() ? code.message() : message);
        error.put("type", code.type());
        error.put("code", code.code());
        error.put("param", null);
        return ResponseEntity.status(code.status()).body(Map.of("type", "error", "error", error));
    }

    @GetMapping("/v1/models")
    public Map<String, Object> listModels() {
        List<Map<String, Object>> data = new ArrayList<>();
        for (ModelEntity m : mapper.selectEnabled()) data.add(toCompat(m));
        Map<String, Object> body = new HashMap<>();
        body.put("object", "list");
        body.put("data", data);
        return body;
    }

    /** OpenAI model 条目 + jv 扩展字段（真实模型名/接口路径/请求格式，供调用方探测转发规则） */
    private Map<String, Object> toCompat(ModelEntity m) {
        Map<String, Object> item = new HashMap<>();
        item.put("id", m.getName());
        item.put("object", "model");
        item.put("created", System.currentTimeMillis() / 1000);
        item.put("owned_by", m.getVendor() != null && !m.getVendor().isBlank() ? m.getVendor() : m.getProvider());
        item.put("jv-category", m.getCategory());
        item.put("jv-tier", m.getTier());
        item.put("jv-api-format", m.getApiFormat());
        List<Map<String, Object>> paths = parsePaths(m.getUrlPaths());
        item.put("jv-api-formats", distinctFormats(paths, m.getApiFormat()));
        item.put("jv-base-url", m.getBaseUrl());
        item.put("jv-context-len", m.getContextLen());
        item.put("jv-max-tokens", m.getMaxTokens());
        item.put("jv-top-p", m.getTopP());
        item.put("jv-top-k", m.getTopK());
        item.put("jv-temperature", m.getTemperature());
        item.put("jv-real-model", m.getRealName() != null && !m.getRealName().isBlank() ? m.getRealName() : m.getName());
        item.put("jv-url-paths", paths);
        return item;
    }

    /** url_paths JSON 解析；为空时按模型默认格式给出常见路径兜底 */
    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> parsePaths(String json) {
        List<Map<String, Object>> paths = new ArrayList<>();
        if (json != null && !json.isBlank()) {
            try {
                List<Object> raw = new com.fasterxml.jackson.databind.ObjectMapper()
                        .readValue(json, List.class);
                for (Object o : raw) {
                    if (o instanceof Map) paths.add((Map<String, Object>) o);
                }
            } catch (Exception ignore) { /* JSON 非法时走兜底 */ }
        }
        if (paths.isEmpty()) {
            for (String p : new String[]{"/v1/chat/completions", "/chat/completions"}) {
                Map<String, Object> e = new HashMap<>();
                e.put("path", p);
                e.put("format", "openai");
                paths.add(e);
            }
        }
        return paths;
    }

    /** 从路径配置去重出该模型支持的协议；对外保留 anthropic 命名，空配置回退到默认格式 */
    private List<String> distinctFormats(List<Map<String, Object>> paths, String fallback) {
        List<String> out = new ArrayList<>();
        for (Map<String, Object> p : paths) {
            Object f = p.get("format");
            if (f == null || String.valueOf(f).isBlank()) continue;
            String v = String.valueOf(f).trim().toLowerCase();
            if (!out.contains(v)) out.add(v);
        }
        if (out.isEmpty()) {
            String v = fallback == null || fallback.isBlank() ? "openai" : fallback.trim().toLowerCase();
            out.add(v);
        }
        return out;
    }
}
