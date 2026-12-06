<template>
  <div class="billing-page">
    <div class="page-header">
      <div>
        <div class="page-title">账单中心</div>
        <div class="page-subtitle">账户资产、收支分析与交易对账单 · jv-genai-billing</div>
      </div>
    </div>

    <div class="asset-grid">
      <div class="asset-card primary">
        <div class="asset-top">
          <div>
            <div class="asset-label">账户可用余额</div>
            <div class="asset-value">{{ summaryLoaded ? '¥' + fmtMoney(summary.balance) : '¥--' }}</div>
          </div>
          <span class="asset-badge" :class="{ low: balanceLow }">{{ balanceStatus }}</span>
        </div>
        <div class="asset-footer">
          <button class="btn btn-light btn-sm" @click="openTopup">＋ 立即充值</button>
          <span class="asset-hint">预警线 ¥50.00</span>
        </div>
      </div>

      <div class="asset-card">
        <div class="asset-card-head">
          <span class="asset-icon consume">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M4 19V5m0 14h16M8 15l3-4 3 2 4-6" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </span>
          <span class="asset-label">本月消费</span>
        </div>
        <div class="asset-value small">{{ summaryLoaded ? '¥' + fmtMoney(summary.monthConsume) : '¥--' }}</div>
        <div class="asset-meta">日均 ¥{{ fmtMoney(monthConsumeAvg) }} · {{ summary.monthRequests || 0 }} 次调用</div>
      </div>

      <div class="asset-card">
        <div class="asset-card-head">
          <span class="asset-icon topup">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <rect x="3" y="6" width="18" height="12" rx="2" />
              <path d="M3 10h18M16 14h2" stroke-linecap="round" />
            </svg>
          </span>
          <span class="asset-label">本月充值</span>
        </div>
        <div class="asset-value small">{{ summaryLoaded ? '¥' + fmtMoney(summary.monthTopup) : '¥--' }}</div>
        <div class="asset-meta">{{ summary.monthTopupCount || 0 }} 笔入账</div>
      </div>

      <div class="asset-card">
        <div class="asset-card-head">
          <span class="asset-icon today">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M12 3v18M5 10l7-7 7 7" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </span>
          <span class="asset-label">今日消费</span>
        </div>
        <div class="asset-value small">{{ summaryLoaded ? '¥' + fmtMoney(summary.todayConsume) : '¥--' }}</div>
        <div class="asset-meta">实时累计 · {{ summary.todayRequests || 0 }} 次调用</div>
      </div>
    </div>


    <div class="card flow-card">
      <div class="card-header flow-head">
        <div class="insight-title">
          <b>账单流水明细</b>
          <span class="text-xs muted">共 {{ total }} 条</span>
        </div>
        <button class="btn btn-secondary btn-sm" :disabled="!orders.length" @click="exportCsv">导出当前页 CSV</button>
      </div>

      <div class="flow-toolbar">
        <div class="segmented">
          <div class="seg" :class="{ active: type === '' }" @click="setType('')">全部</div>
          <div class="seg" :class="{ active: type === 'topup' }" @click="setType('topup')">充值记录</div>
          <div class="seg" :class="{ active: type === 'consume' }" @click="setType('consume')">消费账单</div>
        </div>
        <select class="form-select flow-select" v-model="channelFilter" @change="applyFilters">
          <option v-for="c in channelOptions" :key="c.value" :value="c.value">{{ c.label }}</option>
        </select>
        <input class="form-input flow-date" type="date" v-model="from" @change="markCustomRange" />
        <span class="muted">至</span>
        <input class="form-input flow-date" type="date" v-model="to" @change="markCustomRange" />
        <input
          class="form-input flow-search"
          v-model="keyword"
          placeholder="搜索订单号 / 备注"
          @keyup.enter="applyFilters"
        />
        <button class="btn btn-primary btn-sm" @click="applyFilters">查询</button>
        <button class="btn btn-secondary btn-sm" @click="resetFilters">重置</button>
      </div>
      <div v-if="copyError" class="copy-error">{{ copyError }}</div>
      <div v-if="filterError" class="toolbar-error">{{ filterError }}</div>

      <div class="table-wrap">
        <table class="flow-table">
          <thead>
            <tr>
              <th>订单号</th>
              <th>类型</th>
              <th class="text-right">变动金额</th>
              <th class="text-right">交易后余额</th>
              <th>渠道</th>
              <th>时间</th>
              <th>备注</th>
            </tr>
          </thead>
          <tbody>
            <template v-if="loadingOrders">
              <tr><td colspan="7"><div class="empty compact">加载中…</div></td></tr>
            </template>
            <template v-else-if="!orders.length">
              <tr><td colspan="7"><div class="empty compact">所选条件下暂无数据</div></td></tr>
            </template>
            <template v-else>
              <tr v-for="o in orders" :key="o.id">
                <td class="order-no">
                  <span class="mono">{{ o.orderNo }}</span>
                  <button class="copy-btn" @click="copyOrder(o.orderNo)">
                    {{ copiedOrder === o.orderNo ? '已复制' : '复制' }}
                  </button>
                </td>
                <td>
                  <span class="tag" :class="o.type === 'topup' ? 'tag-success' : 'tag-info'">
                    {{ o.type === 'topup' ? '充值' : '消费' }}
                  </span>
                </td>
                <td class="text-right num-cell" :class="o.type === 'topup' ? 'in' : 'out'">{{ signedMoney(o) }}</td>
                <td class="text-right mono">¥{{ fmtMoney(o.balanceAfter) }}</td>
                <td><span class="channel-pill">{{ channelName(o.channel) }}</span></td>
                <td class="muted">{{ fmtTime(o.createdAt) }}</td>
                <td class="muted remark" :title="o.remark">{{ o.remark || '-' }}</td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>

      <div class="flow-footer">
        <span class="text-sm muted">共 {{ total }} 条 · 第 {{ page }} / {{ totalPages }} 页</span>
        <div class="pager-ctrl">
          <select class="form-select page-size" :value="size" @change="changeSize($event.target.value)">
            <option v-for="s in [10, 20, 50, 100]" :key="s" :value="s">{{ s }} 条/页</option>
          </select>
          <button class="btn btn-secondary btn-sm" :disabled="page <= 1" @click="changePage(page - 1)">上一页</button>
          <button class="btn btn-secondary btn-sm" :disabled="page >= totalPages" @click="changePage(page + 1)">下一页</button>
        </div>
      </div>
    </div>

    <div v-if="topupOpen" class="modal-mask show" @click.self="closeTopup">
      <div class="modal topup-modal">
        <div class="modal-header">
          <div>
            <div class="modal-title">账户充值</div>
            <div class="modal-subtitle">选择充值金额与支付方式，提交后即时到账</div>
          </div>
          <button class="modal-close" :disabled="submitting" @click="closeTopup">×</button>
        </div>
        <div class="modal-body">
          <div class="topup-block">
            <label class="form-label">充值金额</label>
            <div class="amount-options">
              <button
                v-for="a in amountOptions"
                :key="a"
                type="button"
                class="amount-opt"
                :class="{ active: Number(amount) === a }"
                @click="pickAmount(a)"
              >¥{{ a.toLocaleString('zh-CN') }}</button>
              <button
                type="button"
                class="amount-opt"
                :class="{ active: !amountOptions.includes(Number(amount)) }"
                @click="focusCustom"
              >自定义</button>
            </div>
            <input
              ref="amountInput"
              class="form-input topup-input"
              type="number"
              min="0.01"
              step="0.01"
              v-model="amount"
              placeholder="输入充值金额"
            />
          </div>

          <div class="topup-block">
            <label class="form-label">支付方式</label>
            <div class="pay-grid">
              <div
                v-for="m in payMethods"
                :key="m.value"
                class="pay-method"
                :class="{ active: channel === m.value }"
                @click="channel = m.value"
              >
                <span class="pay-icon" :style="{ color: m.color, background: m.bg }">{{ m.short }}</span>
                <span class="pay-label">{{ m.label }}</span>
                <span class="pay-radio"></span>
              </div>
            </div>
          </div>

          <div class="topup-preview">
            <div><span class="muted">当前余额</span><b>¥{{ fmtMoney(summary.balance) }}</b></div>
            <span class="preview-arrow">→</span>
            <div><span class="muted">充值后余额</span><b class="preview-after">¥{{ fmtMoney(afterBalance) }}</b></div>
          </div>
          <div class="topup-note">当前为沙箱模拟充值，提交后即时入账并生成充值单号。</div>
          <div v-if="topupError" class="form-error">{{ topupError }}</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" :disabled="submitting" @click="closeTopup">取消</button>
          <button class="btn btn-primary" :disabled="submitting || !canTopup" @click="doTopup">
            {{ submitting ? '提交中…' : '确认充值' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { api } from '../api'

const summary = ref({})
const summaryLoaded = ref(false)
const orders = ref([])
const total = ref(0)
const type = ref('')
const channelFilter = ref('')
const keyword = ref('')
const page = ref(1)
const size = ref(10)
const loadingOrders = ref(false)
const filterError = ref('')
const topupOpen = ref(false)
const amount = ref(100)
const channel = ref('alipay')
const submitting = ref(false)
const topupError = ref('')
const amountInput = ref(null)
const copiedOrder = ref('')
const copyError = ref('')
const from = ref(monthsAgoStart(3))
const to = ref(todayStr())

const amountOptions = [50, 100, 500, 1000, 5000]
const channelOptions = [
  { value: '', label: '全部渠道' },
  { value: 'alipay', label: '支付宝' },
  { value: 'wechat', label: '微信支付' },
  { value: 'bank_card', label: '银行卡' },
  { value: 'balance', label: '对公转账' },
  { value: 'api', label: '模型调用' }
]
const payMethods = [
  { value: 'alipay', label: '支付宝', short: '支', color: '#1677FF', bg: '#EAF3FF' },
  { value: 'wechat', label: '微信支付', short: '微', color: '#07C160', bg: '#E8F9F0' },
  { value: 'bank_card', label: '银行卡', short: '卡', color: '#5B6472', bg: '#F1F3F5' },
  { value: 'balance', label: '对公转账', short: '企', color: '#7B5CFF', bg: '#F1EDFF' }
]
const CHANNEL_META = {
  alipay: { label: '支付宝', short: '支', color: '#1677FF', bg: '#EAF3FF' },
  wechat: { label: '微信支付', short: '微', color: '#07C160', bg: '#E8F9F0' },
  bank_card: { label: '银行卡', short: '卡', color: '#5B6472', bg: '#F1F3F5' },
  balance: { label: '对公转账', short: '企', color: '#7B5CFF', bg: '#F1EDFF' },
  api: { label: '模型调用', short: 'API', color: '#4D6BFE', bg: '#EEF1FE' }
}

const totalPages = computed(() => Math.max(1, Math.ceil(Number(total.value || 0) / Number(size.value || 1))))
const balanceLow = computed(() => Number(summary.value.balance || 0) < 50)
const balanceStatus = computed(() => balanceLow.value ? '余额偏低' : '余额充足')
const monthConsumeAvg = computed(() => {
  const days = Math.max(1, new Date().getDate())
  return Number(summary.value.monthConsume || 0) / days
})
const topupAmount = computed(() => Number(amount.value) || 0)
const afterBalance = computed(() => Number(summary.value.balance || 0) + topupAmount.value)
const canTopup = computed(() => topupAmount.value > 0 && !submitting.value)

onMounted(() => {
  loadSummary()
  loadOrders()
})

function pad(n) { return String(n).padStart(2, '0') }
function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
function monthsAgoStart(n) {
  const d = new Date()
  d.setDate(1)
  d.setMonth(d.getMonth() - n)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-01`
}

async function loadSummary() {
  const res = await api('/api/billing/summary')
  if (res.code === 0) {
    summary.value = res.data || {}
    summaryLoaded.value = true
  }
}

async function loadOrders() {
  loadingOrders.value = true
  filterError.value = ''
  try {
    const params = new URLSearchParams({
      page: String(page.value),
      size: String(size.value)
    })
    if (type.value) params.set('type', type.value)
    if (channelFilter.value) params.set('channel', channelFilter.value)
    if (keyword.value.trim()) params.set('keyword', keyword.value.trim())
    if (from.value) params.set('from', from.value)
    if (to.value) params.set('to', to.value)
    const res = await api('/api/billing/orders?' + params.toString())
    if (res.code === 0) {
      orders.value = res.data?.list || []
      total.value = Number(res.data?.total || 0)
      const pages = Math.max(1, Number(res.data?.totalPages || 1))
      if (page.value > pages) {
        page.value = pages
        return loadOrders()
      }
    } else {
      orders.value = []
      total.value = 0
      filterError.value = res.message || '账单加载失败'
    }
  } catch (e) {
    orders.value = []
    total.value = 0
    filterError.value = '账单加载失败，请稍后重试'
  } finally {
    loadingOrders.value = false
  }
}

function setType(t) {
  type.value = t
  page.value = 1
  loadOrders()
}

function applyFilters() {
  filterError.value = ''
  if (!from.value || !to.value) {
    filterError.value = '请选择完整的时间区间'
    return
  }
  if (from.value > to.value) {
    filterError.value = '开始日期不能晚于结束日期'
    return
  }
  page.value = 1
  loadOrders()
}

function markCustomRange() {
  filterError.value = ''
}

function resetFilters() {
  type.value = ''
  channelFilter.value = ''
  keyword.value = ''
  from.value = monthsAgoStart(3)
  to.value = todayStr()
  page.value = 1
  filterError.value = ''
  loadOrders()
}

function changePage(p) {
  page.value = Math.min(Math.max(Number(p) || 1, 1), totalPages.value)
  loadOrders()
}

function changeSize(v) {
  size.value = Number(v) || 10
  page.value = 1
  loadOrders()
}

function openTopup() {
  amount.value = 100
  channel.value = 'alipay'
  topupError.value = ''
  submitting.value = false
  topupOpen.value = true
}

function closeTopup() {
  if (submitting.value) return
  topupOpen.value = false
}

function pickAmount(v) {
  amount.value = v
}

function focusCustom() {
  amount.value = ''
  nextTick(() => amountInput.value?.focus())
}

async function doTopup() {
  const n = Number(amount.value)
  if (!n || n <= 0) {
    topupError.value = '请输入有效的充值金额'
    return
  }
  if (n > 1000000) {
    topupError.value = '单笔充值金额不能超过 1,000,000 元'
    return
  }
  submitting.value = true
  topupError.value = ''
  try {
    const res = await api('/api/billing/topup', {
      method: 'POST',
      body: JSON.stringify({ amount: n, channel: channel.value })
    })
    if (res.code === 0) {
      topupOpen.value = false
      amount.value = 100
      page.value = 1
      await Promise.all([loadSummary(), loadOrders()])
    } else {
      topupError.value = res.message || '充值失败'
    }
  } catch (e) {
    topupError.value = '充值失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}

async function copyOrder(orderNo) {
  let ok = false
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(orderNo)
      ok = true
    }
  } catch (e) {
    ok = false
  }
  if (!ok) {
    const ta = document.createElement('textarea')
    ta.value = orderNo
    ta.setAttribute('readonly', '')
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    try { ok = document.execCommand('copy') } catch (e) { ok = false }
    ta.remove()
  }
  copiedOrder.value = ok ? orderNo : ''
  if (!ok) {
    copyError.value = '复制失败，请手动选择订单号'
    setTimeout(() => { copyError.value = '' }, 2000)
    return
  }
  setTimeout(() => {
    if (copiedOrder.value === orderNo) copiedOrder.value = ''
  }, 1600)
}

function exportCsv() {
  if (!orders.value.length) return
  const esc = v => `"${String(v ?? '').replace(/"/g, '""')}"`
  const header = ['订单号', '类型', '变动金额', '交易后余额', '渠道', '时间', '备注']
  const rows = orders.value.map(o => [
    o.orderNo,
    o.type === 'topup' ? '充值' : '消费',
    signedMoney(o),
    '¥' + fmtMoney(o.balanceAfter),
    channelName(o.channel),
    fmtTime(o.createdAt),
    o.remark || ''
  ])
  const csv = '\uFEFF' + [header, ...rows].map(r => r.map(esc).join(',')).join('\n')
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `billing-${todayStr()}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

function channelMeta(c) {
  return CHANNEL_META[c] || {
    label: c || '-',
    short: String(c || '?').slice(0, 2).toUpperCase(),
    color: '#6B7280',
    bg: '#F3F4F6'
  }
}
function channelName(c) { return channelMeta(c).label }
function fmtMoney(v) {
  return Number(v || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
function signedMoney(o) {
  return (o.type === 'topup' ? '+' : '-') + '¥' + fmtMoney(o.amount)
}
function fmtTime(s) {
  return s ? String(s).replace('T', ' ').slice(0, 19) : ''
}
</script>

<style scoped>
.billing-page { padding-bottom: 8px; }

.asset-grid {
  display: grid;
  grid-template-columns: 1.4fr 1fr 1fr 1fr;
  gap: 16px;
  margin-bottom: 16px;
}
.asset-card {
  min-height: 150px;
  padding: 18px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid var(--border);
  box-shadow: 0 1px 2px rgba(17, 24, 39, 0.03);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
}
.asset-card.primary {
  border: none;
  color: #fff;
  background:
    radial-gradient(circle at 88% 8%, rgba(77, 107, 254, 0.5), transparent 34%),
    linear-gradient(135deg, #1f2937 0%, #111827 58%, #0b1220 100%);
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.16);
}
.asset-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.asset-label { font-size: 13px; color: var(--text-secondary); }
.asset-card.primary .asset-label { color: rgba(255, 255, 255, 0.68); }
.asset-value {
  margin-top: 8px;
  font-size: 34px;
  line-height: 1.05;
  font-weight: 700;
  letter-spacing: -0.8px;
  font-variant-numeric: tabular-nums;
}
.asset-value.small { font-size: 26px; margin-top: 12px; }
.asset-badge {
  flex-shrink: 0;
  padding: 4px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  color: #a7f3d0;
  background: rgba(16, 185, 129, 0.16);
  border: 1px solid rgba(16, 185, 129, 0.24);
}
.asset-badge.low {
  color: #fecdd3;
  background: rgba(227, 77, 89, 0.18);
  border-color: rgba(227, 77, 89, 0.28);
}
.asset-footer { display: flex; align-items: center; gap: 12px; }
.asset-hint { font-size: 11.5px; color: rgba(255, 255, 255, 0.52); }
.btn-light {
  background: #fff;
  color: #111827;
  border: 1px solid #fff;
}
.btn-light:hover { background: #f3f4f6; }
.asset-card-head { display: flex; align-items: center; gap: 9px; }
.asset-icon {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.asset-icon svg { width: 17px; height: 17px; }
.asset-icon.consume { color: #4d6bfe; background: #eef1fe; }
.asset-icon.topup { color: #00a870; background: #e8f7f1; }
.asset-icon.today { color: #ed7b2f; background: #fef3e8; }
.asset-meta {
  margin-top: 8px;
  font-size: 11.5px;
  color: var(--text-tertiary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.insight-title { display: flex; align-items: baseline; gap: 10px; min-width: 0; }
.insight-title b { font-size: 14px; }

.num-cell { font-variant-numeric: tabular-nums; white-space: nowrap; }
.num-cell .text-xs { margin-left: 5px; }
.in { color: var(--success); }
.out { color: var(--danger); }

.flow-card { overflow: hidden; }
/* 流水列表：表头固定，仅记录行上下滚动 */
.flow-card .table-wrap { overflow: auto; scrollbar-gutter: stable; }
.flow-card thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: #fff;
  box-shadow: inset 0 -1px 0 var(--border);
}
@media (max-width: 1100px) {
  .flow-card .table-wrap { max-height: 58vh; }
}
.flow-head { align-items: center; gap: 12px; }
.flow-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid var(--border-light);
  border-bottom: 1px solid var(--border-light);
}
.flow-select { width: 124px; height: 30px; font-size: 12.5px; }
.flow-date { width: 138px; height: 30px; font-size: 12.5px; }
.flow-search { width: 190px; height: 30px; font-size: 12.5px; }
.toolbar-error {
  padding: 8px 16px;
  color: var(--danger);
  background: var(--danger-soft);
  font-size: 12.5px;
}
.flow-table th, .flow-table td { padding: 11px 14px; }
.flow-table th { font-size: 12px; }
.flow-table td { font-size: 12.5px; }
.flow-table .order-no { white-space: nowrap; }
.flow-table .tag { white-space: nowrap; }
.copy-btn {
  margin-left: 6px;
  border: 0;
  background: transparent;
  color: var(--text-tertiary);
  font-size: 11px;
  cursor: pointer;
  padding: 2px 3px;
  border-radius: 4px;
}
.copy-btn:hover { color: var(--accent); background: var(--accent-soft); }
.copy-error {
  margin: 0 18px 12px;
  padding: 7px 11px;
  border-radius: 8px;
  font-size: 12px;
  color: #b42318;
  background: #fef3f2;
  border: 1px solid #fecdca;
}
.flow-table .remark {
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.channel-pill {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 6px;
  background: var(--bg-soft);
  color: var(--text-secondary);
  font-size: 11.5px;
  white-space: nowrap;
}
.flow-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-top: 1px solid var(--border-light);
}
.pager-ctrl { display: flex; align-items: center; gap: 8px; }
.pager-ctrl .btn:disabled { opacity: 0.45; cursor: not-allowed; }
.page-size { width: 104px; height: 30px; font-size: 12.5px; }
.empty.compact { padding: 36px 0; }

.topup-modal { max-width: 560px; }
.topup-block { margin-bottom: 20px; }
.topup-block:last-of-type { margin-bottom: 0; }
.topup-block .form-label { display: block; margin-bottom: 9px; }
.amount-options { gap: 8px; }
.amount-opt {
  min-width: 72px;
  height: 38px;
  padding: 0 14px;
  border: 1px solid transparent;
  font-size: 13.5px;
}
.amount-opt.active { border-color: var(--primary); }
.topup-input { margin-top: 10px; height: 38px; }
.pay-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.pay-method {
  height: 54px;
  margin-bottom: 0;
  padding: 0 12px;
  gap: 10px;
}
.pay-icon {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 11px;
  font-weight: 700;
}
.pay-label { font-size: 13px; }
.pay-radio { margin-left: auto; }
.topup-preview {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 18px;
  padding: 14px 16px;
  border-radius: 10px;
  background: var(--bg-soft);
  margin-top: 18px;
}
.topup-preview > div { display: flex; flex-direction: column; gap: 3px; text-align: center; }
.topup-preview b { font-size: 15px; font-variant-numeric: tabular-nums; }
.topup-preview .muted { font-size: 11.5px; }
.preview-arrow { color: var(--text-tertiary); }
.preview-after { color: var(--success); }
.topup-note {
  margin-top: 10px;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--text-tertiary);
}
.form-error { margin-top: 10px; }

@media (max-width: 1100px) {
  .asset-grid { grid-template-columns: 1.4fr 1fr 1fr; }
  .asset-card.primary { grid-column: span 1; }
  .asset-card:last-child { grid-column: span 3; min-height: 116px; }
}
@media (max-width: 900px) {
  .asset-grid { grid-template-columns: 1fr 1fr; }
  .asset-card.primary { grid-column: span 2; }
  .asset-card:last-child { grid-column: span 2; min-height: 116px; }
  .flow-search { width: 100%; }
}
@media (max-width: 620px) {
  .asset-grid { grid-template-columns: 1fr; }
  .asset-card.primary, .asset-card:last-child { grid-column: span 1; }
  .pay-grid { grid-template-columns: 1fr; }
  .flow-footer { align-items: flex-start; flex-direction: column; }
}
</style>

<style>
/* 窄屏：内容无法在一屏内放下，回退为整页滚动，列表自身仍限高滚动 */
@media (max-width: 1100px) {
  #subapp-container.fill-page:has(.billing-page) { height: auto !important; min-height: 0 !important; overflow: visible !important; }
  #subapp-container.fill-page:has(.billing-page) #app,
  #subapp-container.fill-page:has(.billing-page) > * { height: auto !important; min-height: 0 !important; }
}

/* 定高模式：账单页铺满内容区，仅流水表格滚动（宽屏内容可完整容纳时启用） */
@media (min-width: 1101px) {
  #subapp-container.fill-page:has(.billing-page) #app,
  #subapp-container.fill-page:has(.billing-page) .app {
    height: 100%; min-height: 0; overflow: hidden;
    display: flex; flex-direction: column;
  }
  #subapp-container.fill-page:has(.billing-page) .main-wrap { flex: 1; min-height: 0; }
  #subapp-container.fill-page:has(.billing-page) .main {
    flex: 1; min-width: 0; height: 100%; min-height: 0;
    display: flex; flex-direction: column; overflow: hidden;
  }
  #subapp-container.fill-page:has(.billing-page) .main > .content {
    flex: 1; min-height: 0; display: flex; flex-direction: column;
    overflow: auto; padding: 12px 16px;
  }
  #subapp-container.fill-page:has(.billing-page) .billing-page {
    display: flex; flex-direction: column;
    flex: 1; height: 100%; min-height: 0;
  }
  #subapp-container.fill-page:has(.billing-page) .billing-page > .asset-grid,
  #subapp-container.fill-page:has(.billing-page) .flow-card > .flow-head,
  #subapp-container.fill-page:has(.billing-page) .flow-card > .flow-toolbar,
  #subapp-container.fill-page:has(.billing-page) .flow-card > .flow-footer { flex-shrink: 0; }
  /* 铺满模式下压缩顶部信息区，把高度让给流水列表 */
  #subapp-container.fill-page:has(.billing-page) .billing-page > .page-header { margin-bottom: 10px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .page-title { font-size: 18px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .page-subtitle { font-size: 12px; margin-top: 2px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-grid { margin-bottom: 10px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-card { min-height: 100px; padding: 12px 14px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-label { font-size: 12px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-value { font-size: 24px; margin-top: 4px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-value.small { font-size: 19px; margin-top: 4px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-meta { margin-top: 2px; font-size: 11px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-footer { gap: 8px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-icon { width: 24px; height: 24px; border-radius: 7px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .asset-icon svg { width: 14px; height: 14px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .flow-head { padding: 8px 14px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .flow-toolbar { padding: 7px 14px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .flow-footer { padding: 7px 14px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .flow-table th,
  #subapp-container.fill-page:has(.billing-page) .billing-page .flow-table td { padding: 8px 14px; }
  /* 备注列限宽，把空间让给时间列，避免折行抬高行高 */
  #subapp-container.fill-page:has(.billing-page) .billing-page .flow-table .remark { max-width: 200px; }
  #subapp-container.fill-page:has(.billing-page) .billing-page .flow-table td.muted { white-space: nowrap; }
  #subapp-container.fill-page:has(.billing-page) .billing-page > .flow-card {
    display: flex; flex-direction: column;
    flex: 1; min-height: 260px;
  }
  #subapp-container.fill-page:has(.billing-page) .flow-card > .table-wrap {
    flex: 1; min-height: 0; max-height: none;
    overflow: auto; scrollbar-gutter: stable;
  }
  /* 满 10 条才均摊行高铺满列表；不足 10 条按自然行高，剩余空间留白 */
  #subapp-container.fill-page:has(.billing-page) .flow-card > .table-wrap > table:has(tbody > tr:nth-child(10)) { height: 100%; }
}

/* 铺满模式下的窄宽区间：备注列再收窄，避免表格出现横向滚动 */
@media (min-width: 1101px) and (max-width: 1180px) {
  #subapp-container.fill-page:has(.billing-page) .billing-page .flow-table .remark { max-width: 130px; }
}
</style>
