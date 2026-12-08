<template>
  <div class="home-page">
    <!-- Hero：欢迎语 + 余额状态 + 主操作，合并原独立余额条 -->
    <section class="home-hero">
      <div class="hero-glow" aria-hidden="true"></div>
      <div class="hero-main">
        <div class="hero-eyebrow">{{ todayText }} · GENAI STUDIO</div>
        <h1>{{ greetText }}，{{ displayName }} <span class="wave">👋</span></h1>
        <p class="hero-desc">一个工作台，串联模型、知识、图谱与提示词能力。</p>
        <div class="hero-balance">
          <span class="balance-label">账户余额</span>
          <b class="balance-value">¥{{ fmtMoney(billing.balance) }}</b>
          <span class="tag" :class="balanceState.class">{{ balanceState.label }}</span>
          <router-link class="balance-link" to="/fe-admin/billing">去充值 ›</router-link>
        </div>
      </div>
      <div class="hero-actions">
        <router-link class="btn btn-accent" to="/fe-chats/playground">打开体验中心 →</router-link>
        <router-link class="btn btn-secondary" to="/fe-docs/api-docs">接口文档</router-link>
      </div>
    </section>

    <!-- 四张 KPI：数字等宽排版，整卡可点击下钻 -->
    <section class="kpi-grid">
      <router-link v-for="k in kpis" :key="k.label" class="kpi-card" :class="'tone-' + k.tone" :to="k.to">
        <div class="kpi-head">
          <div class="kpi-label">{{ k.label }}</div>
          <span class="kpi-icon" v-html="k.icon"></span>
        </div>
        <div class="kpi-values">
          <div class="kpi-metric">
            <span class="kpi-period">{{ k.periods?.[0] || '本日' }}</span>
            <b>{{ k.today }}</b>
          </div>
          <span class="kpi-split" aria-hidden="true"></span>
          <div class="kpi-metric">
            <span class="kpi-period">{{ k.periods?.[1] || '本月' }}</span>
            <b>{{ k.month }}</b>
          </div>
        </div>
        <div class="kpi-note">{{ k.note }}</div>
      </router-link>
    </section>

    <!-- 核心能力矩阵：把平台真正的 AI 能力放到首页黄金位置 -->
    <section class="capability card">
      <div class="capability-head">
        <div>
          <div class="card-title">核心工作台</div>
          <div class="card-subtitle">从调试到知识资产，一步直达</div>
        </div>
        <span class="capability-hint">{{ quicks.length }} 个常用入口</span>
      </div>
      <div class="capability-grid">
        <router-link
          v-for="(q, i) in quicks"
          :key="q.to"
          class="cap-item"
          :class="'tone-' + q.tone"
          :to="q.to"
          :style="{ animationDelay: (i * 30) + 'ms' }"
        >
          <span class="cap-icon" v-html="q.icon"></span>
          <span class="cap-copy">
            <b>{{ q.title }}</b>
            <small>{{ q.desc }}</small>
          </span>
          <span class="cap-arrow">↗</span>
        </router-link>
      </div>
    </section>

    <section class="work-grid">
      <div class="work-main">
        <!-- 趋势图：SVG 只画折线网格，圆点与文字用 HTML 定位，避免拉伸变形 -->
        <div class="card trend-card">
          <div class="card-header trend-head">
            <div>
              <div class="card-title">调用趋势</div>
              <div class="card-subtitle">{{ trendMetricConf.label }} · 近 {{ trendRange }} 天</div>
            </div>
            <div class="trend-controls">
              <div class="segmented">
                <button v-for="m in trendMetrics" :key="m.key" type="button"
                        :class="{ active: trendMetric === m.key }" @click="trendMetric = m.key">{{ m.label }}</button>
              </div>
              <div class="segmented compact">
                <button v-for="r in trendRanges" :key="r" type="button"
                        :class="{ active: trendRange === r }" @click="trendRange = r">{{ r }}天</button>
              </div>
            </div>
          </div>
          <div class="card-body trend-body">
            <div class="trend-summary">
              <span>当前 {{ trendMetricConf.label }}</span>
              <b>{{ trendMetricConf.format(series[series.length - 1] || 0) }}</b>
            </div>
            <div v-if="visibleDaily.length" class="chart-wrap">
              <svg class="trend-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
                <line v-for="t in yTicks" :key="t.top" x1="8" :y1="t.top" x2="92" :y2="t.top" class="chart-grid" />
                <polygon :points="areaPoints" class="chart-area" />
                <polyline :points="linePoints" class="chart-line" vector-effect="non-scaling-stroke" />
              </svg>
              <div class="chart-y-axis">
                <span v-for="t in yTicks" :key="'y' + t.top" :style="{ top: t.top + '%' }">{{ t.label }}</span>
              </div>
              <button
                v-for="(d, i) in visibleDaily"
                :key="d.statDate + '-' + i"
                type="button"
                class="chart-point"
                :style="{ left: xPct(i) + '%', top: yPct(series[i]) + '%' }"
                :aria-label="`${d.statDate} ${trendMetricConf.label} ${trendMetricConf.format(series[i])}`"
                @mouseenter="hoveredIndex = i"
                @mouseleave="hoveredIndex = null"
                @focus="hoveredIndex = i"
                @blur="hoveredIndex = null"
              ></button>
              <div v-if="hoveredPoint" class="chart-tip" :style="chartTipStyle">
                <span>{{ hoveredPoint.date }}</span>
                <b>{{ trendMetricConf.format(hoveredPoint.value) }}</b>
              </div>
              <div class="chart-x-axis">
                <span v-for="(d, i) in visibleDaily" :key="'x' + i" :style="{ left: xPct(i) + '%' }">{{ d.statDate.slice(5) }}</span>
              </div>
            </div>
            <div v-else class="chart-empty">暂无趋势数据</div>
          </div>
        </div>

        <div class="card rank-card">
          <div class="card-header">
            <div>
              <div class="card-title">热门模型排行</div>
              <div class="card-subtitle">近 14 天 · 按成本排序</div>
            </div>
            <router-link class="card-link" to="/fe-dashboard/costs">成本统计 →</router-link>
          </div>
          <div class="table-wrap">
            <table class="rank-table">
              <thead>
                <tr><th>模型</th><th>请求数</th><th>Token</th><th>成本</th><th>成本占比</th></tr>
              </thead>
              <tbody>
                <tr v-for="m in topModels" :key="m.model">
                  <td>
                    <router-link class="model-link" :to="{ path: '/fe-chats/playground', query: { model: m.model } }">{{ m.model }}</router-link>
                  </td>
                  <td class="num">{{ fmtNum(m.requests) }}</td>
                  <td class="num">{{ fmtTokens(m.tokens) }}</td>
                  <td class="num">¥{{ fmtMoney(m.cost) }}</td>
                  <td>
                    <div class="ratio-cell">
                      <span class="ratio-bar"><i :style="{ width: ratioPct(m.cost) + '%' }"></i></span>
                      <span class="ratio-num">{{ ratioPct(m.cost) }}%</span>
                    </div>
                  </td>
                </tr>
                <tr v-if="!topModels.length"><td colspan="5" class="empty-row">暂无数据</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="work-side">
        <div class="card mix-card">
          <div class="card-header">
            <div>
              <div class="card-title">成本构成</div>
              <div class="card-subtitle">按模型聚合近 14 天成本</div>
            </div>
          </div>
          <div class="card-body mix-body">
            <div class="donut" :style="{ '--mix-gradient': mixGradient }">
              <div class="donut-hole">
                <span>¥{{ fmtMoney(totalCostRaw) }}</span>
                <small>总成本</small>
              </div>
            </div>
            <div class="mix-legend">
              <div v-for="(m, i) in topModels" :key="m.model" class="mix-row">
                <span class="mix-dot" :style="{ background: DIST_COLORS[i % DIST_COLORS.length] }"></span>
                <span class="mix-name" :title="m.model">{{ m.model }}</span>
                <b>{{ ratioPct(m.cost) }}%</b>
              </div>
              <div v-if="!topModels.length" class="text-sm muted">暂无数据</div>
            </div>
          </div>
        </div>

        <div class="card activity-card">
          <div class="card-header">
            <div>
              <div class="card-title">最近调用动态</div>
              <div class="card-subtitle">实时状态 · 耗时 · 相对时间</div>
            </div>
            <router-link class="card-link" to="/fe-dashboard/usage-logs">全部日志 →</router-link>
          </div>
          <div class="card-body activity-list">
            <div v-for="l in recentLogs" :key="l.id" class="activity-row">
              <span class="activity-dot" :class="statusClass(l.status)"></span>
              <div class="activity-main">
                <div class="activity-title">
                  <b>{{ l.model || '未知模型' }}</b>
                  <span :class="['status-text', statusClass(l.status)]">{{ statusLabel(l.status) }}</span>
                </div>
                <div class="activity-meta">{{ fmtTokens(l.totalTokens) }} tok · ¥{{ fmtMoney(l.cost) }} · {{ relTime(l.createdAt) }}</div>
              </div>
              <span class="activity-duration">{{ fmtDuration(l.durationMs) }}</span>
            </div>
            <div v-if="!recentLogs.length" class="text-sm muted">暂无请求记录</div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { getUser } from '../api'

const user = getUser()
const displayName = computed(() => user?.name || user?.username || '用户')

const overview = ref({ today: {}, month: {} })
const billing = ref({})
const modelTotal = ref(0)
const modelOnline = ref(0)
const daily = ref([])
const topModels = ref([])
const recentLogs = ref([])

const fmtNum = n => Number(n || 0).toLocaleString('en-US')
const fmtMoney = n => Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const fmtTokens = n => {
  n = Number(n || 0)
  return n >= 1000000 ? (n / 1000000).toFixed(1) + 'M' : n >= 1000 ? (n / 1000).toFixed(1) + 'K' : String(n)
}

const now = new Date()
const week = '日一二三四五六'[now.getDay()]
const todayText = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')} 星期${week}`
const greetText = now.getHours() < 6 ? '凌晨好' : now.getHours() < 12 ? '上午好' : now.getHours() < 14 ? '中午好' : now.getHours() < 18 ? '下午好' : '晚上好'

const today = computed(() => overview.value.today || {})
const month = computed(() => overview.value.month || {})
const hasBalance = computed(() => billing.value && billing.value.balance !== undefined && billing.value.balance !== null)
const balanceState = computed(() => {
  if (!hasBalance.value) return { label: '待同步', class: 'tag-gray' }
  return Number(billing.value.balance) < 50
    ? { label: '余额偏低', class: 'tag-danger' }
    : { label: '余额充足', class: 'tag-success' }
})

const ICONS = {
  requests: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
  tokens: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 7V4h16v3M9 20h6M12 4v16"/></svg>',
  cost: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>',
  models: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/></svg>',
  chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a8 8 0 0 1-8 8H4l2-3a8 8 0 1 1 15-5z"/></svg>',
  prompt: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 3h14v18l-7-4-7 4z"/><path d="M9 8h6M9 12h4"/></svg>',
  kb: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M13 10h5M13 14h5"/></svg>',
  graph: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="7" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8.3 6.4l7.4.3M7.2 8.2l3.7 7.6M16.8 9.2l-3.6 6.6"/></svg>',
  onto: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="6" rx="1"/><rect x="14" y="3" width="7" height="6" rx="1"/><rect x="8.5" y="15" width="7" height="6" rx="1"/><path d="M6.5 9v3h11V9M12 12v3"/></svg>',
  rag: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21M8 10.5h5"/></svg>',
  key: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="7.5" cy="15.5" r="4.5"/><path d="M11 12l9-9m-3 3 2.5 2.5M15 9l2 2"/></svg>'
}

const kpis = computed(() => [
  { label: '调用请求', today: fmtNum(today.value.requests), month: fmtNum(month.value.requests), note: '本日 / 本月请求量', to: '/fe-dashboard/usage-logs', tone: 'blue', icon: ICONS.requests },
  { label: 'Token 消耗', today: fmtTokens(today.value.tokens), month: fmtTokens(month.value.tokens), note: '本日 / 本月 Token', to: '/fe-dashboard/costs', tone: 'cyan', icon: ICONS.tokens },
  { label: '消费金额', today: '¥' + fmtMoney(today.value.cost), month: '¥' + fmtMoney(month.value.cost), note: '本日 / 本月消费', to: '/fe-admin/billing', tone: 'amber', icon: ICONS.cost },
  { label: '平台模型', today: String(modelOnline.value), month: String(modelTotal.value), periods: ['在线', '全部'], note: '已上架 / 全部模型', to: '/fe-models/models', tone: 'green', icon: ICONS.models }
])

const quicks = [
  { title: '体验中心', desc: '在线对话调试', to: '/fe-chats/playground', tone: 'blue', icon: ICONS.chat },
  { title: '模型广场', desc: '查看可用模型', to: '/fe-models/models', tone: 'indigo', icon: ICONS.models },
  { title: '提示词广场', desc: '复用优质模板', to: '/fe-prompt/square', tone: 'amber', icon: ICONS.prompt },
  { title: '知识库 KB', desc: '知识资产工作台', to: '/fe-knowledgebase/kb-next', tone: 'cyan', icon: ICONS.kb },
  { title: '知识图谱', desc: '实体关系探索', to: '/fe-graph/graph-v2', tone: 'green', icon: ICONS.graph },
  { title: '本体图谱', desc: 'Schema 与规则', to: '/fe-graph/onto-next', tone: 'violet', icon: ICONS.onto },
  { title: 'RAG 管理', desc: '检索策略配置', to: '/fe-knowledgebase/rag', tone: 'teal', icon: ICONS.rag },
  { title: 'API Key', desc: '密钥创建与轮转', to: '/fe-admin/apikey', tone: 'slate', icon: ICONS.key }
]

async function getJson(url) {
  try {
    const token = localStorage.getItem('genai_token') || ''
    const r = await fetch(url, { headers: token ? { Authorization: token } : {} }).then(res => res.json())
    return r?.code === 0 ? r.data : null
  } catch { return null }
}

onMounted(async () => {
  const [ov, bl, md, online, dl, bm, lg] = await Promise.all([
    getJson('/api/costs/overview'),
    getJson('/api/billing/summary'),
    getJson('/api/models?size=1'),
    getJson('/api/models?status=1&size=1'),
    getJson('/api/costs/daily?days=14'),
    getJson('/api/costs/by-model?days=14'),
    getJson('/api/logs?size=5')
  ])
  if (ov) overview.value = ov
  if (bl) billing.value = bl
  if (md) modelTotal.value = Number(md.total ?? (Array.isArray(md) ? md.length : 0)) || 0
  if (online) modelOnline.value = Number(online.total ?? (Array.isArray(online) ? online.length : 0)) || 0
  if (dl) daily.value = [...dl].reverse()
  if (bm) topModels.value = bm.slice(0, 5)
  if (lg) recentLogs.value = lg.list || []
})

/* ===== 趋势图：指标 / 区间切换，HTML 圆点避免 SVG 拉伸 ===== */
const trendMetrics = [
  { key: 'requests', label: '请求量', format: v => fmtNum(v) },
  { key: 'tokens', label: 'Token', format: v => fmtTokens(v) },
  { key: 'cost', label: '成本', format: v => '¥' + fmtMoney(v) }
]
const trendRanges = [7, 14]
const trendMetric = ref('requests')
const trendRange = ref(7)
const hoveredIndex = ref(null)

const trendMetricConf = computed(() => trendMetrics.find(m => m.key === trendMetric.value) || trendMetrics[0])
const visibleDaily = computed(() => daily.value.slice(-trendRange.value))
const series = computed(() => visibleDaily.value.map(d => Number(d[trendMetric.value]) || 0))
const maxVal = computed(() => Math.max(1, ...series.value))

const xPct = i => visibleDaily.value.length <= 1 ? 50 : 8 + (i * 84) / (visibleDaily.value.length - 1)
const yPct = v => 84 - (Number(v || 0) / maxVal.value) * 68
const linePoints = computed(() => series.value.map((v, i) => `${xPct(i)},${yPct(v)}`).join(' '))
const areaPoints = computed(() => visibleDaily.value.length ? `8,84 ${linePoints.value} ${xPct(visibleDaily.value.length - 1)},84` : '')
const fmtAxis = v => trendMetric.value === 'cost' ? '¥' + fmtMoney(v) : fmtTokens(v)
const yTicks = computed(() => [1, 2 / 3, 1 / 3, 0].map(f => ({ top: yPct(maxVal.value * f), label: fmtAxis(maxVal.value * f) })))

const hoveredPoint = computed(() => {
  const i = hoveredIndex.value
  if (i == null || !visibleDaily.value[i]) return null
  return { date: visibleDaily.value[i].statDate, value: series.value[i] || 0, x: xPct(i), y: yPct(series.value[i]) }
})
const chartTipStyle = computed(() => hoveredPoint.value
  ? { left: `clamp(72px, ${hoveredPoint.value.x}%, calc(100% - 72px))`, top: hoveredPoint.value.y + '%' }
  : {})

watch([trendMetric, trendRange], () => { hoveredIndex.value = null })

/* ===== 成本构成与排行 ===== */
const DIST_COLORS = ['#4D6BFE', '#22C55E', '#F59E0B', '#06B6D4', '#A855F7']
const totalCostRaw = computed(() => topModels.value.reduce((s, m) => s + Number(m.cost || 0), 0))
const ratioPct = c => totalCostRaw.value ? Math.round((Number(c || 0) / totalCostRaw.value) * 1000) / 10 : 0
const mixGradient = computed(() => {
  if (!topModels.value.length || !totalCostRaw.value) return 'conic-gradient(#EEF1FE 0 100%)'
  let acc = 0
  const stops = topModels.value.map((m, i) => {
    const start = acc
    acc += (Number(m.cost || 0) / totalCostRaw.value) * 100
    return `${DIST_COLORS[i % DIST_COLORS.length]} ${start}% ${acc}%`
  })
  return `conic-gradient(${stops.join(',')})`
})

/* ===== 最近调用动态 ===== */
function statusLabel(s) {
  if (s === 'success' || s === 'SUCCESS') return '成功'
  if (s === 'fail' || s === 'FAIL' || s === 'error' || s === 'ERROR') return '失败'
  return s || '未知'
}
function statusClass(s) {
  return ['success', 'SUCCESS'].includes(s) ? 'success' : ['fail', 'FAIL', 'error', 'ERROR'].includes(s) ? 'danger' : 'warning'
}
function parseTime(v) {
  if (!v) return null
  const d = new Date(String(v).trim().replace(' ', 'T'))
  return Number.isNaN(d.getTime()) ? null : d
}
function relTime(v) {
  const d = parseTime(v)
  if (!d) return '—'
  const diff = Math.max(0, Date.now() - d.getTime())
  const m = Math.floor(diff / 60000)
  if (m < 1) return '刚刚'
  if (m < 60) return `${m}分钟前`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h}小时前`
  return `${Math.floor(h / 24)}天前`
}
function fmtDuration(ms) {
  const n = Number(ms || 0)
  return n >= 1000 ? (n / 1000).toFixed(1) + 's' : n + 'ms'
}
</script>

<style scoped>
.home-page {
  --canvas: #f6f8fb;
  --line: #e8edf5;
  --ink: #1a1f2e;
  --muted: #6b7280;
  display: flex;
  flex-direction: column;
  gap: 10px;
  height: calc(100vh - 45px);
  min-height: 640px;
  margin: -24px -20px -40px;
  padding: 12px 20px 14px;
  background: var(--canvas);
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}

.card {
  border: 1px solid var(--line);
  border-radius: 16px;
  box-shadow: 0 4px 18px rgba(30, 45, 90, 0.045);
  overflow: hidden;
}
.card-header { padding: 16px 20px; border-bottom: 1px solid var(--line); }
.card-body { padding: 18px 20px; }
.card-title { font-size: 15px; font-weight: 650; letter-spacing: -0.2px; }
.card-subtitle { font-size: 12px; color: var(--muted); margin-top: 3px; }
.card-link { font-size: 12.5px; color: var(--accent); font-weight: 600; text-decoration: none; }
.card-link:hover { color: var(--accent-hover); }

/* Hero */
.home-hero {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex: 0 0 auto;
  gap: 18px;
  min-height: 112px;
  padding: 12px 22px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: linear-gradient(118deg, #ffffff 0%, #f8faff 58%, #eef2ff 100%);
  box-shadow: 0 6px 24px rgba(30, 45, 90, 0.06);
  overflow: hidden;
}
.hero-glow {
  position: absolute;
  right: 12%;
  top: -110px;
  width: 220px;
  height: 220px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(77, 107, 254, 0.14), rgba(77, 107, 254, 0));
  pointer-events: none;
}
.hero-main, .hero-actions { position: relative; z-index: 1; }
.hero-eyebrow { font-size: 10px; font-weight: 700; letter-spacing: 1.4px; color: var(--accent); margin-bottom: 4px; }
.home-hero h1 { font-size: 21px; line-height: 1.2; letter-spacing: -0.6px; font-weight: 720; margin: 0; }
.wave { display: inline-block; animation: wave 2.4s ease-in-out infinite; transform-origin: 70% 70%; }
.hero-desc { margin-top: 3px; font-size: 11.5px; color: var(--muted); }
.hero-balance { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
.balance-label { font-size: 11px; color: var(--muted); }
.balance-value { font-size: 17px; letter-spacing: -0.5px; }
.balance-link { font-size: 11.5px; color: var(--accent); font-weight: 600; }
.balance-link:hover { color: var(--accent-hover); }
.hero-actions { display: flex; gap: 8px; flex-shrink: 0; }

/* KPI */
.kpi-grid {
  display: grid;
  flex: 0 0 auto;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.kpi-card {
  --tone: #4d6bfe;
  --tone-soft: #eef1fe;
  position: relative;
  display: block;
  min-height: 106px;
  padding: 10px 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 4px 18px rgba(30, 45, 90, 0.045);
  color: inherit;
  text-decoration: none;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}
.kpi-card:hover { transform: translateY(-2px); border-color: var(--tone); box-shadow: 0 10px 24px rgba(30, 45, 90, 0.09); }
.kpi-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.kpi-label { font-size: 11.5px; color: var(--muted); }
.kpi-values {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 1px minmax(0, 1fr);
  gap: 9px;
  align-items: center;
  margin-top: 8px;
}
.kpi-metric { min-width: 0; }
.kpi-period { display: block; margin-bottom: 2px; font-size: 10px; color: var(--text-tertiary); }
.kpi-metric b {
  display: block;
  font-size: 17px;
  font-weight: 720;
  letter-spacing: -0.5px;
  line-height: 1.15;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.kpi-split { width: 1px; height: 26px; background: var(--line); }
.kpi-note { margin-top: 6px; font-size: 10px; color: var(--text-tertiary); }
.kpi-icon, .cap-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--tone-soft);
  color: var(--tone);
  flex-shrink: 0;
}
.kpi-icon { width: 30px; height: 30px; border-radius: 8px; }
.kpi-icon svg { width: 16px; height: 16px; }

.tone-blue { --tone: #4d6bfe; --tone-soft: #eef1fe; }
.tone-cyan { --tone: #0891b2; --tone-soft: #e6f7fa; }
.tone-amber { --tone: #d97706; --tone-soft: #fef3e2; }
.tone-green { --tone: #059669; --tone-soft: #e8f7f1; }
.tone-indigo { --tone: #5b62d6; --tone-soft: #eef0ff; }
.tone-violet { --tone: #8b5cf6; --tone-soft: #f3edff; }
.tone-teal { --tone: #0d9488; --tone-soft: #e6f7f4; }
.tone-slate { --tone: #475569; --tone-soft: #eef1f5; }

/* 能力矩阵 */
.capability { flex: 0 0 auto; }
.capability-head {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 8px 14px; border-bottom: 1px solid var(--line);
}
.capability-hint { font-size: 11px; color: var(--text-tertiary); }
.capability-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 5px; padding: 8px; }
.cap-item {
  display: flex; align-items: center; gap: 7px;
  min-height: 42px; padding: 6px 8px;
  border: 1px solid var(--line); border-radius: 9px;
  background: #fff; color: inherit; text-decoration: none;
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
  animation: rise 0.32s ease both;
}
.cap-item:hover { transform: translateY(-2px); border-color: var(--tone); box-shadow: 0 8px 18px rgba(30, 45, 90, 0.08); }
.cap-icon { width: 26px; height: 26px; border-radius: 7px; }
.cap-icon svg { width: 15px; height: 15px; }
.cap-copy { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 1px; }
.cap-copy b { font-size: 11.5px; font-weight: 650; }
.cap-copy small { font-size: 10px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cap-arrow { font-size: 11px; color: var(--text-quaternary); transition: color 0.16s ease, transform 0.16s ease; }
.cap-item:hover .cap-arrow { color: var(--tone); transform: translate(2px, -2px); }

/* 趋势 + 排行 + 右栏 */
.work-grid { display: grid; flex: 1 1 auto; min-height: 0; grid-template-columns: minmax(0, 1.75fr) minmax(280px, 1fr); gap: 10px; align-items: stretch; }
.work-main, .work-side { display: flex; flex-direction: column; gap: 10px; min-width: 0; min-height: 0; }
.trend-card, .rank-card { display: flex; flex-direction: column; min-height: 0; }
.trend-card { flex: 1.1 1 0; }
.rank-card { flex: 1 1 0; }
.work-side .mix-card { flex: 0 0 auto; }
.work-side .activity-card { flex: 1 1 auto; min-height: 0; }

.trend-head { align-items: center; padding: 10px 16px; }
.trend-controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.segmented { display: inline-flex; padding: 2px; border: 1px solid var(--line); border-radius: 8px; background: #f8fafc; }
.segmented button {
  height: 24px; padding: 0 10px; border-radius: 6px;
  font-size: 11.5px; color: var(--muted); white-space: nowrap; transition: all 0.14s;
}
.segmented button:hover { color: var(--ink); }
.segmented button.active { background: #fff; color: var(--accent); font-weight: 650; box-shadow: var(--shadow-xs); }
.segmented.compact button { padding: 0 8px; }

.trend-body { flex: 1; min-height: 0; display: flex; flex-direction: column; padding: 9px 16px 12px; }
.trend-summary { display: flex; align-items: baseline; gap: 8px; margin-bottom: 6px; }
.trend-summary span { font-size: 11.5px; color: var(--muted); }
.trend-summary b { font-size: 17px; letter-spacing: -0.5px; }
.chart-wrap { position: relative; flex: 1; min-height: 96px; height: auto; }
.trend-svg { position: absolute; inset: 0; width: 100%; height: 84%; overflow: visible; }
.chart-grid { stroke: #e9edf5; stroke-width: 1; stroke-dasharray: 4 5; vector-effect: non-scaling-stroke; }
.chart-area { fill: rgba(77, 107, 254, 0.11); }
.chart-line { fill: none; stroke: var(--accent); stroke-width: 2.4; stroke-linejoin: round; stroke-linecap: round; }
.chart-y-axis { position: absolute; left: 0; top: 0; width: 100%; height: 84%; pointer-events: none; }
.chart-y-axis span {
  position: absolute; left: 0; transform: translateY(-50%);
  font-size: 9.5px; color: var(--text-tertiary); background: rgba(255, 255, 255, 0.82); padding: 0 3px;
}
.chart-point {
  position: absolute; z-index: 2; width: 10px; height: 10px; padding: 0;
  border: 2px solid var(--accent); border-radius: 50%; background: #fff;
  transform: translate(-50%, -50%); cursor: pointer;
  transition: transform 0.14s ease, box-shadow 0.14s ease;
}
.chart-point:hover, .chart-point:focus { transform: translate(-50%, -50%) scale(1.35); box-shadow: 0 0 0 5px rgba(77, 107, 254, 0.16); outline: none; }
.chart-x-axis { position: absolute; left: 0; right: 0; bottom: 0; height: 20px; }
.chart-x-axis span { position: absolute; transform: translateX(-50%); font-size: 9.5px; color: var(--text-tertiary); white-space: nowrap; }
.chart-tip {
  position: absolute; z-index: 3; transform: translate(-50%, calc(-100% - 12px));
  display: flex; flex-direction: column; gap: 2px; padding: 6px 9px;
  border-radius: 8px; background: #1a1f2e; color: #fff; font-size: 10.5px;
  box-shadow: 0 8px 20px rgba(26, 31, 46, 0.24); pointer-events: none; white-space: nowrap;
}
.chart-tip b { font-size: 12px; }
.chart-empty { flex: 1; min-height: 96px; display: flex; align-items: center; justify-content: center; font-size: 12px; color: var(--text-tertiary); }

.rank-card .card-header { padding: 10px 16px; }
.rank-card .table-wrap { flex: 1; min-height: 0; overflow: auto; }
.rank-table th, .rank-table td { padding: 7px 16px; font-size: 12px; white-space: nowrap; }
.rank-table th { text-align: left; color: var(--text-tertiary); font-weight: 500; border-bottom: 1px solid var(--line); position: sticky; top: 0; background: #fff; z-index: 1; }
.rank-table td { border-bottom: 1px solid var(--line-light); }
.rank-table tr:last-child td { border-bottom: 0; }
.rank-table .num { text-align: right; font-variant-numeric: tabular-nums; }
.model-link { color: var(--accent); font-weight: 650; }
.model-link:hover { color: var(--accent-hover); }
.ratio-cell { display: flex; align-items: center; gap: 8px; min-width: 116px; }
.ratio-bar { display: inline-block; width: 66px; height: 6px; border-radius: 4px; background: var(--bg-soft); overflow: hidden; }
.ratio-bar i { display: block; height: 100%; border-radius: 4px; background: var(--accent); }
.ratio-num { font-size: 11px; color: var(--muted); min-width: 34px; text-align: right; }
.empty-row { text-align: center; color: var(--text-tertiary); padding: 24px 16px !important; }

.mix-card .card-header, .activity-card .card-header { padding: 9px 14px; }
.mix-body { display: flex; flex-direction: row; align-items: center; gap: 12px; padding: 10px 14px; }
.donut {
  width: 78px; height: 78px; border-radius: 50%; flex-shrink: 0;
  background: var(--mix-gradient);
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 6px 18px rgba(30, 45, 90, 0.08);
}
.donut-hole {
  width: 50px; height: 50px; border-radius: 50%; background: #fff;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 1px;
}
.donut-hole span { font-size: 11px; font-weight: 720; letter-spacing: -0.4px; }
.donut-hole small { font-size: 8px; color: var(--muted); }
.mix-legend { flex: 1; min-width: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 3px 8px; }
.mix-row { display: flex; align-items: center; gap: 6px; font-size: 10.5px; }
.mix-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
.mix-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--muted); }
.mix-row b { font-variant-numeric: tabular-nums; }

.activity-list { flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 1px; overflow: auto; padding: 6px 16px; }
.activity-row { display: flex; align-items: center; gap: 9px; padding: 6px 0; border-bottom: 1px solid var(--line-light); }
.activity-row:last-child { border-bottom: 0; }
.activity-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; background: var(--warning); }
.activity-dot.success { background: var(--success); }
.activity-dot.danger { background: var(--danger); }
.activity-main { flex: 1; min-width: 0; }
.activity-title { display: flex; align-items: center; gap: 7px; }
.activity-title b { font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.status-text { font-size: 10.5px; color: var(--warning); }
.status-text.success { color: var(--success); }
.status-text.danger { color: var(--danger); }
.activity-meta { margin-top: 2px; font-size: 10.5px; color: var(--text-tertiary); }
.activity-duration { font-size: 11px; color: var(--muted); font-variant-numeric: tabular-nums; flex-shrink: 0; }

@keyframes rise { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
@keyframes wave { 0%, 70%, 100% { transform: rotate(0); } 78% { transform: rotate(12deg); } 86% { transform: rotate(-8deg); } }

@media (max-width: 1280px) {
  .home-page { height: auto; min-height: calc(100vh - 45px); }
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .capability-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .work-grid { grid-template-columns: 1fr; }
  .work-side { display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
}
@media (max-width: 760px) {
  .home-hero { flex-direction: column; align-items: flex-start; padding: 16px 18px; }
  .hero-actions { width: 100%; }
  .hero-actions .btn { flex: 1; }
  .kpi-grid, .capability-grid { grid-template-columns: 1fr; }
  .work-side { grid-template-columns: 1fr; }
  .trend-head { flex-direction: column; align-items: flex-start; }
  .chart-wrap { flex: 0 0 150px; }
  .rank-table th, .rank-table td { padding: 8px 12px; }
}
@media (max-height: 760px) {
  .home-page { height: auto; min-height: calc(100vh - 45px); }
  .chart-wrap { flex: 0 0 130px; }
  .work-grid { min-height: 360px; }
}
@media (prefers-reduced-motion: reduce) {
  .cap-item, .wave { animation: none; }
  .kpi-card, .cap-item { transition: none; }
}
</style>
