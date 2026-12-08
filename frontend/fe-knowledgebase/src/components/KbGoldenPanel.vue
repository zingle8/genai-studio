<template>
  <div class="kbg">
    <!-- 顶部工具与三向量统计条 -->
    <div class="kbg-toolbar">
      <div class="kbg-badge">黄金答案库 · 标准问答</div>
      <input v-model="q" class="kbg-input" placeholder="搜索问题、依据或标准回复…" />
      <span class="kbg-stat">
        共 <b>{{ total }}</b> 条问答 · 向量就绪 <b>{{ vectorizedCount }}</b>/{{ list.length }}
      </span>
      <span class="kbg-grow"></span>
      <button class="kbg-btn" :disabled="vecBusy" @click="runBackfill">
        {{ vecBusy ? '生成向量中…' : '⚡ 补齐三列向量' }}
      </button>
      <button class="kbg-btn" :disabled="batchBusy" @click="pickBatchFile">
        {{ batchBusy ? '导入中…' : '📥 Excel/CSV 批量导入' }}
      </button>
      <input ref="batchInput" type="file" accept=".xlsx,.xlsm,.csv,.json,.txt" hidden @change="onBatchFile" />
      <button class="kbg-btn primary" @click="openForm(null)">＋ 新增标准问答</button>
    </div>

    <!-- 问答表格 -->
    <div class="kbg-table-wrap">
      <table class="kbg-table">
        <thead>
          <tr>
            <th style="width: 26%">标准问题（Question）</th>
            <th style="width: 22%">原因 / 参考依据（Reason）</th>
            <th>标准回复（Answer）</th>
            <th style="width: 118px">三列向量</th>
            <th style="width: 132px">更新时间</th>
            <th style="width: 96px; text-align: right">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loading">
            <td colspan="6" class="kbg-empty">正在加载黄金问答…</td>
          </tr>
          <tr v-else-if="!filtered.length">
            <td colspan="6" class="kbg-empty">
              暂无标准问答条目，可点击右上角「新增标准问答」或「Excel/CSV 批量导入」（表头支持：问题 / 原因 / 回复）
            </td>
          </tr>
          <tr v-for="item in filtered" :key="item.id">
            <td class="kbg-q"><b>{{ item.question }}</b></td>
            <td class="kbg-reason">{{ item.reason || '—' }}</td>
            <td class="kbg-ans">{{ item.answer }}</td>
            <td>
              <div class="kbg-vecs" :title="`模型：${item.vectorModel || 'bge-m3'} (${item.vectorDim || 1024}维)`">
                <span :class="{ on: item.hasQuestionVector }">问</span>
                <span :class="{ on: item.hasReasonVector }">因</span>
                <span :class="{ on: item.hasAnswerVector }">答</span>
              </div>
            </td>
            <td class="kbg-time">{{ (item.createdAt || '').slice(0, 16) || '—' }}</td>
            <td class="kbg-act">
              <button class="kbg-link" @click="openForm(item)">编辑</button>
              <button class="kbg-link danger" @click="removeItem(item)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 分页条 -->
    <div class="kbg-pager">
      <span>第 {{ page }} / {{ pageCount }} 页（共 {{ total }} 条）</span>
      <span class="kbg-grow"></span>
      <button class="kbg-btn sm" :disabled="page <= 1" @click="goPage(page - 1)">上一页</button>
      <button class="kbg-btn sm" :disabled="page >= pageCount" @click="goPage(page + 1)">下一页</button>
    </div>

    <!-- 单条录入/编辑弹窗 -->
    <div v-if="editing" class="kbg-mask" @click.self="editing = null">
      <div class="kbg-modal">
        <div class="kbg-modal-h">
          <b>{{ editing.id ? '编辑标准问答' : '新增标准问答' }}</b>
          <button class="kbg-close" @click="editing = null">×</button>
        </div>
        <div class="kbg-modal-b">
          <div class="kbg-field">
            <label>标准问题（Question）<i>*</i></label>
            <input v-model="editing.question" class="kbg-input full" placeholder="输入用户高频提问，如：财务公司最低注册资本额是多少？" />
          </div>
          <div class="kbg-field">
            <label>原因 / 法规依据（Reason，选填）</label>
            <input v-model="editing.reason" class="kbg-input full" placeholder="如：《金融体系法律制度》第 15/83/M 号法令第三条" />
          </div>
          <div class="kbg-field">
            <label>标准回复（Answer）<i>*</i></label>
            <textarea v-model="editing.answer" class="kbg-textarea" rows="5" placeholder="输入经过审核的标准权威口径答案…"></textarea>
          </div>
        </div>
        <div class="kbg-modal-f">
          <button class="kbg-btn" @click="editing = null">取消</button>
          <button class="kbg-btn primary" :disabled="saveBusy" @click="saveItem">
            {{ saveBusy ? '保存并向量化…' : '保存问答' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 删除确认弹窗（替代浏览器原生 confirm） -->
    <div v-if="deleting" class="kbg-mask" @click.self="deleting = null">
      <div class="kbg-modal" style="width: 380px">
        <div class="kbg-modal-h">
          <b>删除标准问答</b>
          <button class="kbg-close" @click="deleting = null">×</button>
        </div>
        <div class="kbg-modal-b">
          <p style="margin: 0; font-size: 12.5px; color: #4e5969; line-height: 1.6">
            确认彻底删除标准问答「<b>{{ deleting.question.slice(0, 48) }}</b>」？关联的分块与三列向量将一并移除。
          </p>
        </div>
        <div class="kbg-modal-f">
          <button class="kbg-btn" @click="deleting = null">取消</button>
          <button class="kbg-btn danger-solid" @click="confirmRemoveItem">确认删除</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import {
  answerList, answerCreate, answerUpdate, answerDelete, answerBatch, answerVectorize
} from '../api'

const props = defineProps({
  kbId: { type: Number, default: 0 }
})
const emit = defineEmits(['toast', 'changed'])

const list = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const loading = ref(false)
const q = ref('')
const editing = ref(null)
const deleting = ref(null)
const saveBusy = ref(false)
const vecBusy = ref(false)
const batchBusy = ref(false)
const batchInput = ref(null)

const pageCount = computed(() => Math.max(1, Math.ceil((total.value || 0) / size.value)))
const vectorizedCount = computed(() => list.value.filter(x => x.hasQuestionVector && x.hasAnswerVector).length)
const filtered = computed(() => {
  const kw = q.value.trim().toLowerCase()
  if (!kw) return list.value
  return list.value.filter(x =>
    String(x.question || '').toLowerCase().includes(kw) ||
    String(x.reason || '').toLowerCase().includes(kw) ||
    String(x.answer || '').toLowerCase().includes(kw)
  )
})

async function load() {
  if (!props.kbId) { list.value = []; total.value = 0; return }
  loading.value = true
  try {
    const r = await answerList(props.kbId, page.value, size.value)
    list.value = (r && r.list) || []
    total.value = Number((r && r.total) || 0)
  } catch (e) {
    emit('toast', (e && e.message) || '加载黄金问答失败')
  } finally {
    loading.value = false
  }
}

watch(() => props.kbId, () => {
  page.value = 1
  load()
}, { immediate: true })

function goPage(p) {
  page.value = Math.max(1, Math.min(pageCount.value, p))
  load()
}

function openForm(item) {
  editing.value = item
    ? { id: item.id, question: item.question || '', reason: item.reason || '', answer: item.answer || '' }
    : { id: 0, question: '', reason: '', answer: '' }
}

async function saveItem() {
  if (!editing.value) return
  const payload = {
    question: (editing.value.question || '').trim(),
    reason: (editing.value.reason || '').trim(),
    answer: (editing.value.answer || '').trim()
  }
  if (!payload.question || !payload.answer) {
    emit('toast', '标准问题和标准回复不能为空')
    return
  }
  saveBusy.value = true
  try {
    if (editing.value.id) {
      await answerUpdate(props.kbId, editing.value.id, payload)
      emit('toast', '标准问答已更新并同步向量')
    } else {
      await answerCreate(props.kbId, payload)
      emit('toast', '标准问答已新增并写入向量')
    }
    editing.value = null
    await load()
    emit('changed')
  } catch (e) {
    emit('toast', (e && e.message) || '保存问答失败')
  } finally {
    saveBusy.value = false
  }
}

function removeItem(item) {
  deleting.value = item
}

async function confirmRemoveItem() {
  const item = deleting.value
  if (!item) return
  deleting.value = null
  try {
    await answerDelete(props.kbId, item.id)
    emit('toast', '已删除该问答')
    await load()
    emit('changed')
  } catch (e) {
    emit('toast', (e && e.message) || '删除失败')
  }
}

async function runBackfill() {
  if (!props.kbId) return
  vecBusy.value = true
  try {
    const r = await answerVectorize(props.kbId, 0)
    emit('toast', `三列向量补齐完成：本次补齐 ${r.filled || 0} 条`)
    await load()
  } catch (e) {
    emit('toast', (e && e.message) || '向量补齐失败（请确认 38103 向量服务已启动）')
  } finally {
    vecBusy.value = false
  }
}

function pickBatchFile() {
  if (batchInput.value) {
    batchInput.value.value = ''
    batchInput.value.click()
  }
}

async function onBatchFile(ev) {
  const f = ev.target.files && ev.target.files[0]
  if (!f || !props.kbId) return
  batchBusy.value = true
  try {
    const r = await answerBatch(props.kbId, f)
    emit('toast', `批量导入完成：成功 ${r.success || 0} 条` + (r.failed ? `，失败 ${r.failed} 条` : ''))
    page.value = 1
    await load()
    emit('changed')
  } catch (e) {
    emit('toast', (e && e.message) || '批量导入失败')
  } finally {
    batchBusy.value = false
  }
}
</script>

<style scoped>
.kbg {
  flex: 1; min-height: 0; display: flex; flex-direction: column;
  background: #fff; border: 1px solid #e7e7e7; border-radius: 12px; overflow: hidden;
}
.kbg-toolbar {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  padding: 10px 14px; border-bottom: 1px solid #f0f0f0; background: #fafbfc;
}
.kbg-badge {
  height: 24px; padding: 0 9px; border-radius: 6px;
  display: inline-flex; align-items: center;
  background: #fef3c7; color: #b45309; font-size: 11.5px; font-weight: 700;
}
.kbg-input {
  height: 30px; width: 240px; padding: 0 10px; border: 1px solid #dcdcdc; border-radius: 7px;
  font-size: 12px; outline: none; background: #fff;
}
.kbg-input.full { width: 100%; height: 32px; }
.kbg-input:focus, .kbg-textarea:focus { border-color: #0052d9; }
.kbg-stat { font-size: 11.5px; color: #86909c; }
.kbg-stat b { color: #1d2129; font-variant-numeric: tabular-nums; }
.kbg-grow { flex: 1; }

.kbg-btn {
  height: 30px; padding: 0 11px; border-radius: 7px; border: 1px solid #dcdcdc;
  background: #fff; color: #1d2129; font-size: 12px; font-weight: 500; cursor: pointer;
}
.kbg-btn.sm { height: 26px; padding: 0 9px; font-size: 11.5px; }
.kbg-btn:hover:not(:disabled) { border-color: #b5c7ff; color: #0052d9; }
.kbg-btn.primary { background: #0052d9; border-color: #0052d9; color: #fff; }
.kbg-btn.primary:hover:not(:disabled) { background: #003cab; }
.kbg-btn.danger-solid { background: #e34d59; border-color: #e34d59; color: #fff; }
.kbg-btn.danger-solid:hover:not(:disabled) { background: #c93b47; color: #fff; }
.kbg-btn:disabled { opacity: .5; cursor: not-allowed; }

.kbg-table-wrap { flex: 1; min-height: 260px; overflow: auto; }
.kbg-table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.kbg-table th {
  position: sticky; top: 0; z-index: 1; text-align: left;
  padding: 9px 12px; background: #f7f8fa; border-bottom: 1px solid #eceef2;
  font-size: 11.5px; font-weight: 600; color: #4e5969;
}
.kbg-table td {
  padding: 10px 12px; border-bottom: 1px solid #f2f3f5; vertical-align: top; line-height: 1.5;
}
.kbg-table tr:hover td { background: #fafcff; }
.kbg-q b { color: #1d2129; font-weight: 600; }
.kbg-reason { color: #86909c; font-size: 12px; }
.kbg-ans { color: #272e3b; white-space: pre-wrap; max-height: 96px; overflow: hidden; }
.kbg-vecs { display: inline-flex; gap: 4px; }
.kbg-vecs span {
  width: 20px; height: 20px; border-radius: 5px; display: grid; place-items: center;
  font-size: 10.5px; font-weight: 600; background: #f2f3f5; color: #a9aeb8;
}
.kbg-vecs span.on { background: #e8f8f1; color: #2ba471; }
.kbg-time { color: #86909c; font-size: 11.5px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.kbg-act { text-align: right; white-space: nowrap; }
.kbg-link {
  border: 0; background: transparent; color: #0052d9; font-size: 12px; cursor: pointer; padding: 2px 5px;
}
.kbg-link.danger { color: #e34d59; }
.kbg-link:hover { text-decoration: underline; }
.kbg-empty { text-align: center; padding: 42px 16px !important; color: #86909c; font-size: 12.5px; }

.kbg-pager {
  display: flex; align-items: center; gap: 8px;
  padding: 8px 14px; border-top: 1px solid #f0f0f0; font-size: 12px; color: #86909c;
}

.kbg-mask {
  position: fixed; inset: 0; z-index: 96; padding: 16px;
  background: rgba(15, 23, 42, .35); display: grid; place-items: center;
}
.kbg-modal {
  width: 520px; max-width: 100%; background: #fff; border-radius: 12px;
  box-shadow: 0 24px 60px rgba(15, 23, 42, .25); overflow: hidden;
}
.kbg-modal-h {
  display: flex; align-items: center; justify-content: space-between;
  padding: 13px 16px; border-bottom: 1px solid #f0f0f0;
}
.kbg-modal-h b { font-size: 14px; }
.kbg-close { border: 0; background: transparent; font-size: 18px; color: #86909c; cursor: pointer; }
.kbg-modal-b { padding: 14px 16px; display: flex; flex-direction: column; gap: 11px; }
.kbg-field { display: flex; flex-direction: column; gap: 5px; }
.kbg-field label { font-size: 12px; font-weight: 600; color: #4e5969; }
.kbg-field label i { color: #e34d59; font-style: normal; }
.kbg-textarea {
  width: 100%; padding: 8px 10px; border: 1px solid #dcdcdc; border-radius: 7px;
  font-size: 12.5px; line-height: 1.55; font-family: inherit; resize: vertical; outline: none;
}
.kbg-modal-f {
  display: flex; justify-content: flex-end; gap: 8px;
  padding: 11px 16px; border-top: 1px solid #f0f0f0; background: #fafbfc;
}
</style>
