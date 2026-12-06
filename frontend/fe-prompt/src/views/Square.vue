<template>
  <div>
    <div class="page-header">
      <div>
        <div class="page-title">提示词广场</div>
        <div class="page-subtitle">精选提示词模板一览（新增 / 编辑请在「提示词管理」操作）</div>
      </div>
      <div v-if="isAdmin" class="page-actions">
        <span class="link text-sm" style="cursor:pointer;" @click="goAdmin">前往提示词管理 ›</span>
      </div>
    </div>

    <div class="filter-bar">
      <div class="search-box">
        <input class="form-input" v-model="keywordInput" placeholder="搜索模板名 / 标签 / 内容"
               style="width:240px;" @keyup.enter="applyKeyword" />
        <button v-if="keywordInput" class="search-clear" title="清空" @click="clearKeyword">×</button>
      </div>
      <button class="btn btn-primary" @click="applyKeyword">查询</button>
      <div class="spacer"></div>
      <span class="text-sm muted">共 {{ total }} 个模板</span>
    </div>

    <div class="type-tabs" v-for="g in visibleGroups" :key="g.group" style="margin-top:6px;">
      <span class="tab-group-label">{{ g.group }}</span>
      <button v-for="t in g.tabs" :key="t.key" class="type-tab" :class="{ active: category === t.key }"
              @click="selectCategory(t.key)">
        {{ t.label }}<span class="tab-count">{{ t.count }}</span>
      </button>
    </div>

    <div v-if="loading" class="state-box">加载中…</div>

    <div v-else-if="error" class="state-box error">
      <span>加载失败：{{ error }}</span>
      <button class="btn btn-secondary btn-sm" @click="reload">重试</button>
    </div>

    <template v-else>
      <div class="model-grid">
        <div v-for="p in list" :key="p.id" class="model-card" role="button" tabindex="0"
             @click="showDetail(p)" @keydown.enter.prevent="showDetail(p)" @keydown.space.prevent="showDetail(p)">
          <div class="model-card-head">
            <b class="model-card-name">{{ p.name }}</b>
            <span class="tag tag-accent cat-tag">{{ p.category || '其他' }}</span>
          </div>
          <div class="model-card-tags">
            <span class="tag" v-for="t in tagList(p)" :key="t">{{ t }}</span>
          </div>
          <div class="model-card-desc">{{ plainContent(p.content) }}</div>
          <div class="model-card-foot">
            <span class="text-xs muted">{{ varList(p).length ? varList(p).length + ' 个变量' : '无变量' }} · 更新 {{ dateOf(p) }}</span>
            <span class="link">查看详情 ›</span>
          </div>
        </div>
      </div>
      <div v-if="!list.length" class="empty" style="padding:48px 0;">{{ emptyText }}</div>
      <div v-if="page < totalPages" class="load-more">
        <button class="btn btn-secondary" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : '更多（' + list.length + ' / ' + total + '）' }}
        </button>
      </div>
    </template>

    <div v-if="detailOpen" class="modal-mask show" @click.self="closeDetail">
      <div class="modal" style="max-width:660px;">
        <div class="modal-header">
          <div class="modal-title">{{ cur?.name }}</div>
          <button class="modal-close" @click="closeDetail">×</button>
        </div>
        <div class="modal-body">
          <div class="detail-tags">
            <span class="tag tag-accent">{{ cur?.category || '其他' }}</span>
            <span class="tag" v-for="t in tagList(cur)" :key="t">{{ t }}</span>
          </div>

          <div class="detail-sec-title">变量</div>
          <div v-if="detailVars.length" class="var-fill">
            <div v-for="v in detailVars" :key="v" class="var-fill-row">
              <label class="var-fill-label">{{ wrapVar(v) }}</label>
              <input class="form-input" v-model="varValues[v]" :placeholder="'填写 ' + v" />
            </div>
          </div>
          <div v-else-if="!loadingDetail" class="text-xs muted" style="margin-bottom:12px;">该模板无变量，可直接复制使用</div>

          <div class="detail-sec-title">{{ detailVars.length ? '预览（已填写内容）' : '提示词内容' }}</div>
          <div v-if="loadingDetail" class="state-box">加载中…</div>
          <div v-else class="detail-body">{{ previewContent }}</div>

          <div class="usage-note">使用方式：复制提示词后到「体验中心」粘贴使用；也可直接点「去体验中心试用」自动带入模板与变量。</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-ghost" @click="copyText(rawContent, 'raw')">{{ copied === 'raw' ? '✓ 已复制原文' : '复制原文' }}</button>
          <button class="btn btn-ghost" @click="copyFilled">{{ copied === 'filled' ? '✓ 已复制' : '复制已填写' }}</button>
          <button class="btn btn-secondary" @click="trialPrompt">去体验中心试用 ›</button>
          <button class="btn btn-primary" @click="closeDetail">关闭</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { api, getUser, goApp } from '../api'
import { useRouter, useRoute } from 'vue-router'
const router = useRouter()
const route = useRoute()

const isAdmin = computed(() => String(getUser()?.role || '').toUpperCase() === 'ADMIN')

/* 分类（与后端 CATEGORIES 保持一致的固定词表） */
const CATEGORY_GROUPS = [
  { group: '领域', items: ['通用', '编程开发', '办公效能', 'RAG 问答', '翻译', '教育培训'] },
  { group: '行业', items: ['医疗健康', '法律', '金融', '市场营销', '电商', '新媒体', '人力资源', '客服', '数据分析', '产品', 'IT 运维', '学术科研', '生活服务', '项目管理', '知识付费', '爆款文案', '爆款短视频', '爆款小说', '爆款短剧剧本', '图片海报生成', '提示词工具', '其他'] }
]

const keywordInput = ref('')
const keyword = ref('')
const category = ref('all')
const list = ref([])
const total = ref(0)
const page = ref(1)
const size = 50
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)))
const loading = ref(false)
const loadingMore = ref(false)
const error = ref('')
const stats = ref({ total: 0, byCategory: {} })

/* 详情 */
const detailOpen = ref(false)
const cur = ref(null)
const loadingDetail = ref(false)
const varValues = ref({})
const copied = ref('')

const visibleGroups = computed(() => {
  const allTab = { key: 'all', label: '全部', count: stats.value.total || 0 }
  return CATEGORY_GROUPS
    .map(g => ({
      group: g.group,
      tabs: g.items
        .map(name => ({ key: name, label: name, count: countOf(name) }))
        .filter(t => t.count > 0 || t.key === category.value)
    }))
    .map(r => (r.group === '领域' ? { ...r, tabs: [allTab, ...r.tabs] } : r))
    .filter(r => r.tabs.length > 0)
})

function countOf(name) { return Number(stats.value.byCategory?.[name] || 0) }

const emptyText = computed(() => {
  if (keyword.value) return `没有匹配「${keyword.value}」的提示词`
  if (category.value !== 'all') return `「${category.value}」分类下暂无提示词`
  return '暂无提示词'
})

onMounted(() => {
  keywordInput.value = typeof route.query.kw === 'string' ? route.query.kw : ''
  keyword.value = keywordInput.value
  const cat = typeof route.query.cat === 'string' ? route.query.cat : ''
  category.value = cat || 'all'
  loadStats()
  loadFirst()
})

watch([keyword, category], () => {
  const query = {}
  if (keyword.value) query.kw = keyword.value
  if (category.value !== 'all') query.cat = category.value
  router.replace({ query }).catch(() => {})
})

async function loadStats() {
  try {
    const res = await api('/api/prompts/stats?keyword=' + encodeURIComponent(keyword.value))
    if (res.code === 0) stats.value = { total: res.data.total || 0, byCategory: res.data.byCategory || {} }
  } catch (e) { /* 角标失败不影响列表 */ }
}

async function fetchPage(p) {
  const qs = new URLSearchParams({ status: '1', page: String(p), size: String(size), sort: 'updated' })
  if (keyword.value) qs.set('keyword', keyword.value)
  if (category.value !== 'all') qs.set('category', category.value)
  const res = await api('/api/prompts?' + qs.toString())
  if (res.code !== 0) throw new Error(res.message || '接口返回异常')
  return res.data
}

async function loadFirst() {
  loading.value = true; error.value = ''
  try {
    page.value = 1
    const data = await fetchPage(1)
    list.value = data.list || []
    total.value = data.total || 0
  } catch (e) {
    error.value = e.message || '网络异常'
    list.value = []; total.value = 0
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (loadingMore.value || page.value >= totalPages.value) return
  loadingMore.value = true
  try {
    const data = await fetchPage(page.value + 1)
    page.value += 1
    list.value = list.value.concat(data.list || [])
    total.value = data.total || total.value
  } catch (e) {
    error.value = e.message || '网络异常'
  } finally {
    loadingMore.value = false
  }
}

function reload() { loadStats(); loadFirst() }

function applyKeyword() { keyword.value = keywordInput.value.trim(); loadStats(); loadFirst() }
function clearKeyword() { keywordInput.value = ''; applyKeyword() }
function selectCategory(key) {
  if (category.value === key) return
  category.value = key
  loadStats()
  loadFirst()
}

/* ---------- 详情 ---------- */
function tagList(p) { return (p?.tags || '').split(/[,，]/).map(s => s.trim()).filter(Boolean) }
function varList(p) {
  const fromContent = [...String(p?.content || '').matchAll(/\{\{\s*([\w\u4e00-\u9fa5.-]+)\s*\}\}/g)].map(m => m[1])
  const uniq = [...new Set(fromContent)]
  if (uniq.length) return uniq
  return (p?.variables || '').split(',').map(s => s.trim()).filter(Boolean)
}
function plainContent(c) { return String(c || '') }
function dateOf(p) { return (p?.updatedAt || p?.createdAt || '').slice(0, 10) }
function wrapVar(v) { return '{{' + v + '}}' }

const rawContent = computed(() => String(cur.value?.content || ''))
const detailVars = computed(() => (cur.value ? varList(cur.value) : []))
const previewContent = computed(() => rawContent.value.replace(/\{\{\s*([\w\u4e00-\u9fa5.-]+)\s*\}\}/g,
  (_, k) => (varValues.value[k] ? String(varValues.value[k]) : `{{${k}}}`)))

async function showDetail(p) {
  cur.value = p
  detailOpen.value = true
  copied.value = ''
  loadingDetail.value = false
  varValues.value = {}
  // 列表已带 content，仍取一次详情以拿到最新内容与变量
  loadingDetail.value = true
  try {
    const res = await api('/api/prompts/' + p.id)
    if (res.code === 0 && res.data) cur.value = res.data
  } catch (e) { /* 回落到列表数据 */ }
  loadingDetail.value = false
}

function closeDetail() { detailOpen.value = false }

async function copyText(text, key) {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    copied.value = key
    setTimeout(() => { if (copied.value === key) copied.value = '' }, 1500)
  } catch (e) { alert('复制失败，请手动选择文本复制') }
}
function copyFilled() { copyText(previewContent.value, 'filled') }

function goAdmin() {
  router.push('/prompts')
}
function trialPrompt() {
  if (!cur.value) return
  const filled = {}
  for (const v of detailVars.value) if (varValues.value[v]) filled[v] = varValues.value[v]
  sessionStorage.setItem('genai_prompt_fill_' + cur.value.id, JSON.stringify(filled))
  const url = '/fe-chats/playground?mode=debug&promptId=' + cur.value.id
  if (goApp(url)) return
  // 主应用路由不可用：门户内退回整页跳转，独立调试时提示
  if (location.pathname.startsWith('/fe-prompt/')) location.assign(url)
  else alert('请在平台门户（而非子应用调试页）中使用体验中心')
}
</script>

<style>
.model-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px; }
.model-card {
  background: #fff; border: 1px solid var(--border-light); border-radius: 12px;
  padding: 16px; cursor: pointer; transition: box-shadow .15s, transform .15s;
  display: flex; flex-direction: column; gap: 10px;
}
.model-card:hover, .model-card:focus-visible { box-shadow: 0 6px 20px rgba(0,0,0,0.08); transform: translateY(-2px); outline: none; }
.model-card:focus-visible { border-color: var(--primary, #4d6bfe); }
.model-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.model-card-head .tag { white-space: nowrap; flex-shrink: 0; }
.cat-tag { background: var(--primary-soft, #eef1fe); color: var(--primary, #4d6bfe); }
.model-card-name { font-size: 15px; }
.model-card-tags { display: flex; flex-wrap: wrap; gap: 6px; min-height: 22px; }
.model-card-desc {
  font-size: 13px; color: var(--text-muted, #6b7280); line-height: 1.55;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  min-height: 40px; word-break: break-word;
}
.model-card-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: auto; }

.search-box { position: relative; display: inline-flex; align-items: center; }
.search-clear {
  position: absolute; right: 8px; top: 50%; transform: translateY(-50%);
  border: none; background: var(--bg-soft, #f1f2f5); color: var(--text-muted, #6b7280);
  width: 18px; height: 18px; border-radius: 50%; line-height: 1; cursor: pointer; font-size: 13px;
}
.state-box {
  display: flex; align-items: center; justify-content: center; gap: 10px;
  padding: 48px 0; color: var(--text-muted, #6b7280); font-size: 13px;
}
.state-box.error { color: var(--danger, #e5484d); }
.load-more { display: flex; justify-content: center; margin-top: 18px; }

.detail-sec-title {
  font-size: 12px; font-weight: 600; color: var(--text-muted, #6b7280);
  margin-bottom: 8px; padding-left: 8px;
  border-left: 3px solid var(--primary, #4d6bfe); line-height: 1.4;
}
.detail-body {
  font-size: 13.5px; line-height: 1.7; color: var(--text-muted, #4b5563);
  white-space: pre-wrap; background: var(--bg-soft, #f7f8fa);
  border-radius: 10px; padding: 12px 14px; min-height: 80px; max-height: 300px; overflow-y: auto;
  word-break: break-word;
}
.detail-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
.var-fill { display: flex; flex-direction: column; gap: 8px; margin-bottom: 12px; }
.var-fill-row { display: flex; align-items: center; gap: 10px; }
.var-fill-label {
  flex: 0 0 132px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
  color: var(--primary, #4d6bfe); background: var(--bg-soft, #f7f8fa);
  border: 1px solid var(--border-light, #e5e8ef); border-radius: 6px; padding: 3px 8px;
  text-align: center; word-break: break-all;
}
.var-fill-row .form-input { flex: 1; }
.usage-note {
  font-size: 12px; line-height: 1.7; color: var(--text-muted, #6b7280);
  background: var(--bg-soft, #f7f8fa); border-radius: 8px; padding: 10px 12px; margin-top: 14px;
}
.tag-muted { background: #f3f4f6; color: #6b7280; }
.type-tabs { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; }
.tab-group-label { font-size: 12px; font-weight: 700; color: var(--text-muted, #6b7280); margin-right: 4px; min-width: 44px; }
.type-tab {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 7px 14px; font-size: 13px; cursor: pointer;
  border: 1px solid var(--border-light, #e5e8ef); border-radius: 999px;
  background: #fff; color: var(--text, #1f2430); transition: all .15s;
}
.type-tab:hover { border-color: var(--primary, #4d6bfe); color: var(--primary, #4d6bfe); }
.type-tab.active { background: var(--primary, #4d6bfe); border-color: var(--primary, #4d6bfe); color: #fff; font-weight: 600; }
.tab-count { font-size: 11px; padding: 1px 7px; border-radius: 999px; background: rgba(0,0,0,0.06); color: inherit; }
.type-tab.active .tab-count { background: rgba(255,255,255,0.25); }
.filter-bar { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
.filter-bar .spacer { flex: 1; }

@media (max-width: 720px) {
  .filter-bar { flex-wrap: wrap; }
  .filter-bar .spacer { display: none; }
  .model-grid { grid-template-columns: 1fr; }
  .var-fill-row { flex-direction: column; align-items: stretch; }
  .var-fill-label { flex: none; }
  /* 窄屏分类改为单行横向滚动，避免占满首屏 */
  .type-tabs { flex-wrap: nowrap; overflow-x: auto; padding-bottom: 4px; }
  .type-tabs::-webkit-scrollbar { height: 0; }
  .tab-group-label { position: sticky; left: 0; z-index: 1; background: #fff; padding: 2px 6px 2px 0; }
  .type-tab { flex: 0 0 auto; }
}
</style>
