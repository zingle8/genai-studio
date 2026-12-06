package com.zimo.genai.models.controller;

import com.zimo.genai.comm.auth.RequireRole;

import com.zimo.genai.comm.api.Result;
import com.zimo.genai.models.entity.ModelEntity;
import com.zimo.genai.models.mapper.ModelMapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.web.bind.annotation.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 模型广场：模型注册/上下架管理 */
@RestController
@RequestMapping("/api/models")
public class ModelController {

    private static final ObjectMapper OM = new ObjectMapper();

    /** 探测用上游客户端：连接 10s、整体 25s，避免阻塞管理页面 */
    private static final HttpClient PROBE_CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(10))
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    private final ModelMapper mapper;

    public ModelController(ModelMapper mapper) { this.mapper = mapper; }

    @GetMapping
    public Result<Map<String, Object>> list(@RequestParam(required = false) String keyword,
                                            @RequestParam(required = false) String provider,
                                            @RequestParam(required = false) String vendor,
                                            @RequestParam(required = false) String category,
                                            @RequestParam(required = false) String tier,
                                            @RequestParam(required = false) Integer status,
                                            @RequestParam(defaultValue = "1") long page,
                                            @RequestParam(defaultValue = "20") long size) {
        Map<String, Object> data = new HashMap<>();
        data.put("total", mapper.count(keyword, provider, vendor, category, tier, status));
        List<ModelEntity> list = mapper.list(keyword, provider, vendor, category, tier, status,
                (page - 1) * size, (int) size);
        list.forEach(m -> m.setApiKey(maskKey(m.getApiKey()))); // apiKey 掩码返回，不泄露明文
        data.put("list", list);
        return Result.ok(data);
    }

    /** 注册默认值：文本/多模态 12000，Ollama 减半 6000；采样参数统一兜底 */
    private void applyParamDefaults(ModelEntity e) {
        if (e.getMaxTokens() == null) {
            String src = String.valueOf(e.getProvider()) + ' ' + e.getVendor() + ' '
                    + e.getApiFormat() + ' ' + e.getBaseUrl();
            e.setMaxTokens(src.toLowerCase().contains("ollama") || src.contains("11434") ? 6000 : 12000);
        }
        if (e.getTopP() == null) e.setTopP(0.9);
        if (e.getTopK() == null) e.setTopK(50);
        if (e.getTemperature() == null) e.setTemperature(0.7);
        if (e.getContextLen() == null) e.setContextLen(128000);
    }

    /** apiKey 脱敏：保留前 3 后 4 位 */
    private String maskKey(String key) {
        if (key == null || key.isBlank()) return "";
        if (key.length() <= 8) return key.charAt(0) + "****";
        return key.substring(0, Math.min(3, key.length())) + "****" + key.substring(key.length() - 4);
    }

    @RequireRole("ADMIN")

    @PostMapping
    public Result<Object> create(@RequestBody ModelEntity e) {
        if (e.getName() == null || e.getName().isBlank()) return Result.fail(400, "模型名称不能为空");
        if (e.getStatus() == null) e.setStatus(1);
        applyParamDefaults(e);
        mapper.insert(e);
        return Result.ok(e);
    }

    @RequireRole("ADMIN")

    @PutMapping("/{id}")
    public Result<Object> update(@PathVariable Long id, @RequestBody ModelEntity e) {
        e.setId(id);
        mapper.update(e);
        return Result.ok(Map.of("id", id));
    }

    @RequireRole("ADMIN")

    @DeleteMapping("/{id}")
    public Result<Object> delete(@PathVariable Long id) {
        mapper.delete(id);
        return Result.ok(Map.of("id", id));
    }

    /**
     * 上游连通性测试：用该模型已注册的 baseUrl / urlPaths / apiFormat / apiKey 发一次最小生成请求。
     * 只对管理员开放；返回耗时、HTTP 状态与回复片段，密钥不回显。
     */
    @RequireRole("ADMIN")

    @PostMapping("/{id}/probe")
    public Result<Object> probe(@PathVariable Long id) {
        ModelEntity m = mapper.selectWithKey(id);
        if (m == null) return Result.fail(404, "模型不存在");
        if (m.getBaseUrl() == null || m.getBaseUrl().isBlank()) return Result.fail(400, "该模型未配置 Base URL，无法测试连通性");
        return runProbe(m);
    }

    /**
     * 草稿探测：注册/编辑弹窗里不保存也能测活。
     * 编辑场景（带 id 且密钥留空）用库里的真实密钥补齐，避免拿掩码口令去连上游。
     */
    @RequireRole("ADMIN")

    @PostMapping("/probe")
    public Result<Object> probeDraft(@RequestBody ModelEntity e) {
        if (e.getId() != null && (e.getApiKey() == null || e.getApiKey().isBlank())) {
            ModelEntity old = mapper.selectWithKey(e.getId());
            if (old != null) e.setApiKey(old.getApiKey());
        }
        if (e.getBaseUrl() == null || e.getBaseUrl().isBlank()) return Result.fail(400, "请先填写 Base URL 再测试");
        return runProbe(e);
    }

    /** 按模型已注册的路径 / 格式 / 密钥发一次最小请求；请求体按路径类型自适应 */
    private Result<Object> runProbe(ModelEntity m) {
        String path = pickProbePath(m.getUrlPaths(), m.getCategory());
        String format = normalizeFormat(pickFormat(m.getUrlPaths(), path, m.getApiFormat()));
        String realName = (m.getRealName() == null || m.getRealName().isBlank()) ? m.getName() : m.getRealName();
        String url = joinUrl(pickBaseUrl(m.getBaseUrl()), path);

        Map<String, Object> out = new LinkedHashMap<>();
        out.put("model", realName);
        out.put("format", format);
        out.put("path", path);
        out.put("url", url);
        long t0 = System.currentTimeMillis();
        try {
            HttpRequest.Builder rb = HttpRequest.newBuilder(URI.create(url))
                    .timeout(Duration.ofSeconds(25))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(probeBody(format, realName, path), StandardCharsets.UTF_8));
            String apiKey = m.getApiKey() == null ? "" : m.getApiKey().trim();
            switch (format) {
                case "claude" -> {
                    if (!apiKey.isEmpty()) rb.header("x-api-key", apiKey);
                    rb.header("anthropic-version", "2023-06-01");
                }
                case "gemini" -> { if (!apiKey.isEmpty()) rb.header("x-goog-api-key", apiKey); }
                default -> { if (!apiKey.isEmpty()) rb.header("Authorization", "Bearer " + apiKey); }
            }
            HttpResponse<String> resp = PROBE_CLIENT.send(rb.build(),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            String body = resp.body() == null ? "" : resp.body();
            boolean ok = resp.statusCode() >= 200 && resp.statusCode() < 300;
            out.put("ok", ok);
            out.put("status", resp.statusCode());
            out.put("latencyMs", System.currentTimeMillis() - t0);
            out.put("sample", ok ? extractSample(format, body, path) : "");
            out.put("message", ok ? "连通正常" : truncate(extractError(body), 300));
            return Result.ok(out);
        } catch (HttpTimeoutException e) {
            out.put("ok", false);
            out.put("latencyMs", System.currentTimeMillis() - t0);
            out.put("message", "请求超时（25 秒内未返回），请检查 Base URL 是否可达");
            return Result.ok(out);
        } catch (Exception e) {
            out.put("ok", false);
            out.put("latencyMs", System.currentTimeMillis() - t0);
            out.put("message", "连接失败：" + (e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage()));
            return Result.ok(out);
        }
    }

    /** base_url 允许逗号分隔多实例，探测取第一个 */
    private String pickBaseUrl(String baseUrl) {
        String first = baseUrl.split(",")[0].trim();
        return first.replaceAll("/+$", "");
    }

    private String joinUrl(String baseUrl, String path) {
        String p = path == null || path.isBlank() ? "/chat/completions" : path.trim();
        if (!p.startsWith("/")) p = "/" + p;
        return baseUrl + p;
    }

    /** 判断类契约：新版 /v1/systemone 与旧版 laya/nanojev 入口共用 state + questions */
    private boolean isJudgePath(String p) {
        return p.contains("systemone") || p.contains("nanojev") || p.contains("laya") || p.contains("judge");
    }

    /** 按模型类型优先匹配对应接口；未命中再按生成类 → 首条兜底 */
    private String pickProbePath(String urlPathsJson, String category) {
        List<Map<String, String>> items = parsePaths(urlPathsJson);
        String cat = category == null ? "" : category.toLowerCase();
        String want = (cat.contains("向量") || cat.contains("embedding")) ? "embedding"
                : (cat.contains("排序") || cat.contains("rerank")) ? "rerank"
                : (cat.contains("判断") || cat.contains("judge")) ? "judge" : "";
        if (!want.isEmpty()) {
            for (Map<String, String> it : items) {
                String p = it.getOrDefault("path", "").toLowerCase();
                if (p.contains(want) || ("judge".equals(want) && isJudgePath(p))) return it.get("path");
            }
        }
        for (Map<String, String> it : items) {
            String p = it.getOrDefault("path", "").toLowerCase();
            if (p.contains("chat/completions") || p.contains("messages") || p.contains("generatecontent")
                    || p.contains("completions")) return it.get("path");
        }
        return items.isEmpty() ? "/chat/completions" : items.get(0).get("path");
    }

    /** 路径级格式优先，未声明则用模型级 apiFormat */
    private String pickFormat(String urlPathsJson, String path, String fallback) {
        for (Map<String, String> it : parsePaths(urlPathsJson)) {
            if (path != null && path.equals(it.get("path")) && it.get("format") != null && !it.get("format").isBlank()) {
                return it.get("format").trim().toLowerCase();
            }
        }
        return fallback == null || fallback.isBlank() ? "openai" : fallback.trim().toLowerCase();
    }

    /** anthropic 与 claude 是同一协议族：对外可写 anthropic，内部按 claude 处理 */
    private String normalizeFormat(String format) {
        if (format == null || format.isBlank()) return "openai";
        String v = format.trim().toLowerCase();
        return "anthropic".equals(v) ? "claude" : v;
    }

    private List<Map<String, String>> parsePaths(String urlPathsJson) {
        List<Map<String, String>> out = new ArrayList<>();
        if (urlPathsJson == null || urlPathsJson.isBlank()) return out;
        try {
            JsonNode arr = OM.readTree(urlPathsJson);
            if (arr.isArray()) {
                for (JsonNode n : arr) {
                    if (!n.isObject()) continue;
                    Map<String, String> it = new HashMap<>();
                    it.put("path", n.path("path").asText(""));
                    it.put("format", n.path("format").asText(""));
                    if (!it.get("path").isBlank()) out.add(it);
                }
            }
        } catch (Exception ignored) { /* 非法 JSON 走默认路径 */ }
        return out;
    }

    private String probeBody(String format, String model, String path) {
        String p = path == null ? "" : path.toLowerCase();
        try {
            Map<String, Object> body = new LinkedHashMap<>();
            if (p.contains("embedding")) {
                body.put("model", model);
                body.put("input", List.of("ping"));
            } else if (p.contains("rerank")) {
                body.put("model", model);
                body.put("query", "ping");
                body.put("documents", List.of("ping", "pong"));
                body.put("top_n", 1);
            } else if (isJudgePath(p)) {
                body.put("model", model);
                body.put("state", "连通性测试");
                body.put("questions", Map.of("q1", Map.of("type", "noul", "instructions", "这是连通性测试，请判断为是")));
            } else {
                switch (format) {
                    case "gemini" -> {
                        body.put("contents", List.of(Map.of("role", "user", "parts", List.of(Map.of("text", "ping")))));
                        body.put("generationConfig", Map.of("maxOutputTokens", 16));
                    }
                    case "claude" -> {
                        body.put("model", model);
                        body.put("max_tokens", 16);
                        body.put("messages", List.of(Map.of("role", "user", "content", "ping")));
                    }
                    default -> {
                        body.put("model", model);
                        body.put("messages", List.of(Map.of("role", "user", "content", "ping")));
                        body.put("max_tokens", 16);
                        body.put("stream", false);
                    }
                }
            }
            return OM.writeValueAsString(body);
        } catch (Exception e) {
            return "{\"model\":\"" + model + "\",\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}],\"max_tokens\":16}";
        }
    }

    /** 尽量取到模型真正的回复片段，便于确认不仅连通且能推理；向量/重排/判断按各自结构解析 */
    private String extractSample(String format, String body, String path) {
        String p = path == null ? "" : path.toLowerCase();
        try {
            JsonNode root = OM.readTree(body);
            if (p.contains("embedding")) {
                JsonNode arr = root.path("data");
                if (!arr.isArray() || arr.isEmpty()) arr = root.path("results");
                JsonNode vec = arr.path(0).path("embedding");
                if (vec.isArray() && vec.size() > 0) {
                    return "向量维度 " + vec.size() + " · 首值 " + vec.path(0).asText();
                }
            } else if (p.contains("rerank")) {
                JsonNode arr = root.path("data");
                if (!arr.isArray() || arr.isEmpty()) arr = root.path("results");
                JsonNode first = arr.path(0);
                String score = first.path("relevance_score").asText("");
                if (score.isBlank()) score = first.path("score").asText("");
                if (!score.isBlank()) return "首条相关度 " + score;
            } else if (isJudgePath(p)) {
                JsonNode answers = root.path("answers");
                if (answers.isObject() || answers.isArray()) return truncate(answers.toString(), 200);
            }
            String text = switch (format) {
                case "gemini" -> root.path("candidates").path(0).path("content").path("parts").path(0).path("text").asText("");
                case "claude" -> root.path("content").path(0).path("text").asText("");
                default -> {
                    JsonNode c = root.path("choices").path(0);
                    String s = c.path("message").path("content").asText("");
                    if (s.isBlank()) s = c.path("text").asText("");
                    yield s;
                }
            };
            if (!text.isBlank()) return truncate(text.replaceAll("\\s+", " ").trim(), 200);
        } catch (Exception ignored) { /* 非 JSON 回退原文 */ }
        return truncate(body.replaceAll("\\s+", " ").trim(), 200);
    }

    /** 提取上游错误信息：优先 JSON 的 error.message / message */
    private String extractError(String body) {
        try {
            JsonNode root = OM.readTree(body);
            String msg = root.path("error").path("message").asText("");
            if (msg.isBlank()) msg = root.path("message").asText("");
            if (!msg.isBlank()) return msg;
        } catch (Exception ignored) { /* 回退原文 */ }
        return body;
    }

    private String truncate(String s, int max) {
        if (s == null) return "";
        String v = s.length() > max ? s.substring(0, max) + "…" : s;
        return v.replaceAll("\\s+", " ").trim();
    }
}
