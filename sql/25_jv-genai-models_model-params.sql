-- ============================================================
-- 25：模型输出/采样参数落库（模型广场注册、展示、网关默认值注入）
--     文本大模型 / 多模态大模型：max_tokens = 12000
--     Ollama 本地模型：max_tokens = 6000（通用值减半）
--     top_p / top_k / temperature / context_len 同步在管理面与广场展示
--     幂等：MySQL 5.7 不支持 ADD COLUMN IF NOT EXISTS，用 information_schema 判断
-- ============================================================
USE genai_models;

SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_models' AND TABLE_NAME = 'tb_model_info'
    AND COLUMN_NAME = 'max_tokens'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE genai_models.tb_model_info ADD COLUMN max_tokens INT NULL DEFAULT 12000 COMMENT ''最大输出 token 数（文本/多模态默认 12000，Ollama 默认 6000）'' AFTER context_len',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_models' AND TABLE_NAME = 'tb_model_info'
    AND COLUMN_NAME = 'top_p'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE genai_models.tb_model_info ADD COLUMN top_p DECIMAL(10,4) NULL DEFAULT 0.9000 COMMENT ''核采样概率阈值'' AFTER max_tokens',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_models' AND TABLE_NAME = 'tb_model_info'
    AND COLUMN_NAME = 'top_k'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE genai_models.tb_model_info ADD COLUMN top_k INT NULL DEFAULT 50 COMMENT ''Top-K 采样'' AFTER top_p',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = 'genai_models' AND TABLE_NAME = 'tb_model_info'
    AND COLUMN_NAME = 'temperature'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE genai_models.tb_model_info ADD COLUMN temperature DECIMAL(10,4) NULL DEFAULT 0.7000 COMMENT ''采样温度'' AFTER top_k',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 存量数据补齐：文本/多模态 12000，Ollama 6000，其余空值按 12000 兜底
UPDATE tb_model_info SET max_tokens = 12000 WHERE max_tokens IS NULL;
UPDATE tb_model_info SET max_tokens = 12000
WHERE category IN ('文本生成', '多模态')
  AND provider NOT LIKE '%Ollama%' AND vendor NOT LIKE '%Ollama%';
UPDATE tb_model_info SET max_tokens = 6000
WHERE provider LIKE '%Ollama%' OR vendor LIKE '%Ollama%';

UPDATE tb_model_info SET top_p = 0.9000 WHERE top_p IS NULL;
UPDATE tb_model_info SET top_k = 50 WHERE top_k IS NULL;
UPDATE tb_model_info SET temperature = 0.7000 WHERE temperature IS NULL;
