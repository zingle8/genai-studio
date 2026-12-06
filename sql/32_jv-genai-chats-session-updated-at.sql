-- ============================================================
-- 32：会话活跃时间排序 & 消息耗时字段（幂等）
-- ============================================================
USE genai_chats;

-- tb_chat_session.updated_at：批量落库后刷新，列表按 pinned DESC, updated_at DESC 排序
SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_chats' AND TABLE_NAME = 'tb_chat_session'
    AND COLUMN_NAME = 'updated_at'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE genai_chats.tb_chat_session ADD COLUMN updated_at DATETIME NULL AFTER created_at',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

UPDATE genai_chats.tb_chat_session SET updated_at = created_at WHERE updated_at IS NULL;

SET @sql = (
  SELECT IF(COLUMN_TYPE = 'datetime',
    'ALTER TABLE genai_chats.tb_chat_session MODIFY COLUMN updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP',
    'SELECT 1')
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_chats' AND TABLE_NAME = 'tb_chat_session'
    AND COLUMN_NAME = 'updated_at'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- tb_chat_message.duration_ms：ChatMapper 已在使用，历史分区表补齐该列
SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_chats' AND TABLE_NAME = 'tb_chat_message'
    AND COLUMN_NAME = 'duration_ms'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE genai_chats.tb_chat_message ADD COLUMN duration_ms INT NOT NULL DEFAULT 0 AFTER completion_tokens',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @idx_exists = (
  SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = 'genai_chats' AND TABLE_NAME = 'tb_chat_session'
    AND INDEX_NAME = 'idx_session_updated'
);
SET @sql = IF(@idx_exists = 0,
  'CREATE INDEX idx_session_updated ON genai_chats.tb_chat_session (pinned, updated_at)',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
