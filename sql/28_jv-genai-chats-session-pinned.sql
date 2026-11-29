-- ============================================================
-- 28：会话置顶字段（幂等）
-- ============================================================
USE genai_chats;

SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_chats' AND TABLE_NAME = 'tb_chat_session'
    AND COLUMN_NAME = 'pinned'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE genai_chats.tb_chat_session ADD COLUMN pinned TINYINT NOT NULL DEFAULT 0 COMMENT ''1 置顶'' AFTER owner',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
