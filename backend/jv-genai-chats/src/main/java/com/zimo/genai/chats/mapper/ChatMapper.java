package com.zimo.genai.chats.mapper;

import com.zimo.genai.chats.entity.ChatMessage;
import com.zimo.genai.chats.entity.ChatMessageAction;
import com.zimo.genai.chats.entity.ChatSession;
import com.zimo.genai.chats.entity.FeedbackDim;
import org.apache.ibatis.annotations.*;

import java.util.List;

@Mapper
public interface ChatMapper {

    @Select("SELECT * FROM tb_chat_session ORDER BY pinned DESC, updated_at DESC, id DESC LIMIT #{offset}, #{size}")
    List<ChatSession> listSessions(@Param("offset") long offset, @Param("size") int size);

    @Select("SELECT COUNT(*) FROM tb_chat_session")
    long countSessions();

    @Insert("INSERT INTO tb_chat_session(title, owner) VALUES(#{title}, #{owner})")
    @Options(useGeneratedKeys = true, keyProperty = "id")
    int insertSession(ChatSession s);

    @Update("UPDATE tb_chat_session SET title=#{title} WHERE id=#{id}")
    int renameSession(ChatSession s);

    @Update("UPDATE tb_chat_session SET pinned=#{pinned} WHERE id=#{id}")
    int pinSession(@Param("id") Long id, @Param("pinned") Integer pinned);

    @Delete("DELETE FROM tb_chat_message_action WHERE session_id=#{id}")
    int deleteActionsBySession(@Param("id") Long id);

    @Delete("DELETE FROM tb_chat_message WHERE session_id=#{id}")
    int deleteMessagesBySession(@Param("id") Long id);

    @Delete("DELETE FROM tb_chat_session WHERE id=#{id}")
    int deleteSession(@Param("id") Long id);

    @Update("UPDATE tb_chat_session SET updated_at=NOW() WHERE id=#{id}")
    int touchSession(@Param("id") Long id);

    @Select("SELECT id, session_id AS sessionId, role, content, reasoning_content AS reasoningContent, model, trace_id AS traceId, "
            + "prompt_tokens AS promptTokens, completion_tokens AS completionTokens, duration_ms AS durationMs, cost, created_at AS createdAt "
            + "FROM tb_chat_message WHERE session_id=#{sessionId} ORDER BY id ASC")
    List<ChatMessage> listMessages(@Param("sessionId") Long sessionId);

    @Select("SELECT id, session_id AS sessionId, role, content, reasoning_content AS reasoningContent, model, trace_id AS traceId, "
            + "prompt_tokens AS promptTokens, completion_tokens AS completionTokens, duration_ms AS durationMs, cost, created_at AS createdAt "
            + "FROM tb_chat_message WHERE session_id=#{sessionId} AND trace_id=#{traceId} ORDER BY id ASC")
    List<ChatMessage> listMessagesByTrace(@Param("sessionId") Long sessionId, @Param("traceId") String traceId);

    @Insert("INSERT INTO tb_chat_message(session_id, role, content, reasoning_content, model, trace_id, prompt_tokens, completion_tokens, duration_ms, cost) "
            + "VALUES(#{sessionId}, #{role}, #{content}, #{reasoningContent}, #{model}, #{traceId}, #{promptTokens}, #{completionTokens}, #{durationMs}, #{cost})")
    @Options(useGeneratedKeys = true, keyProperty = "id")
    int insertMessage(ChatMessage m);

    /** 一轮消息批量插入：同一事务内由 Controller 调用，避免逐条 SQL 往返 */
    @Insert({
            "<script>",
            "INSERT INTO tb_chat_message(session_id, role, content, reasoning_content, model, trace_id, prompt_tokens, completion_tokens, duration_ms, cost) VALUES",
            "<foreach collection='messages' item='m' separator=','>",
            "(#{m.sessionId}, #{m.role}, #{m.content}, #{m.reasoningContent}, #{m.model}, #{m.traceId}, #{m.promptTokens}, #{m.completionTokens}, #{m.durationMs}, #{m.cost})",
            "</foreach>",
            "</script>"
    })
    int insertMessages(@Param("messages") List<ChatMessage> messages);

    /** 重新生成：按会话+消息 id 原位更新 assistant 回复 */
    @Update("UPDATE tb_chat_message SET content=#{content}, reasoning_content=#{reasoningContent}, "
            + "model=#{model}, trace_id=#{traceId}, prompt_tokens=#{promptTokens}, "
            + "completion_tokens=#{completionTokens}, duration_ms=#{durationMs}, cost=#{cost} "
            + "WHERE id=#{id} AND session_id=#{sessionId} AND role='assistant'")
    int updateMessage(ChatMessage m);

    @Select("SELECT id, code, label, sort_order AS sortOrder FROM tb_chat_feedback_dim "
            + "WHERE status=1 ORDER BY sort_order ASC, id ASC")
    List<FeedbackDim> listFeedbackDims();

    @Select("SELECT id, session_id AS sessionId, trace_id AS traceId, message_key AS messageKey, role, owner, "
            + "favored, rating, feedback_code AS feedbackCode, feedback_text AS feedbackText, created_at AS createdAt, updated_at AS updatedAt "
            + "FROM tb_chat_message_action WHERE session_id=#{sessionId} AND owner=#{owner}")
    List<ChatMessageAction> listActions(@Param("sessionId") Long sessionId, @Param("owner") String owner);

    @Insert("INSERT INTO tb_chat_message_action(session_id, trace_id, message_key, role, owner, favored, rating, feedback_code, feedback_text) "
            + "VALUES(#{sessionId}, #{traceId}, #{messageKey}, #{role}, #{owner}, #{favored}, #{rating}, #{feedbackCode}, #{feedbackText}) "
            + "ON DUPLICATE KEY UPDATE favored=VALUES(favored), rating=VALUES(rating), feedback_code=VALUES(feedback_code), "
            + "feedback_text=VALUES(feedback_text), role=VALUES(role)")
    int upsertAction(ChatMessageAction a);
}
