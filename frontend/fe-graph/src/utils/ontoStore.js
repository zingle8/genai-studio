/**
 * 本体图谱（OntoNext）共享数据层
 * 直连 py-genai-ontology（38105），集中管理空间/本体/要素与全部写操作，
 * 供 OntoNext 壳层与 4 个 Tab 组件共用（模块级单例）。
 */
import { ref, computed } from 'vue'
import { genaiHeaders } from './aiContext'

/**
 * 服务地址：开发态走同源相对路径（vite 已配置 /api/onto、/api/rag 代理），
 * 生产构建沿用「当前主机 + 端口」直连，异机部署可用 VITE_ONTO_BASE / VITE_RAG_BASE 覆盖。
 */
function envBase(key) {
  const v = (import.meta.env && import.meta.env[key]) || ''
  return String(v).trim().replace(/\/+$/, '')
}

function hostOrigin(port) {
  try {
    const u = new URL(window.location.origin)
    u.port = String(port)
    return u.origin
  } catch (e) {
    return 'http://localhost:' + port
  }
}

const IS_DEV = !!(import.meta.env && import.meta.env.DEV)

export const ONTO_BASE = envBase('VITE_ONTO_BASE') || (IS_DEV ? '' : hostOrigin(38105))
export const RAG_BASE = envBase('VITE_RAG_BASE') || (IS_DEV ? '' : hostOrigin(38109))

/** API 文档/snippet 用的绝对地址：未配置时按当前站点主机推导 38105 */
export function ontoApiOrigin() {
  return ONTO_BASE || hostOrigin(38105)
}

/** 时间展示：后端存在「本地 naive」与「UTC 带 +00 偏移」两种格式，统一成本地 MM-DD HH:mm */
export function fmtShortTime(s) {
  const raw = String(s || '').trim()
  if (!raw) return ''
  if (/[+-]\d{2}$/.test(raw) || /Z$/i.test(raw)) {
    const iso = raw.replace(' ', 'T').replace(/([+-]\d{2})$/, '$1:00')
    const d = new Date(iso)
    if (!isNaN(d.getTime())) {
      const p = (n) => String(n).padStart(2, '0')
      return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
    }
  }
  return raw.replace('T', ' ').slice(5, 16)
}

/* ---------------- 基础请求 ---------------- */
function qs(params) {
  const p = new URLSearchParams()
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  })
  const s = p.toString()
  return s ? '?' + s : ''
}

export async function ontoReq(path, { method = 'GET', body, params } = {}) {
  const token = localStorage.getItem('genai_token') || ''
  const headers = { 'Content-Type': 'application/json', ...genaiHeaders() }
  if (token) headers.Authorization = token
  let res
  try {
    res = await fetch(ONTO_BASE + path + qs(params), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    })
  } catch (e) {
    throw new Error('无法连接本体服务（38105），请确认服务已启动')
  }
  let json = null
  try { json = await res.json() } catch { /* 非 JSON 响应 */ }
  if (!res.ok || !json || json.code !== 0) {
    const detail = json && (json.detail || json.message)
    throw new Error(typeof detail === 'string' ? detail : `请求失败（HTTP ${res.status}）`)
  }
  return json.data
}

/* ---------------- 全局状态 ---------------- */
export const loading = ref(false)
export const booting = ref(true)
export const spaces = ref([])
export const ontos = ref([])
export const oid = ref(0)
export const full = ref({ ontology: null, classes: [], rels: [], mappings: [], totals: {} })
export const props = ref([])
export const states = ref([])
export const eventDefs = ref([])
export const constraints = ref([])
export const rules = ref([])
export const events = ref([])
export const individuals = ref([])
export const processFlows = ref([])
export const participations = ref({ participations: [], unbound: [], totals: {} })
export const timeline = ref([])
export const versions = ref([])
export const stages = ref([])
export const defs = ref([])
export const checkIssues = ref([])
export const datasources = ref([])
export const toasts = ref([])

/* ---------------- 派生 ---------------- */
export const activeOnto = computed(() => full.value.ontology || ontos.value.find(o => o.id === oid.value) || null)
export const classes = computed(() => full.value.classes || [])
export const rels = computed(() => full.value.rels || [])
export const mappings = computed(() => full.value.mappings || [])
export const classNames = computed(() => classes.value.map(c => c.name))
export const totalObjects = computed(() => ontos.value.reduce((s, o) => s + (o.class_count || 0), 0))
export const totalRels = computed(() => ontos.value.reduce((s, o) => s + (o.rel_count || 0), 0))
export const spaceName = (id) => (spaces.value.find(s => s.id === id) || {}).name || '—'

export const propsByClass = computed(() => {
  const m = {}
  props.value.forEach(p => { (m[p.class_name || ''] ||= []).push(p) })
  return m
})
export const statesByClass = computed(() => {
  const m = {}
  states.value.forEach(s => { (m[s.class_name || ''] ||= []).push(s) })
  return m
})
export const relsByClass = computed(() => {
  const m = {}
  rels.value.forEach(r => {
    (m[r.subj_class] ||= []).push(r)
    if (r.obj_class && r.obj_class !== r.subj_class) (m[r.obj_class] ||= []).push(r)
  })
  return m
})
/** 类层次树：按 parent_name 组织，找不到父节点的作为根 */
export const classTree = computed(() => {
  const names = new Set(classNames.value)
  const children = {}
  classes.value.forEach(c => {
    const p = c.parent_name && names.has(c.parent_name) ? c.parent_name : ''
    ;(children[p] ||= []).push(c)
  })
  const build = (parent, depth) => (children[parent] || [])
    .sort((a, b) => String(a.name).localeCompare(String(b.name), 'zh'))
    .flatMap(c => [{ ...c, depth, hasChildren: !!(children[c.name] || []).length }, ...build(c.name, depth + 1)])
  return build('', 0)
})

/* ---------------- 提示 ---------------- */
let toastSeq = 0
export function toast(msg, type = 'ok') {
  const id = ++toastSeq
  toasts.value.push({ id, msg: String(msg || ''), type })
  setTimeout(() => { toasts.value = toasts.value.filter(t => t.id !== id) }, 3200)
}

/* ---------------- 读取 ---------------- */
export async function loadSpaces() {
  spaces.value = await ontoReq('/api/onto/v2/spaces')
}

export async function loadOntos() {
  ontos.value = await ontoReq('/api/onto/v2/ontologies')
  if (!oid.value && ontos.value.length) oid.value = ontos.value[0].id
  if (oid.value && !ontos.value.some(o => o.id === oid.value)) oid.value = (ontos.value[0] || {}).id || 0
}

export async function loadDatasources() {
  datasources.value = await ontoReq('/api/onto/v2/datasources')
}

/** 载入当前本体的全部要素（并行、容错） */
export async function loadBundle(id = oid.value) {
  // 切到另一个本体时先清空，避免新本体返回前界面仍显示上一个本体的要素
  const curId = (full.value.ontology && full.value.ontology.id) || 0
  if (!id || id !== curId) {
    full.value = { ontology: null, classes: [], rels: [], mappings: [], totals: {} }
    props.value = []; states.value = []; eventDefs.value = []
    constraints.value = []; rules.value = []; events.value = []
    individuals.value = []; timeline.value = []; versions.value = []
    processFlows.value = []
    participations.value = { participations: [], unbound: [], totals: {} }
    stages.value = []; defs.value = []; checkIssues.value = []
  }
  if (!id) return
  loading.value = true
  const safe = (p) => p.catch(() => null)
  try {
    const [f, pr, st, ed, cs, rs, ev, iv, tl, vs, sg, df, ck, pf, pt] = await Promise.all([
      safe(ontoReq(`/api/onto/v2/${id}/full`)),
      safe(ontoReq(`/api/onto/v2/${id}/props`)),
      safe(ontoReq(`/api/onto/v2/${id}/state-transitions`)),
      safe(ontoReq(`/api/onto/v2/${id}/event-defs`)),
      safe(ontoReq(`/api/onto/v2/${id}/constraints`, { params: { limit: 500 } })),
      safe(ontoReq(`/api/onto/v2/${id}/rules`, { params: { limit: 500 } })),
      safe(ontoReq(`/api/onto/v2/${id}/events`, { params: { limit: 200 } })),
      safe(ontoReq(`/api/onto/v2/${id}/individuals`, { params: { limit: 500 } })),
      safe(ontoReq(`/api/onto/v2/${id}/timeline`, { params: { limit: 500 } })),
      safe(ontoReq(`/api/onto/v2/${id}/versions`)),
      safe(ontoReq(`/api/onto/v2/${id}/stages/overview`)),
      safe(ontoReq(`/api/onto/v2/${id}/defs`)),
      safe(ontoReq(`/api/onto/v2/${id}/check`)),
      safe(ontoReq(`/api/onto/v2/${id}/processes`)),
      safe(ontoReq(`/api/onto/v2/${id}/participation`))
    ])
    full.value = f || { ontology: null, classes: [], rels: [], mappings: [], totals: {} }
    props.value = pr || []
    states.value = st || []
    eventDefs.value = ed || []
    constraints.value = cs || []
    rules.value = rs || []
    events.value = ev || []
    individuals.value = iv || []
    timeline.value = tl || []
    versions.value = vs || []
    stages.value = sg || []
    defs.value = df || []
    checkIssues.value = ck || []
    processFlows.value = pf || []
    participations.value = pt || { participations: [], unbound: [], totals: {} }
  } finally {
    loading.value = false
  }
}

export async function boot() {
  booting.value = true
  try {
    await Promise.all([loadSpaces(), loadOntos(), loadDatasources()])
    await loadBundle(oid.value)
  } catch (e) {
    toast(e.message || '加载本体数据失败', 'err')
  } finally {
    booting.value = false
  }
}

export async function reloadAll() {
  try {
    await Promise.all([loadSpaces(), loadOntos(), loadDatasources()])
    await loadBundle(oid.value)
    toast('已刷新')
  } catch (e) {
    toast(e.message || '刷新失败', 'err')
  }
}

export async function selectOnto(id) {
  if (oid.value === id) return
  oid.value = id
  await loadBundle(id)
}

/* ---------------- 空间 / 本体 ---------------- */
export async function createSpace(body) {
  await ontoReq('/api/onto/v2/spaces', { method: 'POST', body })
  await loadSpaces()
  toast('空间已创建')
}

export async function deleteSpace(id) {
  await ontoReq(`/api/onto/v2/spaces/${id}`, { method: 'DELETE' })
  await Promise.all([loadSpaces(), loadOntos()])
  toast('空间已删除')
}

export async function createOnto(body) {
  const data = await ontoReq('/api/onto/v2/ontologies', { method: 'POST', body })
  await loadOntos()
  const newId = (data && (data.id || (data.ontology && data.ontology.id))) || 0
  if (newId) { oid.value = newId; await loadBundle(newId) }
  toast('本体已创建')
  return data
}

export async function updateOnto(id, body) {
  await ontoReq(`/api/onto/v2/ontologies/${id}`, { method: 'PUT', body })
  await loadOntos()
  await loadBundle(oid.value)
  toast('本体信息已更新')
}

export async function deleteOnto(id) {
  await ontoReq(`/api/onto/v2/ontologies/${id}`, { method: 'DELETE' })
  if (oid.value === id) oid.value = 0
  await loadOntos()
  await loadBundle(oid.value)
  toast('本体已删除')
}

/** 清空当前本体的全部要素（保留本体与版本快照），回到空白重新配置 */
export async function resetOnto(id = oid.value) {
  const data = await ontoReq(`/api/onto/v2/ontologies/${id}/reset`, { method: 'POST' })
  await Promise.all([loadOntos(), loadBundle(id)])
  toast('已清空要素，可从「领域分析」重新开始')
  return data
}

export async function importOnto(ontologyId, text, format = 'ttl', mode = 'merge') {
  const data = await ontoReq('/api/onto/v2/import', { method: 'POST', body: { ontologyId, text, format, mode } })
  await Promise.all([loadBundle(ontologyId), loadOntos()])
  const n = data || {}
  const st = n.stats || {}
  if (st.style === 'owl') {
    const ruleExtra = []
    if (Number(st.executableRules) > 0) ruleExtra.push(`${st.executableRules} 条可执行`)
    if (Number(st.ruleMappings) > 0) ruleExtra.push(`${st.ruleMappings} 条映射`)
    const rules = `${st.rules} 规则${ruleExtra.length ? '（' + ruleExtra.join(' · ') + '）' : ''}`
    const enums = Number(st.enums) > 0 ? `（含 ${st.enums} 枚举）` : ''
    const flow = Number(st.processes) > 0 ? ` · ${st.processes} 流程（${st.processSteps} 步）` : ''
    toast(`导入完成：${st.classes} 类 · ${st.objectProperties} 对象属性 · ${st.datatypeProperties} 数据属性 · ` +
      `${rules} · ${st.individuals} 实例${enums}${flow}`, 'ok')
    return data
  }
  const parts = [['classes', '对象'], ['rels', '关系'], ['props', '字段'], ['states', '状态'],
    ['constraints', '约束'], ['rules', '规则'], ['event_defs', '事件'], ['timeline', '时间窗'],
    ['individuals', '个体'], ['mappings', '映射']]
    .filter(([k]) => Number(n[k]) > 0).map(([k, l]) => l + ' ' + n[k])
  toast(parts.length ? '导入完成：' + parts.join(' · ') : '导入完成：没有新增要素（可能已存在）', parts.length ? 'ok' : 'warn')
  return data
}

export async function exportOnto(id, format = 'ttl') {
  return ontoReq(`/api/onto/v2/${id}/export`, { params: { format } })
}

export async function auditList(id, limit = 100) {
  return ontoReq('/api/onto/v2/audit', { params: { oid: id, limit } })
}

export async function owlCheck(id) {
  return ontoReq(`/api/onto/v2/owl/${id}/check`)
}
export async function foundryCheck(id) {
  return ontoReq(`/api/onto/v2/foundry/${id}/check`)
}
export async function consistencyCheck(id) {
  return ontoReq(`/api/onto/v2/${id}/check`)
}

/* ---------------- 要素写操作 ---------------- */
const reload = async () => { await Promise.all([loadBundle(oid.value), loadOntos()]) }

export async function addClass(body) {
  await ontoReq('/api/onto/v2/classes', { method: 'POST', body: { ontologyId: oid.value, ...body } })
  await reload(); toast('业务对象已新增')
}
export async function updateClass(id, body) {
  await ontoReq(`/api/onto/v2/classes/${id}`, { method: 'PUT', body: { ontologyId: oid.value, ...body } })
  await reload(); toast('业务对象已保存')
}
export async function deleteClass(id) {
  await ontoReq(`/api/onto/v2/classes/${id}`, { method: 'DELETE' })
  await reload(); toast('业务对象已删除')
}

export async function addRel(body) {
  await ontoReq('/api/onto/v2/rels', { method: 'POST', body: { ontologyId: oid.value, ...body } })
  await reload(); toast('关系已新增')
}
export async function updateRel(id, body) {
  await ontoReq(`/api/onto/v2/rels/${id}`, { method: 'PUT', body: { ontologyId: oid.value, ...body } })
  await reload(); toast('关系已保存')
}
export async function deleteRel(id) {
  await ontoReq(`/api/onto/v2/rels/${id}`, { method: 'DELETE' })
  await reload(); toast('关系已删除')
}

export async function addProp(body) {
  await ontoReq(`/api/onto/v2/${oid.value}/props`, { method: 'POST', body })
  await reload(); toast('字段已新增')
}
export async function updateProp(id, body) {
  await ontoReq(`/api/onto/v2/${oid.value}/props/${id}`, { method: 'PUT', body })
  await reload(); toast('字段已保存')
}
export async function deleteProp(id) {
  await ontoReq(`/api/onto/v2/${oid.value}/props/${id}`, { method: 'DELETE' })
  await reload(); toast('字段已删除')
}

export async function addState(body) {
  await ontoReq(`/api/onto/v2/${oid.value}/state-transitions`, { method: 'POST', body })
  await reload(); toast('状态流转已新增')
}
export async function deleteState(id) {
  await ontoReq(`/api/onto/v2/${oid.value}/state-transitions/${id}`, { method: 'DELETE' })
  await reload(); toast('状态流转已删除')
}

export async function addEventDef(body) {
  await ontoReq(`/api/onto/v2/${oid.value}/event-defs`, { method: 'POST', body })
  await reload(); toast('事件定义已新增')
}
export async function updateEventDef(id, body) {
  await ontoReq(`/api/onto/v2/${oid.value}/event-defs/${id}`, { method: 'PUT', body })
  await reload(); toast('事件定义已更新')
}
export async function deleteEventDef(id) {
  await ontoReq(`/api/onto/v2/${oid.value}/event-defs/${id}`, { method: 'DELETE' })
  await reload(); toast('事件定义已删除')
}

export async function addConstraint(body) {
  await ontoReq(`/api/onto/v2/${oid.value}/constraints`, { method: 'POST', body })
  await reload(); toast('校验约束已新增')
}
export async function deleteConstraint(id) {
  await ontoReq(`/api/onto/v2/constraints/${id}`, { method: 'DELETE', params: { oid: oid.value } })
  await reload(); toast('校验约束已删除')
}
export async function updateConstraint(id, body) {
  await ontoReq(`/api/onto/v2/constraints/${id}`, { method: 'PUT', body: { ontologyId: oid.value, ...body } })
  await reload(); toast('校验约束已保存')
}
export async function validateConstraints() {
  const data = await ontoReq(`/api/onto/v2/${oid.value}/constraints/validate`, { method: 'POST' })
  await reload()
  return data
}

export async function addRule(body) {
  await ontoReq(`/api/onto/v2/${oid.value}/rules`, { method: 'POST', body })
  await reload(); toast('规则已新增')
}
export async function updateRule(id, body) {
  await ontoReq(`/api/onto/v2/${oid.value}/rules/${id}`, { method: 'PUT', body })
  await reload(); toast('规则已保存')
}
export async function deleteRule(id) {
  await ontoReq(`/api/onto/v2/${oid.value}/rules/${id}`, { method: 'DELETE' })
  await reload(); toast('规则已删除')
}
export async function testRule(id) {
  return ontoReq(`/api/onto/v2/${oid.value}/rules/${id}/test`, { method: 'POST' })
}

export async function addMapping(body) {
  await ontoReq('/api/onto/v2/mappings', { method: 'POST', body: { ontologyId: oid.value, ...body } })
  await reload(); toast('映射已绑定')
}
/** 批量绑定映射：不逐条刷新，由调用方统一 reload，避免请求风暴 */
export async function addMappingQuiet(body) {
  await ontoReq('/api/onto/v2/mappings', { method: 'POST', body: { ontologyId: oid.value, ...body } })
}
export async function deleteMapping(id) {
  await ontoReq(`/api/onto/v2/mappings/${id}`, { method: 'DELETE' })
  await reload(); toast('映射已解绑')
}

export async function addIndividual(body) {
  await ontoReq(`/api/onto/v2/${oid.value}/individuals`, { method: 'POST', body })
  await reload(); toast('测试个体已新增')
}
export async function updateIndividual(id, body) {
  await ontoReq(`/api/onto/v2/${oid.value}/individuals/${id}`, { method: 'PUT', body })
  await reload(); toast('测试个体已保存')
}
export async function deleteIndividual(id) {
  await ontoReq(`/api/onto/v2/${oid.value}/individuals/${id}`, { method: 'DELETE' })
  await reload(); toast('测试个体已删除')
}
export async function checkIndividuals() {
  return ontoReq(`/api/onto/v2/${oid.value}/individuals/check`, { method: 'POST' })
}

export async function addTimeline(body) {
  await ontoReq(`/api/onto/v2/${oid.value}/timeline`, { method: 'POST', body })
  await reload(); toast('时间窗已新增')
}
export async function deleteTimeline(id) {
  await ontoReq(`/api/onto/v2/${oid.value}/timeline/${id}`, { method: 'DELETE' })
  await reload(); toast('时间窗已删除')
}

/* ---------------- 版本 / 推理 / 图谱 / AI ---------------- */
export async function commitVersion(note) {
  const data = await ontoReq(`/api/onto/v2/${oid.value}/versions/commit`, { method: 'POST', body: { note } })
  await reload(); toast('已提交版本快照')
  return data
}
export async function releaseVersion(vid) {
  const data = await ontoReq(`/api/onto/v2/${oid.value}/versions/${vid}/release`, { method: 'POST' })
  await reload(); toast('已发布到生产环境')
  return data
}
export async function rollbackVersion(vid) {
  const data = await ontoReq(`/api/onto/v2/${oid.value}/versions/${vid}/rollback`, { method: 'POST' })
  await reload(); toast('已回滚')
  return data
}
export async function diffVersion(vid) {
  return ontoReq(`/api/onto/v2/${oid.value}/versions/${vid}/diff`)
}

export async function runReason(reasoner = 'HermiT') {
  return ontoReq('/api/onto/v2/reason', { method: 'POST', body: { onto_id: oid.value, reasoner } })
}

export async function graphData(ds = 1, limit = 300, q = '', type = '') {
  return ontoReq('/api/onto/v2/graph-data', { params: { ds, limit, q, type } })
}
export async function viewGraph(id, ds = 1, limit = 300, q = '', type = '') {
  return ontoReq(`/api/onto/v2/${id}/view-graph`, { params: { ds, limit, q, type } })
}
export async function dataStats(id, ds = 1, view = 0) {
  return ontoReq(`/api/onto/v2/${id}/data-stats`, { params: { ds, view } })
}
export async function neighbors(id, ds = 1, nodeId = '', depth = 1, view = 0) {
  return ontoReq(`/api/onto/v2/${id}/neighbors`, { params: { ds, node_id: nodeId, depth, view } })
}

export async function aiCommand(intent) {
  return ontoReq('/api/onto/v2/ai-command', { method: 'POST', body: { intent, mode: 'onto' } })
}
/** 文本分析（流水线步骤 0）：业务文档文本 → AI 生成本体 YAML */
export async function aiDocAnalyze(body) {
  return ontoReq('/api/onto/ai-doc-analyze', { method: 'POST', body })
}
/** 读取内置本体工程师提示词（前端可编辑后随 aiDocAnalyze 回传覆盖） */
export function docPromptGet() {
  return ontoReq('/api/onto/doc-prompt')
}
/** 执行 ai-command 生成的受控 DSL（写操作需 confirmed=true），返回 {ok,message,data} */
export async function executeCommand(command, confirmed = true, source = 'ai') {
  return ontoReq(`/api/onto/${oid.value}/execute`, { method: 'POST', body: { command, confirmed, source } })
}
export async function aiBlueprint(id, body) {
  return ontoReq(`/api/onto/v2/${id}/ai-blueprint`, { method: 'POST', body })
}
export async function aiAssemble(id, body) {
  const data = await ontoReq(`/api/onto/v2/${id}/ai-assemble`, { method: 'POST', body })
  await loadOntos()
  return data
}
export async function aiReverse(id) {
  return ontoReq(`/api/onto/v2/${id}/ai-reverse-analyze`, { method: 'POST' })
}
/** 单对象 AI 深化：推荐中文别名 / 对象分类 / 主键提示 / 业务定义 */
export async function aiClassSuggest(id, name) {
  return ontoReq(`/api/onto/v2/${id}/ai-class-suggest`, { method: 'POST', body: { name } })
}
/** 单对象 AI 补全：推荐字段与关联关系 */
export async function aiClassFields(id, name) {
  return ontoReq(`/api/onto/v2/${id}/ai-class-fields`, { method: 'POST', body: { name } })
}

/** 语义/全文检索走统一 RAG 服务（source_type=onto） */
export async function ontoRagQuery(id, q, mode = 'semantic', topK = 8) {
  const token = localStorage.getItem('genai_token') || ''
  const res = await fetch(RAG_BASE + '/api/rag/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: token } : {}) },
    body: JSON.stringify({ source_type: 'onto', source_id: id, q, mode, top_k: topK })
  })
  const json = await res.json()
  if (!res.ok || !json || json.code !== 0) {
    throw new Error((json && json.detail) || '检索服务不可用')
  }
  return json.data
}

/** 全模态检索与分析中心（8 类要素 / 5 种方式 / 双数据源 / 报告） */
export const ONTO_QUERY_PATH = '/api/onto/v2/query'

export async function ontoQuery(body) {
  return ontoReq(ONTO_QUERY_PATH, { method: 'POST', body })
}

/** 在线调试：返回原始状态码 / 耗时 / 响应体，供 API 模式展示 */
export async function ontoQueryDebug(body) {
  const token = localStorage.getItem('genai_token') || ''
  const headers = { 'Content-Type': 'application/json', ...genaiHeaders() }
  if (token) headers.Authorization = token
  const t0 = performance.now()
  const res = await fetch(ONTO_BASE + ONTO_QUERY_PATH, {
    method: 'POST', headers, body: JSON.stringify(body)
  })
  const text = await res.text()
  return {
    status: res.status,
    ok: res.ok,
    ms: Math.round(performance.now() - t0),
    body: text
  }
}

