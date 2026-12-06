<template>
  <div class="ma-page">
    <div class="page-header">
      <div>
        <div class="page-title">模型管理</div>
        <div class="page-subtitle">模型注册（厂商 / 接口格式 / Base URL / API Key）/ 上下架 / 删除（仅管理员可见）</div>
      </div>
      <div class="page-actions"><button class="btn btn-primary" @click="openCreate">＋ 注册模型</button></div>
    </div>
    <div class="filter-bar">
      <input class="form-input" v-model="keyword" placeholder="模型名 / 提供方 / 厂商 / 真实名" style="width:200px;" @keyup.enter="resetAndLoad" />
      <select class="form-input filter-select" v-model="fProvider" @change="resetAndLoad"><option value="">提供方：全部</option><option v-for="o in providerOptions" :key="o" :value="o">{{ o }}</option></select>
      <select class="form-input filter-select" v-model="fVendor" @change="resetAndLoad"><option value="">厂商：全部</option><option v-for="o in vendorOptions" :key="o" :value="o">{{ o }}</option></select>
      <select class="form-input filter-select" v-model="fCategory" @change="resetAndLoad"><option value="">类型：全部</option><option v-for="o in categoryOptions" :key="o" :value="o">{{ o }}</option></select>
      <select class="form-input filter-select" v-model="fTier" @change="resetAndLoad"><option value="">等级：全部</option><option v-for="o in TIERS" :key="o" :value="o">{{ o }}</option></select>
      <select class="form-input filter-select" v-model="fStatus" @change="resetAndLoad"><option value="">状态：全部</option><option :value="1">已上架</option><option :value="0">已下架</option></select>
      <button class="btn btn-primary" @click="resetAndLoad">查询</button>
      <button v-if="hasFilter" class="btn btn-secondary" @click="clearFilters">清空筛选</button>
      <div class="spacer"></div><span class="text-sm muted">共 {{ total }} 个模型</span>
    </div>
    <div class="card"><div class="card-body no-pad"><div class="table-wrap">
      <table>
        <thead><tr><th>模型</th><th>厂商</th><th>接入</th><th>类型</th><th>等级</th><th>规格（上下文 / 输出）</th><th>状态</th><th class="text-right">操作</th></tr></thead>
        <tbody>
          <tr v-for="m in list" :key="m.id">
            <td><b>{{ m.name }}</b><div class="text-xs muted">{{ m.provider }}<template v-if="m.realName && m.realName !== m.name"> · 上游 {{ m.realName }}</template></div></td>
            <td>
              <span class="vendor-cell">
                <span class="admin-logo vendor-logo" :class="{ 'vendor-logo-img': vendorLogoImage(vendorOf(m)) }" :style="vendorLogoStyle(vendorOf(m))">
                  <img v-if="vendorLogoImage(vendorOf(m))" :src="vendorLogoImage(vendorOf(m))" />
                  <span v-else v-html="vendorLogoHtml(vendorOf(m))"></span>
                </span>
                <span class="muted">{{ m.vendor || '-' }}</span>
              </span>
            </td>
            <td>
              <div class="cell-stack">
                <span class="tag" :class="fmtCls(m.apiFormat)">{{ m.apiFormat || 'openai' }}</span>
                <span class="mono text-xs cell-url" :title="m.baseUrl">{{ shortUrl(m.baseUrl) }}</span>
              </div>
            </td>
            <td><span class="tag" :class="tagCls(m.category)">{{ m.category }}</span></td>
            <td><span class="tag" :class="tierCls(m.tier)">{{ m.tier || '标准' }}</span></td>
            <td class="mono">{{ specOf(m) }}</td>
            <td>
              <div class="status-cell">
                <label class="switch" :title="m.status === 1 ? '点击下架' : '点击上架'">
                  <input type="checkbox" :checked="m.status === 1" @change="toggle(m)" />
                  <span class="switch-slider"></span>
                </label>
                <span class="status-text" :class="{ off: m.status !== 1 }">{{ m.status === 1 ? '已上架' : '已下架' }}</span>
                <span v-if="keyMissing(m)" class="warn-key" title="未配置上游 API Key，转发时会鉴权失败">⚠ 未配密钥</span>
              </div>
            </td>
            <td class="text-right" style="white-space:nowrap;">
              <span class="link" style="cursor:pointer;" @click="openDetail(m)">详情</span> |
              <span class="link" style="cursor:pointer;" @click="openEdit(m)">编辑</span> |
              <span class="link" style="cursor:pointer;" @click="cloneModel(m)">克隆</span> |
              <span class="link" style="color:var(--danger); cursor:pointer;" @click="remove(m)">删除</span>
            </td>
          </tr>
          <tr v-if="!list.length"><td colspan="8"><div class="empty" style="padding:48px 0;">暂无数据</div></td></tr>
        </tbody>
      </table>
    </div></div></div>

    <datalist id="format-options">
      <option v-for="f in formatOptions" :key="f" :value="f" />
    </datalist>

    <div class="pagination-bar">
      <span class="text-sm muted">共 {{ total }} 条</span>
      <span class="page-size-wrap">
        <select class="form-input page-size" v-model.number="pageSize" @change="resetAndLoad">
          <option :value="10">10 个/页</option>
          <option :value="20">20 个/页</option>
          <option :value="50">50 个/页</option>
          <option :value="100">100 个/页</option>
        </select>
      </span>
      <button class="page-btn" :disabled="page <= 1" @click="goPage(page - 1)">‹ 上一页</button>
      <span class="page-info">第 <b>{{ page }}</b> / {{ totalPages }} 页</span>
      <button class="page-btn" :disabled="page >= totalPages" @click="goPage(page + 1)">下一页 ›</button>
    </div>

    <div class="modal-mask" :class="{ show: detailOpen }" @click.self="detailOpen = false">
      <div class="modal modal-lg">
        <div class="modal-header">
          <div>
            <div class="modal-title">{{ detailModel.name }}</div>
            <div class="modal-subtitle">{{ detailModel.provider }}<template v-if="detailModel.vendor"> · {{ detailModel.vendor }}</template></div>
          </div>
          <button class="modal-close" @click="detailOpen = false">×</button>
        </div>
        <div class="modal-body">
          <div class="detail-section-title">基础信息</div>
          <div class="detail-grid">
            <div class="detail-item"><span class="detail-k">真实模型名</span><span class="detail-v mono">{{ detailModel.realName || '-' }}</span></div>
            <div class="detail-item"><span class="detail-k">默认接口格式</span><span class="detail-v"><span class="tag" :class="fmtCls(detailModel.apiFormat)">{{ detailModel.apiFormat || 'openai' }}</span></span></div>
            <div class="detail-item"><span class="detail-k">模型类型</span><span class="detail-v"><span class="tag" :class="tagCls(detailModel.category)">{{ detailModel.category || '-' }}</span></span></div>
            <div class="detail-item"><span class="detail-k">模型等级</span><span class="detail-v"><span class="tag" :class="tierCls(detailModel.tier)">{{ detailModel.tier || '标准' }}</span></span></div>
            <div class="detail-item"><span class="detail-k">状态</span><span class="detail-v"><span class="tag" :class="detailModel.status === 1 ? 'tag-success' : ''">{{ detailModel.status === 1 ? '已上架' : '已下架' }}</span></span></div>
            <div class="detail-item"><span class="detail-k">上下文长度</span><span class="detail-v mono">{{ detailModel.contextLen ? detailModel.contextLen.toLocaleString() : '-' }}</span></div>
            <div class="detail-item"><span class="detail-k">最大输出 Token</span><span class="detail-v mono">{{ detailModel.maxTokens ? detailModel.maxTokens.toLocaleString() : '-' }}</span></div>
            <div class="detail-item"><span class="detail-k">Temperature</span><span class="detail-v mono">{{ detailModel.temperature ?? '-' }}</span></div>
            <div class="detail-item"><span class="detail-k">Top P</span><span class="detail-v mono">{{ detailModel.topP ?? '-' }}</span></div>
            <div class="detail-item"><span class="detail-k">Top K</span><span class="detail-v mono">{{ detailModel.topK ?? '-' }}</span></div>
          </div>

          <div class="detail-section-title">接入配置</div>
          <div class="detail-block"><span class="detail-k">Base URL</span><div class="detail-v mono break">{{ detailModel.baseUrl || '-' }}</div></div>
          <div class="detail-block">
            <span class="detail-k">URL Paths</span>
            <div class="path-list">
              <span v-for="(p, i) in detailPaths" :key="i" class="path-chip"><span class="mono">{{ p.path }}</span><em>{{ p.format }}</em></span>
              <span v-if="!detailPaths.length" class="muted text-sm">未配置，按默认 /chat/completions 兜底</span>
            </div>
          </div>
          <div class="detail-block">
            <span class="detail-k">支持协议</span>
            <div class="path-list">
              <span v-for="f in detailFormats" :key="f" class="tag" :class="fmtCls(f)">{{ f }}</span>
              <span v-if="!detailFormats.length" class="muted text-sm">未配置，按默认接口格式兜底</span>
            </div>
          </div>
          <div class="detail-block"><span class="detail-k">API Key</span><div class="detail-v mono">{{ detailModel.apiKey || '（未配置，适配本地模型）' }}</div></div>

          <div class="detail-section-title">请求参数示例</div>
          <div class="detail-samples">
            <div class="sample-tabs">
              <button v-if="detailCanAnthropic" class="sample-tab" :class="{ on: detailProtocol === 'openai' }" @click="detailProtocol = 'openai'">OpenAI</button>
              <button v-if="detailCanAnthropic" class="sample-tab" :class="{ on: detailProtocol === 'anthropic' }" @click="detailProtocol = 'anthropic'">Anthropic</button>
              <button v-for="l in LANGS" :key="l.key" class="sample-tab" :class="{ on: detailLang === l.key }" @click="detailLang = l.key">{{ l.label }}</button>
              <span class="sample-sp"></span>
              <button class="btn btn-secondary btn-sm" @click="copyDetailSample">{{ detailCopied ? '已复制' : '复制代码' }}</button>
            </div>
            <pre class="sample-code">{{ detailSample }}</pre>
            <div class="sample-hint">{{ detailSampleHint }}</div>
          </div>

          <template v-if="detailModel.description">
            <div class="detail-section-title">模型描述</div>
            <div class="detail-text">{{ detailModel.description }}</div>
          </template>
          <template v-if="detailModel.detail">
            <div class="detail-section-title">模型详情</div>
            <div class="detail-text pre">{{ detailModel.detail }}</div>
          </template>

          <div class="detail-section-title">上游连通性测试</div>
          <div class="probe-box">
            <div class="probe-head">
              <button class="btn btn-secondary btn-sm" :disabled="probing" @click="runProbe">
                {{ probing ? '测试中…' : '开始测试' }}
              </button>
              <span class="text-xs muted">按模型类型发送最小请求（聊天 / 向量 / 重排 / 判断），最长等待 25 秒</span>
            </div>
            <div v-if="probe" ref="probeBox" class="probe-result" :class="probe.ok ? 'ok' : 'fail'">
              <div class="probe-line">
                <span class="tag" :class="probe.ok ? 'tag-success' : 'tag-danger'">{{ probe.ok ? '连通正常' : '连通失败' }}</span>
                <span v-if="probe.status" class="text-xs muted">HTTP {{ probe.status }}</span>
                <span class="text-xs muted">{{ probe.latencyMs }} ms</span>
              </div>
              <div class="text-xs mono muted break">{{ probe.url }}</div>
              <div v-if="probe.message" class="probe-msg">{{ probe.message }}</div>
              <div v-if="probe.sample" class="probe-sample">结果片段：{{ probe.sample }}</div>
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="detailOpen = false">关闭</button>
          <button class="btn btn-primary" @click="openEdit(detailModel); detailOpen = false">编辑该模型</button>
        </div>
      </div>
    </div>

    <div class="modal-mask" :class="{ show: open }" @click.self="open = false">
      <div class="modal modal-reg">
        <div class="modal-header">
          <div>
            <div class="modal-title">{{ editId ? '编辑模型' : '注册模型' }}</div>
            <div class="modal-subtitle">{{ editId ? '修改后保存即生效；密钥留空表示保持原值' : '按「转发配置 → 参数展示」顺序填写，带 ? 的标签可悬停查看说明' }}</div>
          </div>
          <button class="modal-close" @click="open = false">×</button>
        </div>
        <div class="modal-body reg-form">
          <section class="reg-sec">
            <div class="reg-sec-title">① 基础信息</div>
            <div class="reg-grid">
              <label class="reg-field">
                <span class="reg-label">模型名称 <i class="required">*</i></span>
                <input class="form-input" v-model="form.name" placeholder="平台对外 ID，如 GLM-4.7" />
              </label>
              <label class="reg-field">
                <span class="reg-label" title="上游厂商真实模型 ID，转发时由网关替换；留空则与模型名称相同">真实模型名称</span>
                <input class="form-input" v-model="form.realName" placeholder="如 gpt-5.2-2026-08-07" />
              </label>
              <label class="reg-field">
                <span class="reg-label" title="可下拉选择已有值，或直接输入新值">提供方</span>
                <ComboInput v-model="form.provider" :options="providerOptions" placeholder="如 智谱 AI / 本地" />
              </label>
              <label class="reg-field">
                <span class="reg-label" title="可下拉选择已有值，或直接输入新增">模型厂商</span>
                <ComboInput v-model="form.vendor" :options="vendorOptions" placeholder="如 智谱 AI / xAI" />
              </label>
              <label class="reg-field">
                <span class="reg-label" title="决定广场分类与示例代码类型（向量 / 重排 / 判断会隐藏采样参数）">模型类型</span>
                <ComboInput v-model="form.category" :options="categoryOptions" placeholder="文本生成 / 多模态 / 向量 Embedding" />
              </label>
              <label class="reg-field">
                <span class="reg-label" title="关联计费单价：旗舰 / 标准 / 免费">模型等级</span>
                <select class="form-input" v-model="form.tier"><option>旗舰</option><option>标准</option><option>免费</option></select>
              </label>
            </div>
          </section>

          <section class="reg-sec">
            <div class="reg-sec-title">② 转发与鉴权</div>
            <div class="reg-grid">
              <label class="reg-field">
                <span class="reg-label" title="路径未单独声明格式时使用的协议；可下拉选择或输入新增">默认格式</span>
                <ComboInput v-model="form.apiFormat" :options="formatOptions" placeholder="openai / anthropic" />
              </label>
              <label class="reg-field">
                <span class="reg-label">Base URL</span>
                <input class="form-input" v-model="form.baseUrl" placeholder="https://open.bigmodel.cn/api/paas/v4" />
              </label>
            </div>
            <div class="reg-field reg-field-wide">
              <span class="reg-label" title="外接模型转发用上游密钥，调用方无需填写">{{ editId ? 'API Key（留空保持原值）' : 'API Key' }}</span>
              <div class="key-wrap">
                <input class="form-input" :type="showKey ? 'text' : 'password'" v-model="form.apiKey" :placeholder="editId ? '留空则不修改' : 'sk-... 本地模型可留空'" autocomplete="new-password" />
                <button type="button" class="key-eye" @click="showKey = !showKey">{{ showKey ? '隐藏' : '显示' }}</button>
              </div>
            </div>
            <div class="reg-field reg-field-wide">
              <span class="reg-label" title="支持的接口路径及各自请求格式；路径格式优先于默认格式">URL Paths</span>
              <div class="preset-row">
                <button v-for="p in PATH_PRESETS" :key="p.label" type="button" class="preset-chip" @click="addPreset(p)">＋ {{ p.label }}</button>
              </div>
              <div class="url-paths">
                <div v-for="(p, i) in urlPaths" :key="i" class="url-path-row">
                  <input class="form-input" v-model="p.path" placeholder="如 /v1/chat/completions" />
                  <input class="form-input format-input" v-model="p.format" list="format-options" placeholder="格式" autocomplete="off" />
                  <button type="button" class="btn btn-secondary btn-sm" @click="urlPaths.splice(i, 1)" :disabled="urlPaths.length <= 1">删除</button>
                </div>
              </div>
            </div>
          </section>

          <section class="reg-sec">
            <div class="reg-sec-title">③ 参数与展示</div>
            <div class="reg-grid">
              <label class="reg-field">
                <span class="reg-label">上下文长度</span>
                <input class="form-input" type="number" v-model="form.contextLen" placeholder="如 128000" />
              </label>
              <label class="reg-field">
                <span class="reg-label" title="调用方未显式传 max_tokens 时由网关注入；文本/多模态默认 12000，Ollama 默认 6000">最大输出 Token</span>
                <input class="form-input" type="number" min="1" step="1000" v-model="form.maxTokens" placeholder="12000" />
              </label>
            </div>
            <div v-if="isGenModel" class="reg-param-row">
              <label class="reg-param"><span>Temperature</span><input class="form-input" type="number" min="0" max="2" step="0.1" v-model="form.temperature" placeholder="0.7" /></label>
              <label class="reg-param"><span>Top P</span><input class="form-input" type="number" min="0" max="1" step="0.01" v-model="form.topP" placeholder="0.9" /></label>
              <label class="reg-param"><span>Top K</span><input class="form-input" type="number" min="0" step="1" v-model="form.topK" placeholder="50" /></label>
            </div>
            <div class="reg-field reg-field-wide">
              <span class="reg-label" title="模型广场卡片摘要，一句话介绍">模型描述</span>
              <input class="form-input" v-model="form.description" placeholder="如 旗舰文本生成模型，兼具多模态视觉理解" />
            </div>
            <div class="reg-field reg-field-wide">
              <span class="reg-label" title="模型广场详情页完整介绍，支持 **加粗**、`代码` 与 - 列表">模型详情</span>
              <textarea class="form-input" v-model="form.detail" rows="4" placeholder="能力、适用场景、限制与计费说明；支持 **加粗**、`代码` 和 - 列表"></textarea>
            </div>
          </section>

          <div v-if="draftProbe" class="draft-probe" :class="draftProbe.ok ? 'ok' : 'fail'">
            <span class="tag" :class="draftProbe.ok ? 'tag-success' : 'tag-danger'">{{ draftProbe.ok ? '连通正常' : '连通失败' }}</span>
            <span v-if="draftProbe.status" class="text-xs muted">HTTP {{ draftProbe.status }}</span>
            <span class="text-xs muted">{{ draftProbe.latencyMs }} ms</span>
            <span class="draft-probe-url mono">{{ draftProbe.url }}</span>
            <span v-if="draftProbe.message" class="draft-probe-msg">{{ draftProbe.message }}</span>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary left" :disabled="draftProbing" @click="probeDraft">{{ draftProbing ? '测试中…' : '测试连通性' }}</button>
          <button class="btn btn-secondary" @click="open = false">取消</button>
          <button class="btn btn-primary" @click="submit">{{ editId ? '保存' : '注册' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import { api } from '../api'
import ComboInput from '../components/ComboInput.vue'
import { vendorLogoStyle, vendorLogoHtml, vendorLogoImage } from '../utils/vendorLogos'
import { buildSample, sampleHint, LANGS, modelKind, parsePaths, hasAnthropic } from '../utils/samples'
const list = ref([]); const total = ref(0); const keyword = ref(''); const open = ref(false); const editId = ref(null)
/* 下拉筛选 */
const fProvider = ref(''); const fVendor = ref(''); const fCategory = ref(''); const fTier = ref(''); const fStatus = ref('')
/* 分页 */
const page = ref(1); const pageSize = ref(10)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))
const hasFilter = computed(() => !!(keyword.value || fProvider.value || fVendor.value || fCategory.value || fTier.value || fStatus.value !== ''))
const providers = ['智谱 AI', 'DeepSeek', 'OpenAI', 'Anthropic', 'Google', '阿里云', '月之暗面', 'MiniMax', 'OpenRouter', '本地 Ollama', '本地 MLX', '本地 oMLX', '本地']
const vendors = ['智谱 AI', 'DeepSeek', 'OpenAI', 'Anthropic', 'Google', '阿里云', '月之暗面', 'MiniMax', 'xAI Grok', 'Qwen', 'Mistral AI', 'Ant Digital', 'inclusionAI', 'ByteDance Seed', 'Upstage', 'Xiaomi', 'Thinking Machines', 'RadixArk', 'Perplexity', 'Baseten', 'HeyGen', 'Ollama', 'MLX', 'oMLX', 'GenAI Studio', '本地', '其他']
const BASE_FORMATS = ['openai', 'anthropic', 'claude', 'gemini', 'other']
const CATEGORIES = ['文本生成', '多模态', '向量 Embedding', '排序 Reranker', '判断 Judge', '语音', '视频', '图片', 'OCR', '代码', '其他']
const TIERS = ['旗舰', '标准', '免费']
/* URL Paths 一键预设 */
const PATH_PRESETS = [
  { label: 'OpenAI 标准', path: '/v1/chat/completions', format: 'openai' },
  { label: '兼容 /chat/completions', path: '/chat/completions', format: 'openai' },
  { label: 'Claude 双协议', path: '/v1/messages', format: 'anthropic' },
  { label: 'Embedding', path: '/v1/embeddings', format: 'openai' },
  { label: 'Rerank', path: '/v1/rerank', format: 'openai' },
  { label: '判断 SystemOne', path: '/v1/systemone', format: 'openai' }
]

/* 动态合并：预设选项 + 模型列表里已使用的值（用户历史新增自动进入下拉） */
const providerOptions = computed(() => [...new Set([...providers, ...list.value.map(m => m.provider).filter(Boolean)])])
const vendorOptions = computed(() => [...new Set([...vendors, ...list.value.map(m => m.vendor).filter(Boolean)])])
const categoryOptions = computed(() => [...new Set([...CATEGORIES, ...list.value.map(m => m.category).filter(Boolean)])])
const formatOptions = computed(() => {
  const used = []
  for (const m of list.value) {
    if (m.apiFormat) used.push(m.apiFormat)
    try { for (const p of JSON.parse(m.urlPaths || '[]')) if (p.format) used.push(p.format) } catch (e) { /* 忽略 */ }
  }
  return [...new Set([...BASE_FORMATS, ...used])]
})
const DEFAULT_MAX_TOKENS = 12000
const OLLAMA_MAX_TOKENS = 6000
const emptyForm = () => ({ name: '', realName: '', provider: '', vendor: '智谱 AI', apiFormat: 'openai', baseUrl: '', apiKey: '', category: '文本生成', tier: '标准', contextLen: 128000, maxTokens: DEFAULT_MAX_TOKENS, topP: 0.9, topK: 50, temperature: 0.7, description: '', detail: '' })
const form = ref(emptyForm())
const urlPaths = ref([{ path: '/v1/chat/completions', format: 'openai' }])
const showKey = ref(false)
/* 表单内测活 */
const draftProbing = ref(false); const draftProbe = ref(null)
/* 向量 / 重排 / 判断模型不需要采样参数与最大输出 */
const isGenModel = computed(() => modelKind(form.value) === 'chat')

/* 详情弹窗 + 连通性测试 */
const detailOpen = ref(false); const detailModel = ref({}); const probe = ref(null); const probing = ref(false)
const probeBox = ref(null)
const detailPaths = computed(() => parsePaths(detailModel.value))
const detailFormats = computed(() => {
  const set = new Set()
  for (const p of detailPaths.value) if (p.format) set.add(p.format)
  if (!set.size && detailModel.value.apiFormat) set.add(detailModel.value.apiFormat)
  return [...set]
})
/* 请求示例：按模型类型 + 协议 + 语言生成 */
const routerBase = import.meta.env.VITE_ROUTER_BASE || 'http://127.0.0.1:38100'
const detailLang = ref('curl')
const detailProtocol = ref('openai')
const detailCopied = ref(false)
const detailCanAnthropic = computed(() => modelKind(detailModel.value) === 'chat' && hasAnthropic(detailPaths.value))
const detailSample = computed(() => buildSample({
  model: detailModel.value.name || 'your-model',
  base: routerBase,
  kind: modelKind(detailModel.value),
  paths: detailPaths.value,
  protocol: detailProtocol.value,
  lang: detailLang.value
}))
const detailSampleHint = computed(() => sampleHint(modelKind(detailModel.value), detailProtocol.value))
async function copyDetailSample() {
  try {
    await navigator.clipboard.writeText(detailSample.value)
    detailCopied.value = true
    setTimeout(() => { detailCopied.value = false }, 1500)
  } catch (e) { /* 剪贴板不可用时手动选择 */ }
}
function openDetail(m) {
  detailModel.value = m
  probe.value = null
  detailLang.value = 'curl'
  detailProtocol.value = 'openai'
  detailCopied.value = false
  detailOpen.value = true
}
async function runProbe() {
  if (probing.value || !detailModel.value.id) return
  probing.value = true
  probe.value = null
  try {
    const res = await api('/api/models/' + detailModel.value.id + '/probe', { method: 'POST' })
    if (res.code === 0) probe.value = res.data
    else probe.value = { ok: false, message: res.message || '测试失败' }
  } catch (e) {
    probe.value = { ok: false, message: '请求失败：' + (e.message || e) }
  } finally {
    probing.value = false
    nextTick(() => probeBox.value?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }))
  }
}

function looksLikeOllama() {
  const src = [form.value.provider, form.value.vendor, form.value.apiFormat, form.value.baseUrl].join(' ')
  return /ollama|11434/i.test(src)
}
// 只在用户尚未自定义输出上限时切换默认值，避免覆盖手工输入
watch(
  () => [form.value.provider, form.value.vendor, form.value.apiFormat, form.value.baseUrl],
  () => {
    const target = looksLikeOllama() ? OLLAMA_MAX_TOKENS : DEFAULT_MAX_TOKENS
    const previous = target === OLLAMA_MAX_TOKENS ? DEFAULT_MAX_TOKENS : OLLAMA_MAX_TOKENS
    if (!form.value.maxTokens || form.value.maxTokens === previous) form.value.maxTokens = target
  }
)

function parseUrlPaths(json) {
  const paths = parsePaths({ urlPaths: json })
  return paths.length ? paths : [{ path: '/v1/chat/completions', format: 'openai' }]
}
/** 追加预设路径（已存在则忽略） */
function addPreset(p) {
  if (!urlPaths.value.some(x => x.path === p.path)) urlPaths.value.push({ path: p.path, format: p.format })
}
/** 序列化表单：过滤空路径，空真实名回落为模型名 */
function draftBody() {
  const num = v => (v === '' || v === null || v === undefined ? null : Number(v))
  const paths = urlPaths.value.filter(p => p.path && p.path.trim())
  return {
    ...form.value,
    id: editId.value || null,
    realName: (form.value.realName || '').trim() || form.value.name,
    urlPaths: JSON.stringify(paths.map(p => ({ path: p.path.trim(), format: p.format }))),
    contextLen: num(form.value.contextLen),
    maxTokens: num(form.value.maxTokens),
    topP: num(form.value.topP),
    topK: num(form.value.topK),
    temperature: num(form.value.temperature)
  }
}
/** 表单内测活：不必先保存，直接按当前填写内容探测上游 */
async function probeDraft() {
  if (draftProbing.value) return
  if (!form.value.baseUrl) { draftProbe.value = { ok: false, message: '请先填写 Base URL' }; return }
  draftProbing.value = true
  draftProbe.value = null
  try {
    const res = await api('/api/models/probe', { method: 'POST', body: JSON.stringify(draftBody()) })
    draftProbe.value = res.code === 0 ? res.data : { ok: false, message: res.message || '测试失败' }
  } catch (e) {
    draftProbe.value = { ok: false, message: '请求失败：' + (e.message || e) }
  } finally {
    draftProbing.value = false
  }
}

onMounted(load)
async function load() {
  const p = new URLSearchParams()
  if (keyword.value) p.set('keyword', keyword.value)
  if (fProvider.value) p.set('provider', fProvider.value)
  if (fVendor.value) p.set('vendor', fVendor.value)
  if (fCategory.value) p.set('category', fCategory.value)
  if (fTier.value) p.set('tier', fTier.value)
  if (fStatus.value !== '') p.set('status', fStatus.value)
  p.set('page', page.value); p.set('size', pageSize.value)
  const res = await api('/api/models?' + p.toString())
  if (res.code === 0) {
    list.value = res.data.list || []; total.value = res.data.total || 0
    // 数据被删导致当前页超界时回退一页
    if (!list.value.length && page.value > 1) { page.value--; return load() }
  }
}
/** 下拉/查询/页大小变化：回到第 1 页再加载 */
function resetAndLoad() { page.value = 1; load() }
function goPage(p) { if (p < 1 || p > totalPages.value) return; page.value = p; load() }
function clearFilters() {
  keyword.value = ''; fProvider.value = ''; fVendor.value = ''; fCategory.value = ''; fTier.value = ''; fStatus.value = ''
  resetAndLoad()
}
function openCreate() {
  editId.value = null; form.value = emptyForm()
  urlPaths.value = [{ path: '/v1/chat/completions', format: 'openai' }]
  showKey.value = false; draftProbe.value = null
  open.value = true
}
function openEdit(m) {
  editId.value = m.id
  form.value = { name: m.name || '', realName: m.realName || '', provider: m.provider || '', vendor: m.vendor || '其他', apiFormat: m.apiFormat || 'openai', baseUrl: m.baseUrl || '', apiKey: '', category: m.category || '文本生成', tier: m.tier || '标准', contextLen: m.contextLen ?? '', maxTokens: m.maxTokens ?? DEFAULT_MAX_TOKENS, topP: m.topP ?? 0.9, topK: m.topK ?? 50, temperature: m.temperature ?? 0.7, description: m.description || '', detail: m.detail || '' }
  urlPaths.value = parseUrlPaths(m.urlPaths)
  showKey.value = false; draftProbe.value = null
  open.value = true
}
/** 克隆：带出除模型名 / 真实名 / 密钥外的全部配置，便于同厂商批量录入 */
function cloneModel(m) {
  editId.value = null
  form.value = {
    name: '', realName: '',
    provider: m.provider || '', vendor: m.vendor || '其他', apiFormat: m.apiFormat || 'openai',
    baseUrl: m.baseUrl || '', apiKey: '', category: m.category || '文本生成', tier: m.tier || '标准',
    contextLen: m.contextLen ?? '', maxTokens: m.maxTokens ?? DEFAULT_MAX_TOKENS,
    topP: m.topP ?? 0.9, topK: m.topK ?? 50, temperature: m.temperature ?? 0.7,
    description: '', detail: ''
  }
  urlPaths.value = parseUrlPaths(m.urlPaths).map(p => ({ ...p }))
  showKey.value = false; draftProbe.value = null
  open.value = true
}
async function submit() {
  if (!form.value.name) { alert('模型名称不能为空'); return }
  const body = draftBody()
  const res = editId.value
    ? await api('/api/models/' + editId.value, { method: 'PUT', body: JSON.stringify(body) })
    : await api('/api/models', { method: 'POST', body: JSON.stringify(body) })
  if (res.code === 0) { open.value = false; editId.value = null; load() } else alert(res.message || '保存失败')
}
async function toggle(m) {
  await api('/api/models/' + m.id, { method: 'PUT', body: JSON.stringify({ status: m.status === 1 ? 0 : 1 }) })
  load()
}
async function remove(m) {
  if (!confirm('确认删除模型「' + m.name + '」？')) return
  await api('/api/models/' + m.id, { method: 'DELETE' }); load()
}
function vendorOf(m) { return m?.vendor || m?.provider || m?.name || '' }
function isLocalModel(m) { return !m ? false : /本地/i.test(m.provider || '') }
/** 云端模型未配密钥时提示，本地模型无需密钥 */
function keyMissing(m) { return !m?.apiKey && !isLocalModel(m) }
function specOf(m) {
  const k = n => (n ? (n >= 1000 ? `${Math.round(n / 1000)}K` : String(n)) : '—')
  return `${k(m?.contextLen)} / ${k(m?.maxTokens)}`
}
function tagCls(c) {
  if (!c) return ''
  if (c.includes('向量') || c.toLowerCase().includes('embedding')) return 'tag-accent'
  if (c.includes('多模态') || c.includes('语音') || c.includes('OCR')) return 'tag-warning'
  if (c.includes('排序') || c.toLowerCase().includes('rerank')) return 'tag-danger'
  if (c.includes('判断') || c.toLowerCase().includes('judge')) return 'tag-accent'
  return ''
}
function tierCls(t) { return t === '旗舰' ? 'tag-danger' : t === '免费' ? 'tag-success' : '' }
function fmtCls(f) { return f === 'claude' || f === 'anthropic' ? 'tag-warning' : f === 'gemini' ? 'tag-accent' : f === 'other' ? '' : 'tag-success' }
function shortUrl(u) { if (!u) return '-'; return u.length > 34 ? u.slice(0, 34) + '…' : u }
</script>

<style>
/* 定高模式：页面铺满内容区，只有表格列表滚动 */
#subapp-container.fill-page .subapp-root.content {
  height: 100%; min-height: 0; overflow: hidden;
  display: flex; flex-direction: column;
}
#subapp-container.fill-page .ma-page {
  display: flex; flex-direction: column;
  flex: 1; height: 100%; min-height: 0;
}
#subapp-container.fill-page .ma-page .page-header,
#subapp-container.fill-page .ma-page .filter-bar,
#subapp-container.fill-page .ma-page .pagination-bar { flex-shrink: 0; }
#subapp-container.fill-page .ma-page .filter-bar {
  flex-wrap: nowrap; overflow-x: auto; overflow-y: hidden;
}
#subapp-container.fill-page .ma-page .filter-bar > * { flex-shrink: 0; }
#subapp-container.fill-page .ma-page .card {
  display: flex; flex-direction: column;
  flex: 1; min-height: 0; overflow: hidden;
}
#subapp-container.fill-page .ma-page .card-body.no-pad {
  display: flex; flex: 1; min-height: 0; overflow: hidden;
}
#subapp-container.fill-page .ma-page .table-wrap {
  flex: 1; min-height: 0; overflow: auto; scrollbar-gutter: stable;
}
#subapp-container.fill-page .ma-page thead th {
  position: sticky; top: 0; z-index: 1; background: #fff;
}
/* 厂商列 Logo（与模型广场一致） */
.vendor-cell { display: inline-flex; align-items: center; gap: 6px; }
/* 文字型 logo 按内容自适应宽度，避免 oMLX / 本地 等 4 字符标签被裁切 */
.admin-logo.vendor-logo { min-width: 22px; height: 22px; padding: 0 3px; border-radius: 5px; flex-shrink: 0; }
.admin-logo.vendor-logo-img { width: auto; min-width: 30px; max-width: 64px; padding: 1px 3px; }
.admin-logo .vendor-logo-text { font-size: 9px; font-weight: 700; letter-spacing: -.3px; white-space: nowrap; }
.vendor-logo { display: flex; align-items: center; justify-content: center; overflow: hidden; }
.vendor-logo svg, .vendor-logo img { width: 100%; height: 100%; display: block; }
.vendor-logo img { object-fit: contain; }
/* 接入列：格式标签 + 地址两行 */
.cell-stack { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; }
.cell-url { max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
/* 状态列 */
.status-cell { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.status-text { font-size: 12px; color: var(--text-secondary); }
.status-text.off { color: var(--text-quaternary); }
.warn-key { font-size: 11px; color: #b45309; background: #fffbeb; border-radius: 5px; padding: 1px 5px; white-space: nowrap; }
/* 筛选下拉 */
.filter-select { width: 130px; flex-shrink: 0; }
/* 分页条 */
.pagination-bar {
  display: flex; align-items: center; gap: 14px; margin-top: 12px;
  justify-content: flex-end;
}
.pagination-bar .page-size { width: 92px; padding: 4px 8px; font-size: 13px; }
.page-btn {
  height: 28px; padding: 0 12px; border: 1px solid var(--border); border-radius: 6px;
  background: #fff; font-size: 13px; color: var(--text-secondary); cursor: pointer; transition: all .15s;
}
.page-btn:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); }
.page-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.page-info { font-size: 13px; color: var(--text-secondary); }
.page-info b { color: var(--accent); }
</style>

<style scoped>
/* 注册 / 编辑模型弹窗：三分区双列紧凑布局 */
.modal-reg { max-width: 760px; }
.reg-sec { padding-top: 2px; margin-bottom: 18px; }
.reg-sec:last-of-type { margin-bottom: 6px; }
.reg-sec-title {
  font-size: 12.5px; font-weight: 600; color: var(--text-primary);
  padding-bottom: 8px; margin-bottom: 12px; border-bottom: 1px dashed var(--border-light);
}
.reg-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 16px; }
.reg-field { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.reg-field-wide { margin-top: 12px; }
.reg-label { font-size: 12.5px; color: var(--text-secondary); font-weight: 500; }
.reg-label[title] { cursor: help; }
.required { color: var(--danger); font-style: normal; }
.reg-field .form-input, .reg-field :deep(.combo) { width: 100%; }
.key-wrap { display: flex; gap: 8px; align-items: center; }
.key-wrap .form-input { flex: 1; min-width: 0; }
.key-eye {
  flex-shrink: 0; height: 32px; padding: 0 12px; border: 1px solid var(--border);
  border-radius: var(--radius-sm); background: #fff; color: var(--text-secondary);
  font-size: 12px; cursor: pointer;
}
.key-eye:hover { border-color: var(--accent); color: var(--accent); }
/* URL Paths 动态行：路径占满剩余宽度，格式固定 120px（避免被 .reg-field .form-input 的 100% 抢走） */
.url-paths { display: flex; flex-direction: column; gap: 8px; }
.url-path-row { display: flex; gap: 8px; align-items: center; }
.reg-field .url-path-row .form-input { flex: 1 1 0; min-width: 0; width: auto; }
.reg-field .url-path-row .format-input { flex: 0 0 120px; width: 120px; }
.url-path-row .btn { flex: 0 0 auto; }
.reg-field .url-path-row .form-input:focus { box-shadow: 0 0 0 3px var(--accent-soft); }
.preset-row { display: flex; flex-wrap: wrap; gap: 6px; }
.preset-chip {
  padding: 4px 9px; border: 1px dashed var(--border); border-radius: 999px;
  background: #fafbfc; color: var(--text-secondary); font-size: 11.5px; cursor: pointer;
}
.preset-chip:hover { border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }
.reg-param-row { display: flex; gap: 14px; margin-top: 12px; flex-wrap: wrap; }
.reg-param { display: flex; flex-direction: column; gap: 5px; width: 150px; }
.reg-param span { font-size: 12px; color: var(--text-secondary); }
.reg-field textarea.form-input { min-height: 92px; resize: vertical; }
/* 表单内测活结果 */
.draft-probe {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  margin-top: 6px; padding: 9px 12px; border-radius: 8px; font-size: 12px;
}
.draft-probe.ok { background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.25); }
.draft-probe.fail { background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.25); }
.draft-probe-url { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-muted); }
.draft-probe-msg { color: var(--text-primary); }

/* 模型详情弹窗 */
.text-xs { font-size: 12px; }
.detail-section-title {
  font-size: 13px; font-weight: 600; color: var(--text-primary);
  margin: 18px 0 10px; padding-bottom: 6px; border-bottom: 1px solid var(--border);
}
.detail-section-title:first-child { margin-top: 0; }
.detail-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 18px; }
.detail-item { display: flex; align-items: center; gap: 8px; font-size: 13px; min-width: 0; }
.detail-item .detail-k { width: 96px; flex-shrink: 0; }
.detail-k { color: var(--text-secondary); font-size: 12.5px; }
.detail-v { color: var(--text-primary); }
.detail-block { margin-bottom: 10px; font-size: 13px; }
.detail-block .detail-k { display: block; margin-bottom: 4px; }
.break { word-break: break-all; }
.path-list { display: flex; flex-wrap: wrap; gap: 8px; }
.path-chip {
  display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px;
  border: 1px solid var(--border); border-radius: 6px; background: var(--bg-soft); font-size: 12.5px;
}
.path-chip em { font-style: normal; font-size: 11px; color: var(--accent); }
/* 请求参数示例 */
.detail-samples { display: flex; flex-direction: column; gap: 8px; margin-bottom: 12px; }
.sample-tabs { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.sample-tab {
  padding: 4px 10px; font-size: 12px; border-radius: 999px; cursor: pointer;
  border: 1px solid var(--border); background: #fff; color: var(--text-secondary);
}
.sample-tab:hover { border-color: var(--accent); color: var(--accent); }
.sample-tab.on { background: var(--accent-soft, #eef1fe); border-color: var(--accent); color: var(--accent); font-weight: 600; }
.sample-sp { flex: 1; }
.sample-code {
  margin: 0; padding: 10px 12px; border-radius: 8px; max-height: 280px; overflow: auto;
  background: #0f172a; color: #e2e8f0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11.5px; line-height: 1.65; white-space: pre; tab-size: 2;
}
.sample-hint { font-size: 11.5px; color: var(--text-muted, #6b7280); line-height: 1.6; }
.detail-text { font-size: 13px; line-height: 1.7; color: var(--text-secondary); }
.detail-text.pre { white-space: pre-wrap; }
.probe-box { border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; background: var(--bg-soft); }
.probe-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.probe-result {
  margin-top: 12px; padding: 10px 12px; border-radius: 8px;
  display: flex; flex-direction: column; gap: 6px; font-size: 13px;
}
.probe-result.ok { background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.25); }
.probe-result.fail { background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.25); }
.probe-line { display: flex; align-items: center; gap: 10px; }
.probe-msg { color: var(--text-primary); }
.probe-sample { color: var(--text-secondary); font-size: 12.5px; line-height: 1.6; }
@media (max-width: 640px) {
  .detail-grid { grid-template-columns: 1fr; }
  .reg-grid { grid-template-columns: 1fr; }
}
</style>
