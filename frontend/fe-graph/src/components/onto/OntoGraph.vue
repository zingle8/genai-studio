<template>
  <!-- 全屏时 teleport 到 body：铺满整个页面的图层，不受任何祖先容器定位/裁剪影响 -->
  <Teleport to="body" :disabled="!fullscreen">
    <div ref="rootEl" class="onx-graph" :class="{ 'onx-graph-data': isData, 'onx-graph-full': fullscreen }" :style="{ height: fullscreen ? '100vh' : height + 'px' }">
    <div v-if="!isData" class="onx-graph-legends">
      <div v-if="legendItems.length" class="onx-graph-legend">
        <div class="onx-graph-legend-h">顶层实体类</div>
        <div v-for="g in legendItems" :key="g.name" class="onx-graph-legend-i">
          <span class="dot" :style="{ background: g.color }"></span>
          <span class="nm">{{ g.name }}</span><em>{{ g.count }}</em>
        </div>
      </div>
      <div class="onx-graph-legend onx-edge-legend">
        <div class="onx-graph-legend-h">连线图例</div>
        <div class="onx-edge-row"><span class="ln solid"></span>对象关系</div>
        <div class="onx-edge-row"><span class="ln dashed"></span>分类继承</div>
        <div class="onx-edge-row"><span class="ln dotted"></span>流程参与（参与者 → 步骤）</div>
        <div class="onx-edge-note">点划线 = 参与者 → 步骤，线上标注参与角色，线越粗置信度越高</div>
      </div>
    </div>
    <div class="onx-graph-zoom">
      <button :title="fullscreen ? '退出全屏' : '全屏查看'" @click="toggleFullscreen">{{ fullscreen ? '✕' : '⛶' }}</button>
      <button title="放大" @click="zoomBy(1.2)">＋</button>
      <button title="缩小" @click="zoomBy(1 / 1.2)">－</button>
      <button title="复位" @click="reset">↺</button>
    </div>
    <svg :viewBox="`0 0 ${W} ${H}`" @mousedown="startPan" @mousemove="onPan" @mouseup="endPan" @mouseleave="endPan">
      <defs>
        <filter :id="nodeShadowId" x="-30%" y="-30%" width="160%" height="160%">
          <feDropShadow dx="0" dy="1" stdDeviation="1.1" flood-color="#1d2129" flood-opacity="0.16" />
        </filter>
        <marker :id="markerHiId" markerWidth="8" markerHeight="8" refX="7.6" refY="4" orient="auto">
          <path d="M0 0L8 4L0 8z" fill="#0052d9" />
        </marker>
        <marker :id="markerGrayId" markerWidth="7" markerHeight="7" refX="6.6" refY="3.5" orient="auto">
          <path d="M0 0L7 3.5L0 7z" fill="#b8c0cc" />
        </marker>
        <marker :id="markerPartId" markerWidth="8" markerHeight="8" refX="7.6" refY="4" orient="auto">
          <path d="M0 0L8 4L0 8z" fill="#0f9b8e" />
        </marker>
      </defs>
      <g :transform="`translate(${pan.x} ${pan.y}) scale(${scale})`">
        <!-- 边 -->
        <g>
          <line v-for="e in drawnEdges" :key="e.key"
                :x1="pos(e.from).x" :y1="pos(e.from).y" :x2="pos(e.to).x" :y2="pos(e.to).y"
                :stroke="e.color" :stroke-width="e.width" :opacity="e.opacity"
                :stroke-dasharray="e.dashArray"
                :marker-end="`url(#${e.hl ? markerHiId : (e.kind === 'participate' ? markerPartId : markerGrayId)})`" />
          <text v-for="e in drawnEdgeLabels" :key="e.key + '-t'"
                :x="(pos(e.from).x + pos(e.to).x) / 2" :y="(pos(e.from).y + pos(e.to).y) / 2 - 3"
                font-size="8.5" :fill="e.kind === 'participate' ? '#0f9b8e' : '#86909c'"
                :font-weight="e.kind === 'participate' ? 600 : 400" text-anchor="middle">{{ e.label }}</text>
        </g>
        <!-- 节点：数据图谱用「大圆点 + 圆内标签」，其余视图保持小圆点 -->
        <g v-for="n in drawnNodes" :key="n.key" class="onx-graph-node"
           :class="{ dim: isData && activeNeighbors && !activeNeighbors.has(n.key) }"
           style="cursor:pointer" @click.stop="$emit('pick', n.node)"
           @mouseenter="onNodeHover(n, $event)" @mousemove="onNodeHover(n, $event)"
           @mouseleave="hoverNode = null">
          <title v-if="!isData">{{ (n.full || n.label) }}{{ n.node && n.node.agent ? (n.node.participations ? ' · 参与 ' + n.node.participations + ' 步' : ' · 未参与流程') : '' }}</title>
          <circle :cx="pos(n.key).x" :cy="pos(n.key).y" :r="n.r" :filter="`url(#${nodeShadowId})`"
                  :fill="n.color" :stroke="n.key === activeKey ? '#0052d9' : '#fff'"
                  :stroke-width="n.key === activeKey ? 3 : 2" />
          <text :x="labelX(n)" :y="labelY(n)" :font-size="n.font"
                :fill="isData ? '#fff' : (n.key === activeKey ? '#0052d9' : '#4e5969')" :text-anchor="labelAnchor(n)"
                :font-weight="isData || n.key === activeKey ? 600 : 400">{{ n.label }}</text>
          <g v-if="!isData && n.node && n.node.agent"
             :transform="`translate(${pos(n.key).x} ${pos(n.key).y - 11})`">
            <circle r="6" :fill="n.node.participations ? '#0f9b8e' : '#c9cdd4'" stroke="#fff" stroke-width="1.2" />
            <text y="2.4" font-size="7.5" fill="#fff" text-anchor="middle" font-weight="600">{{ n.node.participations || 0 }}</text>
          </g>
        </g>
      </g>
    </svg>
    <!-- 数据图谱节点悬浮卡：属性 / 关系 / 数据规则 -->
    <div v-if="hoverNode && tipData" class="onx-graph-tip" :style="{ left: tipPos.x + 'px', top: tipPos.y + 'px' }">
      <div class="tip-h"><b>{{ tipData.name }}</b><span>{{ tipData.type }}</span></div>
      <div v-if="tipData.classes.length" class="tip-row"><i>映射类</i>{{ tipData.classes.join('、') }}</div>
      <div v-if="tipData.propRows.length" class="tip-sec">
        <div class="tip-t">属性（{{ tipData.propRows.length }}）</div>
        <div v-for="p in tipData.propRows" :key="p.k" class="tip-row"><i>{{ p.k }}</i>{{ p.v }}</div>
      </div>
      <div v-if="tipData.rels.length" class="tip-sec">
        <div class="tip-t">关系（{{ tipData.rels.length }}）</div>
        <div v-for="(r, i) in tipData.rels" :key="'r' + i" class="tip-row">
          <i>{{ r.label || '关联' }}</i>{{ r.dir }} {{ r.other }}
        </div>
      </div>
      <div class="tip-sec">
        <div class="tip-t">数据规则</div>
        <template v-if="tipData.rules.length || tipData.constraints.length">
          <div v-for="(r, i) in tipData.rules" :key="'ru' + i" class="tip-row"><i>规则</i>{{ r.rule_code || r.code || '' }} {{ r.name || '' }}</div>
          <div v-for="(c, i) in tipData.constraints" :key="'c' + i" class="tip-row"><i>约束</i>{{ c.name || '' }}</div>
        </template>
        <div v-else class="tip-row none">该实体类暂无关联的推导规则与防呆约束</div>
      </div>
    </div>
    <div class="onx-graph-hint">
      {{ drawnNodes.length }}{{ drawnNodes.length < nodes.length ? ' / ' + nodes.length : '' }} 节点 · {{ drawnEdges.length }} 连线 · {{ isData ? '悬浮查看属性/关系/规则，点击节点即以它为中心放射展开' : '实线=对象关系，虚线=继承，点划线=流程参与；拖拽平移，点击节点查看详情' }}
      <button v-if="isData && drawnNodes.length < nodes.length" class="onx-graph-more"
              title="把更多已载入节点画进图里（分批渐进渲染）" @click="renderBudget += RENDER_STEP">
        展示更多（还有 {{ nodes.length - drawnNodes.length }} 个节点）
      </button>
    </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'

const props = defineProps({
  nodes: { type: Array, default: () => [] },
  edges: { type: Array, default: () => [] },
  activeId: { type: [String, Number], default: '' },
  /** 高亮某条边：`起点>终点:关系` */
  activeEdge: { type: String, default: '' },
  height: { type: Number, default: 340 },
  /** default = 小圆点本体图；data = 数据图谱大圆点（内嵌标签 + 有向边） */
  variant: { type: String, default: 'default' },
  /** force = 力导向；tree = 按继承边做放射分层（根在中心，子类逐层外扩） */
  layout: { type: String, default: 'force' },
  /** 是否在图左上角展示「顶层实体类」颜色图例 */
  legend: { type: Boolean, default: false },
  /** 数据图谱悬浮卡：node → { classes, rules, constraints }（按物理映射关联的本体规则，由调用方提供） */
  rulesOf: { type: Function, default: null },
  palette: { type: Array, default: () => ['#0052d9', '#2ba471', '#e37318', '#7b61ff', '#e34d59', '#0f9b8e', '#c9a227', '#eb2f96', '#5a7d00', '#8c6d46'] }
})
defineEmits(['pick'])

const isData = computed(() => props.variant === 'data')
const markerSuffix = Math.random().toString(36).slice(2, 8)
const markerHiId = 'onx-arrow-hi-' + markerSuffix
const markerGrayId = 'onx-arrow-gray-' + markerSuffix
const markerPartId = 'onx-arrow-part-' + markerSuffix
const nodeShadowId = 'onx-node-sh-' + markerSuffix

const W = 1180
const H = ref(430)
const scale = ref(1)
const pan = ref({ x: 0, y: 0 })
const layout = ref({})
const fullscreen = ref(false)

/** 顶层实体类（按 n.group 归并）→ 颜色图例，颜色与节点保持一致 */
const groupOrder = computed(() => {
  const m = new Map()
  props.nodes.forEach(n => {
    const g = String(n.group || n.type || '未分组')
    if (!m.has(g)) m.set(g, m.size)
  })
  return m
})
const groupColor = (name) => props.palette[(groupOrder.value.get(name) ?? 0) % props.palette.length]

const legendItems = computed(() => {
  if (!props.legend || isData.value) return []
  const map = new Map()
  props.nodes.forEach(n => {
    const name = String(n.group || n.type || '未分组')
    if (!map.has(name)) map.set(name, { name, color: groupColor(name), count: 0 })
    map.get(name).count += 1
  })
  return [...map.values()].sort((a, b) => b.count - a.count)
})

function toggleFullscreen() {
  fullscreen.value = !fullscreen.value
  if (fullscreen.value) {
    fitFullscreen()
    window.addEventListener('keydown', onFullscreenKey)
    window.addEventListener('resize', fitFullscreen)
  } else {
    H.value = 430
    window.removeEventListener('keydown', onFullscreenKey)
    window.removeEventListener('resize', fitFullscreen)
  }
  reset()
}
/** 全屏图层铺满整个页面：画布比例贴合真实视口 */
function fitFullscreen() {
  const vw = Math.max(1, window.innerWidth)
  const vh = Math.max(1, window.innerHeight)
  H.value = Math.max(430, Math.min(2600, Math.round(vh * W / vw)))
}
function onFullscreenKey(e) {
  if (e.key === 'Escape') {
    fullscreen.value = false
    H.value = 430
    reset()
    window.removeEventListener('keydown', onFullscreenKey)
    window.removeEventListener('resize', fitFullscreen)
  }
}
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onFullscreenKey)
  window.removeEventListener('resize', fitFullscreen)
})

const norm = (v) => String(v === undefined || v === null ? '' : v)
const nodeKey = (n) => norm(n.id !== undefined ? n.id : (n.node_id !== undefined ? n.node_id : n.name))
const edgeFrom = (e) => norm(e.source !== undefined ? e.source
  : (e.source_id !== undefined ? e.source_id
    : (e.from !== undefined ? e.from : e.start)))
const edgeTo = (e) => norm(e.target !== undefined ? e.target
  : (e.target_id !== undefined ? e.target_id
    : (e.to !== undefined ? e.to : e.end)))

const activeKey = computed(() => norm(props.activeId))

/** 渲染预算：数据图谱分批渐进渲染（初始一批，点「展示更多」逐批增加），不设死上限；
 *  预算跨「加载更多」累计（追加数据不重置）；本体概念图节点少，保持固定轻量上限 */
const RENDER_STEP = 200
const renderBudget = ref(RENDER_STEP)
const renderCap = computed(() => (isData.value ? Math.min(renderBudget.value, props.nodes.length) : 140))

/** 数据图谱：从选中节点出发的 BFS 跳数，用于分层布局与圆点尺寸 */
const hopMap = computed(() => {
  const m = new Map()
  const start = activeKey.value
  if (!isData.value || !start) return m
  const adj = new Map()
  props.edges.forEach(e => {
    const f = edgeFrom(e), t = edgeTo(e)
    if (!adj.has(f)) adj.set(f, [])
    if (!adj.has(t)) adj.set(t, [])
    adj.get(f).push(t)
    adj.get(t).push(f)
  })
  m.set(start, 0)
  const queue = [start]
  while (queue.length) {
    const cur = queue.shift()
    const depth = m.get(cur)
    if (depth >= 3) continue
    ;(adj.get(cur) || []).forEach(nb => {
      if (!m.has(nb)) { m.set(nb, depth + 1); queue.push(nb) }
    })
  }
  return m
})

/** 选中节点与其一跳邻居：数据图谱只保留这一圈，其余淡出 */
const activeNeighbors = computed(() => {
  if (!isData.value || !activeKey.value) return null
  const set = new Set([activeKey.value])
  hopMap.value.forEach((depth, key) => { if (depth <= 1) set.add(key) })
  return set
})

/** 取前 N 个节点渲染；数据图谱有选中节点时以「中心 + 一跳邻居 + 其余」排序，保证放射结构完整 */
const drawnList = computed(() => {
  const cap = renderCap.value
  const ak = isData.value ? activeKey.value : ''
  if (ak) {
    const byKey = new Map(props.nodes.map(n => [nodeKey(n), n]))
    const center = byKey.get(ak)
    if (center) {
      const nbKeys = []
      props.edges.forEach(e => {
        const f = edgeFrom(e), t = edgeTo(e)
        if (f === ak && byKey.has(t) && !nbKeys.includes(t)) nbKeys.push(t)
        if (t === ak && byKey.has(f) && !nbKeys.includes(f)) nbKeys.push(f)
      })
      const list = [center].concat(nbKeys.map(k => byKey.get(k)))
      props.nodes.forEach(n => { if (list.length < cap && !list.includes(n)) list.push(n) })
      return list.slice(0, cap)
    }
  }
  return props.nodes.slice(0, cap)
})

const drawnNodes = computed(() => drawnList.value.map(n => {
  const type = n.group || n.type || n.kind || '节点'
  const en = String(n.name || n.label || nodeKey(n))
  const cn = String(n.alias || '')
  const raw = cn ? `${cn} / ${en}` : en
  const key = nodeKey(n)
  const color = groupColor(String(type))
  if (!isData.value) {
    const maxLen = props.layout === 'tree' ? 40 : 26
    return { key, label: raw.length > maxLen ? raw.slice(0, maxLen - 1) + '…' : raw, full: raw, color, r: key === activeKey.value ? 8 : 6, font: 9.5, node: n }
  }
  const depth = hopMap.value.get(key)
  const selected = key === activeKey.value
  const near = depth === 1
  const hasFocus = !!activeKey.value
  const r = selected ? 26 : (!hasFocus ? 16 : (near ? 20 : 13))
  const font = selected ? 10 : (!hasFocus || near ? 9 : 8)
  const maxGlyphs = selected ? 4 : (r >= 20 ? 4 : 3)
  return {
    key,
    label: en.length > maxGlyphs ? en.slice(0, maxGlyphs - 1) + '…' : en,
    color,
    r,
    font,
    node: n
  }
}))

const keySet = computed(() => new Set(drawnNodes.value.map(n => n.key)))

const drawnEdges = computed(() => {
  const out = []
  for (const e of props.edges) {
    const from = edgeFrom(e), to = edgeTo(e)
    if (!keySet.value.has(from) || !keySet.value.has(to)) continue
    const key = from + '>' + to + ':' + (e.type || e.rel || e.rel_type || '')
    const hl = norm(props.activeId) === from || norm(props.activeId) === to ||
      (props.activeEdge && props.activeEdge === key)
    const kind = e.kind || ''
    const part = !isData.value && kind === 'participate'
    /* 参与边置信度可视化：高 > 中 > 低，线更粗、更实 */
    const conf = String(e.confidence || '').toLowerCase()
    const partW = conf === 'high' ? 1.9 : (conf === 'low' ? 1.2 : 1.5)
    const partO = conf === 'high' ? .95 : (conf === 'low' ? .7 : .85)
    out.push({
      key, from, to, hl, kind,
      color: hl ? '#0052d9' : (part ? '#0f9b8e' : '#c9cdd4'),
      width: isData.value ? (hl ? 2.4 : 1.2) : (hl ? 1.8 : (part ? partW : 1)),
      opacity: isData.value ? (hl ? .95 : (activeKey.value ? .22 : .5)) : (hl ? .95 : (part ? partO : .45)),
      arrow: isData.value || part,
      dash: !isData.value && kind === 'inherit',
      dashArray: isData.value ? null : (kind === 'participate' ? '7 3 2 3' : (kind === 'inherit' ? '5 3' : null)),
      label: e.type || e.rel || e.rel_type || ''
    })
    if (out.length >= Math.max(400, renderCap.value * 4)) break
  }
  return out
})

const drawnEdgeLabels = computed(() => {
  if (isData.value) return []
  const all = drawnEdges.value.filter(e => e.label && !e.dash)
  const part = all.filter(e => e.kind === 'participate')
  const rest = all.filter(e => e.kind !== 'participate')
  if (part.length + rest.length <= 14) return [...part, ...rest]
  return [...part, ...rest.filter(e => e.hl)]
})

function computeLayout() {
  const ns = drawnNodes.value
  if (!ns.length) { layout.value = {}; return }
  layout.value = isData.value
    ? radialLayout(ns)
    : (props.layout === 'tree' ? treeLayout(ns) : forceLayout(ns))
}

/** 本体概念图谱：按「继承」边（子类 → 父类）做放射分层，所有类连成一棵树 */
function treeLayout(ns) {
  const keys = new Set(ns.map(n => n.key))
  const parentOf = new Map()
  const children = new Map()
  const hasParent = (k) => parentOf.has(k)
  const reachable = (from, target) => {
    let cur = from
    const guard = new Set()
    while (cur && !guard.has(cur)) {
      if (cur === target) return true
      guard.add(cur)
      cur = parentOf.get(cur)
    }
    return false
  }
  props.edges.forEach(e => {
    if (e.kind !== 'inherit') return
    const child = edgeFrom(e), parent = edgeTo(e)
    if (!keys.has(child) || !keys.has(parent) || child === parent) return
    if (hasParent(child) || reachable(parent, child)) return
    parentOf.set(child, parent)
    if (!children.has(parent)) children.set(parent, [])
    children.get(parent).push(child)
  })

  const size = new Map()
  const counting = new Set()
  function countSubtree(k) {
    if (size.has(k)) return size.get(k)
    if (counting.has(k)) return 1
    counting.add(k)
    let total = 1
    ;(children.get(k) || []).forEach(c => { total += countSubtree(c) })
    counting.delete(k)
    size.set(k, total)
    return total
  }

  let roots = [...keys].filter(k => !parentOf.has(k))
  if (!roots.length) roots = [[...keys][0]]
  roots.forEach(countSubtree)

  const rings = [{ rx: 0, ry: 0 }, { rx: 180, ry: 74 }, { rx: 320, ry: 120 }, { rx: 440, ry: 160 }, { rx: 515, ry: 190 }]
  /* 全屏时画布更高，纵向半径等比拉伸，充分利用屏幕高度 */
  const vScale = H.value / 430
  const ringAt = (level) => {
    const r = rings[Math.min(level, rings.length - 1)]
    return { rx: r.rx, ry: r.ry * vScale }
  }
  const pos = {}

  function place(k, a0, a1, level) {
    const mid = (a0 + a1) / 2
    const ring = ringAt(level)
    pos[k] = level === 0
      ? { x: W / 2, y: H.value / 2 }
      : { x: W / 2 + Math.cos(mid) * ring.rx, y: H.value / 2 + Math.sin(mid) * ring.ry }
    const kids = (children.get(k) || []).filter(c => keys.has(c))
    if (!kids.length) return
    const total = kids.reduce((s, c) => s + (size.get(c) || 1), 0)
    let start = a0
    kids.forEach(c => {
      const span = (a1 - a0) * ((size.get(c) || 1) / total)
      place(c, start, start + span, level + 1)
      start += span
    })
  }

  const rootTotal = roots.reduce((s, r) => s + (size.get(r) || 1), 0) || 1
  let angle = -Math.PI / 2
  roots.forEach(r => {
    const span = Math.PI * 2 * ((size.get(r) || 1) / rootTotal)
    place(r, angle, angle + span, 0)
    angle += span
  })
  return pos
}

/** 数据图谱：以选中节点为圆心的放射状分层布局（中心 → 一跳邻居环 → 其余节点外环） */
function radialLayout(ns) {
  const cx = W / 2, cy = H.value / 2
  const pos = {}
  const keys = ns.map(n => n.key)
  const center = keys.includes(activeKey.value) ? activeKey.value : ''
  if (center) pos[center] = { x: cx, y: cy }
  const hop = hopMap.value
  const near = [], far = []
  keys.forEach(k => {
    if (k === center) return
    if (center && hop.get(k) === 1) near.push(k)
    else far.push(k)
  })
  far.sort((a, b) => (hop.get(a) ?? 99) - (hop.get(b) ?? 99))
  const rings = center
    ? [{ a: 206, b: 112, gap: 52 }, { a: 316, b: 172, gap: 47 }, { a: 378, b: 204, gap: 42 }]
    : [{ a: 128, b: 70, gap: 52 }, { a: 254, b: 138, gap: 47 }, { a: 352, b: 192, gap: 42 }]
  const groups = rings.map(() => [])
  /* 一跳邻居独占第一环（节点过多时溢到第二环），其余按跳数往外铺 */
  const innerCap = 12
  let pending = far
  if (center && near.length) {
    groups[0] = near.slice(0, innerCap)
    pending = near.slice(innerCap).concat(far)
  }
  let gi = center && near.length ? 1 : 0
  for (; gi < rings.length && pending.length; gi++) {
    const ring = rings[gi]
    const cap = Math.max(3, Math.floor((2 * Math.PI * Math.sqrt((ring.a ** 2 + ring.b ** 2) / 2)) / ring.gap))
    groups[gi] = pending.slice(0, cap)
    pending = pending.slice(cap)
  }
  if (pending.length) groups[rings.length - 1] = groups[rings.length - 1].concat(pending)
  groups.forEach((ringKeys, i) => placeRing(pos, ringKeys, rings[i], cx, cy, -Math.PI / 2 + i * 0.16))
  return pos
}

/** 把一组节点按弧长均匀摆在椭圆环上（按角度均分会让长轴两端挤在一起） */
function placeRing(pos, keys, ring, cx, cy, offset) {
  const n = keys.length
  if (!n) return
  const S = 720
  const pts = []
  const acc = [0]
  for (let i = 0; i <= S; i++) {
    const t = (i / S) * Math.PI * 2
    const p = { x: Math.cos(t) * ring.a, y: Math.sin(t) * ring.b }
    if (i) acc.push(acc[i - 1] + Math.hypot(p.x - pts[i - 1].x, p.y - pts[i - 1].y))
    pts.push(p)
  }
  const L = acc[S]
  const shift = ((offset || 0) / (Math.PI * 2)) * L
  keys.forEach((k, i) => {
    let target = ((i / n) * L + shift) % L
    if (target < 0) target += L
    let lo = 0, hi = S
    while (lo < hi) {
      const mid = (lo + hi) >> 1
      if (acc[mid] < target) lo = mid + 1
      else hi = mid
    }
    const j = Math.max(1, lo)
    const segLen = (acc[j] - acc[j - 1]) || 1
    const f = (target - acc[j - 1]) / segLen
    pos[k] = {
      x: cx + pts[j - 1].x + (pts[j].x - pts[j - 1].x) * f,
      y: cy + pts[j - 1].y + (pts[j].y - pts[j - 1].y) * f
    }
  })
}

/** 轻量力导向布局（本体图）：斥力 + 边引力 + 向心 */
function forceLayout(ns) {
  const cx = W / 2, cy = H.value / 2
  const pos = {}
  ns.forEach((n, i) => {
    const a = (i / ns.length) * Math.PI * 2
    const r = Math.min(W, H.value) * 0.32
    pos[n.key] = { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r }
  })
  const links = drawnEdges.value
  const k = 26
  for (let it = 0; it < 60; it++) {
    const disp = {}
    ns.forEach(n => { disp[n.key] = { x: 0, y: 0 } })
    for (let i = 0; i < ns.length; i++) {
      for (let j = i + 1; j < ns.length; j++) {
        const a = pos[ns[i].key], b = pos[ns[j].key]
        let dx = a.x - b.x, dy = a.y - b.y
        let d2 = dx * dx + dy * dy
        if (d2 < 1) { d2 = 1; dx = Math.random() - 0.5; dy = Math.random() - 0.5 }
        const f = (k * k) / d2
        disp[ns[i].key].x += dx * f; disp[ns[i].key].y += dy * f
        disp[ns[j].key].x -= dx * f; disp[ns[j].key].y -= dy * f
      }
    }
    links.forEach(e => {
      const a = pos[e.from], b = pos[e.to]
      if (!a || !b) return
      const dx = a.x - b.x, dy = a.y - b.y
      const d = Math.sqrt(dx * dx + dy * dy) || 1
      const f = d / k
      disp[e.from].x -= dx * f; disp[e.from].y -= dy * f
      disp[e.to].x += dx * f; disp[e.to].y += dy * f
    })
    ns.forEach(n => {
      const p = pos[n.key], d = disp[n.key]
      const len = Math.sqrt(d.x * d.x + d.y * d.y) || 1
      const lim = Math.min(len, 22)
      p.x += (d.x / len) * lim
      p.y += (d.y / len) * lim
      // 向心 + 边界
      p.x += (cx - p.x) * 0.012
      p.y += (cy - p.y) * 0.012
      p.x = Math.max(28, Math.min(W - 28, p.x))
      p.y = Math.max(24, Math.min(H.value - 24, p.y))
    })
  }
  return pos
}

watch(() => [props.nodes, props.edges, props.activeId, H.value], computeLayout, { immediate: true, deep: false })

function pos(key) { return layout.value[key] || { x: W / 2, y: H.value / 2 } }

/** 径向树把标签放到节点外侧，避免相邻节点文字叠在一起 */
function treeLabelSide(n) {
  if (isData.value || props.layout !== 'tree') return 'middle'
  const dx = pos(n.key).x - W / 2
  return dx > 22 ? 'start' : (dx < -22 ? 'end' : 'middle')
}
function labelAnchor(n) { return treeLabelSide(n) }
function labelX(n) {
  if (isData.value) return pos(n.key).x
  const side = treeLabelSide(n)
  return side === 'start' ? pos(n.key).x + 9 : (side === 'end' ? pos(n.key).x - 9 : pos(n.key).x)
}
function labelY(n) {
  if (isData.value) return pos(n.key).y + 3
  return treeLabelSide(n) === 'middle' ? pos(n.key).y - 11 : pos(n.key).y + 3
}

function zoomBy(f) { scale.value = Math.max(0.5, Math.min(2.4, scale.value * f)) }
function reset() { scale.value = 1; pan.value = { x: 0, y: 0 } }

/* ---------- 数据图谱节点悬浮卡 ---------- */
const hoverNode = ref(null)
const tipPos = ref({ x: 0, y: 0 })
const rootEl = ref(null)

function onNodeHover(n, e) {
  if (!isData.value) return
  const rect = rootEl.value?.getBoundingClientRect()
  if (!rect) return
  const x = Math.max(4, Math.min(e.clientX - rect.left + 14, rect.width - 340))
  const y = Math.max(4, Math.min(e.clientY - rect.top + 14, rect.height - 230))
  tipPos.value = { x, y }
  hoverNode.value = n
}

const tipData = computed(() => {
  const n = hoverNode.value
  if (!n) return null
  const node = n.node || {}
  let p = node.props || {}
  if (typeof p === 'string') { try { p = JSON.parse(p) } catch { p = {} } }
  if (!p || typeof p !== 'object' || Array.isArray(p)) p = {}
  const propRows = Object.keys(p).slice(0, 12).map(k => ({ k, v: String(p[k]) }))
  const byKey = new Map(props.nodes.map(x => [nodeKey(x), x]))
  const rels = []
  for (const e of props.edges) {
    const f = edgeFrom(e), t = edgeTo(e)
    let dir = '', other = ''
    if (f === n.key) { dir = '→'; other = t }
    else if (t === n.key) { dir = '←'; other = f }
    else continue
    rels.push({ label: String(e.type || e.rel || e.rel_type || '关联'), dir, other: byKey.get(other)?.name || other })
    if (rels.length >= 14) break
  }
  const meta = props.rulesOf ? (props.rulesOf(node) || {}) : {}
  return {
    name: node.name || n.label || n.key,
    type: String(node.type || node.group || ''),
    propRows, rels,
    classes: (meta.classes || []).slice(0, 4),
    rules: (meta.rules || []).slice(0, 6),
    constraints: (meta.constraints || []).slice(0, 4),
  }
})

let drag = null
function startPan(e) { drag = { x: e.clientX - pan.value.x, y: e.clientY - pan.value.y } }
function onPan(e) {
  if (!drag) return
  pan.value = { x: e.clientX - drag.x, y: e.clientY - drag.y }
}
function endPan() { drag = null }
</script>

<style scoped>
.onx-graph { position: relative; }
.onx-graph-node { transition: opacity .15s ease; }
.onx-graph-node.dim { opacity: .3; }
.onx-graph-data { background: #fff; }
.onx-graph-tip {
  position: absolute; z-index: 40; width: 320px; max-height: 300px; overflow: auto;
  background: #fff; border: 1px solid #e5e6eb; border-radius: 8px;
  box-shadow: 0 8px 24px rgba(29, 33, 41, .18); padding: 10px 12px;
  font-size: 12px; color: #1d2129; pointer-events: none; line-height: 1.5;
}
.onx-graph-tip .tip-h { display: flex; align-items: baseline; gap: 8px; margin-bottom: 6px; }
.onx-graph-tip .tip-h b { font-size: 13px; }
.onx-graph-tip .tip-h span { color: #86909c; font-size: 11px; }
.onx-graph-tip .tip-sec { border-top: 1px dashed #e5e6eb; margin-top: 6px; padding-top: 6px; }
.onx-graph-tip .tip-t { font-weight: 600; color: #4e5969; margin-bottom: 3px; font-size: 11px; }
.onx-graph-tip .tip-row { display: flex; gap: 6px; align-items: baseline; }
.onx-graph-tip .tip-row i {
  flex: none; font-style: normal; font-size: 10px; color: #0052d9;
  background: #f2f3f5; border-radius: 3px; padding: 0 4px; max-width: 84px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.onx-graph-tip .tip-row.none { color: #86909c; }
.onx-graph-tip .tip-row.none i { display: none; }
</style>
