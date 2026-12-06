<template>
  <div class="pm-page">
    <div class="page-header">
      <div>
        <div class="page-title">提示词管理</div>
        <div class="page-subtitle">模板创建 / 分类 / 变量 / 标签（jv-genai-prompt）</div>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" @click="backToSquare">‹ 返回提示词广场</button>
        <button v-if="isAdmin" class="btn btn-primary" @click="openCreate">＋ 新建模板</button>
      </div>
    </div>

    <div v-if="!isAdmin" class="notice-bar">只读模式：当前账号不是管理员，无法新建 / 编辑 / 删除模板。</div>

    <div class="filter-bar prompt-filters">
      <input class="form-input" v-model="keywordInput" placeholder="名称 / 标签 / 内容" style="width:200px;"
             @keyup.enter="search" />
      <select class="form-select" v-model="statusFilter" style="width:118px;" @change="search">
        <option value="">全部状态</option>
        <option value="1">启用</option>
        <option value="0">停用</option>
        <option value="2">回收站</option>
      </select>
      <select class="form-select" v-model="categoryFilter" style="width:132px;" @change="search">
        <option value="">全部分类</option>
        <option v-for="c in CATEGORIES" :key="c" :value="c">{{ c }}</option>
      </select>
      <select class="form-select" v-model="tagFilter" style="width:132px;" @change="search">
        <option value="">全部标签</option>
        <option v-for="t in tags" :key="t" :value="t">{{ t }}</option>
      </select>
      <select class="form-select" v-model="sort" style="width:122px;" @change="search">
        <option value="id">最新创建</option>
        <option value="updated">最近更新</option>
        <option value="name">按名称</option>
      </select>
      <button class="btn btn-primary" @click="search">查询</button>
      <button class="btn btn-secondary" @click="resetFilters">重置</button>
      <div class="spacer"></div>
      <span class="text-sm muted">共 {{ total }} 个模板</span>
    </div>

    <div v-if="isAdmin && selected.length" class="batch-bar">
      <span class="text-sm">已选 <b>{{ selected.length }}</b> 项</span>
      <button class="btn btn-secondary btn-sm" @click="batchStatus(1)">批量启用</button>
      <button class="btn btn-secondary btn-sm" @click="batchStatus(0)">批量停用</button>
      <button class="btn btn-secondary btn-sm danger-text" @click="batchDelete">批量删除</button>
      <button class="btn btn-ghost btn-sm" @click="selected = []">取消选择</button>
    </div>

    <div class="card"><div class="card-body no-pad"><div class="table-wrap">
      <table class="prompt-table">
        <thead>
          <tr>
            <th class="col-check">
              <input v-if="isAdmin" type="checkbox" :checked="allChecked" :disabled="!list.length" @change="toggleAll" />
            </th>
            <th>模板名 / 内容</th>
            <th class="col-cat">分类</th>
            <th class="col-vars">变量</th>
            <th class="col-tags">标签</th>
            <th class="col-status">状态</th>
            <th class="col-time">更新时间</th>
            <th class="text-right col-ops">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loading"><td :colspan="colSpan"><div class="empty" style="padding:36px 0;">加载中…</div></td></tr>
          <tr v-else-if="error">
            <td :colspan="colSpan">
              <div class="empty" style="padding:36px 0;">
                加载失败：{{ error }}
                <button class="btn btn-secondary btn-sm" style="margin-left:8px;" @click="load">重试</button>
              </div>
            </td>
          </tr>
          <template v-else>
            <tr v-for="p in list" :key="p.id">
              <td class="col-check">
                <input v-if="isAdmin" type="checkbox" :value="p.id" v-model="selected" />
              </td>
              <td class="col-name">
                <div class="t-name">
                  {{ p.name }}
                  <span v-if="p.status === 2" class="tag tag-muted" style="font-size:11px;margin-left:6px;">已删除</span>
                </div>
                <div class="t-desc" :title="p.content">{{ p.content }}</div>
              </td>
              <td class="col-cat"><span class="tag tag-accent">{{ p.category || '其他' }}</span></td>
              <td class="col-vars" :title="varList(p).map(wrapVar).join(' ')">
                <span v-for="v in visibleVars(p)" :key="v" class="tag">{{ wrapVar(v) }}</span>
                <span v-if="moreVars(p)" class="tag tag-more">+{{ moreVars(p) }}</span>
                <span v-if="!varList(p).length" class="muted">-</span>
              </td>
              <td class="col-tags" :title="tagList(p).join(' ')">
                <span v-for="t in visibleTags(p)" :key="t" class="tag">{{ t }}</span>
                <span v-if="moreTags(p)" class="tag tag-more">+{{ moreTags(p) }}</span>
                <span v-if="!tagList(p).length" class="muted">-</span>
              </td>
              <td class="col-status">
                <span class="tag" :class="statusClass(p.status)">{{ statusText(p.status) }}</span>
              </td>
              <td class="col-time muted text-sm">{{ (p.updatedAt || p.createdAt || '').replace('T', ' ').slice(0, 16) }}</td>
              <td class="text-right col-ops">
                <template v-if="p.status === 2">
                  <span class="link" @click="restore(p)">恢复</span> |
                  <span class="link danger-text" @click="hardRemove(p)">彻底删除</span>
                </template>
                <template v-else>
                  <span class="link" @click="openEdit(p)">编辑</span> |
                  <span class="link" @click="toggle(p)">{{ p.status === 1 ? '停用' : '启用' }}</span> |
                  <span class="link" @click="copyPrompt(p)">复制</span> |
                  <span class="link danger-text" @click="remove(p)">删除</span>
                </template>
              </td>
            </tr>
            <tr v-if="!list.length">
              <td :colspan="colSpan"><div class="empty" style="padding:36px 0;">{{ emptyText }}</div></td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
    <div class="card-footer">
      <div class="text-sm muted">共 {{ total }} 个模板</div>
      <div class="pager-bar">
        <select class="form-select page-size-select" v-model.number="size" @change="search">
          <option :value="10">10 个/页</option>
          <option :value="20">20 个/页</option>
          <option :value="50">50 个/页</option>
          <option :value="100">100 个/页</option>
        </select>
        <span class="text-sm muted page-info">第 {{ page }} / {{ totalPages }} 页</span>
        <button class="page-btn" :disabled="page <= 1" @click="go(page - 1)">‹ 上一页</button>
        <button class="page-btn" :disabled="page >= totalPages" @click="go(page + 1)">下一页 ›</button>
      </div>
    </div></div></div>

    <!-- 新建 / 编辑 -->
    <div v-if="open" class="modal-mask show" @click.self="closeForm">
      <div class="modal modal-lg">
        <div class="modal-header">
          <div class="modal-title">{{ editId ? '编辑模板' : '新建模板' }}</div>
          <button class="modal-close" @click="closeForm">×</button>
        </div>
        <div class="modal-body">
          <div class="form-row">
            <label class="form-label">模板名称 <span class="required">*</span></label>
            <input class="form-input" v-model="form.name" maxlength="128" placeholder="如：代码评审专家" />
          </div>
          <div class="form-row">
            <label class="form-label">分类</label>
            <select class="form-select" v-model="form.category">
              <option v-for="c in CATEGORIES" :key="c" :value="c">{{ c }}</option>
            </select>
          </div>
          <div class="form-row">
            <label class="form-label">模板内容（变量用 <code v-pre>{{var}}</code> 占位） <span class="required">*</span></label>
            <textarea class="form-textarea prompt-editor" v-model="form.content" rows="10"
                      placeholder="你是……，请针对 {{topic}} 输出……"></textarea>
          </div>
          <div class="form-row">
            <label class="form-label">变量（自动从内容提取，无需手填）</label>
            <div class="var-chips">
              <span v-for="v in formVars" :key="v" class="usage-code">{{ wrapVar(v) }}</span>
              <span v-if="!formVars.length" class="muted text-sm">内容中暂无 <code v-pre>{{变量}}</code> 占位</span>
            </div>
          </div>
          <div class="form-row">
            <label class="form-label">标签（逗号分隔）</label>
            <input class="form-input" v-model="form.tags" placeholder="如：编程,评审" />
          </div>
          <div class="form-row" style="margin-bottom:0;">
            <label class="form-label">状态</label>
            <select class="form-select" v-model.number="form.status" style="width:160px;">
              <option :value="1">启用</option>
              <option :value="0">停用</option>
            </select>
          </div>
          <div v-if="formError" class="form-error">{{ formError }}</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="closeForm">取消</button>
          <button class="btn btn-primary" :disabled="submitting" @click="submit">
            {{ submitting ? '保存中…' : (editId ? '保存' : '创建') }}
          </button>
        </div>
      </div>
    </div>

    <!-- 二次确认 -->
    <div v-if="confirmState" class="modal-mask show" @click.self="closeConfirm">
      <div class="modal" style="max-width:420px;">
        <div class="modal-header">
          <div class="modal-title">{{ confirmState.title }}</div>
          <button class="modal-close" @click="closeConfirm">×</button>
        </div>
        <div class="modal-body">
          <div class="text-sm" style="line-height:1.7;">{{ confirmState.text }}</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="closeConfirm">取消</button>
          <button class="btn btn-primary" :class="{ 'btn-danger': confirmState.danger }" @click="runConfirm">确定</button>
        </div>
      </div>
    </div>

    <div v-if="toast" class="toast">{{ toast }}</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { api, getUser } from '../api'
const router = useRouter()

const CATEGORIES = [
  '通用', '编程开发', '办公效能', 'RAG 问答', '翻译', '教育培训',
  '医疗健康', '法律', '金融', '市场营销', '电商', '新媒体',
  '人力资源', '客服', '数据分析', '产品', 'IT 运维', '学术科研', '生活服务',
  '项目管理', '知识付费', '爆款文案', '爆款短视频', '爆款小说', '爆款短剧剧本',
  '图片海报生成', '提示词工具', '其他'
]

const isAdmin = computed(() => String(getUser()?.role || '').toUpperCase() === 'ADMIN')

const list = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(10)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size.value)))
const keywordInput = ref('')
const keyword = ref('')
const statusFilter = ref('')
const categoryFilter = ref('')
const tagFilter = ref('')
const sort = ref('id')
const tags = ref([])
const loading = ref(false)
const error = ref('')
const selected = ref([])
const toast = ref('')
let toastTimer = null

const colSpan = computed(() => (isAdmin.value ? 8 : 7))
const allChecked = computed(() => list.value.length > 0 && selected.value.length === list.value.length)
const emptyText = computed(() => {
  if (keyword.value) return `没有匹配「${keyword.value}」的模板`
  if (statusFilter.value === '2') return '回收站是空的'
  return '暂无数据'
})

const open = ref(false)
const editId = ref(null)
const submitting = ref(false)
const formError = ref('')
const form = ref({ name: '', content: '', tags: '', category: '其他', status: 1 })
let snapshot = ''
const formVars = computed(() => {
  const found = [...String(form.value.content || '').matchAll(/\{\{\s*([\w\u4e00-\u9fa5.-]+)\s*\}\}/g)].map(m => m[1])
  return [...new Set(found)]
})

const confirmState = ref(null)

onMounted(() => { loadTags(); load() })

let loadSeq = 0
async function load() {
  const seq = ++loadSeq
  loading.value = true; error.value = ''
  const qs = new URLSearchParams({ page: String(page.value), size: String(size.value), sort: sort.value })
  if (keyword.value) qs.set('keyword', keyword.value)
  if (statusFilter.value) qs.set('status', statusFilter.value)
  if (categoryFilter.value) qs.set('category', categoryFilter.value)
  if (tagFilter.value) qs.set('tag', tagFilter.value)
  try {
    const res = await api('/api/prompts?' + qs.toString())
    if (seq !== loadSeq) return
    if (res.code !== 0) throw new Error(res.message || '接口返回异常')
    list.value = res.data.list || []
    total.value = res.data.total || 0
    selected.value = selected.value.filter(id => list.value.some(p => p.id === id))
    if (!list.value.length && page.value > 1) { page.value = totalPages.value; return load() }
  } catch (e) {
    if (seq !== loadSeq) return
    error.value = e.message || '网络异常'
    list.value = []; total.value = 0
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function loadTags() {
  try {
    const res = await api('/api/prompts/tags')
    if (res.code === 0) tags.value = res.data || []
  } catch (e) { /* 忽略 */ }
}

function search() {
  keyword.value = keywordInput.value.trim()
  page.value = 1
  load(); loadTags()
}
function resetFilters() {
  keywordInput.value = ''; keyword.value = ''
  statusFilter.value = ''; categoryFilter.value = ''; tagFilter.value = ''; sort.value = 'id'
  page.value = 1
  load()
}
function go(p) {
  const next = Math.min(Math.max(1, p), totalPages.value)
  if (next === page.value) return
  page.value = next
  load()
}

function tagList(p) {
  const category = (p?.category || '').trim()
  return (p?.tags || '').split(/[,，]/).map(s => s.trim()).filter(t => t && t !== category)
}
function varList(p) { return (p?.variables || '').split(',').map(s => s.trim()).filter(Boolean) }
function visibleVars(p) { return varList(p).slice(0, 1) }
function moreVars(p) { return Math.max(0, varList(p).length - 1) }
function visibleTags(p) { return tagList(p).slice(0, 3) }
function moreTags(p) { return Math.max(0, tagList(p).length - 3) }
function wrapVar(v) { return '{{' + v + '}}' }
function statusText(s) { return s === 1 ? '启用' : s === 2 ? '已删除' : '停用' }
function statusClass(s) { return s === 1 ? 'tag-success' : s === 2 ? 'tag-muted' : '' }

function toggleAll() { selected.value = allChecked.value ? [] : list.value.map(p => p.id) }

function showToast(msg) {
  toast.value = msg
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { toast.value = '' }, 2200)
}

/* ---------- 表单 ---------- */
function openCreate() {
  editId.value = null
  form.value = { name: '', content: '', tags: '', category: '其他', status: 1 }
  formError.value = ''
  snapshot = JSON.stringify(form.value)
  open.value = true
}
function openEdit(p) {
  editId.value = p.id
  form.value = { name: p.name || '', content: p.content || '', tags: p.tags || '', category: p.category || '其他', status: p.status === 0 ? 0 : 1 }
  formError.value = ''
  snapshot = JSON.stringify(form.value)
  open.value = true
}
function closeForm() {
  if (submitting.value) return
  if (JSON.stringify(form.value) !== snapshot) {
    confirmState.value = {
      title: '放弃本次编辑？',
      text: '表单内容尚未保存，关闭后本次修改将丢失。',
      danger: true,
      action: () => { open.value = false }
    }
    return
  }
  open.value = false
}

async function submit() {
  formError.value = ''
  const name = String(form.value.name || '').trim()
  const content = String(form.value.content || '').trim()
  if (!name) { formError.value = '请填写模板名称'; return }
  if (!content) { formError.value = '请填写模板内容'; return }

  const payload = {
    name,
    content,
    tags: String(form.value.tags || ''),
    category: form.value.category,
    status: form.value.status
  }
  submitting.value = true
  try {
    const res = editId.value
      ? await api('/api/prompts/' + editId.value, { method: 'PUT', body: JSON.stringify(payload) })
      : await api('/api/prompts', { method: 'POST', body: JSON.stringify(payload) })
    if (res.code !== 0) { formError.value = res.message || '保存失败'; return }
    open.value = false
    showToast(editId.value ? '已保存' : '已创建')
    loadTags()
    load()
  } catch (e) {
    formError.value = e.message || '网络异常'
  } finally {
    submitting.value = false
  }
}

/* ---------- 行操作 ---------- */
async function patchStatus(id, status) {
  const res = await api('/api/prompts/' + id, { method: 'PUT', body: JSON.stringify({ status }) })
  if (res.code !== 0) throw new Error(res.message || '操作失败')
}
async function toggle(p) {
  try {
    await patchStatus(p.id, p.status === 1 ? 0 : 1)
    showToast(p.status === 1 ? '已停用' : '已启用')
    load()
  } catch (e) { showToast(e.message || '操作失败') }
}
async function restore(p) {
  try {
    await patchStatus(p.id, 1)
    showToast('已恢复并启用')
    load()
  } catch (e) { showToast(e.message || '操作失败') }
}
function remove(p) {
  confirmState.value = {
    title: '删除模板',
    text: `「${p.name}」将移入回收站，可在状态筛选「回收站」中恢复。`,
    danger: true,
    action: async () => {
      const res = await api('/api/prompts/' + p.id, { method: 'DELETE' })
      if (res.code !== 0) throw new Error(res.message || '删除失败')
      showToast('已移入回收站')
      load()
    }
  }
}
function hardRemove(p) {
  confirmState.value = {
    title: '彻底删除',
    text: `「${p.name}」将被永久删除，无法恢复。确认继续？`,
    danger: true,
    action: async () => {
      const res = await api('/api/prompts/' + p.id + '?hard=true', { method: 'DELETE' })
      if (res.code !== 0) throw new Error(res.message || '删除失败')
      showToast('已彻底删除')
      load()
    }
  }
}
async function copyPrompt(p) {
  try {
    await navigator.clipboard.writeText(p.content || '')
    showToast('已复制模板内容')
  } catch (e) { showToast('复制失败，请手动选择') }
}

/* ---------- 批量 ---------- */
async function batchStatus(status) {
  if (!selected.value.length) return
  try {
    for (const id of selected.value) await patchStatus(id, status)
    showToast(`已${status === 1 ? '启用' : '停用'} ${selected.value.length} 个模板`)
    load()
  } catch (e) { showToast(e.message || '批量操作失败'); load() }
}
function batchDelete() {
  const n = selected.value.length
  confirmState.value = {
    title: '批量删除',
    text: `选中的 ${n} 个模板将移入回收站，可在「回收站」中恢复。`,
    danger: true,
    action: async () => {
      for (const id of selected.value) {
        const res = await api('/api/prompts/' + id, { method: 'DELETE' })
        if (res.code !== 0) throw new Error(res.message || '删除失败')
      }
      showToast(`已移入回收站 ${n} 个模板`)
      selected.value = []
      load()
    }
  }
}

async function runConfirm() {
  const act = confirmState.value?.action
  if (!act) return
  try {
    await act()
    confirmState.value = null
  } catch (e) {
    confirmState.value = null
    showToast(e.message || '操作失败')
  }
}
function closeConfirm() { confirmState.value = null }

function backToSquare() {
  router.push('/square')
}
</script>

<style>
.prompt-filters { flex-wrap: wrap; }
.prompt-filters .spacer { flex: 1; min-width: 8px; }
.notice-bar {
  font-size: 12.5px; color: #8a6d3b; background: #fdf6e3; border: 1px solid #f3e3bf;
  border-radius: 8px; padding: 8px 12px; margin-bottom: 12px;
}
.batch-bar {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  background: var(--primary-soft, #eef1fe); border: 1px solid #dfe5ff;
  border-radius: 10px; padding: 8px 12px; margin-bottom: 12px; font-size: 13px;
}
.danger-text { color: var(--danger, #e5484d); }
.pm-page .prompt-table { table-layout: fixed; width: 100%; }
.prompt-table th, .prompt-table td { padding-left: 12px; padding-right: 12px; }
.prompt-table th { padding-top: 10px; padding-bottom: 10px; }
.prompt-table tbody td { padding-top: 12px; padding-bottom: 12px; vertical-align: middle; }
.col-check { width: 38px; text-align: center; }
.col-check input { cursor: pointer; }
.col-cat { width: 92px; }
.col-vars { width: 170px; }
.col-tags { width: 190px; }
.col-status { width: 72px; }
.col-time { width: 132px; white-space: nowrap; }
.col-ops { width: 168px; white-space: nowrap; }
.col-ops .link { margin: 0 1px; }
.col-cat .tag, .col-status .tag { white-space: nowrap; }
.col-vars, .col-tags { overflow: hidden; white-space: nowrap; }
.col-vars .tag, .col-tags .tag {
  flex: 0 0 auto; max-width: 100%; padding: 0 6px;
  font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.col-vars .tag-more, .col-tags .tag-more {
  color: var(--text-tertiary, #8a8f98); background: #f3f4f6;
}
.t-name {
  font-weight: 600; font-size: 13.5px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.t-desc {
  font-size: 12px; color: var(--text-muted, #6b7280); margin-top: 2px; line-height: 1.55;
  max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.prompt-editor { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px; line-height: 1.7; }
.var-chips { display: flex; flex-wrap: wrap; gap: 6px; min-height: 26px; align-items: center; }
.usage-code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
  background: var(--bg-soft, #f7f8fa); border: 1px solid var(--border-light, #e5e8ef);
  border-radius: 6px; padding: 3px 8px; color: var(--primary, #4d6bfe);
}
.form-error { margin-top: 12px; font-size: 12.5px; color: var(--danger, #e5484d); }
.btn-danger { background: var(--danger, #e5484d); border-color: var(--danger, #e5484d); color: #fff; }
.toast {
  position: fixed; left: 50%; bottom: 32px; transform: translateX(-50%);
  background: rgba(20, 24, 33, 0.92); color: #fff; font-size: 13px;
  padding: 9px 18px; border-radius: 999px; z-index: 4000;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
}

@media (max-width: 1280px) {
  .col-vars { display: none; }
  .prompt-table th:nth-child(4), .prompt-table td:nth-child(4) { display: none; }
}
@media (max-width: 1100px) {
  .col-tags { display: none; }
  .prompt-table th:nth-child(5), .prompt-table td:nth-child(5) { display: none; }
}
@media (max-width: 860px) {
  .col-cat, .col-time { display: none; }
  .prompt-table th:nth-child(3), .prompt-table td:nth-child(3),
  .prompt-table th:nth-child(7), .prompt-table td:nth-child(7) { display: none; }
  .col-ops { width: 170px; font-size: 12px; }
  .col-ops .link { margin: 0 1px; }
  .prompt-filters .form-input, .prompt-filters .form-select { width: 46% !important; }
}

/* 定高模式：页面铺满内容区，仅提示词表格滚动 */
#subapp-container.fill-page #app,
#subapp-container.fill-page .subapp-root.content {
  height: 100%; min-height: 0; overflow: hidden;
  display: flex; flex-direction: column;
}
#subapp-container.fill-page .subapp-root.content { padding: 12px 16px 14px; }
#subapp-container.fill-page .pm-page {
  display: flex; flex-direction: column;
  flex: 1; height: 100%; min-height: 0;
}
#subapp-container.fill-page .pm-page .page-header,
#subapp-container.fill-page .pm-page .notice-bar,
#subapp-container.fill-page .pm-page .filter-bar,
#subapp-container.fill-page .pm-page .batch-bar,
#subapp-container.fill-page .pm-page .card-footer { flex-shrink: 0; }
#subapp-container.fill-page .pm-page .page-header {
  flex-wrap: nowrap; align-items: center; margin-bottom: 10px;
}
#subapp-container.fill-page .pm-page .page-title { font-size: 18px; }
#subapp-container.fill-page .pm-page .page-subtitle { margin-top: 2px; }
#subapp-container.fill-page .pm-page .notice-bar,
#subapp-container.fill-page .pm-page .batch-bar { margin-bottom: 8px; padding: 6px 10px; }
#subapp-container.fill-page .pm-page .filter-bar {
  flex-wrap: nowrap; overflow-x: auto; overflow-y: hidden;
  margin-bottom: 10px; gap: 8px;
}
#subapp-container.fill-page .pm-page .filter-bar > * { flex-shrink: 0; }
#subapp-container.fill-page .pm-page .filter-bar .form-input,
#subapp-container.fill-page .pm-page .filter-bar .form-select { height: 30px; }
#subapp-container.fill-page .pm-page .card {
  display: flex; flex-direction: column;
  flex: 1; min-height: 0; overflow: hidden;
}
#subapp-container.fill-page .pm-page .card-body.no-pad {
  display: flex; flex-direction: column;
  flex: 1; min-height: 0; overflow: hidden;
}
#subapp-container.fill-page .pm-page .table-wrap {
  flex: 1; min-height: 0; overflow: auto; scrollbar-gutter: stable;
}
#subapp-container.fill-page .pm-page thead th {
  position: sticky; top: 0; z-index: 1; background: #fff;
}
#subapp-container.fill-page .pm-page .card-footer { padding: 8px 12px; }
#subapp-container.fill-page .pm-page .card-footer .page-btn { height: 26px; padding: 0 8px; }
</style>
