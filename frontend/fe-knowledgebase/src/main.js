import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
// qiankun 生命周期注册（等价 vite-plugin-qiankun helper，包内 ESM 未导出该方法故内联）
const qk = window.proxy || window
function renderWithQiankun(lifecycles) {
  if (qk && qk.__POWERED_BY_QIANKUN__ && qk.qiankunName) {
    window.moudleQiankunAppLifeCycles = window.moudleQiankunAppLifeCycles || {}
    window.moudleQiankunAppLifeCycles[qk.qiankunName] = lifecycles
  }
}
import './assets/style.css'

let instance = null
const base = location.pathname.startsWith('/fe-knowledgebase/') ? '/fe-knowledgebase/' : '/'

const router = createRouter({
  history: createWebHistory(base),
  routes: [
    { path: '/kb', component: () => import('./views/Kb.vue') },
    { path: '/kb-next', component: () => import('./views/KbNext.vue') },
    { path: '/kb-v2', component: () => import('./views/KbV2.vue') },
    { path: '/rag', component: () => import('./views/Rag.vue') },
    { path: '/ocr', component: () => import('./views/Ocr.vue') },
    { path: '/ocr-v2', component: () => import('./views/OcrV2.vue') },
    { path: '/:pathMatch(.*)*', component: () => import('./views/Placeholder.vue') }
  ]
})

function renderApp(props = {}) {
  instance = createApp(App)
  instance.use(router)
  const el = props.container ? props.container.querySelector('#app') : '#app'
  instance.mount(el)
}

renderWithQiankun({
  bootstrap() {},
  mount(props) { renderApp(props) },
  unmount() { if (instance) { instance.unmount(); instance = null } },
  update() {}
})

if (!window.proxy) {
  // 独立访问：标记根节点，便于整页铺满样式生效
  document.documentElement.classList.add('standalone')
  renderApp()
}
