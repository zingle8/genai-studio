/** 统一请求封装（qiankun 环境下直连后端端口，独立访问走 vite 代理） */
import { genaiHeaders } from './utils/aiContext'
const IS_QK = true  // 后端已开 CORS，统一直连后端端口（独立/嵌入环境均可用）
const BASES = {
  '/api/kb': IS_QK ? 'http://localhost:38126' : '',
  '/api/rag': IS_QK ? 'http://localhost:38109' : '',
  '/api/ocr': IS_QK ? 'http://localhost:38128' : ''
}
export function withBase(path) {
  for (const p in BASES) if (path.startsWith(p)) return BASES[p] + path
  return path
}
export async function api(path, options = {}) {
  const token = localStorage.getItem('genai_token') || ''
  // 合并：内建头 < 全局 AI 上下文头 < 登录态 < 调用方自定义头
  const headers = {
    'Content-Type': 'application/json',
    ...genaiHeaders(),
    ...(token ? { Authorization: token } : {}),
    ...(options.headers || {})
  }
  const { headers: _ignored, ...rest } = options
  const canRetry = !options.method || options.method.toUpperCase() === 'GET'
  for (let attempt = 0; attempt < (canRetry ? 2 : 1); attempt++) {
    try {
      const res = await fetch(withBase(path), { ...rest, headers })
      if (res.status >= 500 && canRetry && attempt === 0) continue
      return await res.json()
    } catch (e) {
      if (canRetry && attempt === 0) continue
      throw e
    }
  }
}
export function getUser() {
  try { return JSON.parse(localStorage.getItem('genai_user') || 'null') } catch { return null }
}

/* ============================================================
   知识库 KB v2 封装（只追加，不改动上面的 withBase / api 机制）
   统一解包 {code, data, message}：code!==0 抛错，组件直接拿 data
   ============================================================ */
async function reqKb(path, options = {}) {
  const r = await api(path, options)
  if (r && r.detail !== undefined && r.code === undefined) throw new Error(String(r.detail))
  if (r && r.code !== undefined && r.code !== 0) throw new Error(r.message || r.detail || '请求失败')
  return r && r.data !== undefined ? r.data : r
}
function postJson(path, data) {
  return reqKb(path, { method: 'POST', body: JSON.stringify(data || {}) })
}
function putJson(path, data) {
  return reqKb(path, { method: 'PUT', body: JSON.stringify(data || {}) })
}
function delReq(path) {
  return reqKb(path, { method: 'DELETE' })
}

/* 空间 */
export function kbOptions() { return reqKb('/api/kb/v2/options') }
export function kbSpaces() { return reqKb('/api/kb/v2/spaces') }
export function kbSpaceCreate(name, description = '') { return postJson('/api/kb/v2/spaces', { name, description }) }
export function kbSpaceUpdate(sid, name, description = '') { return putJson(`/api/kb/v2/spaces/${sid}`, { name, description }) }
export function kbSpaceDelete(sid) { return delReq(`/api/kb/v2/spaces/${sid}`) }

/* 知识库 */
export function kbList(spaceId = 0) { return reqKb(`/api/kb/v2/list?space_id=${spaceId}`) }
export function kbCreate(data) { return postJson('/api/kb/v2', data) }
export function kbUpdate(kid, data) { return putJson(`/api/kb/v2/${kid}`, data) }
export function kbDelete(kid) { return delReq(`/api/kb/v2/${kid}`) }
export function kbDetail(kid) { return reqKb(`/api/kb/v2/${kid}`) }

/* 文档 */
export function kbDocList(kid, page = 1, size = 10, filters = {}) {
  const qs = new URLSearchParams({ page: String(page), size: String(size) })
  for (const k of ['status', 'q', 'source', 'tag', 'folder', 'sens']) {
    if (filters[k]) qs.set(k, String(filters[k]))
  }
  return reqKb(`/api/kb/v2/${kid}/docs?${qs.toString()}`)
}
export function kbDocDelete(kid, did) { return delReq(`/api/kb/v2/${kid}/docs/${did}`) }
export function kbDocStatus(kid, did, status) { return putJson(`/api/kb/v2/${kid}/docs/${did}/status`, { status }) }
export function kbDocReparse(kid, did) { return postJson(`/api/kb/v2/${kid}/docs/${did}/reparse`) }
export function kbDocMetadata(kid, did, metadata) { return putJson(`/api/kb/v2/${kid}/docs/${did}/metadata`, { metadata }) }
export function kbDocUpload(kid, name, text, file, { chunkMode = '', chunkLen = 0, overlap = -1, folder = '', sens = '' } = {}) {
  const token = localStorage.getItem('genai_token') || ''
  const fd = new FormData()
  fd.append('name', name)
  if (text) fd.append('text', text)
  if (file) fd.append('file', file)
  if (chunkMode) fd.append('chunk_mode', chunkMode)
  if (chunkLen) fd.append('chunk_len', String(chunkLen))
  if (overlap != null) fd.append('overlap', String(overlap))
  if (folder) fd.append('folder', folder)
  if (sens) fd.append('sens', sens)
  return fetch(withBase(`/api/kb/v2/${kid}/docs`), {
    method: 'POST',
    headers: { ...genaiHeaders(), ...(token ? { Authorization: token } : {}) },
    body: fd
  }).then(r => r.json()).then(r => {
    if (r && r.detail !== undefined && r.code === undefined) throw new Error(String(r.detail))
    if (r && r.code !== undefined && r.code !== 0) throw new Error(r.message || r.detail || '上传失败')
    return r && r.data !== undefined ? r.data : r
  })
}

/* 上传前切分预览（不落库） */
export function kbDocPreview(kid, { name = '', text = '', file = null, chunkMode = '', chunkLen = 0, overlap = -1, limit = 8 } = {}) {
  const token = localStorage.getItem('genai_token') || ''
  const fd = new FormData()
  if (name) fd.append('name', name)
  if (text) fd.append('text', text)
  if (file) fd.append('file', file)
  if (chunkMode) fd.append('chunk_mode', chunkMode)
  if (chunkLen) fd.append('chunk_len', String(chunkLen))
  if (overlap != null) fd.append('overlap', String(overlap))
  if (limit) fd.append('limit', String(limit))
  return fetch(withBase(`/api/kb/v2/${kid}/docs/preview`), {
    method: 'POST',
    headers: { ...genaiHeaders(), ...(token ? { Authorization: token } : {}) },
    body: fd
  }).then(r => r.json()).then(r => {
    if (r && r.detail !== undefined && r.code === undefined) throw new Error(String(r.detail))
    if (r && r.code !== undefined && r.code !== 0) throw new Error(r.message || r.detail || '预览失败')
    return r && r.data !== undefined ? r.data : r
  })
}

/* 分块明细 */
export function kbChunkListExt(kid, did, q = '', filter = 'all') {
  return reqKb(`/api/kb/v2/${kid}/docs/${did}/chunks?q=${encodeURIComponent(q)}&filter=${encodeURIComponent(filter)}`)
}
export function kbChunkUpdate(kid, did, cid, data) { return putJson(`/api/kb/v2/${kid}/docs/${did}/chunks/${cid}`, data) }
export function kbChunkStatus(kid, did, cid, status) { return putJson(`/api/kb/v2/${kid}/docs/${did}/chunks/${cid}/status`, { status }) }
export function kbChunkRevectorize(kid, did, cid) { return postJson(`/api/kb/v2/${kid}/docs/${did}/chunks/${cid}/revectorize`, {}) }
export function kbChunkDelete(kid, did, cid) { return delReq(`/api/kb/v2/${kid}/docs/${did}/chunks/${cid}`) }

/* 真向量化 / 向量统计 / pgvector 检索 */
export function kbVectors(kid) { return reqKb(`/api/kb/v2/${kid}/vectors`) }
export function kbVectorize(kid, batch = 500, chunkId = 0) {
  const qs = new URLSearchParams({ batch: String(batch) })
  if (chunkId) qs.set('chunk_id', String(chunkId))
  return reqKb(`/api/kb/v2/${kid}/vectorize?${qs.toString()}`, { method: 'POST' })
}
export function kbVectorSearch(kid, q, topK = 5, field = 'reply') {
  return reqKb(`/api/kb/v2/${kid}/vector_search?q=${encodeURIComponent(q)}&top_k=${topK}&field=${field}`)
}
export function kbPing(dbType, dbConfig = '', kid = 0) { return postJson('/api/kb/v2/ping', { db_type: dbType, db_config: dbConfig, kid }) }

/* 版本与命中 */
export function kbVersions(kid) { return reqKb(`/api/kb/v2/${kid}/versions`) }
export function kbVersionCreate(kid, version, remark) { return postJson(`/api/kb/v2/${kid}/versions`, { version, remark }) }
export function kbVersionRollback(kid, vid) { return postJson(`/api/kb/v2/${kid}/versions/${vid}/rollback`, {}) }
export function kbHits(kid) { return reqKb(`/api/kb/v2/${kid}/hits`) }

/* 检索 */
export function kbSearch(kid, q, topK = 5) { return reqKb(`/api/kb/v2/${kid}/search?q=${encodeURIComponent(q)}&top_k=${topK}`) }
/** 检索 + 大模型生成答案（需顶栏选择 API Key 与模型，服务端读 X-Genai-* 头） */
export function kbAnswer(kid, q, topK = 5) {
  return reqKb(`/api/kb/v2/${kid}/answer?q=${encodeURIComponent(q)}&top_k=${topK}`, { method: 'POST' })
}
export function kbSemanticSearch(kid, q, topK = 5) { return reqKb(`/api/kb/v2/${kid}/semantic_search?q=${encodeURIComponent(q)}&top_k=${topK}`) }
/** 检索（保留 backend 标识）：返回 { list, total, backend } */
export async function kbSearchFull(kid, q, topK = 5, semantic = false) {
  const path = semantic ? 'semantic_search' : 'search'
  const r = await api(`/api/kb/v2/${kid}/${path}?q=${encodeURIComponent(q)}&top_k=${topK}`)
  if (r && r.code !== undefined && r.code !== 0) throw new Error(r.message || r.detail || '检索失败')
  const body = r && r.data !== undefined ? r : { data: r }
  return {
    list: Array.isArray(body.data) ? body.data : [],
    total: body.total || 0,
    backend: body.backend || (semantic ? 'semantic' : 'fulltext')
  }
}

/* 金融法律法规（真实抓取官方正文，按地域→法律→章节→条款分层入库） */
export function kbLegalSources() { return reqKb('/api/kb/legal/sources') }
export function kbLegalIngest(scope = 'cn', dbType = 'pg') {
  return reqKb(`/api/kb/legal/ingest?scope=${encodeURIComponent(scope)}&db_type=${encodeURIComponent(dbType)}`, { method: 'POST' })
}
/** 异步抓取入库：立即返回 { taskId, status }，用 kbLegalTask 轮询 */
export function kbLegalIngestAsync(scope = 'cn', dbType = 'pg') {
  return reqKb(`/api/kb/legal/ingest/async?scope=${encodeURIComponent(scope)}&db_type=${encodeURIComponent(dbType)}`, { method: 'POST' })
}
export function kbLegalTask(tid) { return reqKb(`/api/kb/legal/tasks/${encodeURIComponent(tid)}`) }

/* 婚姻法大全（独立空间；中国/澳门/香港/台湾/法国/美国/德国/新加坡） */
export function kbMarriageSources() { return reqKb('/api/kb/legal/marriage/sources') }
export function kbMarriageIngest(dbType = 'pg') {
  return reqKb(`/api/kb/legal/ingest?scope=marriage&db_type=${encodeURIComponent(dbType)}`, { method: 'POST' })
}
export function kbMarriageIngestAsync(dbType = 'pg') { return kbLegalIngestAsync('marriage', dbType) }

/* 统一 RAG 查询（38109）：source_type = kb | graph | onto
   返回 { backend, hits: [{ title, content, score, meta }] } */
export async function ragQuery(body) {
  const r = await api('/api/rag/query', { method: 'POST', body: JSON.stringify(body || {}) })
  if (r && r.code !== undefined && r.code !== 0) throw new Error(r.message || r.detail || 'RAG 查询失败')
  return (r && r.data !== undefined) ? r.data : r
}

/* 黄金答案库：单条 / Excel 批量 / 列表 / 编辑 / 删除 / 向量补齐 */
export function answerList(kid, page = 1, size = 10) { return reqKb(`/api/kb/v2/${kid}/answers?page=${page}&size=${size}`) }
export function answerCreate(kid, data) { return postJson(`/api/kb/v2/${kid}/answers`, data) }
export function answerUpdate(kid, aid, data) { return putJson(`/api/kb/v2/${kid}/answers/${aid}`, data) }
export function answerDelete(kid, aid) { return delReq(`/api/kb/v2/${kid}/answers/${aid}`) }
export function answerVectorize(kid, limit = 0) {
  return reqKb(`/api/kb/v2/${kid}/answers/vectorize?limit=${limit}`, { method: 'POST' })
}
export function answerBatch(kid, file) {
  const token = localStorage.getItem('genai_token') || ''
  const fd = new FormData()
  if (file) fd.append('file', file)
  return fetch(withBase(`/api/kb/v2/${kid}/answers/batch`), {
    method: 'POST',
    headers: { ...genaiHeaders(), ...(token ? { Authorization: token } : {}) },
    body: fd
  }).then(r => r.json()).then(r => {
    if (r && r.detail !== undefined && r.code === undefined) throw new Error(String(r.detail))
    if (r && r.code !== undefined && r.code !== 0) throw new Error(r.message || r.detail || '批量上传失败')
    return r && r.data !== undefined ? r.data : r
  })
}

/* ============================================================
   KbNext 工作台增量接口：概览趋势 / 空间跨库资产 / 统一混合检索 / 评估集
   ============================================================ */
export function kbOverview(days = 30) { return reqKb(`/api/kb/v2/overview?days=${days}`) }
export function kbSpaceAssets(sid, filters = {}) {
  const qs = new URLSearchParams()
  for (const k of ['folder', 'status', 'q', 'kb_id']) {
    if (filters[k] !== undefined && filters[k] !== '' && filters[k] !== null) qs.set(k, String(filters[k]))
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : ''
  return reqKb(`/api/kb/v2/spaces/${sid}/assets${suffix}`)
}
export function kbSpaceFolders(sid, folders) { return putJson(`/api/kb/v2/spaces/${sid}/folders`, { folders }) }
export function kbDocsDeliver(targetKbId, docIds, folder = '') {
  return postJson('/api/kb/v2/docs/deliver', { target_kb_id: targetKbId, doc_ids: docIds, folder })
}
export function kbQueryUnified(body) { return postJson('/api/kb/v2/query', body) }

/* RAG 评估集管理与执行（38109） */
export function ragStats() { return reqKb('/api/rag/stats') }
export function ragEvalSets() { return reqKb('/api/rag/eval_sets') }
export function ragEvalSetCreate(data) { return postJson('/api/rag/eval_sets', data) }
export function ragEvalSetUpdate(id, data) { return putJson(`/api/rag/eval_sets/${id}`, data) }
export function ragEvalSetDelete(id) { return delReq(`/api/rag/eval_sets/${id}`) }
export function ragEvaluate(data) { return postJson('/api/rag/evaluate', data) }
export function ragEvalHistory(limit = 30) { return reqKb(`/api/rag/evals?limit=${limit}`) }
export function ragEvalDetail(runId) { return reqKb(`/api/rag/evals/${encodeURIComponent(runId)}`) }
