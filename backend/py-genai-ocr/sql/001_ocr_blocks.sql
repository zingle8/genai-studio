-- OCR 任务表结构升级：新增 blocks（结构化 bbox 文本块，JSON 字符串）
-- 运行时由 app/mapper/ocr_mapper.py 的 ensure_columns() 自动做等价 ALTER，
-- 本文件用于人工核对 / 备份库手工升级。

-- 全新库建表参考（含 blocks）：
-- CREATE TABLE IF NOT EXISTS tb_ocr_task(
--   id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(512) NOT NULL,
--   engine VARCHAR(64) DEFAULT 'auto', size INT DEFAULT 0,
--   status VARCHAR(32) DEFAULT 'pending',
--   text TEXT, error TEXT, cost_ms INT DEFAULT 0,
--   prompt TEXT, image_path VARCHAR(1024), blocks TEXT,
--   created_at DATETIME DEFAULT CURRENT_TIMESTAMP);

-- 存量库升级：
ALTER TABLE tb_ocr_task
  ADD COLUMN blocks TEXT COMMENT '结构化识别块 JSON：[{id,type,label,x,y,w,h,size,bold,mono,conf,text}]';
