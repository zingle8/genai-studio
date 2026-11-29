-- ============================================================
-- 29：模型广场补齐 OpenRouter 当前热门云端模型
--     来源：https://openrouter.ai/models（2026-11 最新榜单）
--     模型名 / model id 对齐 OpenRouter 页面；Logo 使用其官方品牌 SVG
--     链路：调用方 -> jv-genai-router(38100) -> OpenRouter https://openrouter.ai/api/v1
--     说明：外部模型需在平台配置 OpenRouter API Key 后方可实际调用；
--           本脚本仅登记模型信息，供模型广场展示与筛选。
-- ============================================================
USE genai_models;

DROP TEMPORARY TABLE IF EXISTS tmp_openrouter_models;
CREATE TEMPORARY TABLE tmp_openrouter_models (
  name        VARCHAR(128) NOT NULL,
  real_name   VARCHAR(128) NOT NULL,
  vendor      VARCHAR(64)  NOT NULL,
  category    VARCHAR(32)  NOT NULL,
  tier        VARCHAR(16)  NOT NULL,
  context_len INT NULL,
  max_tokens  INT NULL,
  description VARCHAR(512) NOT NULL
);

INSERT INTO tmp_openrouter_models
  (name, real_name, vendor, category, tier, context_len, max_tokens, description) VALUES
('LingDT Decision Fast 1.0', 'antdigital/lingdt-decision-fast-1.0:free', 'Ant Digital', '判断', '免费', 32768, 8192,
 'Ant Digital 决策推理模型（免费版），面向工具调用与结构化决策场景'),
('LingSante 3.1 Air VL', 'inclusionai/lingsante-3.1-air-vl', 'inclusionAI', '多模态', '标准', 131072, 32768,
 'inclusionAI 医疗视觉语言模型，124B 总参 / 5.5B 激活 MoE，支持文本与图像输入'),
('Seed-TTS 3.0', 'bytedance-seed/seed-tts-3-0', 'ByteDance Seed', '语音', '标准', 32768, 8192,
 '字节跳动 Seed 语音合成模型，支持多语种与自然音色克隆'),
('Solar Pro 4 Contributor', 'upstage/solar-pro-4-contributor', 'Upstage', '文本生成', '标准', 524288, 131072,
 'Upstage Solar Pro 4 数据贡献优惠版，52 万上下文旗舰文本模型'),
('Solar Mini 4.5', 'upstage/solar-mini-4-5', 'Upstage', '文本生成', '标准', 524288, 131072,
 'Upstage Solar Mini 4.5 预览版，35B 总参 / 3B 激活 MoE，52 万上下文轻量模型'),
('MiMo-V2.6-Flash-MOPD', 'xiaomi/mimo-v2.6-flash-mopd', 'Xiaomi', '文本生成', '标准', 262144, 32768,
 '小米 MiMo 系列轻量快速模型，面向高并发对话与 Agent 场景'),
('Inkling 2 Mini', 'thinkingmachines/inkling-2-mini', 'Thinking Machines', '文本生成', '标准', 131072, 32768,
 'Thinking Machines Inkling 2 Mini 轻量推理模型'),
('DaisyRose 27B', 'radixark/daisyrose-27b', 'RadixArk', '文本生成', '标准', 131072, 32768,
 'RadixArk DaisyRose 27B 通用文本生成模型'),
('Pplx Embed V2 Context 0.6B', 'perplexity/pplx-embed-v2-context-0.6b', 'Perplexity', '向量', '标准', 32768, 8192,
 'Perplexity 上下文向量模型 0.6B，适合轻量语义检索与 RAG'),
('Pplx Embed V2 Context 9B', 'perplexity/pplx-embed-v2-context-9b', 'Perplexity', '向量', '标准', 32768, 8192,
 'Perplexity 上下文向量模型 9B，高精度长文本语义表示'),
('Groundhog 1', 'baseten/groundhog-1', 'Baseten', '文本生成', '标准', 131072, 32768,
 'Baseten Groundhog 1 通用文本生成模型'),
('Bison 1', 'baseten/bison-1', 'Baseten', '文本生成', '标准', 131072, 32768,
 'Baseten Bison 1 通用文本生成模型'),
('Qwen3 TTS 1.7B', 'qwen/qwen3-tts-1.7b', 'Qwen', '语音', '免费', 32768, 8192,
 '通义千问 Qwen3 语音合成模型（1.7B），支持多语种语音生成'),
('Gemini 2.5 Pro TTS', 'google/gemini-2.5-pro-tts', 'Google', '语音', '标准', 1048576, 65536,
 'Google Gemini 2.5 Pro 语音合成模型，支持高保真语音生成'),
('Gemini 2.5 Flash TTS', 'google/gemini-2.5-flash-tts', 'Google', '语音', '标准', 1048576, 65536,
 'Google Gemini 2.5 Flash 语音合成模型，低延迟语音生成'),
('Pixtral Large 2502', 'mistralai/pixtral-large-2502', 'Mistral AI', '多模态', '标准', 131072, 32768,
 'Mistral Pixtral Large 视觉语言模型，支持高分辨率图像理解'),
('Gemini 4 Neon', 'google/gemini-4-neon', 'Google', '文本生成', '旗舰', 1048576, 65536,
 'Google Gemini 4 Neon 旗舰模型，百万级上下文与强推理能力'),
('Gemini 4 Neon (batch)', 'google/gemini-4-neon:batch', 'Google', '文本生成', '免费', 1048576, 65536,
 'Google Gemini 4 Neon 批处理版本，适合离线大批量任务'),
('Avatar 6 Turbo', 'heygen/heygen-avatar-6-turbo', 'HeyGen', '视频', '标准', 32768, 8192,
 'HeyGen 数字人视频生成（极速版），支持文本驱动虚拟形象'),
('Avatar 6', 'heygen/heygen-avatar-6', 'HeyGen', '视频', '标准', 32768, 8192,
 'HeyGen 数字人视频生成，高拟真虚拟形象与多语种口型同步');

INSERT INTO tb_model_info
  (name, real_name, provider, vendor, api_format, base_url, api_key, url_paths,
   category, tier, context_len, max_tokens, status, description)
SELECT t.name, t.real_name, 'OpenRouter', t.vendor, 'openai', 'https://openrouter.ai/api/v1', '',
       '[{"path":"/chat/completions","format":"openai"}]',
       t.category, t.tier, t.context_len, t.max_tokens, 1, t.description
FROM tmp_openrouter_models t
WHERE NOT EXISTS (SELECT 1 FROM tb_model_info m WHERE m.name = t.name);

DROP TEMPORARY TABLE tmp_openrouter_models;

-- 腾讯云元宝等本地已有模型不受影响；本脚本仅新增，不修改既有记录。
