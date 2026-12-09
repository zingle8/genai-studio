<template>
  <div class="onx">
    <!-- ============ 单行顶栏：标题 + 一级 Tab + AI 上下文 + 主操作 ============ -->
    <header class="onx-top">
      <div class="onx-brand">
        <h1>本体图谱</h1>
        <span class="onx-brand-meta" title="全部本体汇总">
          {{ spaces.length }} 空间 · {{ ontos.length }} 本体 · {{ totalObjects }} 业务对象 · {{ totalRules }} 规则
        </span>
      </div>

      <div class="onx-seg scroll">
        <button v-for="t in tabs" :key="t.key" :class="{ on: tab === t.key }" @click="switchTab(t.key)">
          {{ t.label }}<i v-if="badge(t.key)">{{ badge(t.key) }}</i>
        </button>
      </div>

      <span class="onx-grow-gap"></span>

      <div class="onx-acts">
        <AiContextBar kind="onto" />
        <button class="onx-btn sm" :disabled="loading" title="刷新当前数据" @click="reloadAll">
          {{ loading ? '刷新中…' : '↻ 刷新' }}
        </button>
        <button class="onx-btn sm primary" @click="openCreate">＋ 新建本体</button>
      </div>
    </header>

    <!-- ============ 内容区 ============ -->
    <main class="onx-main">
      <div v-if="booting" class="onx-loading"><i class="onx-spin"></i>正在载入本体资产…</div>

      <template v-else>
        <OntoOverview v-if="tab === 'overview'" @goto="goto" />
        <OntoLibrary v-else-if="tab === 'library'" @goto="goto" @create="openCreate" />
        <OntoStudio v-else-if="tab === 'studio'" :step="studioStep" @goto="goto" @step="studioStep = $event" />
        <OntoQuery v-else-if="tab === 'query'" @goto="goto" />
      </template>
    </main>

    <!-- ============ 新建本体 ============ -->
    <OntoCreateModal v-if="showCreate" @close="showCreate = false" @created="onCreated" />

    <!-- ============ 全局提示 ============ -->
    <div class="onx-toasts">
      <div v-for="t in toasts" :key="t.id" class="onx-toast" :class="t.type">{{ t.msg }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import AiContextBar from '../components/AiContextBar.vue'
import OntoOverview from '../components/onto/OntoOverview.vue'
import OntoLibrary from '../components/onto/OntoLibrary.vue'
import OntoStudio from '../components/onto/OntoStudio.vue'
import OntoQuery from '../components/onto/OntoQuery.vue'
import OntoCreateModal from '../components/onto/OntoCreateModal.vue'
import '../assets/onto-next.css'
import {
  boot, loading, booting, spaces, ontos, totalObjects, toasts,
  reloadAll, selectOnto
} from '../utils/ontoStore'

const tabs = [
  { key: 'overview', label: '概览' },
  { key: 'library', label: '本体库' },
  { key: 'studio', label: '建模流水线' },
  { key: 'query', label: '推理与检索' }
]

const tab = ref('overview')
const studioStep = ref(0)
const showCreate = ref(false)

const totalRules = computed(() => ontos.value.reduce((s, o) => s + (o.rule_count || 0), 0))

function badge(key) {
  if (key === 'library') return ontos.value.length || ''
  if (key === 'studio') return totalObjects.value || ''
  if (key === 'query') return totalRules.value || ''
  return ''
}

function switchTab(key) {
  tab.value = key
}

/** 跨 Tab 跳转：'studio' | { tab, step, oid } */
async function goto(target) {
  if (!target) return
  if (typeof target === 'string') { tab.value = target; return }
  if (target.oid && target.oid !== undefined) await selectOnto(target.oid)
  if (target.step !== undefined) studioStep.value = target.step
  if (target.tab) tab.value = target.tab
}

function openCreate() {
  showCreate.value = true
}

async function onCreated(payload) {
  showCreate.value = false
  if (payload && payload.id) await selectOnto(payload.id)
  if (payload && payload.ai) { studioStep.value = 0; tab.value = 'studio' }
  else if (payload && payload.imported) { tab.value = 'library' }
  else { studioStep.value = 0; tab.value = 'studio' }
}

onMounted(boot)
</script>
