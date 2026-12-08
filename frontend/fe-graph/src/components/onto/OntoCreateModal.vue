<template>
  <div class="onx-mask" @click.self="$emit('close')">
    <div class="onx-modal">
      <div class="onx-modal-h">
        <span>新建本体</span>
        <span class="onx-chip blue">{{ modeLabel }}</span>
        <button class="x" @click="$emit('close')">×</button>
      </div>

      <div class="onx-modal-b">
        <!-- 创建方式 -->
        <div class="onx-pick">
          <button v-for="m in modes" :key="m.key" :class="{ on: mode === m.key }" @click="mode = m.key">
            <b>{{ m.icon }} {{ m.title }}</b>
            <span>{{ m.desc }}</span>
          </button>
        </div>

        <div class="onx-form">
          <div class="onx-field">
            <label>所属空间<em>*</em></label>
            <select v-model.number="form.spaceId" class="onx-select">
              <option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
          </div>
          <div class="onx-field">
            <label>本体名称<em>*</em></label>
            <input v-model.trim="form.name" class="onx-input" placeholder="如：信贷审批风控本体" @input="syncNamespace" />
          </div>
          <div class="onx-field">
            <label>命名空间</label>
            <input v-model.trim="form.namespace" class="onx-input onx-mono" placeholder="onto:credit_risk" />
          </div>
          <div class="onx-field">
            <label>本体类型</label>
            <select v-model="form.scope" class="onx-select">
              <option value="domain">领域级（团队共享）</option>
              <option value="personal">个人级（沙盒）</option>
            </select>
          </div>
          <div class="onx-field full">
            <label>业务说明</label>
            <textarea v-model.trim="form.comment" class="onx-textarea" rows="2"
                      placeholder="一句话说明这个本体覆盖的业务范围"></textarea>
          </div>

          <!-- AI 模式 -->
          <template v-if="mode === 'ai'">
            <div class="onx-field">
              <label>所属行业</label>
              <input v-model.trim="form.industry" class="onx-input" placeholder="如：金融风控 / 电商交易 / 设备运维" />
            </div>
            <div class="onx-field">
              <label>快速填入模板</label>
              <div class="onx-actions">
                <button v-for="t in templates" :key="t.label" class="onx-btn xs" @click="useTemplate(t)">
                  {{ t.label }}
                </button>
              </div>
            </div>
            <div class="onx-field full">
              <label>业务场景描述<em>*</em></label>
              <textarea v-model.trim="form.text" class="onx-textarea" rows="4"
                        placeholder="用业务语言描述有哪些核心事物、它们之间怎么关联、需要什么校验或自动推导…"></textarea>
              <span class="onx-hint">创建后自动进入建模流水线，由 AI 生成对象/属性/关系/规则草案，确认后再落库。</span>
            </div>
          </template>

          <!-- 导入模式 -->
          <template v-if="mode === 'import'">
            <div class="onx-field">
              <label>文件格式</label>
              <select v-model="form.format" class="onx-select">
                <option value="ttl">Turtle（.ttl）</option>
                <option value="yaml">YAML（.yaml）</option>
              </select>
            </div>
            <div class="onx-field full">
              <label>本体内容<em>*</em></label>
              <textarea v-model="form.payload" class="onx-textarea mono" rows="9"
                        placeholder="粘贴 TTL / YAML 本体定义文本"></textarea>
            </div>
          </template>
        </div>

        <div v-if="error" class="onx-check err"><span class="ic">!</span><span>{{ error }}</span></div>
      </div>

      <div class="onx-modal-f">
        <button class="onx-btn" @click="$emit('close')">取消</button>
        <button class="onx-btn primary" :disabled="busy || !canSubmit" @click="submit">
          {{ busy ? '创建中…' : (mode === 'ai' ? '创建并进入 AI 建模 →' : (mode === 'import' ? '创建并导入 →' : '创建并开始建模 →')) }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { spaces, createOnto, importOnto, toast } from '../../utils/ontoStore'

const emit = defineEmits(['close', 'created'])

const modes = [
  { key: 'ai', icon: '✨', title: 'AI 一句话建模', desc: '描述业务自动生成对象、关系与规则草案' },
  { key: 'blank', icon: '📝', title: '空白标准本体', desc: '从零按 4 步流程逐步定义' },
  { key: 'import', icon: '📂', title: '导入已有文件', desc: '粘贴 Turtle / YAML 本体定义' }
]

const templates = [
  {
    label: '金融风控',
    industry: '金融风控',
    text: '包含个人客户、企业客户、贷款申请单、授信账户、跨境交易；个人客户持有银行账户，客户发起贷款申请与交易；' +
      '当单笔跨境交易金额大于 50000 且客户风险等级为高时，自动标记为可疑交易并触发人工复核预警。'
  },
  {
    label: '电商订单',
    industry: '电商交易',
    text: '包含买家、卖家、商品、订单、支付单、物流单；买家下单购买商品，订单关联支付与物流；' +
      '订单金额必须大于 0，已支付订单才能发货，超时未支付自动关闭订单。'
  },
  {
    label: '设备运维',
    industry: '设备运维',
    text: '包含设备、厂区、传感器、告警、维修工单；设备归属厂区，传感器采集设备指标；' +
      '当温度连续 3 次超过阈值时生成高温告警并自动创建维修工单。'
  }
]

const mode = ref('ai')
const busy = ref(false)
const error = ref('')
const form = reactive({
  spaceId: (spaces.value[0] || {}).id || 0,
  name: '',
  namespace: '',
  scope: 'domain',
  comment: '',
  industry: '',
  text: '',
  format: 'ttl',
  payload: ''
})

const modeLabel = computed(() => (modes.find(m => m.key === mode.value) || {}).title || '')

const slug = (s) => String(s || '')
  .toLowerCase()
  .replace(/[^a-z0-9\u4e00-\u9fa5]+/g, '_')
  .replace(/[\u4e00-\u9fa5]/g, '')
  .replace(/^_+|_+$/g, '')
  .slice(0, 40)

function syncNamespace() {
  if (!form.name) return
  const s = slug(form.name)
  form.namespace = s ? 'onto:' + s : 'onto:onto_' + Date.now().toString().slice(-6)
}

const canSubmit = computed(() => {
  if (!form.name || !form.spaceId) return false
  if (mode.value === 'ai') return !!form.text
  if (mode.value === 'import') return !!form.payload.trim()
  return true
})

function useTemplate(t) {
  form.industry = t.industry
  form.text = t.text
  if (!form.name) {
    form.name = t.industry + '本体'
    syncNamespace()
  }
}

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const created = await createOnto({
      name: form.name,
      space_id: form.spaceId,
      scope: form.scope,
      namespace: form.namespace || 'onto:' + slug(form.name),
      authority: form.scope === 'domain' ? 'high' : 'normal',
      comment: form.comment
    })
    const id = (created && (created.id || (created.ontology && created.ontology.id))) || 0
    if (mode.value === 'import' && id) {
      await importOnto(id, form.payload, form.format)
      emit('created', { id, imported: true })
      return
    }
    if (mode.value === 'ai' && id) {
      try {
        sessionStorage.setItem('onto_ai_seed_' + id, JSON.stringify({ industry: form.industry, text: form.text }))
      } catch { /* 忽略存储失败 */ }
      emit('created', { id, ai: true })
      return
    }
    emit('created', { id })
  } catch (e) {
    error.value = e.message || '创建失败'
    toast(error.value, 'err')
  } finally {
    busy.value = false
  }
}
</script>
