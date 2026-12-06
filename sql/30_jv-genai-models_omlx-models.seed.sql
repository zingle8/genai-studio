-- ============================================================
-- 30：模型广场 / 模型管理补齐本地 oMLX 模型（http://127.0.0.1:8888）
--     来源：GET http://127.0.0.1:8888/v1/models（Bearer 密钥见 ~/.omlx/settings.json）
--     链路：调用方 -> jv-genai-router(38100) -> oMLX(8888)
--     接口：OpenAI 兼容 /v1/chat/completions、/chat/completions + Anthropic 兼容 /v1/messages
--     平台对外名统一 omlx- 前缀，real_name 保留 oMLX 原生模型 ID。
--     默认体验模型：omlx-gemma4-26b-a4b（当前已加载的 Gemma4 26B A4B）。
-- ============================================================
USE genai_models;

INSERT INTO tb_model_info
  (name, real_name, provider, vendor, api_format, base_url, api_key, url_paths,
   category, tier, context_len, max_tokens, top_p, top_k, temperature, status, description)
SELECT s.name, s.real_name, '本地 oMLX', 'oMLX', 'openai', 'http://127.0.0.1:8888', 'abcd',
       '[{"path":"/v1/chat/completions","format":"openai"},{"path":"/chat/completions","format":"openai"},{"path":"/v1/messages","format":"anthropic"}]',
       s.category, '免费', s.context_len, 12000, 0.9, 50, 0.7, 1, s.description
FROM (
  SELECT 'omlx-glm-4.7-flash-4bit' AS name, 'GLM-4.7-Flash-4bit' AS real_name,
         '文本生成' AS category, 202752 AS context_len,
         '本地 oMLX GLM-4.7-Flash 4bit（Mac 原生推理，OpenAI 兼容 + Anthropic Messages）' AS description
  UNION ALL SELECT 'omlx-inkling-2-mini-oq4e-mtp', 'Inkling-2-Mini-oQ4e-mtp',
         '多模态', 1048576, '本地 oMLX Inkling-2-Mini oQ4e MTP（长上下文多模态推理，OpenAI 兼容 + Anthropic Messages）'
  UNION ALL SELECT 'omlx-qwen3.8-27b-4bit', 'Qwen3.8-27B-4bit',
         '多模态', 262144, '本地 oMLX Qwen3.8-27B 4bit（多模态推理，OpenAI 兼容 + Anthropic Messages）'
  UNION ALL SELECT 'omlx-gemma4-26b-a4b', 'gemma-4-26b-a4b-it-4bit',
         '多模态', 262144, '本地 oMLX Gemma4 26B A4B IT 4bit（体验中心默认模型，已加载，OpenAI 兼容 + Anthropic Messages）'
  UNION ALL SELECT 'omlx-gemma4-e4b', 'gemma-4-e4b-it-4bit',
         '多模态', 131072, '本地 oMLX Gemma4 E4B IT 4bit（轻量多模态，OpenAI 兼容 + Anthropic Messages）'
) s
WHERE NOT EXISTS (SELECT 1 FROM tb_model_info m WHERE m.name = s.name);

-- 已有库补齐 Anthropic 兼容接口（幂等，可重复执行）
UPDATE tb_model_info
SET url_paths = REPLACE(url_paths, ']', ',{"path":"/v1/messages","format":"anthropic"}]')
WHERE name LIKE 'omlx-%' AND url_paths NOT LIKE '%/v1/messages%';

