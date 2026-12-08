<template>
  <div ref="rootEl" class="ai-ctx">
    <button class="ai-ctx-chip" :class="{ warn: !curKey }" :title="'当前 Key：' + keyLabel + (curKey ? '（' + keyScopeText(curKey) + '）' : '')" @click="toggle">
      <span class="ai-ctx-ico"><OnxIcon name="key" :size="13" style="margin:0" /></span>
      <span class="ai-ctx-txt">{{ keyLabel }}</span>
    </button>
    <button class="ai-ctx-chip" title="选择本页 AI 能力使用的大模型" @click="toggle">
      <span class="ai-ctx-ico"><OnxIcon name="spark" :size="13" style="margin:0" /></span>
      <span class="ai-ctx-txt">{{ llm || '未选模型' }}</span>
    </button>
    <button class="ai-ctx-gear" title="引擎配置：Embedding / Reranker" @click="toggle"><OnxIcon name="gear" :size="14" style="margin:0" /></button>

    <div v-if="panel" class="ai-ctx-panel" @click.stop>
      <div class="ai-ctx-head">
        <b>AI 调用上下文</b>
        <span class="ai-ctx-sub">{{ kindLabel }}</span>
        <span class="ai-ctx-grow"></span>
        <button class="ai-ctx-x" @click="panel = false">×</button>
      </div>

      <div class="ai-ctx-sec">
        <div class="ai-ctx-sec-t">API Key <span class="ai-ctx-hint">决定可用模型白名单与计费归属</span></div>
        <div v-if="loading" class="ai-ctx-empty">加载中…</div>
        <div v-else-if="!keys.length" class="ai-ctx-empty">
          {{ err || '暂无可用 Key' }}，<a href="/fe-admin/apikey" target="_blank">去创建</a>
        </div>
        <div v-else class="ai-ctx-list">
          <button v-for="k in keys" :key="k.id" class="ai-ctx-item" :class="{ on: String(k.id) === keyId }" @click="pickKey(k)">
            <span class="ai-ctx-item-t">{{ k.name || ('Key #' + k.id) }}</span>
            <span class="ai-ctx-tag">{{ keyScopeText(k) }}</span>
            <span class="ai-ctx-tail">…{{ keyTail(k) }}</span>
          </button>
        </div>
      </div>

      <div class="ai-ctx-sec">
        <div class="ai-ctx-sec-t">大模型 <span class="ai-ctx-hint">按当前 Key 白名单过滤</span></div>
        <input v-model="modelQ" class="ai-ctx-search" placeholder="搜索模型名 / 厂商…" />
        <div class="ai-ctx-list tall">
          <button v-for="m in filteredModels" :key="m.id || m.name" class="ai-ctx-item" :class="{ on: m.name === llm }" @click="pickLlm(m)">
            <span class="ai-ctx-item-t">{{ m.name }}</span>
            <span class="ai-ctx-tag">{{ m.vendor || m.provider || '—' }}</span>
            <span v-if="m.tier" class="ai-ctx-tier" :class="'t-' + m.tier">{{ m.tier }}</span>
          </button>
          <div v-if="!filteredModels.length" class="ai-ctx-empty">当前 Key 下没有匹配的模型</div>
        </div>
      </div>

      <div class="ai-ctx-sec">
        <div class="ai-ctx-sec-t">引擎配置</div>
        <div class="ai-ctx-row">
          <span class="ai-ctx-k">Embedding</span>
          <template v-if="embedding">
            <span class="ai-ctx-locked" :title="'当前知识库建库时绑定，不可在此切换'">{{ embedding }} <OnxIcon name="lock" :size="12" style="margin:0" /></span>
          </template>
          <select v-else v-model="emb" class="ai-ctx-select" @change="onEmb">
            <option value="">默认（不指定）</option>
            <option v-for="m in embModels" :key="m.id || m.name" :value="m.name">{{ m.name }}</option>
          </select>
        </div>
        <div class="ai-ctx-row">
          <span class="ai-ctx-k">Reranker</span>
          <select v-model="rr" class="ai-ctx-select" @change="onRr">
            <option value="">不启用</option>
            <option v-for="m in rrModels" :key="m.id || m.name" :value="m.name">{{ m.name }}</option>
          </select>
        </div>
        <div class="ai-ctx-note">
          选择结果会写入本地并在三个页面间共享，同时以 <code>X-Genai-Api-Key / X-Genai-Llm-Model / X-Genai-Embedding-Model / X-Genai-Reranker-Model</code> 请求头透传。
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import OnxIcon from './onto/OnxIcon.vue'
import {
  ctxState, ensureContext, modelsForCurrentKey, currentKey, setKey,
  currentLlm, setLlm, currentEmbedding, setEmbedding, currentReranker, setReranker,
  keyScopeText, keyTail
} from '../utils/aiContext'

const props = defineProps({
  kind: { type: String, default: 'kb' },
  /** 传入表示该值由业务锁定（如知识库建库时绑定的向量模型），只读展示 */
  embedding: { type: String, default: '' }
})
const emit = defineEmits(['change'])

const rootEl = ref(null)
const panel = ref(false)
const keys = ref([])
const models = ref([])
const loading = ref(false)
const err = ref('')
const keyId = ref(localStorage.getItem('genai_ctx_key_id') || '')
const llm = ref(currentLlm())
const emb = ref(currentEmbedding())
const rr = ref(currentReranker())
const modelQ = ref('')

const kindLabel = computed(() => ({ kb: '知识库', graph: '知识图谱', onto: '本体工作台' }[props.kind] || 'AI 上下文'))
const curKey = computed(() => keys.value.find(k => String(k.id) === keyId.value) || null)
const keyLabel = computed(() => {
  const k = curKey.value
  if (!k) return '选 API Key'
  return k.name || ('Key #' + k.id)
})
const allowedModels = computed(() => {
  const k = curKey.value
  if (!k || !k.models || !k.models.length) return models.value
  const allow = new Set(k.models)
  return models.value.filter(m => allow.has(m.name) || allow.has(m.realName))
})
const filteredModels = computed(() => {
  const q = modelQ.value.trim().toLowerCase()
  if (!q) return allowedModels.value
  return allowedModels.value.filter(m =>
    String(m.name || '').toLowerCase().includes(q) ||
    String(m.vendor || '').toLowerCase().includes(q) ||
    String(m.provider || '').toLowerCase().includes(q))
})
const isVec = m => /embedding|向量/i.test(String(m.category || '') + ' ' + String(m.name || ''))
const isRr = m => /rerank|排序/i.test(String(m.category || '') + ' ' + String(m.name || ''))
const embModels = computed(() => allowFrom(models.value.filter(isVec)))
const rrModels = computed(() => allowFrom(models.value.filter(isRr)))

function allowFrom(list) {
  const k = curKey.value
  if (!k || !k.models || !k.models.length) return list
  const allow = new Set(k.models)
  return list.filter(m => allow.has(m.name) || allow.has(m.realName))
}

function toggle() { panel.value = !panel.value }

async function load(force = false) {
  loading.value = true
  await ensureContext(force)
  keys.value = ctxState.keys
  models.value = ctxState.models
  err.value = ctxState.error
  keyId.value = localStorage.getItem('genai_ctx_key_id') || ''
  llm.value = currentLlm()
  rr.value = currentReranker()
  loading.value = false
}

function pickKey(k) {
  setKey(k.id)
  keyId.value = String(k.id)
  llm.value = currentLlm()   // 白名单变化时可能已被回退
  emit('change', { keyId: keyId.value, llm: llm.value })
}

function pickLlm(m) {
  setLlm(m.name)
  llm.value = m.name
  emit('change', { keyId: keyId.value, llm: m.name })
}

function onEmb() { setEmbedding(emb.value); emit('change', { embedding: emb.value }) }
function onRr() { setReranker(rr.value); emit('change', { reranker: rr.value }) }

function onDocClick(e) {
  if (panel.value && rootEl.value && !rootEl.value.contains(e.target)) panel.value = false
}

watch(() => props.embedding, v => {
  if (v) { setEmbedding(v); emb.value = v }
}, { immediate: true })

onMounted(() => {
  load()
  document.addEventListener('mousedown', onDocClick)
})
onBeforeUnmount(() => document.removeEventListener('mousedown', onDocClick))
</script>

<style scoped>
.ai-ctx { position: relative; display: inline-flex; align-items: center; gap: 5px; }
.ai-ctx-chip {
  height: 24px; display: inline-flex; align-items: center; gap: 5px; padding: 0 8px;
  border: 1px solid var(--line, #e3e9f1); border-radius: 6px; background: #fff;
  font-size: 11px; color: var(--text, #16223a); cursor: pointer; max-width: 160px;
}
.ai-ctx-chip:hover { border-color: var(--accent, #db2777); color: var(--accent, #db2777); }
.ai-ctx-chip.warn { border-color: #f0b8b8; color: #c0392b; background: #fff5f5; }
.ai-ctx-ico { font-size: 10px; line-height: 1; opacity: .85; }
.ai-ctx-txt { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ai-ctx-gear {
  width: 24px; height: 24px; border: 1px solid var(--line, #e3e9f1); border-radius: 6px;
  background: #fff; color: var(--muted, #6b7a91); font-size: 12px; line-height: 1; cursor: pointer;
}
.ai-ctx-gear:hover { border-color: var(--accent, #db2777); color: var(--accent, #db2777); }

.ai-ctx-panel {
  position: absolute; top: 30px; right: 0; width: 340px; max-height: 460px; overflow: auto;
  background: #fff; border: 1px solid var(--line, #e3e9f1); border-radius: 10px;
  box-shadow: 0 12px 32px rgba(20, 40, 80, .16); padding: 12px 14px; z-index: 60; text-align: left;
}
.ai-ctx-head { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.ai-ctx-head b { font-size: 12.5px; }
.ai-ctx-sub { font-size: 10.5px; color: var(--muted, #6b7a91); background: #f1f4f9; border-radius: 4px; padding: 1px 6px; }
.ai-ctx-grow { flex: 1; }
.ai-ctx-x { border: none; background: none; font-size: 16px; line-height: 1; color: var(--faint, #97a4b8); cursor: pointer; }
.ai-ctx-x:hover { color: var(--text, #16223a); }
.ai-ctx-sec { padding: 8px 0; border-top: 1px solid #eef2f8; }
.ai-ctx-sec:first-of-type { border-top: none; }
.ai-ctx-sec-t { font-size: 11px; font-weight: 600; color: var(--text, #16223a); margin-bottom: 6px; }
.ai-ctx-hint { font-weight: 400; font-size: 10px; color: var(--faint, #97a4b8); margin-left: 4px; }
.ai-ctx-list { display: flex; flex-direction: column; gap: 4px; max-height: 132px; overflow: auto; }
.ai-ctx-list.tall { max-height: 168px; }
.ai-ctx-item {
  display: flex; align-items: center; gap: 6px; width: 100%; padding: 5px 7px; text-align: left;
  border: 1px solid transparent; border-radius: 6px; background: #f7f9fc; cursor: pointer; font-size: 11px;
}
.ai-ctx-item:hover { background: #eef2f8; }
.ai-ctx-item.on { border-color: var(--accent, #db2777); background: #fdf2f8; }
.ai-ctx-item-t { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; }
.ai-ctx-tag { font-size: 9.5px; color: var(--muted, #6b7a91); background: #eef2f8; border-radius: 4px; padding: 1px 5px; white-space: nowrap; }
.ai-ctx-tier { font-size: 9.5px; border-radius: 4px; padding: 1px 5px; white-space: nowrap; }
.ai-ctx-tier.t-旗舰 { color: #b91c1c; background: #fdecec; }
.ai-ctx-tier.t-标准 { color: #1d4ed8; background: #eef2ff; }
.ai-ctx-tier.t-免费 { color: #15803d; background: #ecfdf3; }
.ai-ctx-tail { font-size: 9.5px; color: var(--faint, #97a4b8); font-family: ui-monospace, Menlo, monospace; }
.ai-ctx-search {
  width: 100%; height: 26px; border: 1px solid var(--line, #e3e9f1); border-radius: 6px;
  padding: 0 8px; font-size: 11px; margin-bottom: 6px; outline: none;
}
.ai-ctx-search:focus { border-color: var(--accent, #db2777); }
.ai-ctx-row { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.ai-ctx-k { width: 76px; flex: none; font-size: 11px; color: var(--muted, #6b7a91); }
.ai-ctx-select {
  flex: 1; min-width: 0; height: 26px; border: 1px solid var(--line, #e3e9f1);
  border-radius: 6px; padding: 0 6px; font-size: 11px; background: #fff; outline: none;
}
.ai-ctx-locked { flex: 1; font-size: 11px; color: var(--text, #16223a); background: #f1f4f9; border-radius: 6px; padding: 4px 8px; }
.ai-ctx-note { font-size: 10px; line-height: 1.6; color: var(--faint, #97a4b8); margin-top: 6px; }
.ai-ctx-note code { font-family: ui-monospace, Menlo, monospace; font-size: 9.5px; }
.ai-ctx-empty { font-size: 10.5px; color: var(--muted, #6b7a91); padding: 4px 0; }
.ai-ctx-empty a { color: var(--accent, #db2777); }
</style>
