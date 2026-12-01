-- ============================================================
-- 知识库 KB v2 增量迁移（genai_kb）
-- 与 app/mapper/kb_mapper.py 的 migrate_ensure_v2() 等价。
-- 服务启动会自动执行 ensure 迁移；本文件供 DBA 审计 / 手工执行。
-- 所有语句幂等：已存在的列会报 Duplicate column，可安全忽略。
-- ============================================================

-- 文档：元数据 JSON（密级 / 负责人 / 标签 / 生效日期）
ALTER TABLE tb_kb_doc ADD COLUMN metadata TEXT DEFAULT '{}';

-- 分块：明细增强字段（索引名 / 类型 / 问答 / 标签 / 状态 / 使用 / 命中 / 更新时间）
ALTER TABLE tb_kb_chunk ADD COLUMN chunk_type VARCHAR(32) DEFAULT 'general';
ALTER TABLE tb_kb_chunk ADD COLUMN name VARCHAR(512) DEFAULT '';
ALTER TABLE tb_kb_chunk ADD COLUMN qa TEXT DEFAULT '';
ALTER TABLE tb_kb_chunk ADD COLUMN tags TEXT DEFAULT '[]';
ALTER TABLE tb_kb_chunk ADD COLUMN chunk_status VARCHAR(32) DEFAULT 'indexed';
ALTER TABLE tb_kb_chunk ADD COLUMN use_count INT DEFAULT 0;
ALTER TABLE tb_kb_chunk ADD COLUMN hit_count INT DEFAULT 0;
ALTER TABLE tb_kb_chunk ADD COLUMN updated_at DATETIME DEFAULT CURRENT_TIMESTAMP;

-- 存量分块补默认值（不覆盖已有编辑）
UPDATE tb_kb_chunk SET name = CONCAT('分块 #', idx + 1) WHERE name IS NULL OR name = '';
UPDATE tb_kb_chunk SET chunk_status = 'indexed' WHERE chunk_status IS NULL;
UPDATE tb_kb_chunk SET tags = '[]' WHERE tags IS NULL;
UPDATE tb_kb_chunk SET qa = '{}' WHERE qa IS NULL;

-- 版本快照表
CREATE TABLE IF NOT EXISTS tb_kb_version (
  id INT AUTO_INCREMENT PRIMARY KEY,
  kb_id INT NOT NULL,
  version VARCHAR(64) NOT NULL,
  remark TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  snapshot TEXT,
  doc_count INT DEFAULT 0,
  chunk_count INT DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_kb_version_kb ON tb_kb_version(kb_id);
