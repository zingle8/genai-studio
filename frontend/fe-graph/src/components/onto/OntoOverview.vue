<template>
  <div class="onx-pane">
    <!-- 指标卡 -->
    <div class="onx-ov-cards">
      <div class="onx-ovx dark" @click="$emit('goto', 'library')">
        <span class="onx-ovx-label">本体资产与健康总览<i class="onx-scope">全部</i></span>
        <b class="onx-ovx-value">{{ ontos.length }}<em>个本体</em></b>
        <span class="onx-ovx-sub">{{ spaces.length }} 个空间 · {{ datasources.length }} 个数据源 · 当前选中「{{ activeName }}」</span>
        <span v-if="errorCount" class="onx-ovx-warn">
          <i class="onx-dot"></i>{{ errorCount }} 项一致性问题 · 去处理 ›
        </span>
        <span v-else class="onx-ovx-ok"><i class="onx-dot live"></i>当前本体一致性检查通过</span>
      </div>

      <div class="onx-ovx" @click="$emit('goto', { tab: 'studio', step: 1 })">
        <span class="onx-ovx-label">概念与对象规模<i class="onx-scope">全部</i></span>
        <b class="onx-ovx-value">{{ totalObjects }}<em>业务对象</em></b>
        <span class="onx-ovx-sub">{{ totalRels }} 条关系 · 当前本体 {{ classes.length }} 类 / {{ rels.length }} 关系</span>
        <span class="onx-ovx-delta">{{ props.length }} 个字段属性 · {{ states.length }} 条状态流转</span>
      </div>

      <div class="onx-ovx" @click="$emit('goto', { tab: 'studio', step: 3 })">
        <span class="onx-ovx-label">校验与规则覆盖<i class="onx-scope">当前本体</i></span>
        <b class="onx-ovx-value">{{ constraints.length + rules.length }}<em>条规则约束</em></b>
        <span class="onx-ovx-sub">{{ constraints.length }} 条防呆校验 · {{ rules.length }} 条推导规则</span>
        <span class="onx-ovx-delta">{{ eventDefs.length }} 个事件定义 · {{ timeline.length }} 个时间窗</span>
      </div>

      <div class="onx-ovx" @click="$emit('goto', { tab: 'studio', step: 4 })">
        <span class="onx-ovx-label">数据映射与发布<i class="onx-scope">当前本体</i></span>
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
          <i>全部 {{ ontos.length }} 个本体 · 点击行切换</i>
          <span class="onx-grow"></span>
          <button class="onx-btn xs" @click="$emit('goto', { tab: 'studio', step: 1 })">进入建模 ›</button>
        </div>
        <div class="onx-card-b">
          <div v-if="!ontos.length" class="onx-empty">
            <b>还没有本体</b>
            <span>创建本体后这里会显示各本体的要素规模对比</span>
          </div>
          <div v-else class="onx-cmp">
            <div class="onx-cmp-h">
              <span>本体</span>
              <span>对象</span>
              <span>属性</span>
              <span>关系</span>
              <span>流转</span>
              <span>校验</span>
              <span>规则</span>
              <span>映射</span>
              <span>事件</span>
            </div>
            <div
              v-for="o in ontos" :key="o.id" class="onx-cmp-row"
              :class="{ on: o.id === oid }" :title="`切换到 ${o.name}`"
              @click="pickOnto(o.id)"
            >
              <span class="onx-cmp-name">
                <i class="onx-dot" :style="{ background: o.id === oid ? '#0052d9' : '#c9cdd4' }"></i>
                <b>{{ o.name }}</b>
                <em>{{ o.version || 'v1' }}</em>
                <span v-if="o.id === oid" class="onx-chip blue">当前</span>
              </span>
              <span>{{ o.class_count || 0 }}</span>
              <span>{{ o.prop_count || 0 }}</span>
              <span>{{ o.rel_count || 0 }}</span>
              <span>{{ o.state_count || 0 }}</span>
              <span>{{ o.constraint_count || 0 }}</span>
              <span>{{ o.rule_count || 0 }}</span>
              <span>{{ o.mapping_count || 0 }}</span>
              <span>{{ o.event_count || 0 }}</span>
            </div>
          </div>

          <div class="onx-card-h" style="border-bottom:0;padding:14px 0 6px">
            <span>最近建模动态</span>
            <i>{{ activeName }} · {{ feed.length }} 条</i>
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

/** 完备度对比表：直接取列表接口的统计字段，全部本体同屏可比 */
async function pickOnto(id) {
  if (id === oid.value) return
  await selectOnto(id)
}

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
