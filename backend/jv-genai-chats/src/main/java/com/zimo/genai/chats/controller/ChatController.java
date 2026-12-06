package com.zimo.genai.chats.controller;

import com.zimo.genai.chats.entity.ChatMessage;
import com.zimo.genai.chats.entity.ChatMessageAction;
import com.zimo.genai.chats.entity.ChatSession;
import com.zimo.genai.chats.mapper.ChatMapper;
import com.zimo.genai.comm.api.Result;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 体验中心：会话与消息。
 * 消息存储按日 RANGE 分区（tb_chat_message）；区分维度：会话 > 轮次(trace_id) > 消息(model)。
 * 真实推理由前端经 jv-genai-router 直连，调用完成后批量保存消息到本服务。
 */
@RestController
@RequestMapping("/api/chats")
public class ChatController {

    private final ChatMapper mapper;

    public ChatController(ChatMapper mapper) { this.mapper = mapper; }

    @GetMapping
    public Result<Map<String, Object>> sessions(@RequestParam(defaultValue = "1") long page,
                                                @RequestParam(defaultValue = "50") long size) {
        Map<String, Object> data = new HashMap<>();
        data.put("total", mapper.countSessions());
        data.put("list", mapper.listSessions((page - 1) * size, (int) size));
        return Result.ok(data);
    }

    @PostMapping
    public Result<ChatSession> create(@RequestBody Map<String, String> body) {
        ChatSession s = new ChatSession();
        s.setTitle(body.getOrDefault("title", "新会话"));
        s.setOwner(body.getOrDefault("owner", "admin"));
        mapper.insertSession(s);
        return Result.ok(s);
    }

    @PutMapping("/{id}")
    public Result<Object> rename(@PathVariable Long id, @RequestBody Map<String, String> body) {
        ChatSession s = new ChatSession();
        s.setId(id);
        s.setTitle(body.get("title"));
        mapper.renameSession(s);
        return Result.ok(Map.of("id", id));
    }

    /** 置顶 / 取消置顶 */
    @PutMapping("/{id}/pin")
    public Result<Object> pin(@PathVariable Long id, @RequestBody Map<String, Object> body) {
        Object raw = body.get("pinned");
        int pinned = raw instanceof Boolean b ? (b ? 1 : 0)
                : raw instanceof Number n && n.intValue() != 0 ? 1 : 0;
        mapper.pinSession(id, pinned);
        return Result.ok(Map.of("id", id, "pinned", pinned));
    }

    @Transactional
    @DeleteMapping("/{id}")
    public Result<Object> delete(@PathVariable Long id) {
        mapper.deleteActionsBySession(id);
        mapper.deleteMessagesBySession(id);
        mapper.deleteSession(id);
        return Result.ok(Map.of("id", id));
    }

    @GetMapping("/{id}/messages")
    public Result<Object> messages(@PathVariable Long id) {
        return Result.ok(mapper.listMessages(id));
    }

    /** 发送消息（演示回复，已由前端真实调用替代，接口保留兼容） */
    @Transactional
    @PostMapping("/{id}/messages")
    public Result<Object> send(@PathVariable Long id, @RequestBody Map<String, String> body) {
        String content = body.get("content");
        if (content == null || content.isBlank()) return Result.fail(400, "消息内容不能为空");
        ChatMessage user = new ChatMessage();
        user.setSessionId(id);
        user.setRole("user");
        user.setContent(content);
        mapper.insertMessage(user);

        ChatMessage bot = new ChatMessage();
        bot.setSessionId(id);
        bot.setRole("assistant");
        bot.setContent("（演示回复，体验中心已改为直连模型路由）已收到：「" + content + "」\n"
                + "— " + LocalDateTime.now().format(DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss")));
        mapper.insertMessage(bot);
        mapper.touchSession(id);

        return Result.ok(List.of(user, bot));
    }

    /**
     * 批量保存一轮消息（体验中心真实调用后落库）：
     * 轮次区分 = trace_id（一次提问 + N 个模型回复共用同一 trace_id）
     * body: { messages: [{role, content, model?, traceId?, promptTokens?, completionTokens?, cost?}] }
     */
    @Transactional
    @PostMapping("/{id}/messages/batch")
    public Result<Object> saveBatch(@PathVariable Long id, @RequestBody Map<String, Object> body) {
        Object raw = body.get("messages");
        if (!(raw instanceof List<?> list) || list.isEmpty()) return Result.fail(400, "messages 不能为空");
        List<ChatMessage> batch = new ArrayList<>();
        for (Object o : list) {
            if (!(o instanceof Map<?, ?> m)) continue;
            Object content = m.get("content");
            if (content == null || String.valueOf(content).isBlank()) continue;
            ChatMessage msg = new ChatMessage();
            msg.setSessionId(id);
            msg.setRole(m.get("role") == null ? "user" : String.valueOf(m.get("role")));
            msg.setContent(String.valueOf(content));
            Object reasoning = m.get("reasoningContent");
            msg.setReasoningContent(reasoning == null || String.valueOf(reasoning).isBlank()
                    ? null : String.valueOf(reasoning));
            msg.setModel(m.get("model") == null ? "" : String.valueOf(m.get("model")));
            msg.setTraceId(m.get("traceId") == null ? "" : String.valueOf(m.get("traceId")));
            msg.setPromptTokens(m.get("promptTokens") instanceof Number n ? n.intValue() : 0);
            msg.setCompletionTokens(m.get("completionTokens") instanceof Number n ? n.intValue() : 0);
            msg.setDurationMs(m.get("durationMs") instanceof Number n ? n.intValue() : 0);
            msg.setCost(m.get("cost") instanceof Number n
                    ? java.math.BigDecimal.valueOf(n.doubleValue()) : java.math.BigDecimal.ZERO);
            batch.add(msg);
        }
        if (batch.isEmpty()) return Result.ok(Map.of("saved", 0));
        int saved = mapper.insertMessages(batch);
        mapper.touchSession(id);
        return Result.ok(Map.of("saved", saved));
    }

    /** 重新生成：原位更新某条 assistant 回复，不新增消息行 */
    @PutMapping("/{id}/messages/{messageId}")
    public Result<Object> updateMessage(@PathVariable Long id, @PathVariable Long messageId,
                                        @RequestBody Map<String, Object> body) {
        String content = str(body.get("content"));
        if (content.isBlank()) return Result.fail(400, "消息内容不能为空");
        ChatMessage m = new ChatMessage();
        m.setId(messageId);
        m.setSessionId(id);
        m.setContent(content);
        m.setReasoningContent(str(body.get("reasoningContent")));
        m.setModel(str(body.get("model")));
        m.setTraceId(str(body.get("traceId")));
        m.setPromptTokens(intOf(body.get("promptTokens")));
        m.setCompletionTokens(intOf(body.get("completionTokens")));
        m.setDurationMs(intOf(body.get("durationMs")));
        Object cost = body.get("cost");
        m.setCost(cost instanceof Number n ? java.math.BigDecimal.valueOf(n.doubleValue())
                : new java.math.BigDecimal(str(cost).isEmpty() ? "0" : str(cost)));
        int updated = mapper.updateMessage(m);
        if (updated == 0) return Result.fail(404, "消息不存在或不是 assistant 回复");
        mapper.touchSession(id);
        return Result.ok(Map.of("id", messageId, "updated", updated));
    }

    /** 按轮次查询消息（trace_id 关联一次提问与 N 个模型回复） */
    @GetMapping("/{id}/trace/{traceId}")
    public Result<Object> trace(@PathVariable Long id, @PathVariable String traceId) {
        return Result.ok(mapper.listMessagesByTrace(id, traceId));
    }

    /** 反馈维度：前端展示并供用户选择 */
    @GetMapping("/feedback-dims")
    public Result<Object> feedbackDims() {
        return Result.ok(mapper.listFeedbackDims());
    }

    /** 当前会话的消息操作记录（收藏/反馈），用于恢复前端状态 */
    @GetMapping("/{id}/actions")
    public Result<Object> actions(@PathVariable Long id,
                                  @RequestParam(defaultValue = "admin") String owner) {
        return Result.ok(mapper.listActions(id, owner));
    }

    /** 保存单条消息的收藏/反馈；同一会话+轮次+消息+用户唯一 */
    @PostMapping("/{id}/actions")
    public Result<Object> saveAction(@PathVariable Long id, @RequestBody Map<String, Object> body) {
        String traceId = str(body.get("traceId"));
        String messageKey = str(body.get("messageKey"));
        if (messageKey.isBlank()) return Result.fail(400, "messageKey 不能为空");
        ChatMessageAction a = new ChatMessageAction();
        a.setSessionId(id);
        a.setTraceId(traceId);
        a.setMessageKey(messageKey);
        a.setRole(str(body.get("role")).isBlank() ? "user" : str(body.get("role")));
        a.setOwner(str(body.get("owner")).isBlank() ? "admin" : str(body.get("owner")));
        Object fav = body.get("favored");
        a.setFavored(fav instanceof Boolean b ? (b ? 1 : 0)
                : fav instanceof Number n ? (n.intValue() != 0 ? 1 : 0) : 0);
        Object rating = body.get("rating");
        int ratingValue = rating instanceof Number n ? n.intValue() : 0;
        a.setRating(ratingValue == 1 || ratingValue == -1 ? ratingValue : 0);
        a.setFeedbackCode(str(body.get("feedbackCode")));
        a.setFeedbackText(str(body.get("feedbackText")));
        mapper.upsertAction(a);
        return Result.ok(Map.of("messageKey", messageKey, "favored", a.getFavored()));
    }

    private String str(Object o) {
        return o == null ? "" : String.valueOf(o);
    }

    private int intOf(Object o) {
        return o instanceof Number n ? n.intValue() : 0;
    }
}
