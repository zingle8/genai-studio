<template>
  <div class="onx-pane">
    <div class="onx-split">
      <!-- 左：空间 -->
      <div class="onx-card">
        <div class="onx-card-h">
          <span>本体空间</span>
          <span class="onx-grow"></span>
          <button class="onx-btn xs" @click="openSpace">＋ 新建</button>
        </div>
        <div class="onx-card-b tight">
          <div class="onx-rail">
            <button class="onx-rail-item" :class="{ on: spaceFilter === 0 }" @click="spaceFilter = 0">
              全部空间 <em>{{ ontos.length }}</em>
            </button>
            <button v-for="s in spaces" :key="s.id" class="onx-rail-item"
                    :class="{ on: spaceFilter === s.id }" @click="spaceFilter = s.id">
              {{ s.name }} <em>{{ countOf(s.id) }}</em>
            </button>
          </div>
          <div v-if="spaceFilter" class="onx-actions" style="margin-top:10px">
            <button class="onx-link danger" @click="removeSpace(spaceFilter)">删除当前空间</button>
          </div>
          <div class="onx-hint" style="margin-top:10px">
            空间用于按业务域隔离本体；删除空间前请先清空其中的本体。
          </div>
        </div>
      </div>

      <!-- 右：本体列表 -->
      <div class="onx-card">
        <div class="onx-card-h">
          <span>本体资产</span>
          <i>{{ filtered.length }}</i>
          <span class="onx-grow"></span>
          <input v-model.trim="q" class="onx-input sm" placeholder="搜索名称 / 命名空间…" style="width:180px" />
          <select v-model="envFilter" class="onx-select sm">
            <option value="">全部状态</option>
            <option value="released">已发布生产</option>
            <option value="draft">未发布</option>
            <option value="empty">待完善（无对象）</option>
          </select>
          <button class="onx-btn sm" @click="openDatasource">🔌 数据源 {{ datasources.length }}</button>
          <button class="onx-btn sm primary" @click="$emit('create')">＋ 新建本体</button>
        </div>

        <div class="onx-card-b">
          <div v-if="!filtered.length" class="onx-empty">
            <b>没有匹配的本体</b>
            <span>换个关键词，或新建一个本体开始建模</span>
          </div>
          <div v-else class="onx-list">
            <div v-for="o in filtered" :key="o.id" class="onx-item">
              <div class="onx-item-main">
                <div class="onx-item-t">
                  {{ o.name }}
                  <span class="onx-chip" :class="o.scope === 'domain' ? 'blue' : ''">{{ o.scope === 'domain' ? '领域级' : '个人级' }}</span>
                  <span class="onx-chip" :class="stateOf(o) === 'released' ? 'green' : (stateOf(o) === 'empty' ? 'orange' : '')">
                    {{ stateText(o) }}
                  </span>
                  <span class="onx-chip">{{ o.version || 'v1' }}</span>
                </div>
                <div class="onx-item-s">
                  <span class="onx-mono">{{ o.namespace || '—' }}</span>
                  <span v-if="o.space_name"> · {{ o.space_name }}</span>
                </div>
                <div v-if="o.comment" class="onx-item-s">{{ o.comment }}</div>
                <div class="onx-item-s">
                  {{ o.class_count || 0 }} 业务对象 · {{ o.rel_count || 0 }} 关系
                  <span v-if="o.id === oid"> · <b style="color:var(--accent)">当前选中</b></span>
                </div>
              </div>
              <div class="onx-item-acts">
                <button class="onx-link" @click="enterStudio(o.id)">进入建模</button>
                <button class="onx-link" @click="openImport(o)">导入</button>
                <button class="onx-link" @click="openExport(o)">导出</button>
                <button class="onx-link" @click="openAudit(o)">审计</button>
                <button class="onx-link" @click="openEdit(o)">编辑</button>
                <button class="onx-link danger" @click="removeOnto(o)">删除</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ============ 弹窗 ============ -->
    <div v-if="modal" class="onx-mask" @click.self="closeModal">
      <div class="onx-modal" :class="{ wide: modal === 'audit' || modal === 'export' || modal === 'datasource' }">
        <div class="onx-modal-h">
          <span>{{ modalTitle }}</span>
          <button class="x" @click="closeModal">×</button>
        </div>

        <!-- 新建空间 -->
        <div v-if="modal === 'space'" class="onx-modal-b">
          <div class="onx-form one">
            <div class="onx-field">
              <label>空间名称<em>*</em></label>
              <input v-model.trim="spaceDraft.name" class="onx-input" placeholder="如：金融风控域" />
            </div>
            <div class="onx-field">
              <label>说明</label>
              <input v-model.trim="spaceDraft.comment" class="onx-input" placeholder="该空间覆盖的业务范围" />
            </div>
          </div>
        </div>

        <!-- 导入 -->
        <div v-if="modal === 'import'" class="onx-modal-b">
          <div class="onx-hint">目标本体：<b>{{ cur.name }}</b>（导入会追加/覆盖同名要素）</div>
          <div class="onx-form one">
            <div class="onx-field">
              <label>格式</label>
              <select v-model="importDraft.format" class="onx-select">
                <option value="ttl">Turtle（.ttl）</option>
                <option value="yaml">YAML（.yaml）</option>
              </select>
            </div>
            <div class="onx-field">
              <label>内容<em>*</em></label>
              <textarea v-model="importDraft.text" class="onx-textarea mono" rows="12" placeholder="粘贴本体定义文本"></textarea>
            </div>
          </div>
        </div>

        <!-- 导出 -->
        <div v-if="modal === 'export'" class="onx-modal-b">
          <div class="onx-toolbar">
            <select v-model="exportFormat" class="onx-select sm" @change="doExport">
              <option value="ttl">Turtle（.ttl）</option>
              <option value="yaml">YAML（.yaml）</option>
            </select>
            <button class="onx-btn sm" @click="copyExport">复制</button>
            <button class="onx-btn sm" @click="downloadExport">下载文件</button>
            <span class="onx-hint">{{ exportText.length }} 字符</span>
          </div>
          <textarea :value="exportText" class="onx-textarea mono" rows="16" readonly></textarea>
        </div>

        <!-- 审计 -->
        <div v-if="modal === 'audit'" class="onx-modal-b">
          <div v-if="!auditRows.length" class="onx-empty"><b>暂无审计记录</b></div>
          <div v-else class="onx-scroll" style="max-height:52vh">
            <table class="onx-table">
              <thead><tr><th>时间</th><th>操作</th><th>对象</th><th>详情</th></tr></thead>
              <tbody>
                <tr v-for="a in auditRows" :key="a.id">
                  <td class="num onx-faint">{{ shortTime(a.created_at) }}</td>
                  <td>{{ a.op }}</td>
                  <td>{{ a.target_name || a.target_type }}</td>
                  <td class="onx-muted">{{ a.detail }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- 编辑本体 -->
        <div v-if="modal === 'edit'" class="onx-modal-b">
          <div class="onx-form">
            <div class="onx-field">
              <label>名称<em>*</em></label>
              <input v-model.trim="editDraft.name" class="onx-input" />
            </div>
            <div class="onx-field">
              <label>命名空间</label>
              <input v-model.trim="editDraft.namespace" class="onx-input onx-mono" />
            </div>
            <div class="onx-field">
              <label>类型</label>
              <select v-model="editDraft.scope" class="onx-select">
                <option value="domain">领域级</option>
                <option value="personal">个人级</option>
              </select>
            </div>
            <div class="onx-field">
              <label>所属空间</label>
              <select v-model.number="editDraft.space_id" class="onx-select">
                <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
              </select>
            </div>
            <div class="onx-field full">
              <label>说明</label>
              <textarea v-model.trim="editDraft.comment" class="onx-textarea" rows="3"></textarea>
            </div>
          </div>
        </div>

        <!-- 数据源 -->
        <div v-if="modal === 'datasource'" class="onx-modal-b">
          <div class="onx-list">
            <div v-for="d in datasources" :key="d.id" class="onx-item">
              <div class="onx-item-main">
                <div class="onx-item-t">{{ d.name }} <span class="onx-chip">{{ d.type }}</span></div>
                <div class="onx-item-s onx-mono">{{ d.config }}</div>
              </div>
            </div>
            <div v-if="!datasources.length" class="onx-empty"><b>暂无数据源</b></div>
          </div>
          <div class="onx-card-h" style="border-bottom:0">新增数据源</div>
          <div class="onx-form">
            <div class="onx-field">
              <label>名称<em>*</em></label>
              <input v-model.trim="dsDraft.name" class="onx-input" placeholder="如：生产交易图谱" />
            </div>
            <div class="onx-field">
              <label>类型</label>
              <select v-model="dsDraft.type" class="onx-select">
                <option value="graph-ref">知识图谱引用（graph-ref）</option>
                <option value="builtin-demo">内置示例数据</option>
              </select>
            </div>
            <div v-if="dsDraft.type === 'graph-ref'" class="onx-field">
              <label>图谱 ID</label>
              <input v-model.number="dsDraft.graphId" class="onx-input" type="number" min="1" placeholder="如：18" />
            </div>
          </div>
        </div>

        <div class="onx-modal-f">
          <button class="onx-btn" @click="closeModal">取消</button>
          <button class="onx-btn primary" :disabled="busy" @click="confirmModal">
            {{ busy ? '处理中…' : confirmText }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import {
  spaces, ontos, oid, datasources, selectOnto, createSpace, deleteSpace,
  updateOnto, deleteOnto, importOnto, exportOnto, auditList, toast, loadDatasources, ontoReq, fmtShortTime
} from '../../utils/ontoStore'

const emit = defineEmits(['goto', 'create'])

const q = ref('')
const envFilter = ref('')
const spaceFilter = ref(0)

const filtered = computed(() => {
  const kw = q.value.toLowerCase()
  return ontos.value.filter(o => {
    if (spaceFilter.value && o.space_id !== spaceFilter.value) return false
    if (kw && !((o.name || '') + (o.namespace || '')).toLowerCase().includes(kw)) return false
    if (envFilter.value && stateOf(o) !== envFilter.value) return false
    return true
  })
})

function countOf(sid) {
  return ontos.value.filter(o => o.space_id === sid).length
}

function stateOf(o) {
  if (!o.class_count) return 'empty'
  return o.version && o.version !== 'v1' ? 'released' : 'draft'
}
function stateText(o) {
  const s = stateOf(o)
  if (s === 'empty') return '待完善'
  if (s === 'released') return '已有版本'
  return '建模中'
}

async function enterStudio(id) {
  await selectOnto(id)
  emit('goto', { tab: 'studio', step: 1 })
}

/* ---------- 空间 ---------- */
const modal = ref('')
const busy = ref(false)
const cur = ref({})
const spaceDraft = reactive({ name: '', comment: '' })
const importDraft = reactive({ text: '', format: 'ttl' })
const editDraft = reactive({ name: '', namespace: '', scope: 'domain', space_id: 0, comment: '' })
const dsDraft = reactive({ name: '', type: 'graph-ref', graphId: 0 })
const exportFormat = ref('ttl')
const exportText = ref('')
const auditRows = ref([])

const modalTitle = computed(() => ({
  space: '新建本体空间', import: '导入本体定义', export: '导出本体定义',
  audit: '本体审计日志', edit: '编辑本体信息', datasource: '数据源管理'
}[modal.value] || ''))
const confirmText = computed(() => ({
  space: '创建空间', import: '开始导入', export: '关闭', audit: '关闭', edit: '保存修改', datasource: '新增数据源'
}[modal.value] || '确定'))

function closeModal() { modal.value = '' }
function openSpace() { spaceDraft.name = ''; spaceDraft.comment = ''; modal.value = 'space' }
function openImport(o) { cur.value = o; importDraft.text = ''; importDraft.format = 'ttl'; modal.value = 'import' }
function openEdit(o) {
  cur.value = o
  Object.assign(editDraft, {
    name: o.name, namespace: o.namespace || '', scope: o.scope || 'domain',
    space_id: o.space_id || 0, comment: o.comment || ''
  })
  modal.value = 'edit'
}
async function openExport(o) {
  cur.value = o
  exportFormat.value = 'ttl'
  exportText.value = ''
  modal.value = 'export'
  await doExport()
}
async function doExport() {
  try {
    const data = await exportOnto(cur.value.id, exportFormat.value)
    exportText.value = (data && data.text) || ''
  } catch (e) { toast(e.message, 'err') }
}
async function openAudit(o) {
  cur.value = o
  auditRows.value = []
  modal.value = 'audit'
  try { auditRows.value = await auditList(o.id, 200) } catch (e) { toast(e.message, 'err') }
}
async function openDatasource() {
  modal.value = 'datasource'
  try { await loadDatasources() } catch (e) { toast(e.message, 'err') }
}

function shortTime(s) { return fmtShortTime(s) }

async function confirmModal() {
  if (modal.value === 'space') {
    if (!spaceDraft.name) return toast('请填写空间名称', 'warn')
    busy.value = true
    try { await createSpace({ name: spaceDraft.name, comment: spaceDraft.comment }); closeModal() }
    catch (e) { toast(e.message, 'err') } finally { busy.value = false }
    return
  }
  if (modal.value === 'import') {
    if (!importDraft.text.trim()) return toast('请粘贴本体定义内容', 'warn')
    busy.value = true
    try {
      await importOnto(cur.value.id, importDraft.text, importDraft.format)
      closeModal()
    } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
    return
  }
  if (modal.value === 'edit') {
    if (!editDraft.name) return toast('请填写本体名称', 'warn')
    busy.value = true
    try {
      await updateOnto(cur.value.id, {
        name: editDraft.name, space_id: editDraft.space_id, scope: editDraft.scope,
        namespace: editDraft.namespace, authority: editDraft.scope === 'domain' ? 'high' : 'normal',
        comment: editDraft.comment
      })
      closeModal()
    } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
    return
  }
  if (modal.value === 'datasource') {
    if (!dsDraft.name) return toast('请填写数据源名称', 'warn')
    busy.value = true
    try {
      await ontoReq('/api/onto/v2/datasources', {
        method: 'POST',
        body: { name: dsDraft.name, type: dsDraft.type, config: dsDraft.type === 'graph-ref' ? { graphId: dsDraft.graphId || 0 } : {} }
      })
      await loadDatasources()
      dsDraft.name = ''
      toast('数据源已新增')
    } catch (e) { toast(e.message, 'err') } finally { busy.value = false }
    return
  }
  closeModal()
}

async function removeSpace(sid) {
  const s = spaces.value.find(x => x.id === sid)
  if (!s) return
  if (!window.confirm(`确认删除空间「${s.name}」？空间内的本体需先清空。`)) return
  try {
    await deleteSpace(sid)
    spaceFilter.value = 0
  } catch (e) { toast(e.message, 'err') }
}

async function removeOnto(o) {
  if (!window.confirm(`确认删除本体「${o.name}」？该操作会移除其全部要素定义。`)) return
  try { await deleteOnto(o.id) } catch (e) { toast(e.message, 'err') }
}

function copyExport() {
  navigator.clipboard?.writeText(exportText.value).then(
    () => toast('已复制到剪贴板'),
    () => toast('复制失败，请手动选择', 'warn')
  )
}
function downloadExport() {
  const blob = new Blob([exportText.value], { type: 'text/plain;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `${(cur.value.name || 'ontology')}.${exportFormat.value === 'yaml' ? 'yaml' : 'ttl'}`
  a.click()
  URL.revokeObjectURL(a.href)
}
</script>
