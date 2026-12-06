/** 统一请求封装 */
export async function api(path, options = {}) {
  const token = localStorage.getItem('genai_token') || ''
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: token } : {}) },
    ...options
  })
  return res.json()
}
export function getUser() {
  try { return JSON.parse(localStorage.getItem('genai_user') || 'null') } catch { return null }
}
/** 跨子应用跳转：优先走主应用路由；主应用不可用时返回 false，由调用方整页跳转 */
export function goApp(path) {
  const nav = (window.proxy && window.proxy.__genaiNavigate) || window.__genaiNavigate
  if (typeof nav === 'function') { nav(path); return true }
  return false
}
