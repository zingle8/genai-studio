<template>
  <div v-if="visible" class="kbm-mask" @click.self="close">
    <div class="kbm-modal">
      <div class="kbm-head">
        <div>
          <b>{{ isEdit ? '编辑知识库配置' : '新建知识库' }}</b>
          <span class="kbm-sub">{{ isEdit ? '支持调整知识库类型、切分规则与底层存储模型' : '选择知识库类型与所属空间，初始化索引策略' }}</span>
        </div>
        <button class="kbm-close" @click="close">×</button>
      </div>

      <div class="kbm-body">
        <!-- 1. 知识库类型卡片单选 -->
        <div class="kbm-field">
          <label>知识库类型 <i>*</i></label>
          <div class="kbm-types">
            <button v-for="t in primaryTypes" :key="t.value" type="button" class="kbm-type-card"
                    :class="{ on: form.kb_type === t.value, [t.tone]: true }"
                    @click="form.kb_type = t.value">
              <div class="kbm-type-top">
                <span class="kbm-type-badge">{{ t.tag }}</span>
                <i class="kbm-radio"></i>
              </div>
              <b>{{ t.label }}</b>
              <span>{{ t.desc }}</span>
            </button>
          </div>
          <div class="kbm-extra-types">
            <span>兼容细分子类型：</span>
            <button v-for="t in extraTypes" :key="t.value" type="button" class="kbm-pill"
                    :class="{ on: form.kb_type === t.value }" @click="form.kb_type = t.value">
              {{ t.label }}
            </button>
          </div>
          <div v-if="isEdit && origType && origType !== form.kb_type" class="kbm-warn">
            提示：当前正在将类型由「{{ typeLabel(origType) }}」切换为「{{ typeLabel(form.kb_type) }}」。存量文档与分块数据不会丢失，工作台视图与优先召回策略将按新类型生效。
          </div>
        </div>

        <!-- 2. 名称与所属空间 -->
        <div class="kbm-grid2">
          <div class="kbm-field">
            <label>知识库名称 <i>*</i></label>
            <input v-model="form.name" class="kbm-input" placeholder="如：商业银行监管法规库" maxlength="120" />
          </div>
          <div class="kbm-field">
            <label>所属知识空间 <i>*</i></label>
            <select v-model.number="form.space_id" class="kbm-select">
              <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
          </div>
        </div>

        <div class="kbm-field">
          <label>描述说明</label>
          <textarea v-model="form.description" class="kbm-textarea" rows="2"
                    placeholder="简要说明该知识库覆盖的业务范围、适用场景或维护口径（选填）"></textarea>
        </div>

        <!-- 3. 按知识库类型动态展示切分/问答策略 -->
        <div v-if="form.kb_type === 'golden_answer'" class="kbm-strategy golden">
          <div class="kbm-strategy-title">黄金答案库专属策略</div>
          <p>每条标准问答拆分为 <b>标准问题 / 原因与依据 / 标准回复</b> 三列独立 1024 维向量入库，检索时优先匹配问题向量并融合 Rerank 精排，支持单条录入与 Excel/CSV 批量导入。</p>
        </div>
        <div v-else class="kbm-strategy">
          <div class="kbm-strategy-title">默认文本切分规则</div>
          <div class="kbm-grid3">
            <div class="kbm-field compact">
              <label>切分方式</label>
              <select v-model="form.chunk_mode" class="kbm-select">
                <option value="paragraph">按段落优先</option>
                <option value="sentence">按句子边界</option>
                <option value="fixed">固定字符长度</option>
              </select>
            </div>
            <div class="kbm-field compact">
              <label>分段长度（字符）</label>
              <input v-model.number="form.chunk_len" type="number" min="100" max="4000" step="50" class="kbm-input" />
            </div>
            <div class="kbm-field compact">
              <label>相邻重叠（字符）</label>
              <input v-model.number="form.overlap" type="number" min="0" max="500" step="10" class="kbm-input" />
            </div>
          </div>
        </div>

        <!-- 4. 存储引擎与向量/重排模型（可折叠高级配置） -->
        <div class="kbm-adv">
          <button type="button" class="kbm-adv-toggle" @click="advOpen = !advOpen">
            <span>⚙ 存储引擎与向量模型配置</span>
            <span class="kbm-adv-summary">
              {{ form.db_type === 'es' ? 'Elasticsearch' : 'PostgreSQL (pgvector)' }} · {{ form.embedding_model || 'bge-m3' }}
            </span>
            <i>{{ advOpen ? '收起 ▲' : '展开 ▼' }}</i>
          </button>

          <div v-if="advOpen" class="kbm-adv-body">
            <div class="kbm-grid3">
              <div class="kbm-field compact">
                <label>存储引擎</label>
                <select v-model="form.db_type" class="kbm-select" @change="onDbTypeChange">
                  <option value="pg">PostgreSQL (pgvector)</option>
                  <option value="es">Elasticsearch</option>
                </select>
              </div>
              <div class="kbm-field compact">
                <label>Embedding 向量模型</label>
                <select v-model="form.embedding_model" class="kbm-select">
                  <option v-for="m in embeddingModels" :key="m" :value="m">{{ m }}</option>
                </select>
              </div>
              <div class="kbm-field compact">
                <label>Reranker 精排模型</label>
                <select v-model="form.reranker_model" class="kbm-select">
                  <option v-for="m in rerankerModels" :key="m" :value="m">{{ m }}</option>
                </select>
              </div>
            </div>

            <div class="kbm-field compact">
              <div class="kbm-conn-head">
                <label>存储连接配置（JSON）</label>
                <span v-if="pingState" class="kbm-ping-msg" :class="pingState.ok ? 'ok' : 'err'">
                  {{ pingState.msg }}
                </span>
                <button type="button" class="kbm-btn sm" :disabled="pingBusy" @click="testPing">
                  {{ pingBusy ? '检测中…' : '测试连接' }}
                </button>
              </div>
              <textarea v-model="form.db_config" class="kbm-textarea mono" rows="2"></textarea>
            </div>
          </div>
        </div>

        <div v-if="errMsg" class="kbm-err">{{ errMsg }}</div>
      </div>

      <div class="kbm-foot">
        <button type="button" class="kbm-btn" @click="close">取消</button>
        <button type="button" class="kbm-btn primary" :disabled="saving" @click="submit">
          {{ saving ? '保存中…' : (isEdit ? '保存更新' : '创建知识库') }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { kbPing } from '../api'

const props = defineProps({
  visible: { type: Boolean, default: false },
  mode: { type: String, default: 'create' }, // create | edit
  initial: { type: Object, default: null },
  spaces: { type: Array, default: () => [] },
  defaultSpaceId: { type: Number, default: 0 },
  options: { type: Object, default: () => ({}) }
})

const emit = defineEmits(['close', 'saved'])

const DEFAULT_PG = '{"host":"localhost","port":5432,"user":"postgres","password":"","dbname":"postgres"}'
const DEFAULT_ES = '{"url":"http://localhost:9200","user":"","password":""}'

const primaryTypes = [
  {
    value: 'file',
    tag: '推荐 · 多格式解析',
    label: '文件知识库',
    desc: '自动解析 PDF / Excel / CSV / HTML / MD 等文件并注入标题上下文索引',
    tone: 'blue'
  },
  {
    value: 'golden_answer',
    tag: '高优精准问答',
    label: '黄金答案库',
    desc: '结构化维护「问题 + 依据 + 标准回复」，支持 Excel 批量导入与三向量召回',
    tone: 'amber'
  },
  {
    value: 'doc',
    tag: '通用文本',
    label: '文档知识库',
    desc: '面向纯文本、规章条款与长段落手册的标准切分向量库',
    tone: 'slate'
  }
]

const extraTypes = [
  { value: 'qa', label: 'QA 问答对' },
  { value: 'faq', label: 'FAQ 常见问题' }
]

const isEdit = computed(() => props.mode === 'edit')
const embeddingModels = computed(() =>
  (props.options && props.options.embeddingModels && props.options.embeddingModels.length)
    ? props.options.embeddingModels
    : ['bge-m3', 'text-embedding-ada-002', 'bge-large-zh']
)
const rerankerModels = computed(() =>
  (props.options && props.options.rerankerModels && props.options.rerankerModels.length)
    ? props.options.rerankerModels
    : ['bge-reranker-v2-m3', 'bge-reranker-large', '（无）']
)

const form = ref({
  id: 0,
  name: '',
  description: '',
  space_id: 0,
  kb_type: 'file',
  db_type: 'pg',
  db_config: DEFAULT_PG,
  chunk_mode: 'paragraph',
  chunk_len: 500,
  overlap: 50,
  index_method: 'high',
  meta_filter: true,
  embedding_model: 'bge-m3',
  reranker_model: 'bge-reranker-v2-m3'
})
const origType = ref('')
const advOpen = ref(false)
const pingBusy = ref(false)
const pingState = ref(null)
const saving = ref(false)
const errMsg = ref('')

function typeLabel(v) {
  return ({
    file: '文件知识库',
    golden_answer: '黄金答案库',
    doc: '文档知识库',
    qa: 'QA 问答对',
    faq: 'FAQ 常见问题'
  })[v] || v
}

watch(() => props.visible, v => {
  if (!v) return
  errMsg.value = ''
  pingState.value = null
  saving.value = false
  if (props.mode === 'edit' && props.initial) {
    const it = props.initial
    const raw = it.raw || it
    origType.value = raw.kb_type || it.typeKey || 'doc'
    form.value = {
      id: raw.id || it.id || 0,
      name: raw.name || it.name || '',
      description: raw.description ?? it.desc ?? '',
      space_id: Number(raw.space_id || it.spaceId || (props.spaces[0] && props.spaces[0].id) || 0),
      kb_type: raw.kb_type || it.typeKey || 'doc',
      db_type: raw.db_type || (it.store === 'Elasticsearch' ? 'es' : 'pg'),
      db_config: raw.db_config || (raw.db_type === 'es' ? DEFAULT_ES : DEFAULT_PG),
      chunk_mode: raw.chunk_mode || 'paragraph',
      chunk_len: Number(raw.chunk_len || 500),
      overlap: Number(raw.overlap ?? 50),
      index_method: raw.index_method || 'high',
      meta_filter: raw.meta_filter !== undefined ? Boolean(raw.meta_filter) : true,
      embedding_model: raw.embedding_model || it.model || 'bge-m3',
      reranker_model: raw.reranker_model || 'bge-reranker-v2-m3'
    }
    advOpen.value = false
  } else {
    origType.value = ''
    const defSid = props.defaultSpaceId || (props.spaces[0] && props.spaces[0].id) || 0
    form.value = {
      id: 0,
      name: '',
      description: '',
      space_id: Number(defSid),
      kb_type: 'file',
      db_type: 'pg',
      db_config: DEFAULT_PG,
      chunk_mode: 'paragraph',
      chunk_len: 500,
      overlap: 50,
      index_method: 'high',
      meta_filter: true,
      embedding_model: 'bge-m3',
      reranker_model: 'bge-reranker-v2-m3'
    }
    advOpen.value = false
  }
}, { immediate: true })

function onDbTypeChange() {
  pingState.value = null
  form.value.db_config = form.value.db_type === 'es' ? DEFAULT_ES : DEFAULT_PG
}

async function testPing() {
  pingState.value = null
  const raw = (form.value.db_config || '').trim()
  try {
    JSON.parse(raw || '{}')
  } catch (e) {
    pingState.value = { ok: false, msg: 'JSON 格式错误' }
    return
  }
  pingBusy.value = true
  try {
    const r = await kbPing(form.value.db_type, raw, isEdit.value ? form.value.id : 0)
    pingState.value = { ok: Boolean(r && r.ok), msg: (r && r.ok) ? '连接正常' : '连接失败' }
  } catch (e) {
    pingState.value = { ok: false, msg: (e && e.message) || '连接失败' }
  } finally {
    pingBusy.value = false
  }
}

function close() {
  if (saving.value) return
  emit('close')
}

async function submit() {
  errMsg.value = ''
  if (!form.value.name.trim()) {
    errMsg.value = '请填写知识库名称'
    return
  }
  if (!form.value.space_id) {
    errMsg.value = '请选择所属知识空间（如尚无空间请先新建空间）'
    return
  }
  try {
    JSON.parse((form.value.db_config || '').trim() || '{}')
  } catch {
    errMsg.value = '存储连接配置不是有效的 JSON 格式'
    advOpen.value = true
    return
  }
  saving.value = true
  try {
    const payload = {
      name: form.value.name.trim(),
      description: (form.value.description || '').trim(),
      space_id: Number(form.value.space_id),
      db_type: form.value.db_type,
      db_config: (form.value.db_config || '').trim(),
      kb_type: form.value.kb_type,
      chunk_mode: form.value.chunk_mode || 'paragraph',
      chunk_len: Math.max(50, Math.min(4000, Number(form.value.chunk_len || 500))),
      overlap: Math.max(0, Math.min(500, Number(form.value.overlap ?? 50))),
      index_method: form.value.index_method || 'high',
      meta_filter: Boolean(form.value.meta_filter),
      embedding_model: form.value.embedding_model || 'bge-m3',
      reranker_model: form.value.reranker_model === '（无）' ? '' : (form.value.reranker_model || '')
    }
    emit('saved', { id: form.value.id, isEdit: isEdit.value, payload, done: (err) => {
      saving.value = false
      if (err) errMsg.value = err
    } })
  } catch (e) {
    saving.value = false
    errMsg.value = (e && e.message) || '保存失败'
  }
}
</script>

<style scoped>
.kbm-mask {
  position: fixed; inset: 0; z-index: 95; padding: 16px;
  background: rgba(15, 23, 42, .36); display: grid; place-items: center;
}
.kbm-modal {
  width: 600px; max-width: 100%; max-height: 90vh;
  display: flex; flex-direction: column;
  background: #fff; border-radius: 12px; border: 1px solid #e7e7e7;
  box-shadow: 0 24px 64px rgba(15, 23, 42, .24); overflow: hidden;
}
.kbm-head {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;
  padding: 15px 18px 12px; border-bottom: 1px solid #f0f0f0;
}
.kbm-head b { display: block; font-size: 15px; font-weight: 700; color: #1d2129; }
.kbm-sub { display: block; margin-top: 2px; font-size: 12px; color: #86909c; }
.kbm-close {
  width: 26px; height: 26px; border: 0; border-radius: 6px;
  background: transparent; color: #86909c; font-size: 18px; cursor: pointer;
}
.kbm-close:hover { background: #f2f3f5; color: #1d2129; }

.kbm-body {
  flex: 1; min-height: 0; overflow-y: auto; padding: 14px 18px;
  display: flex; flex-direction: column; gap: 12px;
}
.kbm-field { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
.kbm-field.compact { gap: 4px; }
.kbm-field label { font-size: 12px; font-weight: 600; color: #4e5969; }
.kbm-field label i { color: #e34d59; font-style: normal; }
.kbm-grid2 { display: grid; grid-template-columns: 1.25fr 1fr; gap: 10px; }
.kbm-grid3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }

.kbm-input, .kbm-select, .kbm-textarea {
  width: 100%; border: 1px solid #dcdcdc; border-radius: 7px;
  background: #fff; color: #1d2129; font-size: 12.5px; outline: none;
  transition: border-color .15s, box-shadow .15s;
}
.kbm-input, .kbm-select { height: 32px; padding: 0 10px; }
.kbm-textarea { padding: 7px 10px; resize: vertical; line-height: 1.5; font-family: inherit; }
.kbm-textarea.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; }
.kbm-input:focus, .kbm-select:focus, .kbm-textarea:focus {
  border-color: #0052d9; box-shadow: 0 0 0 2px rgba(0, 82, 217, .1);
}

/* 类型卡片 */
.kbm-types { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.kbm-type-card {
  text-align: left; padding: 10px 11px; border-radius: 9px;
  border: 1px solid #e5e6eb; background: #fafbfc; cursor: pointer;
  display: flex; flex-direction: column; gap: 4px;
  transition: border-color .15s, background .15s, box-shadow .15s;
}
.kbm-type-card:hover { border-color: #b5c7ff; background: #fff; }
.kbm-type-card.on {
  border-color: #0052d9; background: #f2f7ff;
  box-shadow: inset 0 0 0 1px #0052d9;
}
.kbm-type-card.amber.on {
  border-color: #d97706; background: #fffbeb;
  box-shadow: inset 0 0 0 1px #d97706;
}
.kbm-type-top { display: flex; align-items: center; justify-content: space-between; gap: 4px; }
.kbm-type-badge {
  font-size: 10px; font-weight: 600; padding: 1px 6px; border-radius: 4px;
  background: #e8f0fe; color: #0052d9;
}
.kbm-type-card.amber .kbm-type-badge { background: #fef3c7; color: #b45309; }
.kbm-type-card.slate .kbm-type-badge { background: #eef0f4; color: #4e5969; }
.kbm-radio {
  width: 13px; height: 13px; border-radius: 50%; border: 1.5px solid #c9cdd4; background: #fff;
}
.kbm-type-card.on .kbm-radio { border-color: #0052d9; box-shadow: inset 0 0 0 3px #0052d9; }
.kbm-type-card.amber.on .kbm-radio { border-color: #d97706; box-shadow: inset 0 0 0 3px #d97706; }
.kbm-type-card b { font-size: 13px; font-weight: 700; color: #1d2129; }
.kbm-type-card span { font-size: 11px; color: #86909c; line-height: 1.45; }

.kbm-extra-types { display: flex; align-items: center; gap: 6px; margin-top: 2px; font-size: 11.5px; color: #86909c; }
.kbm-pill {
  height: 22px; padding: 0 9px; border-radius: 11px; border: 1px solid #e5e6eb;
  background: #fff; color: #4e5969; font-size: 11px; cursor: pointer;
}
.kbm-pill.on { border-color: #0052d9; background: #ecf2fe; color: #0052d9; font-weight: 600; }

.kbm-warn {
  padding: 7px 10px; border-radius: 7px; background: #fff7e8; border: 1px solid #ffd591;
  color: #ad6800; font-size: 11.5px; line-height: 1.5;
}

.kbm-strategy {
  padding: 10px 12px; border-radius: 8px; background: #f8f9fb; border: 1px solid #edf0f5;
  display: flex; flex-direction: column; gap: 8px;
}
.kbm-strategy.golden { background: #fffcf2; border-color: #fde68a; }
.kbm-strategy-title { font-size: 12px; font-weight: 700; color: #1d2129; }
.kbm-strategy p { margin: 0; font-size: 11.5px; color: #4e5969; line-height: 1.55; }

.kbm-adv { border: 1px solid #eceef2; border-radius: 8px; overflow: hidden; }
.kbm-adv-toggle {
  width: 100%; height: 34px; padding: 0 12px; border: 0; background: #fafbfc;
  display: flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 600; color: #1d2129; cursor: pointer;
}
.kbm-adv-summary { margin-left: auto; font-size: 11px; font-weight: 400; color: #86909c; }
.kbm-adv-toggle i { font-style: normal; font-size: 11px; color: #0052d9; }
.kbm-adv-body { padding: 10px 12px 12px; border-top: 1px solid #eceef2; display: flex; flex-direction: column; gap: 10px; }
.kbm-conn-head { display: flex; align-items: center; gap: 8px; }
.kbm-conn-head label { margin-right: auto; }
.kbm-ping-msg { font-size: 11.5px; font-weight: 600; }
.kbm-ping-msg.ok { color: #2ba471; }
.kbm-ping-msg.err { color: #e34d59; }

.kbm-err {
  padding: 7px 10px; border-radius: 7px; background: #fdecee; color: #d54941; font-size: 12px;
}

.kbm-foot {
  display: flex; justify-content: flex-end; gap: 8px;
  padding: 12px 18px; border-top: 1px solid #f0f0f0; background: #fafbfc;
}
.kbm-btn {
  height: 32px; padding: 0 14px; border-radius: 7px; border: 1px solid #dcdcdc;
  background: #fff; color: #1d2129; font-size: 12.5px; font-weight: 500; cursor: pointer;
}
.kbm-btn.sm { height: 24px; padding: 0 9px; font-size: 11.5px; }
.kbm-btn:hover:not(:disabled) { border-color: #b5c7ff; color: #0052d9; }
.kbm-btn.primary { background: #0052d9; border-color: #0052d9; color: #fff; }
.kbm-btn.primary:hover:not(:disabled) { background: #003cab; border-color: #003cab; color: #fff; }
.kbm-btn:disabled { opacity: .55; cursor: not-allowed; }

@media (max-width: 640px) {
  .kbm-types, .kbm-grid2, .kbm-grid3 { grid-template-columns: minmax(0, 1fr); }
}
</style>
