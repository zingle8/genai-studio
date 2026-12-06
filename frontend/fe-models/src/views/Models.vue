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
          <button class="mp-filter-title" @click="toggleGroup('mode')">
            计费与部署
            <svg :class="{ open: !collapsed.mode }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
          </button>
          <div v-show="!collapsed.mode" class="mp-filter-options">
            <button v-for="o in MODES" :key="o.key" class="mp-filter-chip"
                    :class="{ active: modeKey === o.key }" @click="modeKey = modeKey === o.key ? '' : o.key">
              {{ o.label }}<span class="chip-count">{{ modeCount(o.key) }}</span>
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
            <input v-model="keyword" placeholder="搜索名称 / 厂商 / 底座" />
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

        <div v-if="activeChips.length" class="mp-active-bar">
          <span class="mp-active-label">已选条件</span>
          <button v-for="c in activeChips" :key="c.key" class="mp-active-chip" @click="c.clear()">
            {{ c.label }}<span class="mp-active-x">×</span>
          </button>
          <button class="mp-active-clear" @click="clearFilters">清空全部</button>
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
                  <b :title="m.name">{{ m.name }}</b>
                  <button class="mp-copy-inline" title="复制模型 ID（调用时 model 传该名称）" @click.stop="copyModelId(m)">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
                  </button>
                  <span v-if="copiedId === m.id" class="copied-hint">已复制</span>
                  <span class="mp-tier" :class="tierClsOf(m)">{{ tierText(m) }}</span>
                </div>
              </div>
            </div>
            <div class="mp-tags">
              <span class="mp-tag" :class="tagCls(m.category)">{{ m.category || '文本生成' }}</span>
              <span class="mp-tag mp-tag-muted">{{ m.vendor || m.provider || '-' }}</span>
              <span class="mp-tag mp-tag-muted">{{ m.apiFormat || 'openai' }}</span>
            </div>
            <p class="mp-desc">{{ m.description || '暂无描述' }}</p>
            <p v-if="upstreamOf(m)" class="mp-upstream">上游底座：<code>{{ upstreamOf(m) }}</code></p>
            <div class="mp-price">
              <span>输入：<b>{{ priceOf(m) }}</b></span>
              <span>输出：<b>{{ priceOf(m, true) }}</b></span>
            </div>
            <div class="mp-card-foot">
              <span class="mp-foot-num"><b>{{ fmtTokens(m.contextLen) }}</b> 上下文</span>
              <span class="mp-foot-num"><b>{{ fmtTokens(m.maxTokens) }}</b> 输出</span>
              <button class="mp-try-btn" @click.stop="goPlayground(m)">立即体验</button>
              <button class="mp-detail-link" @click.stop="showDetail(m)">详情 ›</button>
            </div>
          </article>
          <div v-if="!filteredList.length" class="empty" style="grid-column:1/-1; padding:48px 0;">没有符合条件的模型</div>
        </div>
      </main>
    </div>

    <div class="modal-mask" :class="{ show: detailOpen }" @click.self="detailOpen = false">
      <div class="modal mp-modal-detail">
        <div class="mp-detail-head">
          <div class="mp-logo mp-detail-logo vendor-logo" :class="{ 'vendor-logo-img': vendorLogoImage(vendorOf(cur)) }" :style="vendorLogoStyle(vendorOf(cur))">
            <img v-if="vendorLogoImage(vendorOf(cur))" :src="vendorLogoImage(vendorOf(cur))" />
            <span v-else v-html="vendorLogoHtml(vendorOf(cur))"></span>
          </div>
          <div class="mp-detail-title">
            <div class="mp-dt-name">
              <h3>{{ cur?.name || '-' }}</h3>
              <span class="mp-tier" :class="tierClsOf(cur)">{{ tierText(cur) }}</span>
              <span class="mp-local" :class="{ cloud: !isLocal(cur) }">{{ isLocal(cur) ? '本地部署' : '云端 API' }}</span>
            </div>
            <div class="mp-dt-sub">
              <button class="mp-id-pill" title="复制模型 ID" @click="copyModelId(cur)">
                <span class="mp-id-label">model id</span>
                <code>{{ cur?.name }}</code>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              </button>
              <span v-if="copiedId === cur?.id" class="copied-hint">已复制</span>
              <span class="mp-dt-vendor">{{ cur?.vendor || cur?.provider }}<template v-if="cur?.vendor && cur?.provider && cur.vendor !== cur.provider"> · {{ cur.provider }}</template></span>
            </div>
          </div>
          <button class="modal-close" @click="detailOpen = false">×</button>
        </div>

        <div class="mp-spec-bar">
          <div class="mp-spec"><span>输入单价</span><b>{{ priceOf(cur) }}</b></div>
          <div class="mp-spec"><span>输出单价</span><b>{{ priceOf(cur, true) }}</b></div>
          <div class="mp-spec"><span>上下文窗口</span><b>{{ fmtTokens(cur?.contextLen) }}</b></div>
          <div class="mp-spec"><span>最大输出</span><b>{{ fmtTokens(cur?.maxTokens) }}</b></div>
        </div>

        <div class="mp-detail-tabs">
          <button :class="{ on: detailTab === 'overview' }" @click="detailTab = 'overview'">模型概览</button>
          <button :class="{ on: detailTab === 'api' }" @click="detailTab = 'api'">API 接入指南</button>
        </div>

        <div class="modal-body mp-detail-body">
          <template v-if="detailTab === 'overview'">
            <p class="mp-lead">{{ cur?.description || '暂无描述' }}</p>
            <div v-if="cur?.detail" class="mp-detail-rich" v-html="renderDetail(cur.detail)"></div>

            <template v-if="showSampling">
              <div class="mp-sec-label">默认采样参数</div>
              <div class="mp-param-row">
                <span class="mp-param">Temperature <b>{{ cur?.temperature ?? '-' }}</b></span>
                <span class="mp-param">Top P <b>{{ cur?.topP ?? '-' }}</b></span>
                <span class="mp-param">Top K <b>{{ cur?.topK ?? '-' }}</b></span>
              </div>
            </template>

            <div class="mp-sec-label">模型信息</div>
            <div class="mp-info-grid">
              <div class="mp-info"><span>模型类型</span><b>{{ cur?.category || '文本生成' }}</b></div>
              <div class="mp-info"><span>接口格式</span><b>{{ cur?.apiFormat || 'openai' }}</b></div>
              <div class="mp-info"><span>计费等级</span><b>{{ cur?.tier || '标准' }}</b></div>
              <div class="mp-info"><span>上游底座</span><b class="mono">{{ upstreamOf(cur) || '同平台名' }}</b></div>
            </div>

            <div v-if="cur?.baseUrl" class="mp-hint-line">该模型由平台统一转发，调用方无需关心上游地址与密钥。</div>
          </template>

          <template v-else>
            <div class="mp-api-top">
              <div class="mp-sec-label">平台统一端点</div>
              <button class="mp-api-key-link" @click="goApiKeys">去获取 API Key ›</button>
            </div>
            <div class="mp-endpoints">
              <div v-for="(p, i) in curPaths" :key="i" class="mp-endpoint">
                <code>{{ routerBase }}{{ p.path }}</code>
                <span class="tag tag-gray">{{ p.format }}</span>
                <button class="mp-endpoint-copy" title="复制端点" @click="copyText(routerBase + p.path)">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
                </button>
              </div>
            </div>
            <div class="mp-auth-hint">
              请求头：<code>Authorization: Bearer sk-...</code>
              <template v-if="canAnthropic">；Anthropic 兼容调用也可用 <code>x-api-key</code> + <code>anthropic-version</code></template>
            </div>

            <div class="mp-sample-bar">
              <div class="mp-protocol-tabs" v-if="canAnthropic">
                <button :class="{ on: sampleProtocol === 'openai' }" @click="sampleProtocol = 'openai'">OpenAI</button>
                <button :class="{ on: sampleProtocol === 'anthropic' }" @click="sampleProtocol = 'anthropic'">Anthropic</button>
              </div>
              <div class="mp-lang-tabs">
                <button v-for="l in LANGS" :key="l.key" :class="{ on: sampleLang === l.key }" @click="sampleLang = l.key">{{ l.label }}</button>
              </div>
              <span class="mp-sp"></span>
              <button class="btn btn-secondary btn-sm" @click="copySample">{{ copied ? '已复制' : '复制代码' }}</button>
            </div>
            <pre class="mp-code">{{ currentSample }}</pre>
            <div class="mp-code-hint">{{ currentHint }}</div>
          </template>
        </div>

        <div class="modal-footer mp-detail-foot">
          <span class="mp-foot-note">调用时 model 传平台模型名，上方可一键复制</span>
          <button class="btn btn-secondary" @click="detailOpen = false">关闭</button>
          <button class="btn btn-primary" @click="goPlayground(cur)">立即体验 ›</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { vendorLogoStyle, vendorLogoHtml, vendorLogoImage } from '../utils/vendorLogos'
import { buildSample, sampleHint, LANGS, modelKind, parsePaths, hasAnthropic as pathsHaveAnthropic } from '../utils/samples'

const list = ref([]); const total = ref(0); const keyword = ref('')
const detailOpen = ref(false); const cur = ref(null)
const routerBase = import.meta.env.VITE_ROUTER_BASE || 'http://127.0.0.1:38100'

/* 定价：优先读取 tb_model_price 接口，未就绪时按等级回退（与 SQL 16 默认值一致） */
const PRICE_FALLBACK = {
  旗舰: { priceIn: 0.06, priceOut: 0.06 },
  标准: { priceIn: 0.02, priceOut: 0.02 },
  免费: { priceIn: 0, priceOut: 0 }
}
const priceByTier = ref({ ...PRICE_FALLBACK })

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
const MODES = [
  { key: 'free',  label: '免费模型' },
  { key: 'local', label: '本地部署' },
  { key: 'cloud', label: '云端 API' }
]
const tab = ref('all')
const supplier = ref('')
const modeKey = ref('')
const contextKey = ref('all')
const collapsed = ref({ category: false, supplier: false, mode: false, context: false })
const tokenUnit = ref('k')
const sortKey = ref('recommend')
const viewMode = ref('grid')
const copiedId = ref(null)
const copied = ref(false)

function matchTab(m, t) {
  if (!t || !t.match) return true
  const c = (m.category || '文本生成').toLowerCase()
  return t.match.some(k => c.includes(k.toLowerCase()))
}

function isLocal(m) { return !m ? false : /本地/.test(m.provider || '') }
function isFree(m) { return priceOf(m) === '免费' }
function matchModeWith(m, key) {
  if (key === 'free') return isFree(m)
  if (key === 'local') return isLocal(m)
  if (key === 'cloud') return !isLocal(m)
  return true
}
function matchMode(m) { return matchModeWith(m, modeKey.value) }
/* 未配置上下文（0 / null）的向量、重排模型不归入任何长度区间 */
function matchContext(m) {
  const n = Number(m.contextLen) || 0
  if (contextKey.value === 'all') return true
  if (n <= 0) return false
  if (contextKey.value === 'lt16') return n < 16000
  if (contextKey.value === '16-64') return n >= 16000 && n <= 64000
  return n > 64000
}

/* 单一维度匹配；skip 指定忽略哪个维度，用于左侧计数（计数不受自身筛选影响） */
function passFilter(m, skip) {
  const kw = keyword.value.trim().toLowerCase()
  if (skip !== 'tab' && !matchTab(m, TABS.find(t => t.key === tab.value))) return false
  if (skip !== 'supplier' && supplier.value && (m.vendor || m.provider || '') !== supplier.value) return false
  if (skip !== 'mode' && !matchMode(m)) return false
  if (skip !== 'context' && !matchContext(m)) return false
  if (kw && !(`${m.name} ${m.realName} ${m.vendor} ${m.provider} ${m.category}`.toLowerCase().includes(kw))) return false
  return true
}
function countOf(t) { return list.value.filter(m => passFilter(m, 'tab') && matchTab(m, t)).length }

/* 供应商列表：从已加载模型动态汇总（受其他筛选影响） */
const suppliers = computed(() => {
  const map = new Map()
  for (const m of list.value) {
    if (!passFilter(m, 'supplier')) continue
    const name = m.vendor || m.provider || ''
    if (!name) continue
    map.set(name, (map.get(name) || 0) + 1)
  }
  return [...map.entries()].map(([name, count]) => ({ name, count })).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
})
function modeCount(key) { return list.value.filter(m => passFilter(m, 'mode') && matchModeWith(m, key)).length }

function tierRank(m) {
  if (m.tier === '免费') return 0
  if (m.tier === '标准') return 1
  if (m.tier === '旗舰') return 2
  return 3
}

/* 分类 / 供应商 / 计费部署 / 上下文 / 关键词 过滤 + 排序 */
const filteredList = computed(() => {
  const arr = list.value.filter(m => passFilter(m, ''))
  if (sortKey.value === 'name') return arr.sort((a, b) => (a.name || '').localeCompare(b.name || ''))
  if (sortKey.value === 'context') return arr.sort((a, b) => (b.contextLen || 0) - (a.contextLen || 0))
  if (sortKey.value === 'output') return arr.sort((a, b) => (b.maxTokens || 0) - (a.maxTokens || 0))
  return arr.sort((a, b) => tierRank(a) - tierRank(b) || (a.name || '').localeCompare(b.name || ''))
})

const activeChips = computed(() => {
  const chips = []
  if (keyword.value.trim()) chips.push({ key: 'kw', label: `搜索：${keyword.value.trim()}`, clear: () => { keyword.value = '' } })
  if (tab.value !== 'all') {
    const t = TABS.find(x => x.key === tab.value)
    chips.push({ key: 'tab', label: `分类：${t?.label || tab.value}`, clear: () => { tab.value = 'all' } })
  }
  if (supplier.value) chips.push({ key: 'sup', label: `供应商：${supplier.value}`, clear: () => { supplier.value = '' } })
  if (modeKey.value) {
    const o = MODES.find(x => x.key === modeKey.value)
    chips.push({ key: 'mode', label: o?.label || modeKey.value, clear: () => { modeKey.value = '' } })
  }
  if (contextKey.value !== 'all') {
    const c = CONTEXT_FILTERS.find(x => x.key === contextKey.value)
    chips.push({ key: 'ctx', label: `上下文：${c?.label || contextKey.value}`, clear: () => { contextKey.value = 'all' } })
  }
  return chips
})
function clearFilters() {
  keyword.value = ''; tab.value = 'all'; supplier.value = ''; modeKey.value = ''; contextKey.value = 'all'
}

function toggleGroup(key) { collapsed.value[key] = !collapsed.value[key] }

function fmtTokens(n) {
  if (!n) return '—'
  if (tokenUnit.value === 'k') return n >= 1000 ? `${(n / 1000).toFixed(n % 1000 === 0 ? 0 : 1)}K` : String(n)
  return n >= 1000000 ? `${(n / 1000000).toFixed(n % 1000000 === 0 ? 0 : 2)}M` : `${(n / 1000).toFixed(1)}K`
}

function fmtPriceNumber(v) {
  const n = Number(v)
  if (!isFinite(n)) return '-'
  return n.toFixed(4).replace(/0+$/, '').replace(/\.$/, '')
}
function priceOf(m, output = false) {
  if (!m || m.tier === '免费' || isLocal(m)) return '免费'
  const p = priceByTier.value[m.tier] || PRICE_FALLBACK[m.tier] || PRICE_FALLBACK['标准']
  const unit = tokenUnit.value === 'm' ? 1000 : 1
  const n = Number(output ? p.priceOut : p.priceIn) * unit
  if (!n) return '免费'
  return `¥${fmtPriceNumber(n)}/${tokenUnit.value === 'm' ? '百万' : '千'}tokens`
}
/** 等级徽标与价格口径保持一致：实际免费时显示「免费」，避免标标准却写免费 */
function tierText(m) {
  if (!m) return '标准'
  return priceOf(m) === '免费' ? '免费' : (m.tier || '标准')
}
function tierClsOf(m) {
  const t = tierText(m)
  if (t === '免费') return 'tier-free'
  if (t === '旗舰') return 'tier-flagship'
  return 'tier-standard'
}

/** 模型所属厂商：优先 vendor，其次 provider，再兜底模型名 */
function vendorOf(m) { return m?.vendor || m?.provider || m?.name || '' }
/** 上游真实模型名（与平台名不同才展示） */
function upstreamOf(m) { return m?.realName && m.realName !== m.name ? m.realName : '' }

async function copyText(text) {
  try { await navigator.clipboard.writeText(text) } catch (e) { /* 剪贴板未授权时用户可手动选择 */ }
}
async function copyModelId(m) {
  if (!m) return
  try {
    await navigator.clipboard.writeText(m.name)
    copiedId.value = m.id
    setTimeout(() => { if (copiedId.value === m.id) copiedId.value = null }, 1500)
  } catch (e) { /* 浏览器未授权剪贴板时忽略 */ }
}

onMounted(() => {
  // 窄屏时筛选面板会让模型列表排到很下面，默认折叠、按需展开
  if (window.innerWidth < 820) collapsed.value = { category: true, supplier: true, mode: true, context: true }
  load(); loadPrices()
})
async function load() {
  // 上架模型百级以内，一次拉全量后前端过滤：左侧计数不会因搜索而残缺
  const res = await api('/api/models?status=1&size=500')
  if (res.code === 0) { list.value = res.data.list || []; total.value = res.data.total || 0 }
}
async function loadPrices() {
  try {
    const res = await api('/api/costs/prices')
    if (res.code === 0 && Array.isArray(res.data)) {
      const map = { ...PRICE_FALLBACK }
      for (const p of res.data) map[p.tier] = { priceIn: p.priceIn, priceOut: p.priceOut }
      priceByTier.value = map
    }
  } catch (e) { /* 定价接口未部署时使用等级回退价 */ }
}

/* ===== 详情弹框 ===== */
const detailTab = ref('overview')
const sampleLang = ref('curl')
const sampleProtocol = ref('openai')
function showDetail(m) {
  cur.value = m; detailOpen.value = true; detailTab.value = 'overview'
  sampleLang.value = 'curl'; sampleProtocol.value = 'openai'; copied.value = false
}
const curPaths = computed(() => {
  const paths = parsePaths(cur.value || {})
  return paths.length ? paths : [{ path: '/v1/chat/completions', format: 'openai' }]
})
const curKind = computed(() => modelKind(cur.value || {}))
const canAnthropic = computed(() => curKind.value === 'chat' && pathsHaveAnthropic(curPaths.value))
const showSampling = computed(() => curKind.value === 'chat' && (cur.value?.temperature != null || cur.value?.topP != null))
const currentSample = computed(() => buildSample({
  model: cur.value?.name || 'your-model',
  base: routerBase,
  kind: curKind.value,
  paths: curPaths.value,
  protocol: sampleProtocol.value,
  lang: sampleLang.value
}))
const currentHint = computed(() => sampleHint(curKind.value, sampleProtocol.value))
async function copySample() {
  try {
    await navigator.clipboard.writeText(currentSample.value)
    copied.value = true
    setTimeout(() => { copied.value = false }, 1500)
  } catch (e) { /* 剪贴板不可用时用户可手动选择 */ }
}

/** 详情文本的轻量渲染：先转义再支持 **加粗**、`代码`、- 列表与 ### 标题 */
function renderDetail(text) {
  const esc = String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  const inline = s => s.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>')
  let html = ''; let inList = false
  for (const raw of esc.split(/\r?\n/)) {
    const line = raw.trim()
    if (!line) { if (inList) { html += '</ul>'; inList = false } continue }
    if (/^[-*]\s+/.test(line)) {
      if (!inList) { html += '<ul>'; inList = true }
      html += `<li>${inline(line.replace(/^[-*]\s+/, ''))}</li>`
      continue
    }
    if (inList) { html += '</ul>'; inList = false }
    if (/^#{1,4}\s+/.test(line)) { html += `<h4>${inline(line.replace(/^#{1,4}\s+/, ''))}</h4>`; continue }
    html += `<p>${inline(line)}</p>`
  }
  if (inList) html += '</ul>'
  return html
}

/** 跨子应用跳转：走基座注入的 __genaiNavigate，避免子应用 router 把 base 拼进目标路径 */
function navigateTo(path) {
  const nav = (window.proxy && window.proxy.__genaiNavigate) || window.__genaiNavigate
  if (nav) { nav(path); return }
  // 子应用独立调试时没有基座路由，整页跳转兜底
  window.location.assign(path)
}
function goApiKeys() { navigateTo('/fe-admin/apikey') }

/** 向量 / 重排 / 判断类模型直接打开体验中心「特殊模式」并预选模型 */
function goPlayground(m) {
  if (!m) return
  const kind = modelKind(m)
  const qs = kind === 'chat'
    ? `?model=${encodeURIComponent(m.name)}`
    : `?mode=special&model=${encodeURIComponent(m.name)}`
  detailOpen.value = false
  navigateTo('/fe-chats/playground' + qs)
}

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
#subapp-container.fill-page .subapp-root.content {
  height: 100%; min-height: 0; overflow: hidden;
  display: flex; flex-direction: column;
}
.mp-page {
  display: flex; flex-direction: column;
  flex: 1; height: 100%; min-height: 0;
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
  display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 12px;
  padding: 10px 12px; background: #fff; border: 1px solid var(--border-light); border-radius: 12px;
}
.mp-segment button, .mp-sort { white-space: nowrap; }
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

/* 已选条件条 */
.mp-active-bar {
  flex-shrink: 0; display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  margin-bottom: 12px; padding: 8px 12px; border: 1px dashed var(--border-light, #e5e8ef);
  border-radius: 10px; background: #fbfcfe;
}
.mp-active-label { font-size: 11.5px; color: var(--text-muted, #6b7280); }
.mp-active-chip {
  display: inline-flex; align-items: center; gap: 6px; padding: 3px 9px; border-radius: 999px;
  border: 1px solid var(--border-light, #e5e8ef); background: #fff; color: var(--text-secondary, #4b5563);
  font-size: 11.5px; cursor: pointer;
}
.mp-active-chip:hover { border-color: #fca5a5; color: #dc2626; }
.mp-active-x { font-size: 12px; line-height: 1; }
.mp-active-clear { margin-left: auto; border: none; background: none; color: var(--primary, #4d6bfe); font-size: 11.5px; cursor: pointer; }

.model-grid {
  flex: 1; min-height: 0; overflow-y: auto; padding-right: 4px;
  display: grid; grid-template-columns: repeat(auto-fill, minmax(276px, 1fr)); gap: 14px;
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
.mp-name-row { display: flex; align-items: center; gap: 6px; flex-wrap: nowrap; min-width: 0; }
.mp-name-row b {
  flex: 1 1 auto; min-width: 0;
  font-size: 13.5px; color: var(--text, #1f2430); line-height: 1.35;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  word-break: break-word;
}
.mp-tier { padding: 1px 6px; border-radius: 999px; font-size: 10px; font-weight: 600; flex-shrink: 0; }
.tier-free { background: #e8f7ef; color: #0f9d67; }
.tier-standard { background: #eef2ff; color: #4d6bfe; }
.tier-flagship { background: #fef2f2; color: #dc2626; }
.mp-local { padding: 1px 6px; border-radius: 999px; font-size: 10px; background: #f3f4f6; color: #6b7280; flex-shrink: 0; }
.mp-local.cloud { background: #eff6ff; color: #2563eb; }
.mp-copy-inline {
  display: inline-flex; padding: 1px; border: none; background: none; color: var(--text-muted, #6b7280);
  cursor: pointer; flex-shrink: 0;
}
.mp-copy-inline:hover { color: var(--primary, #4d6bfe); }
.mp-copy-inline svg { width: 12px; height: 12px; }
.mp-foot-num { white-space: nowrap; }
.mp-id-label { font-size: 10px; color: var(--text-muted, #6b7280); letter-spacing: .2px; }
.mp-model-id { display: flex; align-items: center; gap: 5px; margin-top: 4px; min-width: 0; }
.mp-model-id code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; color: var(--text-muted, #6b7280);
  background: #f7f8fa; border: 1px solid var(--border-light); border-radius: 5px; padding: 2px 6px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0;
}
.mp-model-id button {
  display: inline-flex; padding: 2px; border: none; background: none; color: var(--text-muted, #6b7280); cursor: pointer; flex-shrink: 0;
}
.mp-model-id button:hover { color: var(--primary, #4d6bfe); }
.mp-model-id svg { width: 12px; height: 12px; }
.copied-hint { font-size: 10px; color: #0f9d67; white-space: nowrap; }
.mp-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.mp-tag { padding: 3px 7px; border-radius: 6px; font-size: 10.5px; background: #eef2ff; color: #4d6bfe; }
.mp-tag-muted { background: #f3f4f6; color: #6b7280; }
.mp-desc {
  margin: 0; font-size: 12px; color: var(--text-muted, #6b7280); line-height: 1.55;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 37px;
}
.mp-upstream { margin: 0; font-size: 11px; color: var(--text-muted, #6b7280); }
.mp-upstream code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px;
  background: #f7f8fa; border-radius: 4px; padding: 1px 5px;
}
.mp-price { display: flex; gap: 14px; font-size: 11px; color: var(--text-muted, #6b7280); }
.mp-price b { color: var(--text, #1f2430); font-weight: 600; }
.mp-card-foot {
  display: flex; align-items: center; gap: 10px; margin-top: auto;
  padding-top: 10px; border-top: 1px solid var(--border-light); font-size: 11px; color: var(--text-muted, #6b7280);
}
.mp-card-foot b { color: var(--text, #1f2430); font-size: 12px; }
.mp-try-btn {
  margin-left: auto; padding: 4px 9px; border: 1px solid var(--primary, #4d6bfe); border-radius: 6px;
  background: var(--accent-soft-2, #eef2ff); color: var(--primary, #4d6bfe);
  font-size: 11px; font-weight: 600; cursor: pointer; white-space: nowrap;
}
.mp-try-btn:hover { background: var(--primary, #4d6bfe); color: #fff; }
.mp-detail-link { border: none; background: none; color: var(--primary, #4d6bfe); font-size: 11px; cursor: pointer; }

.model-grid.list { grid-template-columns: 1fr; }
.model-grid.list .model-card {
  display: grid; grid-template-columns: 260px 1fr 170px; grid-template-rows: auto auto;
  align-items: center; column-gap: 16px;
}
.model-grid.list .mp-card-top { grid-column: 1; grid-row: 1 / span 2; }
.model-grid.list .mp-tags { grid-column: 2; grid-row: 1; }
.model-grid.list .mp-desc { grid-column: 2; grid-row: 2; }
.model-grid.list .mp-upstream { grid-column: 2; grid-row: 2; align-self: end; }
.model-grid.list .mp-price { grid-column: 3; grid-row: 1; justify-content: flex-end; }
.model-grid.list .mp-card-foot { grid-column: 3; grid-row: 2; border-top: none; padding-top: 0; justify-content: flex-end; }

@media (max-width: 820px) {
  .mp-page { height: auto; min-height: 0; }
  .mp-toolbar-title { width: 100%; }
  .mp-search { flex: 1 1 100%; max-width: none; }
  .mp-layout { flex-direction: column; }
  .mp-side { width: 100%; max-height: none; }
  .mp-main { overflow: visible; }
  .model-grid, .model-grid.list { grid-template-columns: 1fr; overflow: visible; }
  .model-grid.list .model-card { grid-template-columns: 1fr; grid-template-rows: auto; }
  .model-grid.list .mp-card-top,
  .model-grid.list .mp-tags,
  .model-grid.list .mp-desc,
  .model-grid.list .mp-upstream,
  .model-grid.list .mp-price,
  .model-grid.list .mp-card-foot { grid-column: 1; grid-row: auto; justify-content: flex-start; }
  /* 定高模式下仍保持左右布局：侧栏与主区不滚动，只有卡片区滚动 */
  #subapp-container.fill-page .mp-page { height: 100%; }
  #subapp-container.fill-page .mp-layout { flex-direction: row; }
  #subapp-container.fill-page .mp-side { width: 150px; max-height: 100%; }
  #subapp-container.fill-page .mp-main { overflow: hidden; }
  #subapp-container.fill-page .model-grid,
  #subapp-container.fill-page .model-grid.list { overflow-y: auto; }
}

/* ===== 详情弹框（720px） ===== */
.mp-modal-detail { max-width: 720px; }
.mp-detail-head { display: flex; align-items: flex-start; gap: 14px; padding: 22px 24px 14px; }
.mp-detail-logo { width: 44px; height: 44px; border-radius: 11px; flex-shrink: 0; }
.mp-detail-logo.vendor-logo-img { width: auto; min-width: 64px; max-width: 132px; height: 34px; padding: 4px 6px; }
.mp-detail-title { flex: 1; min-width: 0; }
.mp-dt-name { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.mp-dt-name h3 { margin: 0; font-size: 17px; font-weight: 600; color: var(--text-primary, #1f2430); }
.mp-dt-sub { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 7px; }
.mp-id-pill {
  display: inline-flex; align-items: center; gap: 6px; padding: 2px 7px;
  border: 1px solid var(--border-light, #e5e8ef); border-radius: 6px; background: #f7f8fa; cursor: pointer;
  max-width: 100%;
}
.mp-id-pill code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; color: var(--text-secondary, #4b5563);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 380px;
}
.mp-id-pill svg { width: 12px; height: 12px; color: var(--text-muted, #6b7280); flex-shrink: 0; }
.mp-id-pill:hover { border-color: var(--primary, #4d6bfe); }
.mp-dt-vendor { font-size: 11.5px; color: var(--text-muted, #6b7280); }

.mp-spec-bar {
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1px;
  margin: 0 24px; background: var(--border-light, #e5e8ef);
  border: 1px solid var(--border-light, #e5e8ef); border-radius: 10px; overflow: hidden;
}
.mp-spec { background: #fafbfc; padding: 10px 12px; display: flex; flex-direction: column; gap: 3px; }
.mp-spec span { font-size: 11px; color: var(--text-muted, #6b7280); }
.mp-spec b { font-size: 13px; color: var(--text, #1f2430); font-weight: 600; }

.mp-detail-tabs { display: flex; gap: 6px; padding: 14px 24px 0; border-bottom: 1px solid var(--border-light, #e5e8ef); }
.mp-detail-tabs button {
  padding: 8px 4px; margin-bottom: -1px; border: none; background: none; cursor: pointer;
  font-size: 13px; color: var(--text-muted, #6b7280); border-bottom: 2px solid transparent;
}
.mp-detail-tabs button:hover { color: var(--primary, #4d6bfe); }
.mp-detail-tabs button.on { color: var(--primary, #4d6bfe); border-bottom-color: var(--primary, #4d6bfe); font-weight: 600; }

.mp-detail-body { padding: 16px 24px 20px; }
.mp-lead { margin: 0 0 12px; font-size: 13.5px; line-height: 1.7; color: var(--text-primary, #1f2430); }
.mp-sec-label { font-size: 12px; font-weight: 600; color: var(--text-muted, #6b7280); margin: 14px 0 8px; }
.mp-sec-label:first-child { margin-top: 0; }
.mp-detail-rich {
  font-size: 13px; line-height: 1.75; color: var(--text-secondary, #4b5563);
  background: #fafbfc; border: 1px solid var(--border-light, #e5e8ef); border-radius: 10px; padding: 12px 14px;
}
.mp-detail-rich h4 { margin: 10px 0 6px; font-size: 13px; color: var(--text, #1f2430); }
.mp-detail-rich p { margin: 0 0 8px; }
.mp-detail-rich p:last-child { margin-bottom: 0; }
.mp-detail-rich ul { margin: 0 0 8px; padding-left: 18px; }
.mp-detail-rich li { margin: 2px 0; }
.mp-detail-rich code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
  background: #fff; border: 1px solid var(--border-light); border-radius: 4px; padding: 0 4px;
}
.mp-param-row { display: flex; gap: 10px; flex-wrap: wrap; }
.mp-param {
  font-size: 11.5px; color: var(--text-muted, #6b7280); background: #f7f8fa;
  border: 1px solid var(--border-light, #e5e8ef); border-radius: 7px; padding: 5px 10px;
}
.mp-param b { color: var(--text, #1f2430); margin-left: 4px; }
.mp-info-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.mp-info { display: flex; align-items: center; justify-content: space-between; gap: 10px; background: #f7f8fa; border-radius: 8px; padding: 8px 11px; }
.mp-info span { font-size: 11.5px; color: var(--text-muted, #6b7280); flex-shrink: 0; }
.mp-info b { font-size: 12.5px; color: var(--text, #1f2430); font-weight: 600; text-align: right; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mp-hint-line { margin-top: 12px; font-size: 11.5px; color: var(--text-muted, #6b7280); }

.mp-api-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.mp-api-key-link { border: none; background: none; color: var(--primary, #4d6bfe); font-size: 11.5px; cursor: pointer; padding: 0; }
.mp-endpoints { display: flex; flex-direction: column; gap: 6px; }
.mp-endpoint {
  display: flex; align-items: center; gap: 8px; padding: 7px 10px;
  border: 1px solid var(--border-light, #e5e8ef); border-radius: 8px; background: #fafbfc;
}
.mp-endpoint code {
  flex: 1; min-width: 0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11.5px; color: var(--text, #1f2430); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.mp-endpoint-copy { display: inline-flex; padding: 2px; border: none; background: none; color: var(--text-muted, #6b7280); cursor: pointer; }
.mp-endpoint-copy:hover { color: var(--primary, #4d6bfe); }
.mp-endpoint-copy svg { width: 13px; height: 13px; }
.mp-auth-hint { margin-top: 8px; font-size: 11.5px; color: var(--text-muted, #6b7280); line-height: 1.7; }
.mp-auth-hint code, .mp-code-hint code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px;
  background: #fff; border: 1px solid var(--border-light, #e5e8ef); border-radius: 4px; padding: 1px 5px;
  color: var(--primary, #4d6bfe);
}
.mp-sample-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 14px; }
.mp-protocol-tabs, .mp-lang-tabs { display: flex; gap: 2px; padding: 2px; border: 1px solid var(--border-light, #e5e8ef); border-radius: 8px; background: #fafbfc; }
.mp-protocol-tabs button, .mp-lang-tabs button {
  padding: 4px 10px; border: none; border-radius: 6px; background: none; cursor: pointer;
  font-size: 11.5px; color: var(--text-muted, #6b7280);
}
.mp-protocol-tabs button.on, .mp-lang-tabs button.on { background: #fff; color: var(--primary, #4d6bfe); font-weight: 600; box-shadow: 0 1px 2px rgba(15,23,42,.08); }
.mp-sp { flex: 1; }
.mp-code {
  margin: 8px 0 0; padding: 12px 14px; border-radius: 9px; max-height: 300px; overflow: auto;
  background: #0f172a; color: #e2e8f0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11.5px; line-height: 1.65; white-space: pre; tab-size: 2;
}
.mp-code-hint { margin-top: 8px; font-size: 11.5px; color: var(--text-muted, #6b7280); line-height: 1.6; }
.mp-detail-foot .mp-foot-note { margin-right: auto; font-size: 11px; color: var(--text-muted, #6b7280); }

@media (max-width: 720px) {
  .mp-spec-bar { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mp-info-grid { grid-template-columns: 1fr; }
  .mp-id-pill code { max-width: 160px; }
}
</style>
