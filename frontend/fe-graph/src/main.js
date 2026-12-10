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
const base = location.pathname.startsWith('/fe-graph/') ? '/fe-graph/' : '/'

const router = createRouter({
  history: createWebHistory(base),
  routes: [
    { path: '/', redirect: '/onto-next' },
    { path: '/onto-next', component: () => import('./views/OntoNext.vue') },
    { path: '/graph', component: () => import('./views/Graph.vue') },
    { path: '/graph-v2', component: () => import('./views/GraphV2.vue') },
    { path: '/:pathMatch(.*)*', component: () => import('./views/Placeholder.vue') }
  ]
})

// 页面标题：本体图谱与知识图谱共用同一子应用，按路由区分（qiankun 内由主应用管标题）
if (!window.proxy) {
  router.afterEach((to) => {
    document.title = to.path.startsWith('/graph') ? '知识图谱' : '本体图谱'
  })
}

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

if (!window.proxy) { renderApp() }
