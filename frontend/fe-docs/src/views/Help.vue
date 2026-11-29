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
  { q: '忘记密码怎么办？', a: '账号体系统一在网关平台（jv-api-gateway-user），请联系平台管理员重置。' }
]
</script>
