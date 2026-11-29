package com.zimo.genai.chats.entity;

import java.time.LocalDateTime;

/** 用户对话记录：单条消息的收藏与反馈 */
public class ChatMessageAction {
    private Long id;
    private Long sessionId;
    private String traceId;
    private String messageKey;
    private String role;
    private String owner = "admin";
    private Integer favored = 0;
    private Integer rating = 0;          // 1 点赞 / -1 点踩 / 0 未评价
    private String feedbackCode = "";
    private String feedbackText;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getSessionId() { return sessionId; }
    public void setSessionId(Long sessionId) { this.sessionId = sessionId; }
    public String getTraceId() { return traceId; }
    public void setTraceId(String traceId) { this.traceId = traceId; }
    public String getMessageKey() { return messageKey; }
    public void setMessageKey(String messageKey) { this.messageKey = messageKey; }
    public String getRole() { return role; }
    public void setRole(String role) { this.role = role; }
    public String getOwner() { return owner; }
    public void setOwner(String owner) { this.owner = owner; }
    public Integer getFavored() { return favored; }
    public void setFavored(Integer favored) { this.favored = favored; }
    public Integer getRating() { return rating; }
    public void setRating(Integer rating) { this.rating = rating; }
    public String getFeedbackCode() { return feedbackCode; }
    public void setFeedbackCode(String feedbackCode) { this.feedbackCode = feedbackCode; }
    public String getFeedbackText() { return feedbackText; }
    public void setFeedbackText(String feedbackText) { this.feedbackText = feedbackText; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) { this.createdAt = createdAt; }
    public LocalDateTime getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(LocalDateTime updatedAt) { this.updatedAt = updatedAt; }
}
