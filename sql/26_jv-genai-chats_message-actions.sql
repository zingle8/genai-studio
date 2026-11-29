-- ============================================================
-- 26：体验中心消息操作（收藏 / 反馈）与反馈维度
--   用户的对话记录表：tb_chat_message_action
--   反馈内容维度表：tb_chat_feedback_dim
--   幂等执行：CREATE TABLE IF NOT EXISTS + INSERT IGNORE
-- ============================================================
USE genai_chats;

CREATE TABLE IF NOT EXISTS tb_chat_feedback_dim (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(64) NOT NULL COMMENT '反馈编码',
  label VARCHAR(128) NOT NULL COMMENT '展示文案',
  sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序',
  status TINYINT NOT NULL DEFAULT 1 COMMENT '1 启用 0 停用',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_feedback_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='反馈内容维度（展示与用户选择）';

INSERT IGNORE INTO tb_chat_feedback_dim(code, label, sort_order, status) VALUES
  ('accurate',   '回答准确',   10, 1),
  ('helpful',    '有帮助',     20, 1),
  ('incomplete', '内容不完整', 30, 1),
  ('inaccurate', '内容不准确', 40, 1),
  ('format',     '格式混乱',   50, 1),
  ('slow',       '响应过慢',   60, 1),
  ('other',      '其他',       99, 1);

CREATE TABLE IF NOT EXISTS tb_chat_message_action (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  session_id BIGINT NOT NULL COMMENT '会话 ID',
  trace_id VARCHAR(64) NOT NULL DEFAULT '' COMMENT '轮次 ID',
  message_key VARCHAR(128) NOT NULL COMMENT '消息定位：当前轮次内 role:index',
  role VARCHAR(16) NOT NULL COMMENT 'user / assistant',
  owner VARCHAR(64) NOT NULL DEFAULT 'admin' COMMENT '操作用户',
  favored TINYINT NOT NULL DEFAULT 0 COMMENT '1 已收藏',
  rating TINYINT NOT NULL DEFAULT 0 COMMENT '1 点赞 -1 点踩 0 未评价',
  feedback_code VARCHAR(64) NOT NULL DEFAULT '' COMMENT '反馈维度编码，多个用逗号分隔',
  feedback_text TEXT COMMENT '补充说明',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_message_action (session_id, trace_id, message_key, owner),
  KEY idx_action_session (session_id),
  KEY idx_action_favored (owner, favored)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户对话记录（消息收藏与反馈）';
