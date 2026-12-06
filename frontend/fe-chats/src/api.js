/** 统一请求封装 */
export async function api(path, options = {}) {
  const token = localStorage.getItem('genai_token') || ''
  const headers = { 'Content-Type': 'application/json', ...(token ? { Authorization: token } : {}) }
  const res = await fetch(path, { ...options, headers: { ...headers, ...(options.headers || {}) } })
  return res.json()
}
export function getUser() {
  try { return JSON.parse(localStorage.getItem('genai_user') || 'null') } catch { return null }
}

/**
 * 模型路由统一调用封装（jv-genai-router，OpenAI 兼容）
 * 自动注入平台 API Key（localStorage.genai_model_api_key，管理面 ApiKey 页创建后复制）。
 * 平台内所有直连模型的调用（对话/向量/重排等）统一走此封装，避免 401。
 */
export const ROUTER_BASE = '' // 走 vite 代理 /v1 → http://localhost:38100（避免浏览器 CORS）

function responseHeaders(res) {
  const out = {}
  res.headers?.forEach((v, k) => { out[k] = v })
  return out
}

/**
 * 流式调用（SSE）：逐帧回调。
 * onDelta(正文增量, 累计正文)、onReasoning(思考增量, 累计思考)
 * 第五参 signal 用于中止；第六参 traceId 写入 X-Trace-Id，使调用与后端使用日志同源。
 * 返回值带 _headers / _cost：成本在流结束后才能算出，由 router 的 SSE 尾帧 jv_cost 回传。
 */
export async function routerStream(path, body, onDelta, onReasoning, signal, traceId) {
  const key = getModelApiKey()
  const headers = { 'Content-Type': 'application/json' }
  if (key) headers['Authorization'] = key.startsWith('Bearer ') ? key : 'Bearer ' + key
  if (traceId) headers['X-Trace-Id'] = traceId
  const res = await fetch(ROUTER_BASE + path, { headers, method: 'POST', body: JSON.stringify(body), signal })
  const _headers = responseHeaders(res)
  if (!res.ok || !res.body) {
    const err = await res.json().catch(() => ({}))
    return { code: res.status, error: err.error || { message: err.message || '模型调用失败' }, _headers }
  }
  const reader = res.body.getReader()
  const dec = new TextDecoder()
  let buf = '', content = '', reasoning = '', usage = null, finish = null, model = body.model || '', cost = null
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buf += dec.decode(value, { stream: true })
    const lines = buf.split('\n')
    buf = lines.pop()
    for (const line of lines) {
      const s = line.trim()
      if (!s.startsWith('data:')) continue
      const data = s.slice(5).trim()
      if (!data || data === '[DONE]') continue
      try {
        const j = JSON.parse(data)
        if (j.usage) usage = j.usage
        if (j.jv_cost != null && j.jv_cost !== '') cost = Number(j.jv_cost)
        if (j.model) model = j.model
        const ch = j.choices && j.choices[0]
        if (ch) {
          if (ch.finish_reason) finish = ch.finish_reason
          const d = ch.delta || ch.message || {}
          const rDelta = d.reasoning_content || ''
          if (rDelta) { reasoning += rDelta; if (onReasoning) onReasoning(rDelta, reasoning) }
          const delta = d.content || ''
          if (delta) { content += delta; if (onDelta) onDelta(delta, content) }
        }
      } catch (e) { /* 跳过不完整帧 */ }
    }
  }
  if (cost == null && _headers['x-usage-cost']) cost = Number(_headers['x-usage-cost'])
  return { model, choices: [{ message: { role: 'assistant', content, reasoning_content: reasoning }, finish_reason: finish || 'stop' }],
    usage: usage || {}, _stream: true, _headers, _cost: Number.isFinite(cost) ? cost : 0 }
}

export function getModelApiKey() {
  return localStorage.getItem('genai_model_api_key') || ''
}

export async function routerApi(path, options = {}) {
  const key = getModelApiKey()
  const headers = { 'Content-Type': 'application/json' }
  if (key) headers['Authorization'] = key.startsWith('Bearer ') ? key : 'Bearer ' + key
  const res = await fetch(ROUTER_BASE + path, { ...options, headers: { ...headers, ...(options.headers || {}) } })
  const _headers = responseHeaders(res)
  const body = await res.json().catch(() => ({}))
  if (!res.ok && body.error) return { code: res.status, message: body.error.message || '模型调用失败', _headers }
  if (!res.ok) return { ...body, code: res.status, _headers }
  const costHeader = _headers['x-usage-cost']
  return { ...body, _headers, _cost: body.jv_cost != null ? Number(body.jv_cost)
    : (costHeader ? Number(costHeader) : 0) }
}
