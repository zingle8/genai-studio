<template>
  <!-- 1. 单库版本快照与命中治理侧滑抽屉 -->
  <template v-if="govKb">
    <div class="kbgv-mask" @click="emit('close-gov')"></div>
    <aside class="kbgv-drawer">
      <div class="kbgv-head">
        <div>
          <b>{{ govKb.name }} · 治理与版本</b>
          <span class="kbgv-sub">查看文档检索命中率、清理零命中资产或创建版本快照</span>
        </div>
        <button class="kbgv-close" @click="emit('close-gov')">×</button>
      </div>

      <div class="kbgv-tabs">
        <button :class="{ on: govTab === 'hits' }" @click="govTab = 'hits'">命中与零命中分析</button>
        <button :class="{ on: govTab === 'versions' }" @click="govTab = 'versions'">版本快照 ({{ versions.length }})</button>
      </div>

      <div class="kbgv-body" v-if="govTab === 'hits'">
        <div v-if="govLoading" class="kbgv-empty">正在统计命中日志…</div>
        <template v-else>
          <div class="kbgv-kpis">
            <div><span>累计命中次数</span><b>{{ hitData.total || 0 }}</b></div>
            <div><span>总文档数</span><b>{{ hitData.docCount || 0 }}</b></div>
            <div><span>零命中文档</span><b :class="{ warn: (hitData.zero || []).length > 0 }">{{ (hitData.zero || []).length }}</b></div>
          </div>

          <div class="kbgv-sec">
            <div class="kbgv-sec-h">高频命中文档 Top 8</div>
            <div v-if="!(hitData.ranking || []).length" class="kbgv-empty">暂无检索命中记录</div>
            <div v-else class="kbgv-rank-list">
              <div v-for="(r, i) in (hitData.ranking || []).slice(0, 8)" :key="r.docId" class="kbgv-rank-row"
                   @click="emit('open-doc', { kb: govKb, docId: r.docId })">
                <span class="kbgv-idx">{{ i + 1 }}</span>
                <span class="kbgv-name">{{ r.name }}</span>
                <b>{{ r.hits }} 次</b>
              </div>
            </div>
          </div>

          <div class="kbgv-sec">
            <div class="kbgv-sec-h">零命中文档治理（{{ (hitData.zero || []).length }} 篇）</div>
            <div v-if="!(hitData.zero || []).length" class="kbgv-ok-box">所有文档均已被检索覆盖，无闲置盲区</div>
            <div v-else class="kbgv-zero-list">
              <div v-for="z in (hitData.zero || []).slice(0, 15)" :key="z.docId" class="kbgv-zero-row">
                <span>{{ z.name }}</span>
                <button class="kbgv-link" @click="emit('open-doc', { kb: govKb, docId: z.docId })">检查分块</button>
              </div>
            </div>
          </div>
        </template>
      </div>

      <div class="kbgv-body" v-else>
        <div class="kbgv-ver-create">
          <input v-model="verName" class="kbgv-input" placeholder="版本号（如 v1.2，留空自动递增）" />
          <input v-model="verRemark" class="kbgv-input" placeholder="版本变更说明（如：补充2026新规）" />
          <button class="kbgv-btn primary" :disabled="verBusy" @click="createVersion">
            {{ verBusy ? '保存中…' : '＋ 创建快照' }}
          </button>
        </div>

        <div v-if="govLoading" class="kbgv-empty">加载版本历史中…</div>
        <div v-else-if="!versions.length" class="kbgv-empty">暂无版本快照，建议在重大文档更新前创建快照</div>
        <div v-else class="kbgv-ver-list">
          <div v-for="v in versions" :key="v.id" class="kbgv-ver-card">
            <div class="kbgv-ver-top">
              <b>{{ v.version }}</b>
              <span>{{ v.createdAt || '' }}</span>
              <button class="kbgv-link" :disabled="verBusy" @click="rollbackVersion(v)">回滚至此版本</button>
            </div>
            <div class="kbgv-ver-meta">
              {{ v.doc_count ?? 0 }} 篇文档 · {{ v.chunk_count ?? 0 }} 个分块
              <span v-if="v.remark"> · {{ v.remark }}</span>
            </div>
          </div>
        </div>
      </div>
    </aside>
  </template>

  <!-- 2. 官方「金融法律法规 / 婚姻法大全」一键抓取入库弹窗 -->
  <div v-if="legalOpen" class="kbgv-modal-mask" @click.self="closeLegal">
    <div class="kbgv-modal">
      <div class="kbgv-head">
        <div>
          <b>官方法规库一键抓取与向量入库</b>
          <span class="kbgv-sub">自动从官方权威数据源拉取最新正文，按章节条款结构化切分并构建向量索引</span>
        </div>
        <button class="kbgv-close" :disabled="legalBusy" @click="closeLegal">×</button>
      </div>

      <div class="kbgv-modal-b">
        <div class="kbgv-grid2">
          <div class="kbgv-field">
            <label>法规专题范围</label>
            <select v-model="legalScope" class="kbgv-select" :disabled="legalBusy">
              <option value="cn">金融法律法规（中国大陆 + 沪深地方）</option>
              <option value="all">金融法律法规（大陆 + 港澳台 + 新加坡全集）</option>
              <option value="marriage">婚姻法大全（中/港澳台/法/美/德/新 8 法域独立空间）</option>
            </select>
          </div>
          <div class="kbgv-field">
            <label>目标存储引擎</label>
            <select v-model="legalDbType" class="kbgv-select" :disabled="legalBusy">
              <option value="pg">PostgreSQL (pgvector 1024维)</option>
              <option value="es">Elasticsearch</option>
            </select>
          </div>
        </div>

        <div v-if="sourceSummary" class="kbgv-src-box">
          <b>已就绪官方数据源：</b>{{ sourceSummary }}
        </div>

        <!-- 实时异步任务进度条 -->
        <div v-if="legalProgress" class="kbgv-prog-box">
          <div class="kbgv-prog-top">
            <b>{{ legalProgress.stage || '正在抓取入库' }}</b>
            <span>{{ legalProgress.label || '' }}</span>
            <em>{{ progressPct }}%</em>
          </div>
          <div class="kbgv-prog-bar"><span :style="{ width: progressPct + '%' }"></span></div>
        </div>

        <div v-if="legalResult" class="kbgv-ok-box">
          入库完成：所属空间「<b>{{ legalResult.spaceName }}</b>」，共更新 <b>{{ legalResult.kbCount || 0 }}</b> 个知识库、<b>{{ legalResult.totalChunks || 0 }}</b> 条法规条款分块。
        </div>
      </div>

      <div class="kbgv-foot">
        <button class="kbgv-btn" :disabled="legalBusy" @click="closeLegal">关闭</button>
        <button class="kbgv-btn primary" :disabled="legalBusy" @click="startLegalIngest">
          {{ legalBusy ? '后台抓取入库中…' : '开始抓取并入库' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import {
  kbHits, kbVersions, kbVersionCreate, kbVersionRollback,
  kbLegalSources, kbMarriageSources, kbLegalIngestAsync, kbLegalTask
} from '../api'

const props = defineProps({
  govKb: { type: Object, default: null },
  legalOpen: { type: Boolean, default: false }
})
const emit = defineEmits(['close-gov', 'close-legal', 'open-doc', 'toast', 'ingested'])

const govTab = ref('hits')
const govLoading = ref(false)
const hitData = ref({ ranking: [], zero: [], total: 0, docCount: 0 })
const versions = ref([])
const verName = ref('')
const verRemark = ref('')
const verBusy = ref(false)

async function loadGov() {
  if (!props.govKb || !props.govKb.id) return
  govLoading.value = true
  try {
    const [h, v] = await Promise.all([
      kbHits(props.govKb.id).catch(() => ({ ranking: [], zero: [], total: 0, docCount: 0 })),
      kbVersions(props.govKb.id).catch(() => [])
    ])
    hitData.value = h || { ranking: [], zero: [], total: 0, docCount: 0 }
    versions.value = Array.isArray(v) ? v : []
  } finally {
    govLoading.value = false
  }
}

watch(() => props.govKb, k => {
  if (k) {
    govTab.value = 'hits'
    loadGov()
  }
})

async function createVersion() {
  if (!props.govKb) return
  verBusy.value = true
  try {
    await kbVersionCreate(props.govKb.id, verName.value.trim(), verRemark.value.trim())
    verName.value = ''
    verRemark.value = ''
    versions.value = await kbVersions(props.govKb.id)
    emit('toast', '已创建知识库版本快照')
  } catch (e) {
    emit('toast', (e && e.message) || '创建快照失败')
  } finally {
    verBusy.value = false
  }
}

async function rollbackVersion(v) {
  if (!props.govKb) return
  verBusy.value = true
  try {
    await kbVersionRollback(props.govKb.id, v.id)
    versions.value = await kbVersions(props.govKb.id)
    emit('toast', `已回滚并记录快照「${v.version}」`)
  } catch (e) {
    emit('toast', (e && e.message) || '回滚失败')
  } finally {
    verBusy.value = false
  }
}

/* 官方法规抓取入库 */
const legalScope = ref('cn')
const legalDbType = ref('pg')
const legalBusy = ref(false)
const legalProgress = ref(null)
const legalResult = ref(null)
const legalMeta = ref(null)
const marriageMeta = ref(null)
let pollTimer = null

function stopPoll() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}
onBeforeUnmount(stopPoll)

watch(() => props.legalOpen, async open => {
  if (!open) return
  legalResult.value = null
  legalProgress.value = null
  if (!legalMeta.value) {
    legalMeta.value = await kbLegalSources().catch(() => null)
    marriageMeta.value = await kbMarriageSources().catch(() => null)
  }
})

const sourceSummary = computed(() => {
  if (legalScope.value === 'marriage' && marriageMeta.value) {
    return `婚姻法大全共 ${marriageMeta.value.lawCount || 0} 部法典，合计约 ${marriageMeta.value.articleCount || 0} 条法文`
  }
  if (legalMeta.value) {
    const cnLen = Array.isArray(legalMeta.value.cn) ? legalMeta.value.cn.length : 0
    if (legalScope.value === 'cn') return `中国大陆及沪深金融监管法规 ${cnLen} 部`
    const extra = ['hk', 'mo', 'tw', 'sg'].reduce((n, k) => n + (Array.isArray(legalMeta.value[k]) ? legalMeta.value[k].length : 0), 0)
    return `中国大陆 ${cnLen} 部 + 港澳台及新加坡金融法规 ${extra} 部`
  }
  return '权威官方法规正文源（自动按法域创建知识库并分层切分）'
})

const progressPct = computed(() => {
  const p = legalProgress.value
  if (!p) return 0
  if (p.status === 'done') return 100
  const tot = Number(p.total || 0)
  const done = Number(p.done || 0)
  return tot > 0 ? Math.min(99, Math.round(done / tot * 100)) : 15
})

function closeLegal() {
  if (legalBusy.value) return
  emit('close-legal')
}

async function startLegalIngest() {
  if (legalBusy.value) return
  legalBusy.value = true
  legalResult.value = null
  legalProgress.value = { stage: '提交任务', label: '正在初始化抓取引擎…', done: 0, total: 100 }
  try {
    const task = await kbLegalIngestAsync(legalScope.value, legalDbType.value)
    const tid = task && task.taskId
    if (!tid) throw new Error('未能获取后台任务 ID')
    await new Promise((resolve, reject) => {
      stopPoll()
      pollTimer = setInterval(async () => {
        try {
          const st = await kbLegalTask(tid)
          legalProgress.value = st
          if (st.status === 'done') {
            stopPoll()
            resolve(st.result || {})
          } else if (st.status === 'failed') {
            stopPoll()
            reject(new Error(st.error || '法规入库任务失败'))
          }
        } catch (err) {
          stopPoll()
          reject(err)
        }
      }, 1200)
    }).then(res => {
      legalResult.value = res
      emit('toast', `法规入库完成：共 ${res.kbCount || 0} 个知识库 / ${res.totalChunks || 0} 条分块`)
      emit('ingested')
    })
  } catch (e) {
    emit('toast', (e && e.message) || '法规入库失败')
  } finally {
    stopPoll()
    legalBusy.value = false
  }
}
</script>

<style scoped>
.kbgv-mask { position: fixed; inset: 0; z-index: 88; background: rgba(15, 23, 42, .26); }
.kbgv-drawer {
  position: fixed; top: 0; right: 0; bottom: 0; z-index: 89; width: 440px; max-width: 94vw;
  background: #fff; border-left: 1px solid #e7e7e7;
  box-shadow: -8px 0 32px rgba(15, 23, 42, .14); display: flex; flex-direction: column;
}
.kbgv-head {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
  padding: 14px 16px 11px; border-bottom: 1px solid #f0f0f0;
}
.kbgv-head b { display: block; font-size: 14px; font-weight: 700; color: #1d2129; }
.kbgv-sub { display: block; margin-top: 2px; font-size: 11.5px; color: #86909c; }
.kbgv-close { border: 0; background: transparent; font-size: 18px; color: #86909c; cursor: pointer; }
.kbgv-close:disabled { opacity: .4; cursor: not-allowed; }

.kbgv-tabs {
  display: flex; gap: 4px; padding: 8px 16px; border-bottom: 1px solid #f0f0f0; background: #fafbfc;
}
.kbgv-tabs button {
  height: 26px; padding: 0 12px; border: 0; border-radius: 6px;
  background: transparent; color: #4e5969; font-size: 12px; cursor: pointer;
}
.kbgv-tabs button.on { background: #ecf2fe; color: #0052d9; font-weight: 600; }

.kbgv-body { flex: 1; min-height: 0; overflow-y: auto; padding: 12px 16px; display: flex; flex-direction: column; gap: 14px; }
.kbgv-kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.kbgv-kpis > div { padding: 9px 10px; border-radius: 8px; background: #f7f8fa; display: flex; flex-direction: column; gap: 3px; }
.kbgv-kpis span { font-size: 11px; color: #86909c; }
.kbgv-kpis b { font-size: 17px; font-variant-numeric: tabular-nums; color: #1d2129; }
.kbgv-kpis b.warn { color: #e37318; }

.kbgv-sec { display: flex; flex-direction: column; gap: 6px; }
.kbgv-sec-h { font-size: 12px; font-weight: 700; color: #4e5969; }
.kbgv-rank-list, .kbgv-zero-list, .kbgv-ver-list { display: flex; flex-direction: column; gap: 5px; }
.kbgv-rank-row, .kbgv-zero-row {
  display: flex; align-items: center; gap: 8px; padding: 7px 9px; border-radius: 7px;
  border: 1px solid #f0f0f0; font-size: 12px; cursor: pointer;
}
.kbgv-rank-row:hover { border-color: #b5c7ff; background: #fafcff; }
.kbgv-idx { width: 18px; height: 18px; border-radius: 4px; display: grid; place-items: center; background: #ecf2fe; color: #0052d9; font-size: 10.5px; font-weight: 700; }
.kbgv-name, .kbgv-zero-row > span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbgv-link { border: 0; background: transparent; color: #0052d9; font-size: 11.5px; cursor: pointer; white-space: nowrap; }
.kbgv-link:hover { text-decoration: underline; }

.kbgv-ver-create { display: flex; flex-direction: column; gap: 7px; padding: 10px; border-radius: 8px; background: #f7f8fa; }
.kbgv-ver-card { padding: 9px 11px; border: 1px solid #eceef2; border-radius: 8px; display: flex; flex-direction: column; gap: 4px; }
.kbgv-ver-top { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.kbgv-ver-top span { color: #86909c; font-size: 11px; margin-right: auto; }
.kbgv-ver-meta { font-size: 11.5px; color: #4e5969; }

.kbgv-modal-mask { position: fixed; inset: 0; z-index: 94; padding: 16px; background: rgba(15, 23, 42, .35); display: grid; place-items: center; }
.kbgv-modal { width: 540px; max-width: 100%; background: #fff; border-radius: 12px; box-shadow: 0 24px 64px rgba(15, 23, 42, .25); overflow: hidden; }
.kbgv-modal-b { padding: 14px 16px; display: flex; flex-direction: column; gap: 12px; }
.kbgv-grid2 { display: grid; grid-template-columns: 1.4fr 1fr; gap: 10px; }
.kbgv-field { display: flex; flex-direction: column; gap: 5px; }
.kbgv-field label { font-size: 12px; font-weight: 600; color: #4e5969; }
.kbgv-input, .kbgv-select {
  height: 30px; padding: 0 10px; border: 1px solid #dcdcdc; border-radius: 7px; font-size: 12px; outline: none; background: #fff;
}
.kbgv-src-box { padding: 8px 11px; border-radius: 7px; background: #f7faff; border: 1px solid #dce6f7; font-size: 12px; color: #1d2129; }
.kbgv-ok-box { padding: 9px 11px; border-radius: 7px; background: #e8f8f1; color: #1e7e55; font-size: 12px; line-height: 1.5; }
.kbgv-prog-box { padding: 10px 12px; border-radius: 8px; background: #fafbfc; border: 1px solid #eceef2; display: flex; flex-direction: column; gap: 7px; }
.kbgv-prog-top { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.kbgv-prog-top span { color: #86909c; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kbgv-prog-top em { font-style: normal; font-weight: 700; color: #0052d9; }
.kbgv-prog-bar { height: 6px; border-radius: 3px; background: #e5e9f2; overflow: hidden; }
.kbgv-prog-bar span { display: block; height: 100%; background: #0052d9; transition: width .25s; }
.kbgv-foot { display: flex; justify-content: flex-end; gap: 8px; padding: 11px 16px; border-top: 1px solid #f0f0f0; background: #fafbfc; }
.kbgv-btn { height: 30px; padding: 0 13px; border-radius: 7px; border: 1px solid #dcdcdc; background: #fff; font-size: 12px; cursor: pointer; }
.kbgv-btn.primary { background: #0052d9; border-color: #0052d9; color: #fff; font-weight: 600; }
.kbgv-btn:disabled { opacity: .5; cursor: not-allowed; }
.kbgv-empty { padding: 28px 12px; text-align: center; font-size: 12px; color: #86909c; }
</style>
