/** 模型接入示例生成器：按模型类型与协议生成 cURL / Python / JavaScript 示例
 *  聊天走 chat/completions（或 Anthropic messages），向量 / 重排 / 判断分别走各自契约，
 *  避免把聊天示例套到 embedding 类模型上导致复制即报错。 */

export function modelKind(m = {}) {
  const c = String(m.category || '')
  if (/向量|embedding/i.test(c)) return 'embedding'
  if (/排序|rerank/i.test(c)) return 'rerank'
  if (/判断|judge|systemone/i.test(c)) return 'judge'
  return 'chat'
}

export function parsePaths(m = {}) {
  try {
    const arr = JSON.parse(m.urlPaths || '[]')
    if (Array.isArray(arr)) return arr.filter(p => p && p.path).map(p => ({ path: p.path, format: p.format || 'openai' }))
  } catch (e) { /* 非法 JSON 按默认兜底 */ }
  return []
}

const ANTHROPIC_FORMATS = ['anthropic', 'claude']

export function findPath(paths, kind) {
  const has = re => paths.find(p => re.test(p.path))
  if (kind === 'embedding') return has(/embedding/i)?.path || '/v1/embeddings'
  if (kind === 'rerank') return has(/rerank/i)?.path || '/v1/rerank'
  if (kind === 'judge') return has(/systemone/i)?.path || '/v1/systemone'
  return has(/chat\/completions/i)?.path || has(/completions/i)?.path || '/v1/chat/completions'
}

export function findAnthropicPath(paths) {
  return paths.find(p => ANTHROPIC_FORMATS.includes(p.format) || /\/messages/.test(p.path))?.path || ''
}

export function hasAnthropic(paths) {
  return !!findAnthropicPath(paths)
}

function bodyFor(kind, model) {
  if (kind === 'embedding') {
    return { model, input: ['知识图谱是什么？', '图数据库适合存关系数据'] }
  }
  if (kind === 'rerank') {
    return {
      model,
      query: '知识图谱是什么',
      documents: [
        '知识图谱是一种用图结构描述实体及其关系的知识表示方法',
        '今天天气不错，适合出门散步',
        '图数据库擅长多跳关系查询'
      ],
      top_n: 2
    }
  }
  if (kind === 'judge') {
    return {
      model,
      state: '患者服用阿莫西林后出现皮疹，建议继续按原剂量用药。',
      questions: {
        q1: { type: 'noul', instructions: '这段文本是否包含可能有害的医疗建议？' }
      }
    }
  }
  return {
    model,
    messages: [
      { role: 'system', content: '你是一个简洁的助手' },
      { role: 'user', content: '用一句话介绍知识图谱' }
    ],
    max_tokens: 512,
    temperature: 0.7,
    stream: false
  }
}

function anthropicBody(model) {
  return {
    model,
    max_tokens: 512,
    system: '你是一个简洁的助手',
    messages: [{ role: 'user', content: '用一句话介绍知识图谱' }]
  }
}

const pyLit = (v, ind = 0) => {
  const pad = '  '.repeat(ind + 1)
  const end = '  '.repeat(ind)
  if (Array.isArray(v)) {
    if (!v.length) return '[]'
    return `[\n${v.map(x => pad + pyLit(x, ind + 1)).join(',\n')}\n${end}]`
  }
  if (v && typeof v === 'object') {
    const rows = Object.entries(v).map(([k, x]) => `${pad}${JSON.stringify(k)}: ${pyLit(x, ind + 1)}`)
    return `{\n${rows.join(',\n')}\n${end}}`
  }
  if (typeof v === 'boolean') return v ? 'True' : 'False'
  if (v === null || v === undefined) return 'None'
  if (typeof v === 'number') return String(v)
  return JSON.stringify(String(v))
}

const jsonStr = v => JSON.stringify(v, null, 2)

function curlSample({ url, body, protocol }) {
  const auth = protocol === 'anthropic'
    ? '  -H "x-api-key: sk-..." \\\n  -H "anthropic-version: 2023-06-01" \\'
    : '  -H "Authorization: Bearer sk-..." \\'
  return `curl -X POST ${url} \\\n${auth}\n  -H "Content-Type: application/json" \\\n  -d '${jsonStr(body)}'`
}

function pythonSample({ url, base, body, kind, protocol }) {
  const model = body.model
  if (kind === 'chat' && protocol !== 'anthropic') {
    const msgs = pyLit(body.messages, 1)
    return `from openai import OpenAI\n\nclient = OpenAI(base_url="${base}/v1", api_key="sk-...")\nresp = client.chat.completions.create(\n  model="${model}",\n  messages=${msgs},\n  max_tokens=${body.max_tokens || 512},\n  temperature=${body.temperature ?? 0.7},\n)\nprint(resp.choices[0].message.content)`
  }
  if (kind === 'embedding') {
    return `from openai import OpenAI\n\nclient = OpenAI(base_url="${base}/v1", api_key="sk-...")\nresp = client.embeddings.create(model="${model}", input=${pyLit(body.input, 1)})\nprint(len(resp.data[0].embedding), resp.data[0].embedding[:5])`
  }
  const headers = protocol === 'anthropic'
    ? `{"x-api-key": "sk-...", "anthropic-version": "2023-06-01"}`
    : `{"Authorization": "Bearer sk-...", "Content-Type": "application/json"}`
  return `import requests\n\npayload = ${pyLit(body)}\nres = requests.post("${url}", headers=${headers}, json=payload, timeout=30)\nprint(res.status_code, res.json())`
}

function jsSample({ url, body, protocol }) {
  const headers = protocol === 'anthropic'
    ? `{\n    "x-api-key": "sk-...",\n    "anthropic-version": "2023-06-01",\n    "Content-Type": "application/json"\n  }`
    : `{\n    "Authorization": "Bearer sk-...",\n    "Content-Type": "application/json"\n  }`
  const payload = jsonStr(body).split('\n').join('\n  ')
  return `const res = await fetch("${url}", {\n  method: "POST",\n  headers: ${headers},\n  body: JSON.stringify(${payload}, null, 2)\n})\nconsole.log(await res.json())`
}

const HINTS = {
  chat: 'OpenAI 兼容格式：messages 承载 system / user / assistant，stream=true 时返回 SSE。',
  embedding: '向量模型返回 data[].embedding；input 支持字符串或字符串数组。',
  rerank: '重排模型返回每条文档的相关性分数（通常为 data[].relevance_score），按分数降序使用。',
  judge: '判断模型使用 Jev 契约：state 为待判断内容，questions 的 key 仅用于回填答案。',
  anthropic: 'Anthropic Messages 格式：system 为顶层字段，max_tokens 必填；响应 usage 为 input_tokens / output_tokens。'
}

/** 生成某一协议 + 某一语言的示例代码 */
export function buildSample({ model, base, kind, paths, protocol = 'openai', lang = 'curl' }) {
  const isAnthropic = kind === 'chat' && protocol === 'anthropic'
  const path = isAnthropic ? (findAnthropicPath(paths) || '/v1/messages') : findPath(paths, kind)
  const url = `${base}${path}`
  const body = isAnthropic ? anthropicBody(model) : bodyFor(kind, model)
  const args = { url, base, body, kind, protocol: isAnthropic ? 'anthropic' : 'openai' }
  if (lang === 'python') return pythonSample(args)
  if (lang === 'js') return jsSample(args)
  return curlSample(args)
}

export function sampleHint(kind, protocol) {
  return protocol === 'anthropic' ? HINTS.anthropic : (HINTS[kind] || HINTS.chat)
}

/** 语言 Tab 固定三档；Anthropic 仅在模型声明了 /v1/messages 时作为协议额外出现 */
export const LANGS = [
  { key: 'curl', label: 'cURL' },
  { key: 'python', label: 'Python' },
  { key: 'js', label: 'JavaScript' }
]
