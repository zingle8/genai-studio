<template>
  <div class="onx-pane">
    <!-- 指标卡 -->
    <div class="onx-ov-cards">
      <div class="onx-ovx dark" @click="$emit('goto', 'library')">
        <span class="onx-ovx-label">本体资产与健康总览</span>
        <b class="onx-ovx-value">{{ ontos.length }}<em>个本体</em></b>
        <span class="onx-ovx-sub">{{ spaces.length }} 个空间 · {{ datasources.length }} 个数据源 · 当前「{{ activeName }}」</span>
        <span v-if="errorCount" class="onx-ovx-warn">
          <i class="onx-dot"></i>{{ errorCount }} 项一致性问题 · 去处理 ›
        </span>
        <span v-else class="onx-ovx-ok"><i class="onx-dot live"></i>当前本体一致性检查通过</span>
      </div>

      <div class="onx-ovx" @click="$emit('goto', { tab: 'studio', step: 1 })">
        <span class="onx-ovx-label">概念与对象规模</span>
        <b class="onx-ovx-value">{{ totalObjects }}<em>业务对象</em></b>
        <span class="onx-ovx-sub">{{ totalRels }} 条关系 · 当前本体 {{ classes.length }} 类 / {{ rels.length }} 关系</span>
        <span class="onx-ovx-delta">{{ props.length }} 个字段属性 · {{ states.length }} 条状态流转</span>
      </div>

      <div class="onx-ovx" @click="$emit('goto', { tab: 'studio', step: 3 })">
        <span class="onx-ovx-label">校验与规则覆盖</span>
        <b class="onx-ovx-value">{{ constraints.length + rules.length }}<em>条规则约束</em></b>
        <span class="onx-ovx-sub">{{ constraints.length }} 条防呆校验 · {{ rules.length }} 条推导规则</span>
        <span class="onx-ovx-delta">{{ eventDefs.length }} 个事件定义 · {{ timeline.length }} 个时间窗</span>
      </div>

      <div class="onx-ovx" @click="$emit('goto', { tab: 'studio', step: 4 })">
        <span class="onx-ovx-label">数据映射与发布</span>
        <b class="onx-ovx-value">{{ mappings.length }}<em>条映射</em></b>
        <span class="onx-ovx-sub">{{ versions.length }} 个版本快照 · {{ releasedCount }} 个已发布生产</span>
        <span class="onx-ovx-delta">当前版本 {{ activeVersion }}</span>
      </div>
    </div>

    <div class="onx-ov2">
      <!-- 左：完备度 + 动态 -->
      <div class="onx-card">
        <div class="onx-card-h">
          <span>本体要素完备度</span>
          <i>{{ activeName }}</i>
          <span class="onx-grow"></span>
          <button class="onx-btn xs" @click="$emit('goto', { tab: 'studio', step: 1 })">进入建模 ›</button>
        </div>
        <div class="onx-card-b">
          <div class="onx-bars">
            <div v-for="b in bars" :key="b.label" class="onx-bar-row">
              <span>{{ b.label }}</span>
              <span class="onx-bar"><i :style="{ width: b.pct + '%', background: b.color }"></i></span>
              <b>{{ b.value }}</b>
            </div>
          </div>

          <div class="onx-card-h" style="border-bottom:0;padding:14px 0 6px">
            <span>最近建模动态</span>
            <i>{{ feed.length }} 条</i>
          </div>
          <div v-if="!feed.length" class="onx-empty">
            <b>暂无变更记录</b>
            <span>新增对象或提交版本后会在这里留痕</span>
          </div>
          <div v-else class="onx-feed">
            <div v-for="(f, i) in feed" :key="i" class="onx-feed-row">
              <span class="onx-feed-time">{{ f.time }}</span>
              <span class="onx-feed-txt">{{ f.text }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 右：核心本体快捷入口 -->
      <div class="onx-card">
        <div class="onx-card-h">
          <span>核心本体快捷入口</span>
          <span class="onx-grow"></span>
          <button class="onx-btn xs" @click="$emit('goto', 'library')">全部 ›</button>
        </div>
        <div class="onx-card-b">
          <div v-if="!ontos.length" class="onx-empty">
            <b>还没有本体</b>
            <span>点击右上角「＋ 新建本体」开始</span>
          </div>
          <div v-else class="onx-quick">
            <div v-for="o in quickOntos" :key="o.id" class="onx-quick-row" @click="enterStudio(o.id)">
              <div class="onx-quick-t">
                <i class="onx-dot" :style="{ background: o.id === oid ? '#0052d9' : '#c9cdd4' }"></i>
                {{ o.name }}
                <span class="onx-chip" :class="o.version === activeVersion && o.id === oid ? 'blue' : ''">{{ o.version || 'v1' }}</span>
              </div>
              <div class="onx-quick-s">
                {{ o.space_name || '—' }} · {{ o.class_count || 0 }} 对象 · {{ o.rel_count || 0 }} 关系
              </div>
              <div class="onx-quick-acts" @click.stop>
                <button class="onx-link" @click="enterStudio(o.id)">去建模</button>
                <button class="onx-link" @click="enterQuery(o.id)">检索问答</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import {
  spaces, ontos, oid, datasources, classes, rels, props, states, eventDefs,
  constraints, rules, timeline, mappings, versions, events, checkIssues,
  activeOnto, totalObjects, totalRels, selectOnto, fmtShortTime
} from '../../utils/ontoStore'

const emit = defineEmits(['goto'])

const activeName = computed(() => (activeOnto.value && activeOnto.value.name) || '未选择本体')
const activeVersion = computed(() => (activeOnto.value && activeOnto.value.version) || '—')
const releasedCount = computed(() => versions.value.filter(v => v.state === '已发布').length)
const errorCount = computed(() => (checkIssues.value || []).filter(i => i.level === 'error').length)

const quickOntos = computed(() => ontos.value.slice(0, 6))

/** 完备度：以当前本体的规模为基准做相对评估（对象数按 12 个达到满格） */
const bars = computed(() => {
  const pct = (v, full) => Math.max(0, Math.min(100, Math.round((v / full) * 100)))
  return [
    { label: '业务对象 Classes', value: classes.value.length, pct: pct(classes.value.length, 12), color: '#0052d9' },
    { label: '字段属性 Properties', value: props.value.length, pct: pct(props.value.length, 30), color: '#3b7ff5' },
    { label: '对象关系 Relations', value: rels.value.length, pct: pct(rels.value.length, 15), color: '#5b8ff9' },
    { label: '防呆校验 Constraints', value: constraints.value.length, pct: pct(constraints.value.length, 10), color: '#2ba471' },
    { label: '推导规则 Rules', value: rules.value.length, pct: pct(rules.value.length, 10), color: '#e37318' },
    { label: '物理映射 Mappings', value: mappings.value.length, pct: pct(mappings.value.length, 20), color: '#7b61ff' }
  ]
})

const feed = computed(() => {
  const v = (versions.value || []).map(x => ({
    at: x.created_at || '',
    text: `版本 ${x.label || 'v' + x.version_no} · ${x.note || x.op || '提交快照'}${x.env ? ' · ' + x.env : ''}`
  }))
  const e = (events.value || []).map(x => ({
    at: x.occurred_at || '',
    text: `${x.kind || '事件'} · ${x.name}${x.description ? '：' + x.description : ''}`
  }))
  const ts = (s) => {
    const t = new Date(String(s).replace(' ', 'T').replace(/([+-]\d{2})$/, '$1:00')).getTime()
    return isNaN(t) ? 0 : t
  }
  return [...v, ...e]
    .filter(x => x.at)
    .sort((a, b) => ts(b.at) - ts(a.at))
    .slice(0, 7)
    .map(x => ({ time: fmtShortTime(x.at), text: x.text }))
})

async function enterStudio(id) {
  await selectOnto(id)
  emit('goto', { tab: 'studio', step: 1 })
}
async function enterQuery(id) {
  await selectOnto(id)
  emit('goto', 'query')
}
</script>
