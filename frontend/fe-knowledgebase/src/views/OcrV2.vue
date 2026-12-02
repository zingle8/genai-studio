<template>
  <div class="v2-page">
    <div class="page-header v2-header">
      <div>
        <div class="page-title v2-title">TextLens · OCR 工作台 <span class="v2-new">新版</span></div>
        <div class="page-subtitle">图像 → 文本 · 框选联动 · 置信度校对 · 版面还原（py-genai-ocr）</div>
      </div>
      <div class="page-actions v2-actions">
        <span class="v2-mini-label">引擎</span>
        <select class="form-select v2-engine" v-model="engine">
          <option value="auto">自动探测</option>
          <option v-for="e in engines" :key="e" :value="'ollama:' + e">{{ e }}</option>
          <option value="tesseract">Tesseract</option>
        </select>
        <select class="form-select v2-lang" v-model="language">
          <option>中英混合</option>
          <option>简体中文</option>
          <option>English</option>
        </select>
        <input ref="fileInput" type="file" accept="image/*" class="v2-hidden-file" @change="onFilePicked" />
        <button class="btn btn-secondary btn-sm" :disabled="running" @click="pickFile">＋ 导入文件</button>
        <button class="btn v2-run" :disabled="running" @click="pickFile">
          <span v-if="running" class="v2-spin"></span>{{ running ? '识别中…' : '开始识别' }}
        </button>
      </div>
    </div>

    <div v-if="error" class="v2-error">
      <span>{{ error }}</span>
      <button class="v2-x" @click="error = ''">×</button>
    </div>

    <!-- 模式切换：识别工作台 / API 模式 -->
    <div class="v2-modeswitch">
      <button class="v2-ms-btn" :class="{ on: view === 'work' }" @click="view = 'work'">识别工作台</button>
      <button class="v2-ms-btn" :class="{ on: view === 'api' }" @click="view = 'api'">API 模式</button>
      <span class="v2-grow"></span>
      <span class="v2-faint" v-if="view === 'api'">直接调用 py-genai-ocr 接口，查看真实返回 JSON</span>
    </div>

    <div v-if="view === 'work'" class="v2-shell">
      <!-- ===== 左栏：功能标签 / 任务队列 / 识别设置 ===== -->
      <aside class="v2-col v2-left">
        <div class="v2-sec-title">功能标签</div>
        <div class="v2-mode-list">
          <div v-for="m in modes" :key="m.key" class="v2-mode"
               :class="{ on: mode === m.key }" @click="chooseMode(m)">
            <div class="v2-mode-icon">{{ m.icon }}</div>
            <div class="v2-mode-txt"><b>{{ m.name }}</b><small>{{ m.desc }}</small></div>
          </div>
        </div>

        <div class="v2-sec-head">任务队列 <span class="v2-count">{{ tasks.length }} 项</span></div>
        <div class="v2-search-row">
          <input class="form-input v2-search" v-model="q" placeholder="搜索文件名 / 识别文本"
                 @keyup.enter="loadTasks" />
          <select class="form-select v2-status-sel" v-model="statusFilter">
            <option value="">全部</option>
            <option value="done">完成</option>
            <option value="running">识别中</option>
            <option value="failed">失败</option>
            <option value="pending">待处理</option>
            <option value="reviewed">已复核</option>
          </select>
        </div>
        <div class="v2-task-list">
          <div v-if="loading" class="v2-loading">任务加载中…</div>
          <template v-else>
            <div v-for="t in tasks" :key="t.id" class="v2-task"
                 :class="{ on: current && current.id === t.id }" @click="selectTask(t.id)">
              <div class="v2-task-main">
                <div class="v2-task-name" :title="t.name">{{ t.name }}</div>
                <div class="v2-task-sub">{{ formatSize(t.size) }} · {{ t.engine }} · {{ t.cost_ms || 0 }}ms</div>
              </div>
              <span class="v2-chip" :class="chipClass(t.status)">{{ statusText(t.status) }}</span>
            </div>
            <div v-if="!tasks.length" class="v2-empty-mini">
              暂无任务<small>上传图片后自动生成</small>
            </div>
          </template>
        </div>

        <div class="v2-sec-head">识别设置</div>
        <div class="v2-settings">
          <label class="v2-field">
            <span>排版解析方案</span>
            <select class="form-select v2-sel" v-model="scheme">
              <option value="multi">多栏 · 按自然段换行</option>
              <option value="code">单栏 · 保留缩进</option>
              <option value="raw">不做处理（原始输出）</option>
            </select>
          </label>
          <label class="v2-field">
            <span>限制图像边长 <b>{{ maxSide }} px</b></span>
            <input type="range" min="1600" max="8000" step="200" v-model.number="maxSide" />
          </label>
          <div class="v2-switch-row">
            <span>自动纠正文本方向</span>
            <label class="switch"><input type="checkbox" v-model="sw.rotate" /><span class="switch-slider"></span></label>
          </div>
          <div class="v2-switch-row">
            <span>表格识别 → Excel</span>
            <label class="switch"><input type="checkbox" v-model="sw.table" /><span class="switch-slider"></span></label>
          </div>
          <div class="v2-switch-row">
            <span>公式识别 → LaTeX</span>
            <label class="switch"><input type="checkbox" v-model="sw.formula" /><span class="switch-slider"></span></label>
          </div>
          <div class="v2-switch-row">
            <span>忽略区域（页眉页脚）</span>
            <label class="switch"><input type="checkbox" v-model="sw.ignore" /><span class="switch-slider"></span></label>
          </div>
          <label class="v2-field">
            <span>识别提示词（OCR Prompt）</span>
            <textarea class="form-textarea v2-prompt" v-model="prompt" rows="3"></textarea>
          </label>
          <div class="v2-btns">
            <button class="btn btn-ghost btn-sm" :disabled="!current" @click="markReviewed">标记复核完成</button>
            <button class="btn btn-ghost btn-sm" :disabled="!current" @click="removeTask">删除任务</button>
          </div>
        </div>
      </aside>

      <!-- ===== 中栏：SVG 纸面 + bbox 叠加 + 三 Tab ===== -->
      <section class="v2-col v2-center">
        <div class="v2-tabs">
          <button v-for="t in mainTabs" :key="t.key" class="v2-tab"
                  :class="{ on: mTab === t.key }" @click="mTab = t.key">{{ t.label }}</button>
          <span class="v2-grow"></span>
          <span class="v2-runstate">
            {{ running ? '版面分析 + 文字识别 ' + Math.round(progress) + '%' :
               (current ? '就绪 · ' + current.engine : '就绪 · 离线引擎') }}
          </span>
        </div>

        <!-- Tab 1：识别结果叠加 -->
        <div v-if="mTab === 'overlay'" class="v2-overlay">
          <div class="v2-stage-toolbar">
            <div class="v2-float">
              <span class="v2-faint">当前文档</span>
              <b>{{ current ? current.name : '未选择任务' }}</b>
              <span class="v2-chip gray">1 / 1 页</span>
            </div>
            <span class="v2-grow"></span>
            <div class="v2-float v2-gap">
              <button class="btn btn-ghost btn-sm v2-icon" title="缩小" @click="zoomOut">−</button>
              <span class="v2-zoomval">{{ Math.round(zoom * 100) }}%</span>
              <button class="btn btn-ghost btn-sm v2-icon" title="放大" @click="zoomIn">＋</button>
              <button class="btn btn-ghost btn-sm" @click="zoomFit">适应</button>
              <button class="btn btn-ghost btn-sm" @click="showBoxes = !showBoxes">
                {{ showBoxes ? '隐藏识别框' : '显示识别框' }}
              </button>
            </div>
          </div>
          <div class="v2-stage">
            <template v-if="current && blocks.length">
              <div class="v2-paper" :style="{ transform: 'scale(' + zoom + ')' }">
                <svg viewBox="0 0 560 740" class="v2-svg">
                  <rect x="0" y="0" width="560" height="740" fill="#fff" />
                  <rect x="40" y="24" width="480" height="692" fill="#fff" stroke="#e6eaf0" />
                  <line x1="70" y1="126" x2="490" y2="126" stroke="#e8edf4" stroke-width="1" />
                  <line x1="70" y1="410" x2="490" y2="410" stroke="#dfe6ef" stroke-width="1" />
                  <image v-if="imageUrl" :href="imageUrl" x="40" y="24" width="480" height="692"
                         preserveAspectRatio="xMidYMid meet" opacity="0.16" />
                  <text v-for="b in blocks" :key="'t-' + b.id" class="v2-txt"
                        :x="b.x + 4" :y="b.y + b.h * 0.72" :font-size="b.size"
                        :font-weight="b.bold ? 700 : 400"
                        :font-family="b.mono ? 'ui-monospace,Menlo,monospace' : ''">{{ b.text }}</text>
                  <g v-if="sw.ignore">
                    <rect class="v2-ignore" x="64" y="674" width="432" height="30" rx="3" />
                    <text x="70" y="664" font-size="10" fill="#dc2626">忽略区域 · 页脚水印（识别时自动剔除）</text>
                  </g>
                  <template v-if="showBoxes">
                    <g v-for="b in blocks" :key="'b-' + b.id" class="v2-boxg"
                       :class="{ on: selectedId === b.id }" @click="selectBlock(b.id)">
                      <rect class="v2-box" :x="b.x" :y="b.y" :width="b.w" :height="b.h" rx="3" />
                      <rect class="v2-tag" :x="b.x - 1" :y="b.y - 13" width="17" height="13" rx="2" />
                      <text class="v2-tag-t" :x="b.x + 2" :y="b.y - 3">{{ b.id }}</text>
                    </g>
                  </template>
                </svg>
              </div>
            </template>
            <div v-else class="v2-stage-empty">
              <div class="v2-empty-icon">▧</div>
              <b>暂无可预览的识别结果</b>
              <span>在左侧选择任务，或点击「开始识别」上传图片</span>
            </div>
            <div v-if="running" class="v2-stage-mask"><span class="v2-spin"></span> 识别进行中…</div>
          </div>
          <div class="v2-note">
            <b>原文 ↔ 识别框联动</b>：点击纸面上的编号框，右侧对应结果卡片会高亮；点击右侧卡片，纸面框同步高亮。
            虚线红框为「忽略区域」，用于排除页眉页脚水印。
          </div>
        </div>

        <!-- Tab 2：版面结构 -->
        <div v-else-if="mTab === 'layout'" class="v2-scroll v2-layout">
          <div class="v2-layout-head">
            <b>版面结构与阅读顺序</b>
            <span>排版方案：{{ schemeText }}</span>
          </div>
          <div v-if="!blocks.length" class="v2-empty-mini">暂无版面数据</div>
          <div v-for="(b, i) in blocks" :key="b.id" class="v2-layout-row"
               :class="{ on: selectedId === b.id }" @click="selectBlock(b.id)">
            <span class="v2-mono v2-faint v2-idx">{{ String(i + 1).padStart(2, '0') }}</span>
            <span class="v2-chip" :class="typeClass(b.type)">{{ b.label }}</span>
            <span class="v2-grow v2-layout-text">{{ b.text }}</span>
            <span class="v2-mono v2-faint">x{{ b.x }} y{{ b.y }}</span>
          </div>
        </div>

        <!-- Tab 3：纯文本 -->
        <div v-else class="v2-scroll v2-plain">
          <div class="v2-plain-head">
            <b>纯文本输出</b><span class="v2-chip gray">txt</span>
            <span class="v2-grow"></span>
            <button class="btn btn-ghost btn-sm" @click="copyText(plainText, '全文')">复制全文</button>
          </div>
          <pre class="v2-code">{{ plainText || '（暂无文本）' }}</pre>
        </div>

        <div class="v2-prog"><i :style="{ width: progress + '%' }"></i></div>
      </section>

      <!-- ===== 右栏：文本块 / 结构化输出 + 统计 ===== -->
      <aside class="v2-col v2-right">
        <div class="v2-sec-head">识别结果 <span class="v2-count">{{ blocks.length }} 个文本块</span></div>
        <div class="v2-tabs v2-tabs-sm">
          <button class="v2-tab" :class="{ on: rTab === 'text' }" @click="rTab = 'text'">文本块</button>
          <button class="v2-tab" :class="{ on: rTab === 'json' }" @click="rTab = 'json'">结构化输出</button>
        </div>

        <div class="v2-right-scroll">
          <template v-if="rTab === 'text'">
            <div class="v2-proof">
              <div class="v2-proof-head"><b>全文校对</b>
                <button class="btn btn-ghost btn-sm" :disabled="!current" @click="saveFullText">保存全文</button>
              </div>
              <textarea class="form-textarea v2-proof-text" v-model="fullText" rows="3"
                        placeholder="识别文本，可直接编辑后保存"></textarea>
            </div>
            <div v-if="!blocks.length" class="v2-empty-mini">暂无识别结果</div>
            <template v-for="b in blocks" :key="b.id">
              <div v-if="drafts[b.id]" class="v2-card"
                   :class="{ on: selectedId === b.id }" @click="selectBlock(b.id)">
              <div class="v2-card-head">
                <span class="v2-mono">#{{ b.id }}</span>
                <span class="v2-chip" :class="typeClass(b.type)">{{ b.label }}</span>
                <span class="v2-grow"></span>
                <span v-if="isLow(b)" class="v2-chip warning">低置信</span>
                <span class="v2-conf" :class="{ low: isLow(b) }">{{ fmtConf(b.conf) }}</span>
                <button class="v2-save" @click.stop="saveBlock(b)">保存</button>
              </div>
              <textarea class="v2-edit" v-model="drafts[b.id].text" rows="2" spellcheck="false"
                        @blur="saveBlock(b)"></textarea>
              <div class="v2-card-foot">
                <div class="v2-bar"><i :style="{ width: (b.conf * 100) + '%', background: isLow(b) ? '#e59a3b' : '#2563eb' }"></i></div>
                <label class="v2-conf-edit">置信度
                  <input type="number" min="0" max="1" step="0.01"
                         v-model.number="drafts[b.id].conf" @change="saveBlock(b)" />
                </label>
              </div>
              </div>
            </template>
          </template>
          <template v-else>
            <div class="v2-json-head">
              <span class="v2-chip gray">JSONL / 结构化输出</span>
              <span class="v2-grow"></span>
              <button class="btn btn-ghost btn-sm" @click="copyText(jsonOutput, '结构化输出')">复制</button>
            </div>
            <pre class="v2-code">{{ jsonOutput }}</pre>
            <div class="v2-tip">
              <b>导出设置</b><br />
              格式决定下游消费方式：txt / md 给人工阅读，jsonl 给程序解析，csv 给表格，双层 PDF 保留原图 + 可搜索文本层。
            </div>
          </template>
        </div>

        <div class="v2-stats">
          <div class="v2-stat"><b>{{ fmtConf(avgConf) }}</b><span>平均置信度</span></div>
          <div class="v2-stat"><b>{{ costText }}</b><span>单页耗时</span></div>
          <div class="v2-stat-wide">
            低置信块（&lt; 0.92）建议人工复核：<b v-if="lowBlocks.length" class="v2-warn">{{ lowIds }}</b>
            <span v-else>无</span>
          </div>
        </div>
      </aside>
    </div>

    <!-- ===== API 模式：接口清单 + 实际返回 JSON ===== -->
    <div v-if="view === 'api'" class="v2-api">
      <aside class="v2-api-side">
        <div class="v2-sec-head">接口清单 <span class="v2-count">{{ apiItems.length }} 个</span></div>
        <div class="v2-api-base">Base <code>{{ ocrBase }}</code></div>
        <div class="v2-api-items">
          <button v-for="it in apiItems" :key="it.method + it.path" class="v2-api-item"
                  :class="{ on: apiKey === it.method + it.path }" @click="selectApi(it)">
            <span class="v2-mth" :class="'v2-mth-' + it.method.toLowerCase()">{{ it.method }}</span>
            <span class="v2-api-name">{{ it.name }}</span>
            <code class="v2-api-path">{{ it.path }}</code>
          </button>
        </div>
      </aside>

      <section class="v2-api-main">
        <div class="v2-api-head">
          <div>
            <b>{{ curApi?.name }}</b>
            <div class="v2-faint" style="margin-top:4px;">{{ curApi?.desc }}</div>
          </div>
          <div class="v2-api-actions">
            <span class="v2-mth" :class="'v2-mth-' + (curApi?.method || 'get').toLowerCase()">{{ curApi?.method }}</span>
            <code class="v2-api-url">{{ apiUrl }}</code>
            <button class="btn btn-ghost btn-sm" :disabled="!apiJson" @click="copyText(apiJson, '返回 JSON')">复制 JSON</button>
          </div>
        </div>

        <div v-if="curApi?.params?.length" class="v2-api-params">
          <div v-for="p in curApi.params" :key="p.name" class="v2-api-param">
            <span class="v2-api-pname">{{ p.name }}</span>
            <input class="form-input" v-model="apiParams[p.name]" :placeholder="p.ph || ''" />
            <span class="v2-faint">{{ p.desc }}</span>
          </div>
        </div>

        <div class="v2-api-run">
          <button class="btn v2-run btn-sm" :disabled="apiBusy" @click="callApi">
            <span v-if="apiBusy" class="v2-spin"></span>{{ apiBusy ? '请求中…' : '发送请求' }}
          </button>
          <span class="v2-faint" v-if="apiMeta">HTTP {{ apiMeta.status }} · {{ apiMeta.ms }}ms · {{ apiMeta.size }}</span>
          <span class="v2-grow"></span>
          <span class="v2-faint">返回体统一为 { code, data } 结构</span>
        </div>

        <pre class="v2-code v2-api-json" v-if="apiJson">{{ apiJson }}</pre>
        <div v-else class="v2-empty-mini" style="padding:40px 0;">点击「发送请求」查看该接口的真实返回 JSON</div>
      </section>
    </div>

    <div v-if="toastMsg" class="v2-toast" :class="toastType">{{ toastMsg }}</div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { withBase } from '../api'

/* ============ 状态 ============ */
const fileInput = ref(null)
const engine = ref('auto')
const language = ref('中英混合')
const engines = ref([])
const tasks = ref([])
const current = ref(null)
const loading = ref(false)
const running = ref(false)
const progress = ref(0)
const error = ref('')
const q = ref('')
const statusFilter = ref('')
const mode = ref('batch')
const scheme = ref('multi')
const maxSide = ref(4000)
const sw = reactive({ rotate: true, table: true, formula: false, ignore: true })
const prompt = ref('识别图片中的全部文字，按原样输出，不要解释。')
const mTab = ref('overlay')
const rTab = ref('text')
const zoom = ref(1)
const showBoxes = ref(true)
const selectedId = ref(null)
const fullText = ref('')
const drafts = reactive({})

const modes = [
  { key: 'shot', icon: '⌥', name: '截图识别', desc: '全局快捷键 ⌥+Q' },
  { key: 'batch', icon: '▦', name: '批量识别', desc: '多图排队处理' },
  { key: 'doc', icon: '▤', name: '文档识别', desc: 'PDF → 双层 PDF' },
  { key: 'qr', icon: '◫', name: '二维码', desc: '19 种协议' }
]
const mainTabs = [
  { key: 'overlay', label: '识别结果叠加' },
  { key: 'layout', label: '版面结构' },
  { key: 'plain', label: '纯文本' }
]

/* ============ 计算属性 ============ */
const blocks = computed(() => current.value?.blocks || [])
const avgConf = computed(() => {
  const list = blocks.value.filter(b => typeof b.conf === 'number')
  return list.length ? list.reduce((s, b) => s + b.conf, 0) / list.length : 0
})
const lowBlocks = computed(() => blocks.value.filter(b => isLow(b)))
const lowIds = computed(() => lowBlocks.value.map(b => '#' + b.id).join(' · '))
const costText = computed(() => current.value?.cost_ms ? (current.value.cost_ms / 1000).toFixed(2) + ' s' : '— s')
const plainText = computed(() => {
  if (blocks.value.length) return blocks.value.map(b => b.text).join('\n')
  return current.value?.text || ''
})
const jsonOutput = computed(() => JSON.stringify({
  taskId: current.value?.id || null,
  engine: current.value?.engine || null,
  layout_scheme: scheme.value,
  blocks: blocks.value.map(b => ({
    id: b.id, type: b.type, text: b.text,
    confidence: b.conf, bbox: [b.x, b.y, b.w, b.h]
  }))
}, null, 2))
const imageUrl = computed(() => current.value?.id
  ? withBase('/api/ocr/v2/tasks/' + current.value.id + '/image') : '')
const schemeText = computed(() => scheme.value === 'multi' ? '多栏 · 按自然段换行'
  : scheme.value === 'code' ? '单栏 · 保留缩进' : '引擎原始输出')

/* ============ 请求封装：fetch + withBase（不改 api.js） ============ */
function reqHeaders(json = false) {
  const token = localStorage.getItem('genai_token') || ''
  return {
    ...(json ? { 'Content-Type': 'application/json' } : {}),
    ...(token ? { Authorization: token } : {})
  }
}
async function apiGet(path) {
  const res = await fetch(withBase(path), { headers: reqHeaders() })
  if (!res.ok) throw new Error('HTTP ' + res.status)
  const r = await res.json()
  if (r.code !== 0) throw new Error(r.detail || r.message || '请求失败')
  return r.data
}
async function apiPut(path, body) {
  const res = await fetch(withBase(path), {
    method: 'PUT', headers: reqHeaders(true), body: JSON.stringify(body)
  })
  if (!res.ok) throw new Error('HTTP ' + res.status)
  const r = await res.json()
  if (r.code !== 0) throw new Error(r.detail || '保存失败')
  return r.data
}

/* ============ API 模式：接口清单 + 实际返回 JSON ============
   接口与后端 py-genai-ocr/app/controller/ocr_controller.py 对应（/v2 为同源别名） */
const view = ref('work')
const ocrBase = 'http://localhost:38128'
const apiItems = [
  { method: 'GET', path: '/api/ocr/v2/engines', name: '探测可用视觉引擎', desc: '返回各视觉引擎可用状态与模型列表（ollama-vision / tesseract）', params: [] },
  { method: 'GET', path: '/api/ocr/v2/tasks', name: '查询识别任务列表', desc: '查询历史识别任务，支持关键字、状态过滤与分页', params: [
    { name: 'limit', ph: '50', desc: '返回条数' }, { name: 'q', ph: '', desc: '文件名/内容关键字' }, { name: 'status', ph: '', desc: 'done / failed / reviewed' }] },
  { method: 'GET', path: '/api/ocr/v2/tasks/{tid}', name: '查询任务详情', desc: '返回单个任务的识别文本、文本块、提示词与耗时', params: [{ name: 'tid', ph: '3', desc: '任务 ID' }] },
  { method: 'GET', path: '/api/ocr/v2/tasks/{tid}/image', name: '获取任务原图', desc: '返回该任务上传的原图文件（图片二进制，非 JSON）', params: [{ name: 'tid', ph: '3', desc: '任务 ID' }] },
  { method: 'PUT', path: '/api/ocr/v2/tasks/{tid}/text', name: '修改任务识别文本', desc: '人工校正识别全文，回写任务正文', params: [{ name: 'tid', ph: '3', desc: '任务 ID' }] },
  { method: 'PUT', path: '/api/ocr/v2/tasks/{tid}/blocks/{bid}', name: '修改单个文本块', desc: '按块 ID 校正识别内容与置信度', params: [
    { name: 'tid', ph: '3', desc: '任务 ID' }, { name: 'bid', ph: '1', desc: '文本块 ID' }] },
  { method: 'PUT', path: '/api/ocr/v2/tasks/{tid}/status', name: '更新任务状态', desc: '修改任务状态（done / reviewed / failed 等）', params: [{ name: 'tid', ph: '3', desc: '任务 ID' }] },
  { method: 'DELETE', path: '/api/ocr/v2/tasks/{tid}', name: '删除识别任务', desc: '删除指定任务及其记录', params: [{ name: 'tid', ph: '3', desc: '任务 ID' }] }
]
const apiKey = ref(apiItems[0].method + apiItems[0].path)
const curApi = ref(apiItems[0])
const apiParams = ref({})
const apiJson = ref('')
const apiBusy = ref(false)
const apiMeta = ref(null)

/** 拼接实际请求 URL：路径占位替换 + 查询串 */
const apiUrl = computed(() => {
  if (!curApi.value) return ''
  let p = curApi.value.path
  const query = []
  for (const prm of curApi.value.params) {
    const v = apiParams.value[prm.name]
    if (v === '' || v === undefined || v === null) continue
    if (p.includes('{' + prm.name + '}')) p = p.replace('{' + prm.name + '}', encodeURIComponent(v))
    else query.push(prm.name + '=' + encodeURIComponent(v))
  }
  if (query.length) p += '?' + query.join('&')
  return ocrBase + p
})
function selectApi(it) {
  curApi.value = it
  apiKey.value = it.method + it.path
  apiParams.value = {}
  for (const prm of it.params) apiParams.value[prm.name] = ''
  apiJson.value = ''
  apiMeta.value = null
}
/** 发送请求，展示服务端真实返回的 JSON */
async function callApi() {
  if (!curApi.value) return
  apiBusy.value = true; apiJson.value = ''; apiMeta.value = null
  const t0 = performance.now()
  try {
    let path = curApi.value.path
    const query = []
    for (const prm of curApi.value.params) {
      const v = apiParams.value[prm.name]
      if (v === '' || v === undefined || v === null) continue
      if (path.includes('{' + prm.name + '}')) path = path.replace('{' + prm.name + '}', encodeURIComponent(v))
      else query.push(prm.name + '=' + encodeURIComponent(v))
    }
    if (query.length) path += '?' + query.join('&')
    const res = await fetch(withBase(path), { headers: reqHeaders() })
    const ms = Math.round(performance.now() - t0)
    const ct = res.headers.get('content-type') || ''
    if (!ct.includes('application/json')) {
      apiJson.value = '（非 JSON 响应）\nContent-Type: ' + ct + '\n字节数: ' + (res.headers.get('content-length') || '未知')
      apiMeta.value = { status: res.status, ms, size: ct }
      return
    }
    const raw = await res.json()
    apiJson.value = JSON.stringify(raw, null, 2)
    apiMeta.value = { status: res.status, ms, size: (apiJson.value.length / 1024).toFixed(1) + ' KB' }
  } catch (e) {
    apiJson.value = JSON.stringify({ error: String((e && e.message) || e) }, null, 2)
    apiMeta.value = { status: 'ERR', ms: Math.round(performance.now() - t0), size: '-' }
  } finally {
    apiBusy.value = false
  }
}

/* ============ 提示 / 工具 ============ */
let toastTimer = null
function toast(msg, type = 'info') {
  toastMsg.value = msg
  toastType.value = type
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { toastMsg.value = '' }, 2600)
}
const toastMsg = ref('')
const toastType = ref('info')

function isLow(b) { return typeof b?.conf === 'number' && b.conf < 0.92 }
function fmtConf(v) { return Number(v ?? 0).toFixed(2) }
function typeClass(t) {
  return t === 'table' || t === 'formula' ? 'warning' : (t === 'para' || t === 'meta' || t === 'note') ? 'gray' : ''
}
function chipClass(s) {
  return s === 'done' || s === 'reviewed' ? 'success' : s === 'running' ? 'warning'
    : s === 'failed' ? 'danger' : 'gray'
}
function statusText(s) {
  return ({ done: '完成', running: '识别中', failed: '失败', pending: '待处理', reviewed: '已复核' })[s] || s || '未知'
}
function formatSize(n) {
  if (!n) return '0 KB'
  return n >= 1024 * 1024 ? (n / 1024 / 1024).toFixed(1) + ' MB' : (n / 1024).toFixed(1) + ' KB'
}
async function copyText(text, label = '内容') {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      toast(label + '已复制到剪贴板')
      return
    }
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    if (!ok) throw new Error('execCommand failed')
    toast(label + '已复制到剪贴板')
  } catch (e) {
    toast('复制失败，请手动选中文本', 'error')
  }
}

/* ============ 数据加载 ============ */
async function loadEngines() {
  try {
    const data = await apiGet('/api/ocr/v2/engines')
    engines.value = data['ollama-vision'] || []
  } catch (e) { toast('引擎探测失败：' + e.message, 'error') }
}
async function loadTasks() {
  loading.value = true
  error.value = ''
  try {
    const p = new URLSearchParams()
    if (q.value.trim()) p.set('q', q.value.trim())
    if (statusFilter.value) p.set('status', statusFilter.value)
    const path = '/api/ocr/v2/tasks' + (p.toString() ? '?' + p.toString() : '')
    tasks.value = await apiGet(path)
    const stillExists = tasks.value.some(t => t.id === current.value?.id)
    if (!current.value && tasks.value.length) await selectTask(tasks.value[0].id)
    else if (!stillExists) clearCurrent()
  } catch (e) {
    error.value = '任务加载失败：' + e.message
  } finally {
    loading.value = false
  }
}
async function selectTask(id) {
  try {
    const t = await apiGet('/api/ocr/v2/tasks/' + id)
    current.value = t
    fullText.value = t.text || ''
    selectedId.value = t.blocks?.[0]?.id ?? null
    initDrafts()
  } catch (e) {
    error.value = '任务详情加载失败：' + e.message
  }
}
function initDrafts() {
  for (const k of Object.keys(drafts)) delete drafts[k]
  for (const b of blocks.value) drafts[b.id] = { text: b.text, conf: b.conf }
}
function clearCurrent() {
  current.value = null
  selectedId.value = null
  fullText.value = ''
  initDrafts()
}
function selectBlock(id) {
  selectedId.value = id
  if (rTab.value === 'json') rTab.value = 'text'
}

/* ============ 交互操作 ============ */
function chooseMode(m) {
  mode.value = m.key
  toast('已切换到「' + m.name + '」标签页')
}
function pickFile() { fileInput.value?.click() }
async function onFilePicked(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  if (!f) return
  await runRecognize(f)
}
async function runRecognize(f) {
  if (running.value) return
  running.value = true
  progress.value = 6
  error.value = ''
  const timer = setInterval(() => {
    progress.value = Math.min(92, progress.value + 6 + Math.random() * 7)
  }, 160)
  try {
    const fd = new FormData()
    fd.append('file', f)
    fd.append('engine', engine.value)
    fd.append('prompt', prompt.value || '识别图片中的全部文字，按原样输出，不要解释。')
    const res = await fetch(withBase('/api/ocr/v2/recognize'), {
      method: 'POST', headers: reqHeaders(), body: fd
    })
    const r = await res.json()
    if (r.code !== 0) throw new Error(r.detail || '识别失败')
    progress.value = 100
    toast('识别完成：' + (r.data.blocks?.length || 0) + ' 个文本块')
    await loadTasks()
    await selectTask(r.data.taskId)
  } catch (e) {
    error.value = '识别失败：' + e.message
    toast('识别失败：' + e.message, 'error')
  } finally {
    clearInterval(timer)
    running.value = false
    setTimeout(() => { progress.value = 0 }, 700)
  }
}
async function saveBlock(b) {
  const d = drafts[b.id]
  if (!d || !current.value) return
  const text = String(d.text ?? '')
  const conf = Number(d.conf)
  if (text === b.text && Math.abs(conf - Number(b.conf)) < 0.001) return
  try {
    const updated = await apiPut('/api/ocr/v2/tasks/' + current.value.id + '/blocks/' + b.id,
      { text, conf: Number.isFinite(conf) ? conf : b.conf })
    b.text = updated.text
    b.conf = updated.conf
    d.text = updated.text
    d.conf = updated.conf
    fullText.value = blocks.value.map(x => x.text).join('\n')
    toast('文本块 #' + b.id + ' 已保存')
  } catch (e) {
    toast('保存失败：' + e.message, 'error')
    d.text = b.text
    d.conf = b.conf
  }
}
async function saveFullText() {
  if (!current.value) return
  try {
    await apiPut('/api/ocr/v2/tasks/' + current.value.id + '/text', { text: fullText.value })
    current.value.text = fullText.value
    toast('全文已保存')
  } catch (e) { toast('保存失败：' + e.message, 'error') }
}
async function markReviewed() {
  if (!current.value) return
  try {
    await apiPut('/api/ocr/v2/tasks/' + current.value.id + '/status', { status: 'reviewed' })
    current.value.status = 'reviewed'
    const t = tasks.value.find(x => x.id === current.value.id)
    if (t) t.status = 'reviewed'
    toast('已标记为「已复核」')
  } catch (e) { toast('状态更新失败：' + e.message, 'error') }
}
async function removeTask() {
  if (!current.value || !confirm('删除任务「' + current.value.name + '」？')) return
  try {
    await fetch(withBase('/api/ocr/v2/tasks/' + current.value.id), {
      method: 'DELETE', headers: reqHeaders()
    })
    const id = current.value.id
    clearCurrent()
    tasks.value = tasks.value.filter(t => t.id !== id)
    toast('任务已删除')
  } catch (e) { toast('删除失败：' + e.message, 'error') }
}

/* ============ 缩放 ============ */
function zoomIn() { zoom.value = Math.min(1.6, Math.round((zoom.value + 0.1) * 10) / 10) }
function zoomOut() { zoom.value = Math.max(0.7, Math.round((zoom.value - 0.1) * 10) / 10) }
function zoomFit() { zoom.value = 1 }

/* ============ 筛选防抖 ============ */
let filterTimer = null
watch([q, statusFilter], () => {
  clearTimeout(filterTimer)
  filterTimer = setTimeout(loadTasks, 320)
})
watch(() => current.value?.id, () => { zoom.value = 1; showBoxes.value = true })

onMounted(() => { loadEngines(); loadTasks() })
</script>

<style scoped>
.v2-page {
  --v2-accent: #2563eb;
  --v2-accent-dark: #1d4ed8;
  --v2-soft: #e8f0ff;
  --v2-line: #e6ebf2;
  --v2-line2: #f0f3f8;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 0;
}
.v2-header { align-items: center; margin-bottom: 0; }
.v2-title { display: flex; align-items: center; gap: 9px; }
.v2-new {
  font-size: 11px; font-weight: 600; color: #fff; background: var(--v2-accent);
  padding: 2px 8px; border-radius: 10px; letter-spacing: 0.5px;
}
.v2-actions { gap: 8px; flex-wrap: wrap; }
.v2-mini-label { font-size: 12px; color: var(--text-tertiary); }
.v2-engine { width: 132px; } .v2-lang { width: 110px; }
.v2-hidden-file { display: none; }
.v2-run { background: var(--v2-accent); color: #fff; }
.v2-run:hover { background: var(--v2-accent-dark); }
.v2-run:disabled { opacity: 0.6; cursor: not-allowed; }
.v2-spin {
  display: inline-block; width: 12px; height: 12px; margin-right: 5px;
  border: 2px solid rgba(255,255,255,.45); border-top-color: #fff;
  border-radius: 50%; animation: v2spin .7s linear infinite;
}
@keyframes v2spin { to { transform: rotate(360deg); } }
.v2-error {
  display: flex; align-items: center; gap: 10px; padding: 9px 14px;
  background: var(--danger-soft); color: var(--danger); border-radius: 8px; font-size: 13px;
}
.v2-x { margin-left: auto; font-size: 18px; color: inherit; line-height: 1; }

/* ===== 三栏骨架 ===== */
.v2-shell {
  display: grid;
  grid-template-columns: 252px minmax(420px, 1fr) 342px;
  gap: 12px;
  height: calc(100vh - 186px);
  min-height: 640px;
}
.v2-col {
  display: flex; flex-direction: column; min-height: 0;
  background: #fff; border: 1px solid var(--border); border-radius: 12px; overflow: hidden;
}
.v2-sec-title {
  padding: 12px 14px 8px; font-size: 11px; font-weight: 600;
  color: var(--text-tertiary); letter-spacing: .5px;
}
.v2-sec-head {
  display: flex; align-items: center; justify-content: space-between;
  padding: 10px 14px; font-size: 12.5px; font-weight: 600; color: var(--text-primary);
  border-top: 1px solid var(--v2-line2); margin-top: 4px;
}
.v2-count { font-size: 11px; color: var(--text-tertiary); font-weight: 400; }
.v2-grow { flex: 1; }
.v2-faint { color: var(--text-tertiary); font-size: 11px; }
.v2-mono { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 11px; color: var(--text-secondary); }

/* ===== 左栏 ===== */
.v2-mode-list { padding: 0 8px; display: flex; flex-direction: column; gap: 3px; }
.v2-mode {
  display: flex; align-items: center; gap: 10px; padding: 8px 9px;
  border-radius: 8px; cursor: pointer; transition: background .14s;
}
.v2-mode:hover { background: var(--bg-soft); }
.v2-mode.on { background: var(--v2-soft); }
.v2-mode-icon {
  width: 28px; height: 28px; flex-shrink: 0; display: flex; align-items: center; justify-content: center;
  border-radius: 7px; background: #f1f5fb; color: var(--v2-accent); font-size: 15px; font-weight: 700;
}
.v2-mode.on .v2-mode-icon { background: var(--v2-accent); color: #fff; }
.v2-mode-txt { display: flex; flex-direction: column; min-width: 0; }
.v2-mode-txt b { font-size: 12.5px; font-weight: 500; }
.v2-mode-txt small { font-size: 10.5px; color: var(--text-tertiary); margin-top: 2px; }
.v2-search-row { display: flex; gap: 6px; padding: 0 10px 8px; }
.v2-search { height: 30px; font-size: 12px; padding: 0 8px; }
.v2-status-sel { width: 82px; height: 30px; font-size: 12px; padding: 0 4px; }
.v2-task-list { flex: 0 1 220px; overflow-y: auto; padding: 0 8px 6px; }
.v2-task {
  display: flex; align-items: center; gap: 8px; padding: 8px 9px;
  border-radius: 8px; cursor: pointer; transition: background .14s;
}
.v2-task:hover { background: var(--bg-soft); }
.v2-task.on { background: var(--v2-soft); box-shadow: inset 2px 0 0 var(--v2-accent); }
.v2-task-main { flex: 1; min-width: 0; }
.v2-task-name {
  font-size: 12px; color: var(--text-primary); white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;
}
.v2-task-sub { font-size: 10px; color: var(--text-tertiary); margin-top: 3px; }
.v2-chip {
  display: inline-flex; align-items: center; height: 18px; padding: 0 7px;
  border-radius: 9px; font-size: 10px; white-space: nowrap; flex-shrink: 0;
  background: #f3f4f6; color: var(--text-secondary);
}
.v2-chip.success { background: #e8f7f1; color: #0f8a5f; }
.v2-chip.warning { background: #fef3e8; color: #c2620b; }
.v2-chip.danger { background: #fdecee; color: #dc2626; }
.v2-chip.gray { background: #f3f4f6; color: var(--text-secondary); }
.v2-loading, .v2-empty-mini {
  padding: 22px 10px; text-align: center; font-size: 12px; color: var(--text-tertiary);
  display: flex; flex-direction: column; gap: 5px;
}
.v2-empty-mini small { font-size: 10.5px; }
.v2-settings { flex: 1; overflow-y: auto; padding: 8px 12px 14px; }
.v2-field { display: block; margin-bottom: 12px; }
.v2-field > span { display: block; font-size: 11.5px; color: var(--text-secondary); margin-bottom: 5px; }
.v2-field > span b { color: var(--v2-accent); }
.v2-field input[type=range] { width: 100%; accent-color: var(--v2-accent); }
.v2-sel { height: 30px; font-size: 11.5px; padding: 0 6px; }
.v2-switch-row {
  display: flex; align-items: center; justify-content: space-between;
  font-size: 11.5px; color: var(--text-secondary); padding: 5px 0;
}
.v2-prompt { font-size: 11.5px; min-height: 62px; padding: 7px 8px; }
.v2-btns { display: flex; gap: 6px; margin-top: 4px; }
.v2-btns .btn { flex: 1; font-size: 11px; padding: 0 6px; }

/* ===== 中栏 ===== */
.v2-tabs {
  display: flex; align-items: center; gap: 4px; padding: 8px 10px;
  border-bottom: 1px solid var(--v2-line); flex-shrink: 0;
}
.v2-tab {
  padding: 6px 12px; font-size: 12.5px; color: var(--text-secondary);
  border-radius: 7px; transition: all .14s;
}
.v2-tab:hover { color: var(--text-primary); background: var(--bg-soft); }
.v2-tab.on { background: var(--v2-accent); color: #fff; font-weight: 500; }
.v2-tabs-sm { padding: 6px 10px; }
.v2-tabs-sm .v2-tab { font-size: 11.5px; padding: 5px 12px; }
.v2-runstate { font-size: 11px; color: var(--text-tertiary); }
.v2-overlay { flex: 1; display: flex; flex-direction: column; min-height: 0; }
.v2-stage-toolbar {
  display: flex; align-items: center; gap: 8px; padding: 8px 12px; flex-shrink: 0;
}
.v2-float {
  display: flex; align-items: center; gap: 7px; padding: 5px 9px;
  background: #f8fbff; border: 1px solid var(--v2-line); border-radius: 8px; font-size: 11.5px;
}
.v2-float b { max-width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.v2-gap { gap: 4px; }
.v2-icon { width: 26px; padding: 0; font-size: 16px; }
.v2-zoomval { min-width: 40px; text-align: center; font-size: 11.5px; font-family: ui-monospace, monospace; }
.v2-stage {
  flex: 1; min-height: 0; overflow: auto; display: flex;
  align-items: flex-start; justify-content: center; padding: 16px 22px;
  background: repeating-linear-gradient(45deg, #fafbfd, #fafbfd 10px, #f7f9fc 10px, #f7f9fc 20px);
  position: relative;
}
.v2-paper { flex: 0 0 auto; transform-origin: top center; transition: transform .18s; }
.v2-svg {
  width: 560px; height: 740px; display: block;
  box-shadow: 0 8px 30px rgba(20,40,80,.16); border-radius: 3px;
}
.v2-txt { fill: #2b3648; font-family: "PingFang SC", "Microsoft YaHei", sans-serif; pointer-events: none; }
.v2-boxg { cursor: pointer; }
.v2-box { fill: rgba(37,99,235,.045); stroke: #2563eb; stroke-width: 1.1; transition: .12s; }
.v2-boxg:hover .v2-box { fill: rgba(37,99,235,.16); stroke-width: 1.7; }
.v2-boxg.on .v2-box { fill: rgba(37,99,235,.20); stroke: #1d4ed8; stroke-width: 2; }
.v2-tag { fill: #2563eb; }
.v2-boxg.on .v2-tag { fill: #1d4ed8; }
.v2-tag-t { fill: #fff; font-size: 10px; font-weight: 700; font-family: ui-monospace, monospace; }
.v2-ignore { fill: rgba(220,38,38,.045); stroke: #dc2626; stroke-width: 1.3; stroke-dasharray: 6 4; }
.v2-stage-empty {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  align-self: stretch; width: 100%; gap: 8px; color: var(--text-tertiary); font-size: 12.5px;
}
.v2-empty-icon { font-size: 54px; color: #cbd5e1; }
.v2-stage-mask {
  position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  gap: 8px; background: rgba(255,255,255,.7); color: var(--v2-accent); font-size: 13px;
}
.v2-note {
  padding: 9px 14px; font-size: 11px; color: var(--text-tertiary); line-height: 1.6;
  border-top: 1px solid var(--v2-line2); flex-shrink: 0;
}
.v2-note b { color: var(--text-secondary); }
.v2-scroll { flex: 1; min-height: 0; overflow-y: auto; background: #fff; }
.v2-layout-head, .v2-plain-head {
  display: flex; align-items: center; gap: 9px; padding: 10px 14px;
  border-bottom: 1px solid var(--v2-line2); font-size: 12.5px;
}
.v2-layout-head span { margin-left: auto; font-size: 11px; color: var(--text-tertiary); }
.v2-layout-row {
  display: flex; align-items: center; gap: 9px; padding: 8px 12px;
  border-bottom: 1px solid var(--v2-line2); font-size: 11.5px; cursor: pointer;
}
.v2-layout-row:hover { background: #f8fbff; }
.v2-layout-row.on { background: var(--v2-soft); }
.v2-idx { width: 22px; }
.v2-layout-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.v2-plain-head b { font-size: 13px; }
.v2-code {
  margin: 12px 14px; padding: 12px; background: #f8fafc; border: 1px solid var(--v2-line);
  border-radius: 8px; font-family: ui-monospace, Menlo, Consolas, monospace;
  font-size: 11.5px; line-height: 1.7; white-space: pre-wrap; word-break: break-all; color: #334155;
}
.v2-prog { height: 3px; background: #e8eef7; flex-shrink: 0; }
.v2-prog i { display: block; height: 100%; background: var(--v2-accent); transition: width .12s linear; }

/* ===== 右栏 ===== */
.v2-right-scroll { flex: 1; min-height: 0; overflow-y: auto; padding: 10px; background: #fbfcfe; }
.v2-proof {
  background: #fff; border: 1px solid var(--v2-line); border-radius: 8px;
  padding: 8px 9px; margin-bottom: 10px;
}
.v2-proof-head { display: flex; align-items: center; justify-content: space-between; font-size: 12px; }
.v2-proof-head .btn { height: 24px; font-size: 11px; }
.v2-proof-text { font-size: 11.5px; min-height: 56px; margin-top: 6px; padding: 6px 8px; }
.v2-card {
  border: 1px solid var(--v2-line); border-radius: 8px; padding: 8px 9px;
  margin-bottom: 8px; cursor: pointer; background: #fff; transition: .14s;
}
.v2-card:hover { border-color: #bcd0ec; }
.v2-card.on { border-color: var(--v2-accent); box-shadow: 0 0 0 2px var(--v2-soft); }
.v2-card-head { display: flex; align-items: center; gap: 6px; }
.v2-conf { font-size: 11px; font-family: ui-monospace, monospace; color: #0f8a5f; }
.v2-conf.low { color: #c2620b; }
.v2-save {
  padding: 2px 7px; font-size: 10px; color: var(--v2-accent);
  border: 1px solid var(--v2-soft); border-radius: 5px; background: #f5f9ff;
}
.v2-save:hover { background: var(--v2-soft); }
.v2-edit {
  width: 100%; border: none; outline: none; resize: vertical; font-size: 12px;
  line-height: 1.6; color: #2b3648; padding: 3px 2px; margin: 5px 0; border-radius: 3px;
}
.v2-edit:focus { background: #f5f9ff; box-shadow: 0 0 0 1px #bcd0ec; }
.v2-card-foot { display: flex; align-items: center; gap: 8px; }
.v2-bar { flex: 1; height: 3px; background: #e8eef7; border-radius: 3px; overflow: hidden; }
.v2-bar i { display: block; height: 100%; }
.v2-conf-edit { font-size: 10px; color: var(--text-tertiary); display: flex; align-items: center; gap: 4px; }
.v2-conf-edit input { width: 48px; height: 22px; border: 1px solid var(--v2-line); border-radius: 4px; padding: 0 4px; font-size: 11px; }
.v2-json-head { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.v2-tip {
  margin-top: 10px; padding: 9px 11px; background: var(--accent-soft);
  border-radius: 8px; font-size: 11px; line-height: 1.7; color: var(--text-secondary);
}
.v2-tip b { color: var(--text-primary); }
.v2-stats {
  flex-shrink: 0; border-top: 1px solid var(--v2-line); background: #fff; padding: 10px;
}
.v2-stat { display: inline-flex; flex-direction: column; width: 48%; }
.v2-stat b { font-size: 18px; color: var(--v2-accent); line-height: 1.1; }
.v2-stat span { font-size: 10.5px; color: var(--text-tertiary); margin-top: 3px; }
.v2-stat-wide { font-size: 10.5px; color: var(--text-tertiary); line-height: 1.6; margin-top: 8px; }
.v2-stat-wide b { color: var(--text-secondary); }
.v2-warn { color: #c2620b !important; }

/* ===== 浮层提示 ===== */
.v2-toast {
  position: fixed; left: 50%; bottom: 28px; transform: translateX(-50%);
  padding: 9px 18px; border-radius: 8px; background: #1f2937; color: #fff;
  font-size: 13px; box-shadow: 0 8px 24px rgba(0,0,0,.18); z-index: 1200;
}
.v2-toast.error { background: #dc2626; }

/* ===== 模式切换 ===== */
.v2-modeswitch { display: flex; align-items: center; gap: 6px; margin-bottom: 10px; flex-shrink: 0; }
.v2-ms-btn {
  border: 1px solid var(--v2-line); background: #fff; color: var(--text-secondary);
  padding: 6px 16px; border-radius: 8px; font-size: 12.5px; cursor: pointer; transition: .14s;
}
.v2-ms-btn:hover { border-color: #bcd0ec; color: var(--v2-accent); }
.v2-ms-btn.on { background: var(--v2-accent); border-color: var(--v2-accent); color: #fff; font-weight: 600; }

/* ===== API 模式 ===== */
.v2-api { display: flex; gap: 12px; align-items: flex-start; flex: 1; min-height: 0; }
.v2-api-side {
  width: 320px; flex-shrink: 0; background: #fff; border: 1px solid var(--v2-line);
  border-radius: 10px; overflow: hidden; display: flex; flex-direction: column;
}
.v2-api-base { padding: 8px 12px; font-size: 11px; color: var(--text-tertiary); border-bottom: 1px solid var(--v2-line2); }
.v2-api-base code { font-family: ui-monospace, Menlo, Consolas, monospace; color: var(--text-secondary); }
.v2-api-items { max-height: calc(100vh - 300px); overflow-y: auto; padding: 6px; }
.v2-api-item {
  display: flex; align-items: center; gap: 8px; width: 100%; text-align: left;
  padding: 8px 10px; border-radius: 8px; border: 1px solid transparent;
  background: none; cursor: pointer; transition: .14s;
}
.v2-api-item:hover { background: #f8fbff; }
.v2-api-item.on { background: var(--v2-soft); border-color: #bcd0ec; }
.v2-api-name { font-size: 12.5px; color: var(--text-primary); font-weight: 500; }
.v2-api-path { font-size: 10.5px; color: var(--text-tertiary); margin-left: auto; white-space: nowrap; }
.v2-api-main {
  flex: 1; min-width: 0; background: #fff; border: 1px solid var(--v2-line);
  border-radius: 10px; padding: 14px 16px; overflow-y: auto; max-height: calc(100vh - 250px);
}
.v2-api-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; flex-wrap: wrap; }
.v2-api-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.v2-api-url {
  font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 11.5px;
  background: #f8fafc; border: 1px solid var(--v2-line); border-radius: 6px;
  padding: 3px 8px; color: var(--text-secondary); word-break: break-all;
}
.v2-api-params { margin-top: 14px; display: flex; flex-direction: column; gap: 8px; }
.v2-api-param { display: flex; align-items: center; gap: 10px; }
.v2-api-pname {
  width: 68px; flex-shrink: 0; font-family: ui-monospace, Menlo, Consolas, monospace;
  font-size: 11.5px; color: var(--text-secondary);
}
.v2-api-param .form-input { flex: 1; height: 28px; font-size: 12px; }
.v2-api-run { display: flex; align-items: center; gap: 10px; margin-top: 14px; }
.v2-api-json { margin: 10px 0 0; max-height: 52vh; overflow: auto; background: #0f172a; color: #e2e8f0; border-color: #0f172a; }
.v2-mth {
  display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
  min-width: 46px; height: 19px; padding: 0 6px; border-radius: 5px;
  font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 10.5px; font-weight: 700; letter-spacing: .3px;
}
.v2-mth-get { background: #e0f2fe; color: #0369a1; }
.v2-mth-post { background: #dcfce7; color: #15803d; }
.v2-mth-put { background: #fef3c7; color: #b45309; }
.v2-mth-delete { background: #fee2e2; color: #b91c1c; }

@media (max-width: 1280px) {
  .v2-shell { grid-template-columns: 224px minmax(380px, 1fr) 300px; }
  .v2-svg { width: 500px; height: 660px; }
}
</style>
