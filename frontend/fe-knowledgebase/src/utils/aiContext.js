/**
 * 全局 AI 上下文：API Key / LLM / Embedding / Reranker 的拉取、持久化与请求头。
 * 三个 V2 页面（知识库 / 知识图谱 / 本体）共用同一份实现，选择结果跨页面保持一致。
 * 说明：后端 Python 服务目前尚未消费这些请求头，透传是为了后续统一走 jv-genai-router。
 */
const LS_KEY = 'genai_ctx_key_id'
const LS_LLM = 'genai_ctx_llm_model'
const LS_EMB = 'genai_ctx_embedding_model'
const LS_RR = 'genai_ctx_reranker_model'

export const ctxState = {
  keys: [],
  models: [],
  loading: false,
  loaded: false,
  error: ''
}

function authHeader() {
  const token = localStorage.getItem('genai_token') || ''
  return token ? { Authorization: token } : {}
}

async function getJson(url) {
  const res = await fetch(url, { headers: authHeader() })
  return res.json()
}

/** 拉取可用 Key 与已上架模型（已拉取过则直接复用，force 强制刷新） */
export async function ensureContext(force = false) {
  if (ctxState.loaded && !force) return ctxState
  ctxState.loading = true
  ctxState.error = ''
  try {
    const [kRes, mRes] = await Promise.all([
      getJson('/api/apikeys/usable').catch(() => null),
      getJson('/api/models?status=1&size=200').catch(() => null)
    ])
    const keys = kRes && kRes.code === 0 && Array.isArray(kRes.data) ? kRes.data : []
    const models = mRes && mRes.code === 0 && mRes.data && Array.isArray(mRes.data.list) ? mRes.data.list : []
    ctxState.keys = keys
    ctxState.models = models
    ctxState.loaded = keys.length > 0 || models.length > 0
    if (!keys.length) ctxState.error = '暂无可用 API Key，请先在开发者中心创建'
    // 默认选「全部模型」的 Key，其次第一个
    if (!currentKey() && keys.length) {
      const full = keys.find(k => !k.models || !k.models.length)
      localStorage.setItem(LS_KEY, String((full || keys[0]).id))
    }
    // 已选模型可能已下线或换了 Key，统一校正，避免带着失效模型名去调网关
    if (models.length) reconcileLlm(models)
  } catch (e) {
    ctxState.error = '加载 AI 上下文失败：' + (e.message || e)
  } finally {
    ctxState.loading = false
  }
  return ctxState
}

/** 让已选模型与后端模型清单保持一致：失效时回退到当前 Key 可用的第一个模型 */
export function reconcileLlm(models) {
  const allowed = modelsForCurrentKey()
  const list = allowed.length ? allowed : (Array.isArray(models) ? models : [])
  if (!list.length) return localStorage.getItem(LS_LLM) || ''
  const cur = localStorage.getItem(LS_LLM) || ''
  if (cur) {
    if (list.some(m => m.name === cur)) return cur
    // 旧版本存的是上游真实模型名，统一改回平台模型名（请求头走名称→realName 路由）
    const byReal = list.find(m => m.realName === cur)
    if (byReal) {
      localStorage.setItem(LS_LLM, byReal.name)
      return byReal.name
    }
  }
  const next = list[0].name
  localStorage.setItem(LS_LLM, next)
  return next
}

export function dropLlm() {
  localStorage.removeItem(LS_LLM)
}

export function currentKey() {
  const id = Number(localStorage.getItem(LS_KEY) || 0)
  return ctxState.keys.find(k => Number(k.id) === id) || null
}

export function setKey(id) {
  localStorage.setItem(LS_KEY, String(id))
  // Key 变了，若已选模型不在新 Key 白名单内则回退到第一个可用模型
  const allowed = modelsForCurrentKey()
  const llm = localStorage.getItem(LS_LLM)
  if (allowed.length && !allowed.some(m => m.name === llm)) {
    localStorage.setItem(LS_LLM, allowed[0].name)
  }
}

/** 当前 Key 可调用的模型；models 为 null 表示不限 */
export function modelsForCurrentKey() {
  const key = currentKey()
  if (!key || !key.models || !key.models.length) return ctxState.models
  const allow = new Set(key.models)
  return ctxState.models.filter(m => allow.has(m.name) || allow.has(m.realName))
}

export function currentLlm() {
  return localStorage.getItem(LS_LLM) || ''
}

export function setLlm(name) {
  localStorage.setItem(LS_LLM, name || '')
}

export function currentEmbedding() {
  return localStorage.getItem(LS_EMB) || ''
}

export function setEmbedding(name) {
  localStorage.setItem(LS_EMB, name || '')
}

export function currentReranker() {
  return localStorage.getItem(LS_RR) || ''
}

export function setReranker(name) {
  localStorage.setItem(LS_RR, name || '')
}

/** 透传给后端 AI 接口的请求头（空值不传） */
export function genaiHeaders() {
  const key = currentKey()
  const h = {}
  if (key && key.apiKey) h['X-Genai-Api-Key'] = key.apiKey
  const llm = currentLlm()
  if (llm) h['X-Genai-Llm-Model'] = llm
  const emb = currentEmbedding()
  if (emb) h['X-Genai-Embedding-Model'] = emb
  const rr = currentReranker()
  if (rr) h['X-Genai-Reranker-Model'] = rr
  return h
}

export function keyScopeText(key) {
  if (!key) return '未选择'
  return !key.models || !key.models.length ? '全部模型' : `限 ${key.models.length} 个模型`
}

export function keyTail(key) {
  const k = key && key.apiKey ? String(key.apiKey) : ''
  return k.length > 4 ? k.slice(-4) : ''
}
