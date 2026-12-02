-- ============================================================
-- 知识库 KB v2：黄金答案库（golden_answer）扩展迁移（genai_kb）
-- 服务启动会自动执行 ensure 建表；本文件供 DBA 审计 / 手工执行。
-- 幂等：重复执行不会破坏存量数据。
-- ============================================================

-- 黄金问答记录：每条问答对应一条 tb_kb_doc（source='answer'）与若干 tb_kb_chunk
CREATE TABLE IF NOT EXISTS tb_kb_answer (
  id INT AUTO_INCREMENT PRIMARY KEY,
  kb_id INT NOT NULL,
  doc_id INT DEFAULT 0,
  question TEXT,
  reason TEXT,
  answer TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_kb_answer_kb (kb_id)
);

-- 文档解析方式标注（由 doc_add 写入 metadata JSON，此处为审计说明）
-- metadata 示例：{"parse_type":"pdf","parse_note":"缺少 pypdf / pdfplumber，已按纯文本兜底入库"}
-- tb_kb_doc.metadata 由启动 ensure 的 migrate_ensure_v2 添加，无需重复变更。
