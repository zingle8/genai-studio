<template>
  <div class="mp-page">
    <div class="page-header">
      <div>
        <div class="page-title">模型广场</div>
        <div class="page-subtitle">可用模型一览（模型的上架 / 注册请在「模型管理」操作）</div>
      </div>
    </div>

    <div class="mp-layout">
      <!-- 左侧筛选栏 -->
      <aside class="mp-side">
        <section class="mp-filter">
          <button class="mp-filter-title" @click="toggleGroup('category')">
            模型分类
            <svg :class="{ open: !collapsed.category }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
          </button>
          <div v-show="!collapsed.category" class="mp-filter-options">
            <button v-for="t in TABS" :key="t.key" class="mp-filter-chip"
                    :class="{ active: tab === t.key }" @click="tab = t.key">
              <span class="chip-glyph">{{ t.glyph }}</span>{{ t.label }}
              <span class="chip-count">{{ countOf(t) }}</span>
            </button>
          </div>
        </section>

        <section class="mp-filter">
          <button class="mp-filter-title" @click="toggleGroup('supplier')">
            模型供应商
            <svg :class="{ open: !collapsed.supplier }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
          </button>
          <div v-show="!collapsed.supplier" class="mp-filter-options">
            <button class="mp-filter-chip" :class="{ active: !supplier }" @click="supplier = ''">
              <span class="chip-glyph">◼</span>全部供应商
            </button>
            <button v-for="s in suppliers" :key="s.name" class="mp-filter-chip"
                    :class="{ active: supplier === s.name }" @click="supplier = s.name">
              <span class="chip-glyph vendor-logo" :class="{ 'vendor-logo-img': vendorLogoImage(s.name) }" :style="vendorLogoStyle(s.name)">
                <img v-if="vendorLogoImage(s.name)" :src="vendorLogoImage(s.name)" />
                <span v-else v-html="vendorLogoHtml(s.name)"></span>
              </span>{{ s.name }}
              <span class="chip-count">{{ s.count }}</span>
            </button>
          </div>
        </section>

        <section class="mp-filter">
          <button class="mp-filter-title" @click="toggleGroup('context')">
            上下文长度
            <svg :class="{ open: !collapsed.context }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
          </button>
          <div v-show="!collapsed.context" class="mp-filter-options context-options">
            <button v-for="c in CONTEXT_FILTERS" :key="c.key" class="mp-filter-chip"
                    :class="{ active: contextKey === c.key }" @click="contextKey = c.key">{{ c.label }}</button>
          </div>
        </section>
      </aside>

      <!-- 主区 -->
      <main class="mp-main">
        <div class="mp-toolbar">
          <div class="mp-toolbar-title">模型 <span class="mp-count">{{ filteredList.length }} / {{ total }}</span></div>
          <div class="mp-search">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input v-model="keyword" placeholder="搜索模型" @keyup.enter="load" />
          </div>
          <div class="mp-segment">
            <button :class="{ active: tokenUnit === 'k' }" @click="tokenUnit = 'k'">千tokens</button>
            <button :class="{ active: tokenUnit === 'm' }" @click="tokenUnit = 'm'">百万tokens</button>
          </div>
          <select v-model="sortKey" class="mp-sort" title="排序方式">
            <option value="recommend">按推荐</option>
            <option value="name">按名称</option>
            <option value="context">按上下文</option>
            <option value="output">按最大输出</option>
          </select>
          <div class="mp-view-toggle">
            <button :class="{ active: viewMode === 'grid' }" title="网格视图" @click="viewMode = 'grid'">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>
            </button>
            <button :class="{ active: viewMode === 'list' }" title="列表视图" @click="viewMode = 'list'">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><circle cx="3.5" cy="6" r="1"/><circle cx="3.5" cy="12" r="1"/><circle cx="3.5" cy="18" r="1"/></svg>
            </button>
          </div>
        </div>

        <div class="model-grid" :class="viewMode">
          <article v-for="m in filteredList" :key="m.id" class="model-card" @click="showDetail(m)">
            <div class="mp-card-top">
              <div class="mp-logo vendor-logo" :class="{ 'vendor-logo-img': vendorLogoImage(vendorOf(m)) }" :style="vendorLogoStyle(vendorOf(m))">
                <img v-if="vendorLogoImage(vendorOf(m))" :src="vendorLogoImage(vendorOf(m))" />
                <span v-else v-html="vendorLogoHtml(vendorOf(m))"></span>
              </div>
              <div class="mp-card-main">
                <div class="mp-name-row">
                  <b>{{ m.name }}</b>
                  <span class="mp-tier" :class="tierCls(m.tier)">{{ m.tier || '标准' }}</span>
                  <span v-if="isLocal(m)" class="mp-local">本地</span>
                </div>
                <div class="mp-model-id">
                  <code>model id: {{ m.realName || m.id }}</code>
                  <button title="复制 model id" @click.stop="copyModelId(m)">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
                  </button>
                  <span v-if="copiedId === m.id" class="copied-hint">已复制</span>
                </div>
              </div>
            </div>
            <div class="mp-tags">
              <span class="mp-tag" :class="tagCls(m.category)">{{ m.category || '文本生成' }}</span>
              <span class="mp-tag mp-tag-muted">{{ m.vendor || m.provider || '-' }}</span>
              <span class="mp-tag mp-tag-muted">{{ m.apiFormat || 'openai' }}</span>
            </div>
            <p class="mp-desc">{{ m.description || '暂无描述' }}</p>
            <div class="mp-price">
              <span>输入：<b>{{ priceOf(m) }}</b></span>
              <span>输出：<b>{{ priceOf(m, true) }}</b></span>
            </div>
            <div class="mp-card-foot">
              <span><b>{{ fmtTokens(m.contextLen) }}</b> 上下文</span>
              <span><b>{{ fmtTokens(m.maxTokens) }}</b> 最大输出</span>
              <button class="mp-detail-link" @click.stop="showDetail(m)">详情 ›</button>
            </div>
          </article>
          <div v-if="!filteredList.length" class="empty" style="grid-column:1/-1; padding:48px 0;">没有符合条件的模型</div>
        </div>
      </main>
    </div>

    <div class="modal-mask" :class="{ show: detailOpen }" @click.self="detailOpen = false">
      <div class="modal" style="max-width:640px;">
        <div class="modal-header"><div class="modal-title">{{ cur?.name }}<span v-if="cur?.realName && cur.realName !== cur.name" class="real-name-hint">（真实模型：{{ cur.realName }}）</span></div><button class="modal-close" @click="detailOpen = false">×</button></div>
        <div class="modal-body">
          <div class="detail-tags">
            <span class="tag" :class="tagCls(cur?.category)">{{ cur?.category || '文本生成' }}</span>
            <span class="tag" :class="isLocal(cur) ? 'tag-success' : 'tag-accent'">{{ isLocal(cur) ? '本地模型' : '外部云端模型' }}</span>
            <span class="tag">{{ cur?.vendor || cur?.provider }}</span>
            <span class="tag tag-muted">{{ cur?.apiFormat || 'openai' }} 格式</span>
            <span class="tag tag-muted">上下文 {{ cur?.contextLen ? cur.contextLen.toLocaleString() : '-' }}</span>
            <span class="tag tag-muted">输出上限 {{ cur?.maxTokens ? cur.maxTokens.toLocaleString() : '-' }}</span>
          </div>

          <!-- 模型详细描述 -->
          <div class="detail-sec-title">模型详细描述</div>
          <div class="detail-desc">{{ cur?.description || '暂无描述' }}</div>
          <div class="detail-body">{{ cur?.detail || '该模型暂无详细说明。' }}</div>

          <!-- 模型使用 -->
          <div class="detail-sec-title" style="margin-top:16px;">模型使用</div>
          <div class="usage-grid">
            <div class="usage-item"><span class="usage-label">接口格式</span><span class="tag" :class="fmtCls(cur?.apiFormat)">{{ cur?.apiFormat || 'openai' }}</span></div>
            <div class="usage-item"><span class="usage-label">计费等级</span><span class="tag" :class="cur?.tier === '旗舰' ? 'tag-danger' : cur?.tier === '免费' ? 'tag-success' : ''">{{ cur?.tier || '标准' }}</span></div>
            <div class="usage-item"><span class="usage-label">上下文长度</span><span class="mono text-xs">{{ cur?.contextLen ? cur.contextLen.toLocaleString() : '-' }}</span></div>
            <div class="usage-item"><span class="usage-label">最大输出 Token</span><span class="mono text-xs">{{ cur?.maxTokens ? cur.maxTokens.toLocaleString() : '-' }}</span></div>
            <div class="usage-item"><span class="usage-label">Temperature</span><span class="mono text-xs">{{ cur?.temperature ?? '-' }}</span></div>
            <div class="usage-item"><span class="usage-label">Top P</span><span class="mono text-xs">{{ cur?.topP ?? '-' }}</span></div>
            <div class="usage-item"><span class="usage-label">Top K</span><span class="mono text-xs">{{ cur?.topK ?? '-' }}</span></div>
            <div class="usage-item"><span class="usage-label">API Key</span><span class="mono text-xs">{{ cur?.apiKey ? '已配置（' + cur.apiKey + '）' : '平台统一鉴权' }}</span></div>
          </div>
          <div class="usage-row" v-if="cur?.baseUrl">
            <span class="usage-label">Base URL</span>
            <code class="usage-code">{{ cur.baseUrl }}</code>
          </div>
          <div class="usage-row">
            <span class="usage-label">支持接口</span>
            <div class="usage-paths">
              <div v-for="(p, i) in curPaths" :key="i" class="usage-path">
                <code class="usage-code">{{ p.path }}</code>
                <span class="tag tag-muted">{{ p.format }}</span>
              </div>
              <span v-if="!curPaths.length" class="text-xs muted">默认 /chat/completions（openai）</span>
            </div>
          </div>
          <div class="usage-note">调用方式：向 <code>http://localhost:38100{{ curPaths[0]?.path || '/chat/completions' }}</code> 发起 POST 请求，请求头携带 <code>Authorization: Bearer sk-...</code>（体验中心「API Key」面板可获取），请求体为 OpenAI 兼容的 messages 格式。</div>
        </div>
        <div class="modal-footer"><button class="btn btn-primary" @click="detailOpen = false">关闭</button></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { vendorLogoStyle, vendorLogoHtml, vendorLogoImage } from '../utils/vendorLogos'
const list = ref([]); const total = ref(0); const keyword = ref('')
const detailOpen = ref(false); const cur = ref(null)

/* 按模型类型的 tab 页签；match 为 category 关键词（大小写不敏感） */
const TABS = [
  { key: 'all',        label: '全部',            glyph: '◼', match: null },
  { key: 'text',       label: '大语言',          glyph: 'T',  match: ['文本'] },
  { key: 'multimodal', label: '多模态',          glyph: '◫', match: ['多模态'] },
  { key: 'image',      label: '生图',            glyph: '▣', match: ['图片', '图像'] },
  { key: 'video',      label: '视频',            glyph: '▷', match: ['视频'] },
  { key: 'voice',      label: '语音',            glyph: '♫', match: ['语音', 'TTS', 'ASR'] },
  { key: 'embedding',  label: '向量',            glyph: '∿', match: ['向量', 'embedding'] },
  { key: 'reranker',   label: '重排',            glyph: '⇅', match: ['排序', 'rerank'] },
  { key: 'judge',      label: '判断',            glyph: '✓', match: ['判断', 'judge'] },
  { key: 'ocr',        label: 'OCR',             glyph: '文', match: ['OCR', '文字识别'] }
]
const CONTEXT_FILTERS = [
  { key: 'all',  label: '全部' },
  { key: 'lt16', label: '16K以下' },
  { key: '16-64', label: '16K-64K' },
  { key: 'gt64', label: '64K以上' }
]
const tab = ref('all')
const supplier = ref('')
const contextKey = ref('all')
const collapsed = ref({ category: false, supplier: false, context: false })
const tokenUnit = ref('k')
const sortKey = ref('recommend')
const viewMode = ref('grid')
const copiedId = ref(null)

function matchTab(m, t) {
  if (!t.match) return true
  const c = (m.category || '文本生成').toLowerCase()
  return t.match.some(k => c.includes(k.toLowerCase()))
}
function countOf(t) { return list.value.filter(m => matchTab(m, t)).length }

/* 供应商列表：从已加载模型动态汇总 */
const suppliers = computed(() => {
  const map = new Map()
  for (const m of list.value) {
    const name = m.vendor || m.provider || ''
    if (!name) continue
    map.set(name, (map.get(name) || 0) + 1)
  }
  return [...map.entries()].map(([name, count]) => ({ name, count })).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
})

function matchContext(m) {
  const n = Number(m.contextLen) || 0
  if (contextKey.value === 'lt16') return n < 16000
  if (contextKey.value === '16-64') return n >= 16000 && n <= 64000
  if (contextKey.value === 'gt64') return n > 64000
  return true
}

function tierRank(m) {
  if (m.tier === '免费') return 0
  if (m.tier === '标准') return 1
  if (m.tier === '旗舰') return 2
  return 3
}

/* 分类 / 供应商 / 上下文 / 关键词 四重过滤 + 排序 */
const filteredList = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  const arr = list.value.filter(m => {
    if (!matchTab(m, TABS.find(t => t.key === tab.value))) return false
    if (supplier.value && (m.vendor || m.provider || '') !== supplier.value) return false
    if (!matchContext(m)) return false
    if (kw && !(`${m.name} ${m.realName} ${m.vendor} ${m.provider}`.toLowerCase().includes(kw))) return false
    return true
  })
  if (sortKey.value === 'name') return arr.sort((a, b) => (a.name || '').localeCompare(b.name || ''))
  if (sortKey.value === 'context') return arr.sort((a, b) => (b.contextLen || 0) - (a.contextLen || 0))
  if (sortKey.value === 'output') return arr.sort((a, b) => (b.maxTokens || 0) - (a.maxTokens || 0))
  return arr.sort((a, b) => tierRank(a) - tierRank(b) || (a.name || '').localeCompare(b.name || ''))
})

function toggleGroup(key) { collapsed.value[key] = !collapsed.value[key] }

function fmtTokens(n) {
  if (!n) return '-'
  if (tokenUnit.value === 'k') return n >= 1000 ? `${(n / 1000).toFixed(n % 1000 === 0 ? 0 : 1)}K` : String(n)
  return n >= 1000000 ? `${(n / 1000000).toFixed(n % 1000000 === 0 ? 0 : 2)}M` : `${(n / 1000).toFixed(1)}K`
}

function priceOf(m) {
  if (m.tier === '免费') return '免费'
  if (isLocal(m)) return '本地免费'
  return '-'
}

/** 模型所属厂商：优先 vendor，其次 provider，再兜底模型名 */
function vendorOf(m) { return m?.vendor || m?.provider || m?.name || '' }

function tierCls(t) {
  if (t === '免费') return 'tier-free'
  if (t === '旗舰') return 'tier-flagship'
  return 'tier-standard'
}

async function copyModelId(m) {
  const id = m.realName || String(m.id)
  try {
    await navigator.clipboard.writeText(id)
    copiedId.value = m.id
    setTimeout(() => { if (copiedId.value === m.id) copiedId.value = null }, 1500)
  } catch (e) { /* 浏览器未授权剪贴板时忽略 */ }
}

onMounted(load)
async function load() {
  const res = await api('/api/models?keyword=' + encodeURIComponent(keyword.value) + '&size=50')
  if (res.code === 0) { list.value = res.data.list || []; total.value = res.data.total || 0 }
}
function showDetail(m) { cur.value = m; detailOpen.value = true }
/** 当前详情模型的接口路径列表（urlPaths JSON 解析，含默认兜底） */
const curPaths = computed(() => {
  try {
    const arr = JSON.parse(cur.value?.urlPaths || '[]')
    if (Array.isArray(arr) && arr.length) return arr.filter(p => p.path).map(p => ({ path: p.path, format: p.format || 'openai' }))
  } catch (e) { /* 非法 JSON 走默认 */ }
  return [{ path: '/chat/completions', format: 'openai' }]
})
/** 是否本地部署模型（provider 含"本地"，如 本地/本地 Ollama） */
function isLocal(m) { return !m ? false : /本地/.test(m.provider || '') }
function fmtCls(f) { return f === 'claude' ? 'tag-warning' : f === 'gemini' ? 'tag-accent' : f === 'other' ? 'tag-muted' : 'tag-success' }
function tagCls(c) {
  if (!c) return ''
  if (c.includes('向量') || c.toLowerCase().includes('embedding')) return 'tag-accent'
  if (c.includes('多模态') || c.includes('语音') || c.includes('OCR') || c.includes('视频') || c.includes('图片')) return 'tag-warning'
  if (c.includes('排序') || c.toLowerCase().includes('rerank')) return 'tag-danger'
  if (c.includes('判断') || c.toLowerCase().includes('judge')) return 'tag-accent'
  return ''
}
</script>

<style>
/* ===== 模型广场：工业实用 / 控制台风格 ===== */
.mp-page {
  display: flex; flex-direction: column;
  height: calc(100vh - 156px); min-height: 520px;
}
.mp-page .page-header { flex-shrink: 0; }
.mp-layout { display: flex; gap: 14px; align-items: stretch; flex: 1; min-height: 0; }
.mp-side {
  width: 214px; flex-shrink: 0; background: #fff; border: 1px solid var(--border-light);
  border-radius: 12px; overflow-y: auto; max-height: 100%;
}
.mp-filter { padding: 13px 14px; border-bottom: 1px solid var(--border-light); }
.mp-filter:last-child { border-bottom: none; }
.mp-filter-title {
  display: flex; align-items: center; justify-content: space-between; width: 100%;
  padding: 0 0 10px; border: none; background: none; cursor: pointer;
  font-size: 12px; font-weight: 600; color: var(--text, #1f2430); letter-spacing: .3px;
}
.mp-filter-title svg { width: 13px; height: 13px; color: var(--text-muted, #6b7280); transition: transform .18s; }
.mp-filter-title svg.open { transform: rotate(180deg); }
.mp-filter-options { display: flex; flex-wrap: wrap; gap: 6px; }
.mp-filter-chip {
  display: inline-flex; align-items: center; gap: 5px; padding: 5px 8px;
  border: 1px solid var(--border-light, #e5e8ef); border-radius: 7px;
  background: #fafbfc; color: var(--text-secondary, #4b5563); font-size: 11.5px; cursor: pointer;
  transition: all .15s;
}
.mp-filter-chip:hover { border-color: var(--primary, #4d6bfe); color: var(--primary, #4d6bfe); }
.mp-filter-chip.active { border-color: var(--primary, #4d6bfe); background: var(--primary, #4d6bfe); color: #fff; }
.chip-glyph {
  display: inline-flex; align-items: center; justify-content: center; min-width: 15px; height: 15px;
  border-radius: 4px; background: rgba(0,0,0,.06); font-size: 9px; font-weight: 700; color: inherit;
}
.mp-filter-chip.active .chip-glyph { background: rgba(255,255,255,.25); }
.chip-count { font-size: 10px; opacity: .65; }
.context-options { display: grid; grid-template-columns: 1fr 1fr; }
.context-options .mp-filter-chip { justify-content: center; }

.mp-main { flex: 1; min-width: 0; min-height: 0; display: flex; flex-direction: column; overflow: hidden; }
.mp-toolbar {
  flex-shrink: 0;
  display: flex; align-items: center; gap: 10px; margin-bottom: 14px;
  padding: 10px 12px; background: #fff; border: 1px solid var(--border-light); border-radius: 12px;
}
.mp-toolbar-title { font-size: 14px; font-weight: 600; color: var(--text, #1f2430); white-space: nowrap; }
.mp-count { font-size: 11px; font-weight: 400; color: var(--text-muted, #6b7280); margin-left: 4px; }
.mp-search {
  flex: 1; min-width: 140px; max-width: 320px; display: flex; align-items: center; gap: 7px;
  height: 30px; padding: 0 10px; border: 1px solid var(--border-light); border-radius: 8px; background: #fafbfc;
}
.mp-search svg { width: 14px; height: 14px; color: var(--text-muted, #6b7280); flex-shrink: 0; }
.mp-search input { flex: 1; min-width: 0; border: none; background: none; outline: none; font-size: 12px; color: var(--text, #1f2430); }
.mp-segment { display: flex; border: 1px solid var(--border-light); border-radius: 8px; overflow: hidden; }
.mp-segment button {
  padding: 6px 10px; border: none; background: #fff; color: var(--text-muted, #6b7280);
  font-size: 11.5px; cursor: pointer;
}
.mp-segment button.active { background: var(--text, #1f2430); color: #fff; }
.mp-sort {
  height: 30px; padding: 0 8px; border: 1px solid var(--border-light); border-radius: 8px;
  background: #fff; color: var(--text-secondary, #4b5563); font-size: 11.5px; cursor: pointer;
}
.mp-view-toggle { display: flex; gap: 2px; margin-left: auto; }
.mp-view-toggle button {
  width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--border-light); border-radius: 7px; background: #fff;
  color: var(--text-muted, #6b7280); cursor: pointer;
}
.mp-view-toggle button.active { border-color: var(--primary, #4d6bfe); color: var(--primary, #4d6bfe); background: var(--accent-soft-2, #eef2ff); }
.mp-view-toggle svg { width: 15px; height: 15px; }

.model-grid {
  flex: 1; min-height: 0; overflow-y: auto; padding-right: 4px;
  display: grid; grid-template-columns: repeat(3, minmax(260px, 1fr)); gap: 14px;
  align-content: start; scrollbar-gutter: stable;
}
.model-card {
  background: #fff; border: 1px solid var(--border-light); border-radius: 12px;
  padding: 15px; cursor: pointer; transition: border-color .15s, box-shadow .15s, transform .15s;
  display: flex; flex-direction: column; gap: 10px;
}
.model-card:hover { border-color: var(--primary, #4d6bfe); box-shadow: 0 6px 20px rgba(15,23,42,.08); transform: translateY(-2px); }
.mp-card-top { display: flex; align-items: center; gap: 10px; }
.mp-logo {
  width: 38px; height: 38px; flex-shrink: 0; border-radius: 9px;
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700; letter-spacing: -.3px;
}
.vendor-logo { display: flex; align-items: center; justify-content: center; overflow: hidden; }
.vendor-logo svg, .vendor-logo img { width: 100%; height: 100%; display: block; }
.vendor-logo img { object-fit: contain; }
.vendor-logo-text { font-size: 10px; font-weight: 700; letter-spacing: -.3px; line-height: 1; }
.chip-glyph.vendor-logo { min-width: 18px; width: 18px; height: 18px; border-radius: 5px; }
.chip-glyph.vendor-logo-img { width: auto; min-width: 36px; max-width: 86px; height: 18px; padding: 1px 3px; }
.chip-glyph.vendor-logo .vendor-logo-text { font-size: 8px; }
.mp-logo.vendor-logo .vendor-logo-text { font-size: 12px; }
.mp-logo.vendor-logo-img {
  width: auto; min-width: 56px; max-width: 118px; height: 30px; padding: 3px 5px; border-radius: 7px;
}
.mp-card-main { flex: 1; min-width: 0; }
.mp-name-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.mp-name-row b { font-size: 13.5px; color: var(--text, #1f2430); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mp-tier { padding: 1px 6px; border-radius: 999px; font-size: 10px; font-weight: 600; }
.tier-free { background: #e8f7ef; color: #0f9d67; }
.tier-standard { background: #eef2ff; color: #4d6bfe; }
.tier-flagship { background: #fef2f2; color: #dc2626; }
.mp-local { padding: 1px 6px; border-radius: 999px; font-size: 10px; background: #f3f4f6; color: #6b7280; }
.mp-model-id { display: flex; align-items: center; gap: 5px; margin-top: 4px; }
.mp-model-id code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; color: var(--text-muted, #6b7280);
  background: #f7f8fa; border: 1px solid var(--border-light); border-radius: 5px; padding: 2px 6px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.mp-model-id button {
  display: inline-flex; padding: 2px; border: none; background: none; color: var(--text-muted, #6b7280); cursor: pointer;
}
.mp-model-id button:hover { color: var(--primary, #4d6bfe); }
.mp-model-id svg { width: 12px; height: 12px; }
.copied-hint { font-size: 10px; color: #0f9d67; }
.mp-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.mp-tag { padding: 3px 7px; border-radius: 6px; font-size: 10.5px; background: #eef2ff; color: #4d6bfe; }
.mp-tag-muted { background: #f3f4f6; color: #6b7280; }
.mp-desc {
  margin: 0; font-size: 12px; color: var(--text-muted, #6b7280); line-height: 1.55;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 37px;
}
.mp-price { display: flex; gap: 14px; font-size: 11px; color: var(--text-muted, #6b7280); }
.mp-price b { color: var(--text, #1f2430); font-weight: 600; }
.mp-card-foot {
  display: flex; align-items: center; gap: 10px; margin-top: auto;
  padding-top: 10px; border-top: 1px solid var(--border-light); font-size: 11px; color: var(--text-muted, #6b7280);
}
.mp-card-foot b { color: var(--text, #1f2430); font-size: 12px; }
.mp-detail-link { margin-left: auto; border: none; background: none; color: var(--primary, #4d6bfe); font-size: 11px; cursor: pointer; }

.model-grid.list { grid-template-columns: 1fr; }
.model-grid.list .model-card {
  display: grid; grid-template-columns: 260px 1fr 170px; grid-template-rows: auto auto;
  align-items: center; column-gap: 16px;
}
.model-grid.list .mp-card-top { grid-column: 1; grid-row: 1 / span 2; }
.model-grid.list .mp-tags { grid-column: 2; grid-row: 1; }
.model-grid.list .mp-desc { grid-column: 2; grid-row: 2; }
.model-grid.list .mp-price { grid-column: 3; grid-row: 1; justify-content: flex-end; }
.model-grid.list .mp-card-foot { grid-column: 3; grid-row: 2; border-top: none; padding-top: 0; justify-content: flex-end; }

@media (max-width: 1180px) {
  .model-grid { grid-template-columns: repeat(2, minmax(260px, 1fr)); }
  .model-grid.list .model-card { grid-template-columns: 220px 1fr 150px; }
}
@media (max-width: 820px) {
  .mp-page { height: auto; min-height: 0; }
  .mp-layout { flex-direction: column; }
  .mp-side { width: 100%; max-height: none; }
  .mp-main { overflow: visible; }
  .model-grid, .model-grid.list { grid-template-columns: 1fr; overflow: visible; }
  .model-grid.list .model-card { grid-template-columns: 1fr; grid-template-rows: auto; }
  .model-grid.list .mp-card-top,
  .model-grid.list .mp-tags,
  .model-grid.list .mp-desc,
  .model-grid.list .mp-price,
  .model-grid.list .mp-card-foot { grid-column: 1; grid-row: auto; justify-content: flex-start; }
}
/* 详情弹窗 */
.detail-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
.detail-desc { font-size: 13.5px; font-weight: 600; color: var(--text, #1f2430); margin-bottom: 10px; }
.detail-body {
  font-size: 13.5px; line-height: 1.7; color: var(--text-muted, #4b5563);
  white-space: pre-wrap; background: var(--bg-soft, #f7f8fa);
  border-radius: 10px; padding: 12px 14px; min-height: 80px;
}
.tag-muted { background: #f3f4f6; color: #6b7280; }
.tag-danger { background: #fef2f2; color: #dc2626; }

/* 详情弹框分区 */
.detail-sec-title {
  font-size: 12px; font-weight: 600; color: var(--text-muted, #6b7280);
  margin-bottom: 8px; padding-left: 8px;
  border-left: 3px solid var(--primary, #4d6bfe); line-height: 1.4;
}
/* 模型使用区块 */
.usage-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 14px; margin-bottom: 10px; }
.usage-item { display: flex; align-items: center; justify-content: space-between; gap: 8px; background: var(--bg-soft, #f7f8fa); border-radius: 8px; padding: 7px 10px; }
.usage-label { font-size: 12px; color: var(--text-muted, #6b7280); flex-shrink: 0; }
.usage-row { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 8px; }
.usage-row .usage-label { padding-top: 4px; width: 64px; }
.usage-paths { display: flex; flex-direction: column; gap: 5px; flex: 1; }
.usage-path { display: flex; align-items: center; gap: 8px; }
.usage-code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
  background: var(--bg-soft, #f7f8fa); border: 1px solid var(--border-light, #e5e8ef);
  border-radius: 6px; padding: 3px 8px; color: var(--text, #1f2430);
  word-break: break-all;
}
.usage-note {
  font-size: 12px; line-height: 1.7; color: var(--text-muted, #6b7280);
  background: var(--bg-soft, #f7f8fa); border-radius: 8px; padding: 10px 12px; margin-top: 4px;
}
.usage-note code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px;
  background: #fff; border: 1px solid var(--border-light, #e5e8ef);
  border-radius: 4px; padding: 1px 5px; color: var(--primary, #4d6bfe);
}

/* 模型类型 tab 页签 */
.type-tabs {
  display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px;
}
.type-tab {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 7px 14px; font-size: 13px; cursor: pointer;
  border: 1px solid var(--border-light, #e5e8ef); border-radius: 999px;
  background: #fff; color: var(--text, #1f2430); transition: all .15s;
}
.type-tab:hover { border-color: var(--primary, #4d6bfe); color: var(--primary, #4d6bfe); }
.type-tab.active {
  background: var(--primary, #4d6bfe); border-color: var(--primary, #4d6bfe); color: #fff; font-weight: 600;
}
.tab-count {
  font-size: 11px; padding: 1px 7px; border-radius: 999px;
  background: rgba(0,0,0,0.06); color: inherit;
}
.type-tab.active .tab-count { background: rgba(255,255,255,0.25); }
</style>
