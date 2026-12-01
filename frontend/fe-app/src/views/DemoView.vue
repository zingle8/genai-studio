<template>
  <div class="demo-wrap">
    <div class="demo-head">
      <div>
        <div class="demo-title">{{ meta.title }}</div>
        <div class="demo-sub">{{ meta.sub }} · 界面范式 Demo（纯前端演示数据）</div>
      </div>
      <span class="demo-badge">新版界面预览</span>
    </div>
    <div class="demo-stage">
      <iframe ref="frame" :src="src" class="demo-frame" frameborder="0" title="界面范式 Demo" @load="onFrameLoad" />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
const frame = ref(null)

const PAGES = {
  kb: { file: 'kb.html', title: '知识库 KB', sub: '空间 / 知识名称 · 文档 / 分块 / 元数据 / 版本 / 命中' },
  kg: { file: 'knowledge-graph.html', title: '知识图谱', sub: '场景探索 · 图例 · Inspector · 最短路径' },
  onto: { file: 'ontology.html', title: '本体图谱', sub: '9 类组成要素 · 推理控制台 · 版本发布管道' },
  ocr: { file: 'ocr.html', title: 'OCR 文档识别', sub: '框选 · 置信度 · 版面还原' },
  hub: { file: 'hub.html', title: 'AI 知识工程工作台', sub: 'OCR → KB → RAG → KG ← Onto 总览' }
}

const key = computed(() => PAGES[route.params.key] ? route.params.key : 'hub')
const meta = computed(() => PAGES[key.value])
const src = computed(() => '/demo/' + PAGES[key.value].file)

function onGoto(e) {
  const target = e.detail
  if (target && PAGES[target] && target !== key.value) router.push('/demo/' + target)
}

function onFrameLoad() {
  const win = frame.value && frame.value.contentWindow
  if (win && !win.__uiwbBridge) {
    win.__uiwbBridge = true
    win.addEventListener('uiwb:goto', (e) => window.postMessage({ type: 'uiwb:goto', detail: e.detail }, '*'))
    win.addEventListener('uiwb:enter', (e) => window.postMessage({ type: 'uiwb:goto', detail: e.detail }, '*'))
  }
}

function onMessage(e) {
  if (e.data && e.data.type === 'uiwb:goto') onGoto({ detail: e.data.detail })
}

onMounted(() => {
  window.addEventListener('uiwb:goto', onGoto)
  window.addEventListener('message', onMessage)
})
onBeforeUnmount(() => {
  window.removeEventListener('uiwb:goto', onGoto)
  window.removeEventListener('message', onMessage)
})
</script>

<style scoped>
.demo-wrap {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 200px);
  min-height: 620px;
  background: #fff;
  border: 1px solid var(--border-light, #e5e7eb);
  border-radius: 10px;
  overflow: hidden;
}
.demo-head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-light, #e5e7eb);
}
.demo-title { font-size: 15px; font-weight: 700; color: var(--text, #1f2937); }
.demo-sub { font-size: 11.5px; color: var(--text-secondary, #6b7280); margin-top: 3px; }
.demo-badge {
  font-size: 11px;
  color: #2563eb;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 20px;
  padding: 4px 10px;
  white-space: nowrap;
}
.demo-stage { flex: 1; min-height: 0; }
.demo-frame { width: 100%; height: 100%; border: 0; display: block; }
</style>
