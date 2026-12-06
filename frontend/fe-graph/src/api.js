
/** qiankun 环境直连后端（独立访问走 vite 代理） */
import { genaiHeaders } from './utils/aiContext'
const IS_QK = true  // 后端已开 CORS，统一直连后端端口
const GBASES = {
  '/api/graph': IS_QK ? 'http://localhost:38137' : '',
  '/api/rag': IS_QK ? 'http://localhost:38109' : '',
}
export function withBase(path) {
  for (const p in GBASES) if (path.startsWith(p)) return GBASES[p] + path
  return path
}
/** 统一请求封装 */
export async function api(path, options = {}) {
  const token = localStorage.getItem('genai_token') || ''
  // 对象 body 自动序列化（字符串 body 保持原样，兼容已手动 JSON.stringify 的调用）
  const opts = options.body && typeof options.body === 'object' && !(options.body instanceof FormData)
    ? { ...options, body: JSON.stringify(options.body) }
    : options
  const headers = {
    'Content-Type': 'application/json',
    ...genaiHeaders(),
    ...(token ? { Authorization: token } : {}),
    ...(opts.headers || {})
  }
  const { headers: _ignored, ...rest } = opts
  // qiankun 首次激活子应用时偶发网络失败/5xx，自动重试 1 次（POST/PUT/DELETE 不重试避免重复写）
  const canRetry = !options.method || options.method.toUpperCase() === 'GET'
  for (let attempt = 0; attempt < (canRetry ? 2 : 1); attempt++) {
    try {
      const res = await fetch(path, { ...rest, headers })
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

/** ===== 知识图谱 V2 工作台 API（追加，复用 api/withBase 机制） ===== */
const gpath = (p) => withBase(p)
export async function graphSpaces() { return api(gpath('/api/graphs/v2/spaces')) }
export async function graphList() { return api(gpath('/api/graphs/v2')) }
export async function graphCreate(body) { return api(gpath('/api/graphs/v2'), { method: 'POST', body }) }
export async function graphUpdate(gid, body) { return api(gpath(`/api/graphs/v2/${gid}`), { method: 'PUT', body }) }
export async function graphDelete(gid) { return api(gpath(`/api/graphs/v2/${gid}`), { method: 'DELETE' }) }
export async function graphNodes(gid, params = {}) {
  const { page = 1, size = 400, q = '', type = '' } = params || {}
  const qs = `page=${page}&size=${size}&q=${encodeURIComponent(q)}&type=${encodeURIComponent(type)}`
  return api(gpath(`/api/graphs/v2/${gid}/nodes?${qs}`))
}
export async function graphEdges(gid, params = {}) {
  const { page = 1, size = 800, rel = '', q = '' } = params || {}
  const qs = `page=${page}&size=${size}&rel=${encodeURIComponent(rel)}&q=${encodeURIComponent(q)}`
  return api(gpath(`/api/graphs/v2/${gid}/edges?${qs}`))
}
export async function graphEntities(gid) { return api(gpath(`/api/graphs/v2/${gid}/entities`)) }
export async function graphScenes(gid) { return api(gpath(`/api/graphs/v2/${gid}/scenes`)) }
export async function graphSceneCreate(gid, body) { return api(gpath(`/api/graphs/v2/${gid}/scenes`), { method: 'POST', body }) }
export async function graphSceneDelete(gid, sid) { return api(gpath(`/api/graphs/v2/${gid}/scenes/${sid}`), { method: 'DELETE' }) }
export async function graphShortestPath(gid, from, to) { return api(gpath(`/api/graphs/v2/${gid}/shortest-path?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`)) }
export async function graphNeighbors(gid, nid, depth = 1) { return api(gpath(`/api/graphs/v2/${gid}/nodes/${nid}/neighbors?depth=${depth}`)) }
export async function graphNeighborhood(gid, nids = [], depth = 1) {
  return api(gpath(`/api/graphs/v2/${gid}/neighborhood?nids=${encodeURIComponent((nids || []).join(','))}&depth=${depth}`))
}
export async function graphVersions(gid) { return api(gpath(`/api/graphs/v2/${gid}/versions`)) }
export async function graphVersionRestore(gid, no) { return api(gpath(`/api/graphs/v2/${gid}/versions/${no}/restore`), { method: 'POST' }) }
export async function graphQuery(gid, cypher) { return api(gpath(`/api/graphs/v2/${gid}/query`), { method: 'POST', body: { cypher } }) }
export async function graphStats(gid) { return api(gpath(`/api/graphs/v2/${gid}/stats`)) }
export async function graphExport(gid, nodeIds = []) { return api(gpath(`/api/graphs/v2/${gid}/export?node_ids=${encodeURIComponent((nodeIds || []).join(','))}`)) }

/** ===== V2 编辑器：节点/关系 CRUD + AI 命令生成 + 预览确认执行 ===== */
export async function graphNodeCreate(gid, body) { return api(gpath(`/api/graphs/v2/${gid}/nodes`), { method: 'POST', body }) }
export async function graphNodeUpdate(gid, nid, body) { return api(gpath(`/api/graphs/v2/${gid}/nodes/${nid}`), { method: 'PUT', body }) }
export async function graphNodeDelete(gid, nid) { return api(gpath(`/api/graphs/v2/${gid}/nodes/${nid}`), { method: 'DELETE' }) }
export async function graphEdgeCreate(gid, body) { return api(gpath(`/api/graphs/v2/${gid}/edges`), { method: 'POST', body }) }
export async function graphEdgeUpdate(gid, eid, body) { return api(gpath(`/api/graphs/v2/${gid}/edges/${eid}`), { method: 'PUT', body }) }
export async function graphEdgeDelete(gid, eid) { return api(gpath(`/api/graphs/v2/${gid}/edges/${eid}`), { method: 'DELETE' }) }
/** 自然语言 → 生成命令（只生成不执行） */
export async function graphAiCommand(gid, intent, mode = 'graph') { return api(gpath(`/api/graphs/v2/${gid}/ai-command`), { method: 'POST', body: { intent, mode } }) }
/** 预览确认后执行；source: manual | ai */
export async function graphExecute(gid, body) { return api(gpath(`/api/graphs/v2/${gid}/execute`), { method: 'POST', body }) }
/** 命令执行审计（只读） */
export async function graphCommandAudit(gid, limit = 100) { return api(gpath(`/api/graphs/v2/${gid}/command-audit?limit=${limit}`)) }

/** ===== V2 实体类模型 / 数据节点关系浏览器 ===== */
/** 实体类型完整模型：层次 + 属性 schema + 节点计数 + 关系类型分布 + 未分类节点 */
export async function entityModel(gid) { return api(gpath(`/api/graphs/v2/${gid}/entity-model`)) }
/** 数据浏览器：按实体类/关系类型/状态/关键词过滤 + 分页，返回 nodes/edges/triples */
export async function dataBrowser(gid, params = {}) {
  const { type = '', q = '', rel = '', status = '', page = 1, size = 20 } = params || {}
  const qs = `type=${encodeURIComponent(type)}&q=${encodeURIComponent(q)}&rel=${encodeURIComponent(rel)}&status=${encodeURIComponent(status)}&page=${page}&size=${size}`
  return api(gpath(`/api/graphs/v2/${gid}/data-browser?${qs}`))
}
/** 实体类型 CRUD（parent_id 支持层次） */
export async function entityCreate(gid, body) { return api(gpath(`/api/graphs/v2/${gid}/entities`), { method: 'POST', body }) }
export async function entityUpdate(gid, eid, body) { return api(gpath(`/api/graphs/v2/${gid}/entities/${eid}`), { method: 'PUT', body }) }
export async function entityDelete(gid, eid) { return api(gpath(`/api/graphs/v2/${gid}/entities/${eid}`), { method: 'DELETE' }) }

/** ===== V2 AI / RAG 自然语言检索（统一 RAG 服务 38109） ===== */
/** source_type: kb | graph | onto；返回 { backend, hits:[{title,content,score,meta}] } */
export async function ragQuery(body) { return api(gpath('/api/rag/query'), { method: 'POST', body }) }

/** ===== 法规图谱语义层（方案 B：语义表 + 图谱投影） ===== */
export async function legalStats() { return api(gpath('/api/graphs/legal/stats')) }
export async function legalLaws(params = {}) {
  const { jurisdiction = '', q = '' } = params || {}
  return api(gpath(`/api/graphs/legal/laws?jurisdiction=${encodeURIComponent(jurisdiction)}&q=${encodeURIComponent(q)}`))
}
export async function legalArticles(params = {}) {
  const { lawId = 0, q = '', chapter = '', limit = 100 } = params || {}
  return api(gpath(`/api/graphs/legal/articles?lawId=${lawId}&q=${encodeURIComponent(q)}&chapter=${encodeURIComponent(chapter)}&limit=${limit}`))
}
export async function legalElements(params = {}) {
  const { articleId = 0, elemType = '', limit = 200 } = params || {}
  return api(gpath(`/api/graphs/legal/elements?articleId=${articleId}&elemType=${encodeURIComponent(elemType)}&limit=${limit}`))
}
export async function legalArticleByChunk(kbId, chunkId) { return api(gpath(`/api/graphs/legal/article/by-chunk?kbId=${kbId}&chunkId=${chunkId}`)) }
