<template>
  <div>
    <div class="page-header"><div><div class="page-title">帮助与反馈</div><div class="page-subtitle">常见问题与问题反馈</div></div></div>
    <div class="card" style="margin-bottom:16px;">
      <div class="card-header"><b>常见问题</b></div>
      <div class="card-body" style="display:flex; flex-direction:column; gap:14px;">
        <div v-for="f in faqs" :key="f.q">
          <div style="font-weight:600; font-size:13.5px;">Q：{{ f.q }}</div>
          <div class="muted" style="font-size:13px; margin-top:4px; line-height:1.7;">A：{{ f.a }}</div>
        </div>
      </div>
    </div>
    <div class="card">
      <div class="card-header"><b>反馈渠道</b></div>
      <div class="card-body muted" style="font-size:13px; line-height:2;">
        接口调用、错误码与鉴权问题，可先在左侧「接口文档 → 模型广场」自助查询（调用流程 / 错误码与限流 / 统一错误码规范 / API Key 等）。<br/>
        平台问题请提交至内部工单系统（应用：app-genai-studio）。<br/>
        网关平台相关问题请联系平台组（jv-api-gateway）。
      </div>
    </div>
  </div>
</template>

<script setup>
const faqs = [
  { q: 'API Key 在哪里创建？', a: '左侧菜单「API Key」进入开发者控制台，创建后密钥仅展示一次，请立即保存。调用模型时通过 Authorization: Bearer sk-... 传入。' },
  { q: '体验中心的回复是真实模型吗？', a: '是真实模型。体验中心经统一路由网关（jv-genai-router）调用模型广场已上架的模型，本地 MLX 模型（mlx-* 前缀）在本机 Metal GPU 上推理，支持流式逐字输出。可在回复上方的模型标签看到实际调用的模型名。' },
  { q: '为什么有些回复带有「思考过程」？', a: '具备 thinking 能力的推理模型（如 mlx-glm-4.7-flash）会先输出思考过程再给出答案。思考内容在气泡上方以「思考过程」折叠按钮展示，默认收起，点击可展开查看；答案在下方气泡中，两者是独立字段（reasoning_content / content）。' },
  { q: '调用模型报错了，错误码怎么看？', a: '所有模块统一返回错误信封 {"type":"error","error":{"message","type","code","param"}}，外层 type 固定为 error 标识这是错误响应。code 为字符串错误码（如 invalid_api_key、rate_limit_exceeded、model_unavailable），type 为错误类别，message 可直接展示。完整错误码对照见左侧「接口文档 → 模型广场 → 统一错误码规范」。HTTP 状态码由响应行返回，不再放在 code 里。' },
  { q: '流式和普通返回的内容字段一样吗？', a: '一样。stream=false 返回完整 JSON，stream=true 返回 SSE 逐帧数据，两者的内容字段都是 role / content / reasoning_content，usage 均使用真实 token 数。前端可用同一套逻辑解析，无需区分两种模式。' },
  { q: '账单和成本数据从哪里来？', a: '账单来自计费服务（jv-genai-billing），按模型等级单价 × 实际 token 用量扣减；成本来自日志 T+1 聚合（jv-genai-costs）。调用明细可在「使用日志」查看，trace_id 关联请求内容与用量记录。' },
  { q: '忘记密码怎么办？', a: '账号体系统一在网关平台（jv-api-gateway-user），请联系平台管理员重置。' },
  { q: '新版本体图谱怎么编辑类 / 关系 / 属性 / 事件 / 时间 / 个体 / 约束？', a: '菜单「本体图谱 Onto」进入新版页面 → 顶栏点「✎ 编辑模式」（按钮变橙色「编辑模式：开」）→ 左栏点目标模块（如 01 实体类 Classes）→ 中栏「编辑工作区」用「＋ 新增 / 编辑选中 / 删除」操作。新增类填「类名 / 父类 / 说明」后点「保存」。规则 Rules 模块用独立的「＋ 新建规则」和每条的编辑表达式/启停/测试；约束用校验按钮；版本用提交/发布/回滚管道；函数与公理是派生只读视图，需通过改规则或类定义间接编辑。所有操作走真实后端 /api/onto/v2/...，落库并写审计。' },
  { q: '本体图谱的「组成要素定义」和 PROCESS 7 阶段怎么编辑？', a: '都需先开启「编辑模式」。① 组成要素定义：中栏顶部「组成要素定义 · {模块名}」卡片点「编辑定义」，改标题/说明/要点后点「保存定义」（存 tb_onto_def）。② PROCESS 阶段：点阶段条上某阶段（如 5 推理验证）→ 下方「阶段 N · 定义与交付」区点「编辑阶段」，改阶段目标/交付物后点「保存阶段」（存 tb_onto_stage），保存后阶段条同步更新。' },
  { q: '新版知识图谱怎么编辑节点 / 关系？', a: '菜单「知识图谱 Graph」进入新版页面 → 中栏画布工具栏点「✎ 编辑模式」→ 左栏用「＋节点 / ＋关系」新增，或点已有节点/边在 Inspector 里点「编辑 / 删除」。表单支持名称/类型/属性 JSON，提交后自动刷新图谱。本体来源的图谱是只读的（写守卫 403），需在图谱自身空间操作。' },
  { q: '什么是命令执行面板？怎么用 AI 生成操作命令？', a: '新版图谱和本体图谱右栏都有「命令执行」面板。手动语句：输入 Cypher / 本体操作语句 → 预览（含风险提示）→「确认执行」；AI 生成：切换到 AI 输入，用中文描述（如「新增一个客户类」「新增关系 worksIn 从A到B」）→ 生成命令预览 → 确认执行。危险语句（DROP/TRUNCATE 等）会被拦截，写操作必须确认后才执行，执行记录可在「审计记录」查看。' },
  { q: '新版 KB 知识库的黄金答案库 / 文件知识库怎么用？', a: '菜单「知识库kb」→「＋ 新建」，在连接配置上方选「知识库类型」：① 黄金答案库：建库后文档 Tab 工具栏出现「黄金问答管理」，可单条录入【问题/原因或参考文档/回复】，也可下载 CSV 模板批量上传 Excel/CSV；② 文件知识库：上传 txt/json/html/excel/pdf 自动解析为文本，结果里标注 parse_type 与降级说明。两种类型都和文档库一样可检索。' },
  { q: '编辑模式、命令执行这些操作会持久化吗？', a: '会。所有编辑都走真实后端 v2 接口并落库（MySQL 存知识库/本体定义，PostgreSQL 存图谱/本体数据），同步写审计与版本快照，刷新页面后仍在。图形过滤器只改可见集合、不改公理；拖拽节点位置默认不持久化（可用场景保存）。' }
]
</script>
