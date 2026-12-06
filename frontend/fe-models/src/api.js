/** 统一请求封装
 *  容错约定：网络失败 / 后端未启动 / 非 JSON 响应时返回 { code: -1, message }，
 *  调用方按 code === 0 判断即可，页面可展示明确的不可用提示而不是空白。 */
export async function api(path, options = {}) {
  const token = localStorage.getItem('genai_token') || ''
  const { headers: extra, ...rest } = options
  let res
  try {
    res = await fetch(path, {
      ...rest,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: token } : {}),
        ...(extra || {})
      }
    })
  } catch (e) {
    return { code: -1, message: '网络错误：' + (e.message || '无法连接后端') }
  }
  const text = await res.text()
  let body
  try {
    body = text ? JSON.parse(text) : {}
  } catch (e) {
    return { code: -1, message: `接口不可用（HTTP ${res.status}），请确认模型服务（38086）已启动` }
  }
  if (!res.ok && body.code === undefined) {
    return { code: -1, message: body.message || body.detail || `请求失败（HTTP ${res.status}）` }
  }
  return body
}
export function getUser() {
  try { return JSON.parse(localStorage.getItem('genai_user') || 'null') } catch { return null }
}
