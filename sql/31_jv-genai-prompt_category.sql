-- 提示词模板：新增分类字段与更新时间（幂等，可重复执行）
-- 1) tb_prompt_template.category      分类（领域/行业，替代前端按标签猜分类）
-- 2) tb_prompt_template.updated_at    更新时间（用于排序与审计）
USE genai_prompt;

SET @db := 'genai_prompt';

-- category
SET @ddl := (SELECT IF(COUNT(*) = 0,
  'ALTER TABLE tb_prompt_template ADD COLUMN category varchar(32) NOT NULL DEFAULT ''其他'' AFTER tags',
  'SELECT ''category exists''')
  FROM information_schema.columns
  WHERE table_schema = @db AND table_name = 'tb_prompt_template' AND column_name = 'category');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- updated_at
SET @ddl := (SELECT IF(COUNT(*) = 0,
  'ALTER TABLE tb_prompt_template ADD COLUMN updated_at datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP AFTER created_at',
  'SELECT ''updated_at exists''')
  FROM information_schema.columns
  WHERE table_schema = @db AND table_name = 'tb_prompt_template' AND column_name = 'updated_at');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 索引（状态 + 分类）
SET @idx := (SELECT IF(COUNT(*) = 0,
  'CREATE INDEX idx_prompt_status_category ON tb_prompt_template(status, category)',
  'SELECT ''index exists''')
  FROM information_schema.statistics
  WHERE table_schema = @db AND table_name = 'tb_prompt_template' AND index_name = 'idx_prompt_status_category');
PREPARE stmt FROM @idx; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 历史数据回填分类：仅处理仍为默认值「其他」的已知模板，可重复执行
UPDATE tb_prompt_template SET category = CASE name
  WHEN '通用助手'            THEN '通用'
  WHEN '代码评审'            THEN '编程开发'
  WHEN '知识库问答'          THEN 'RAG 问答'
  WHEN '文案润色'            THEN '办公效能'
  WHEN '中英互译'            THEN '翻译'
  WHEN '文章摘要'            THEN '办公效能'
  WHEN 'SQL 生成'            THEN '编程开发'
  WHEN '角色扮演面试官'      THEN '教育培训'
  WHEN '周报生成'            THEN '办公效能'
  WHEN '儿童科普'            THEN '教育培训'
  WHEN '医疗健康顾问'        THEN '医疗健康'
  WHEN '法律咨询助手'        THEN '法律'
  WHEN '金融分析师'          THEN '金融'
  WHEN '营销文案专家'        THEN '市场营销'
  WHEN '电商详情页写手'      THEN '电商'
  WHEN 'HR 面试评估官'       THEN '人力资源'
  WHEN '客服话术生成'        THEN '客服'
  WHEN '数据分析专家'        THEN '数据分析'
  WHEN '产品需求拆解'        THEN '产品'
  WHEN '教案设计助手'        THEN '教育培训'
  WHEN '代码评审专家'        THEN '编程开发'
  WHEN '运维故障排查'        THEN 'IT 运维'
  WHEN '学术论文润色'        THEN '学术科研'
  WHEN '小红书种草文案'      THEN '新媒体'
  WHEN 'Python 导师'         THEN '编程开发'
  WHEN '旅行规划师'          THEN '生活服务'
  WHEN '简历优化专家'        THEN '人力资源'
  WHEN '媒体公关声明'        THEN '市场营销'
  ELSE category
END
WHERE category = '其他' AND name IN (
  '通用助手','代码评审','知识库问答','文案润色','中英互译','文章摘要','SQL 生成','角色扮演面试官',
  '周报生成','儿童科普','医疗健康顾问','法律咨询助手','金融分析师','营销文案专家','电商详情页写手',
  'HR 面试评估官','客服话术生成','数据分析专家','产品需求拆解','教案设计助手','代码评审专家',
  '运维故障排查','学术论文润色','小红书种草文案','Python 导师','旅行规划师','简历优化专家','媒体公关声明'
);
