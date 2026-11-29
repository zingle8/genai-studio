-- ============================================================
-- 27：对话记录表增加点赞/点踩字段（幂等）
--     1 点赞 / -1 点踩 / 0 未评价
-- ============================================================
USE genai_chats;

SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_chats' AND TABLE_NAME = 'tb_chat_message_action'
    AND COLUMN_NAME = 'rating'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE genai_chats.tb_chat_message_action ADD COLUMN rating TINYINT NOT NULL DEFAULT 0 COMMENT ''1 点赞 -1 点踩 0 未评价'' AFTER favored',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
